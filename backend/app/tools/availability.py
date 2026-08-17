"""
check_doctor_availability tool.

STRICT RULE FROM THE SPEC: the AI must never invent availability.
This function is the single source of truth — it queries real clinic
working hours + existing bookings in Postgres and returns actual free slots.
"""
from datetime import datetime, timedelta, time
from app.db.database import get_pool


async def find_doctor(name: str = None, specialty: str = None):
    pool = await get_pool()
    async with pool.acquire() as conn:
        if name:
            rows = await conn.fetch(
                "SELECT * FROM doctors WHERE name ILIKE $1", f"%{name}%"
            )
        elif specialty:
            rows = await conn.fetch(
                "SELECT * FROM doctors WHERE specialty ILIKE $1", f"%{specialty}%"
            )
        else:
            rows = await conn.fetch("SELECT * FROM doctors")
    if not rows:
        return {"found": False, "message": "No matching doctor in our clinic records."}
    return {"found": True, "doctors": [dict(r) for r in rows]}


async def check_doctor_availability(doctor_id: int, date: str):
    """date format: YYYY-MM-DD"""
    pool = await get_pool()
    async with pool.acquire() as conn:
        doctor = await conn.fetchrow("SELECT * FROM doctors WHERE id = $1", doctor_id)
        if not doctor:
            return {"available": False, "message": "I don't have that information."}

        day_start = datetime.strptime(date, "%Y-%m-%d")
        weekday = day_start.strftime("%a")  # 'Mon', 'Tue', ...
        if weekday not in doctor["work_days"].split(","):
            return {"available": False, "message": f"{doctor['name']} does not work on that day."}

        work_start = datetime.combine(day_start.date(), doctor["work_start"])
        work_end = datetime.combine(day_start.date(), doctor["work_end"])
        slot_len = timedelta(minutes=doctor["slot_duration_minutes"])

        booked = await conn.fetch(
            """
            SELECT start_time, end_time FROM appointments
            WHERE doctor_id = $1 AND status = 'confirmed'
              AND start_time >= $2 AND start_time < $2 + interval '1 day'
            """,
            doctor_id, day_start,
        )
        booked_ranges = [(r["start_time"], r["end_time"]) for r in booked]

        free_slots = []
        cursor = work_start
        while cursor + slot_len <= work_end:
            slot_end = cursor + slot_len
            overlap = any(cursor < b_end and slot_end > b_start for b_start, b_end in booked_ranges)
            if not overlap:
                free_slots.append(cursor.strftime("%H:%M"))
            cursor += slot_len

        return {
            "available": len(free_slots) > 0,
            "doctor_name": doctor["name"],
            "date": date,
            "free_slots": free_slots,
        }
