from datetime import datetime, timedelta
from app.db.database import get_pool
from app.tools import calendar_tool


async def _get_or_create_patient(conn, patient_name: str, phone: str = None):
    row = await conn.fetchrow("SELECT * FROM patients WHERE name ILIKE $1", patient_name)
    if row:
        return row["id"]
    return await conn.fetchval(
        "INSERT INTO patients (name, phone) VALUES ($1, $2) RETURNING id",
        patient_name, phone,
    )


async def book_appointment(doctor_id: int, date: str, time: str, patient_name: str, phone: str = None):
    """date: YYYY-MM-DD, time: HH:MM. Only call after the patient has confirmed."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        doctor = await conn.fetchrow("SELECT * FROM doctors WHERE id = $1", doctor_id)
        if not doctor:
            return {"success": False, "message": "I don't have that information."}

        start_dt = datetime.strptime(f"{date} {time}", "%Y-%m-%d %H:%M")
        end_dt = start_dt + timedelta(minutes=doctor["slot_duration_minutes"])

        conflict = await conn.fetchval(
            """SELECT id FROM appointments
               WHERE doctor_id=$1 AND status='confirmed'
               AND start_time < $3 AND end_time > $2""",
            doctor_id, start_dt, end_dt,
        )
        if conflict:
            return {"success": False, "message": "That slot was just taken. Please choose another time."}

        patient_id = await _get_or_create_patient(conn, patient_name, phone)

        gcal_event_id = None
        try:
            gcal_event_id = await calendar_tool.create_event(
                summary=f"Appointment: {patient_name} with {doctor['name']}",
                start_dt=start_dt, end_dt=end_dt,
            )
        except Exception:
            gcal_event_id = None  # calendar sync is best-effort, booking still succeeds

        appt_id = await conn.fetchval(
            """INSERT INTO appointments (doctor_id, patient_id, start_time, end_time,
                                          status, google_calendar_event_id)
               VALUES ($1,$2,$3,$4,'confirmed',$5) RETURNING id""",
            doctor_id, patient_id, start_dt, end_dt, gcal_event_id,
        )
        return {
            "success": True,
            "appointment_id": appt_id,
            "doctor_name": doctor["name"],
            "date": date,
            "time": time,
        }


async def cancel_appointment(appointment_id: int):
    pool = await get_pool()
    async with pool.acquire() as conn:
        appt = await conn.fetchrow("SELECT * FROM appointments WHERE id=$1", appointment_id)
        if not appt or appt["status"] != "confirmed":
            return {"success": False, "message": "I don't have that information."}
        await conn.execute("UPDATE appointments SET status='cancelled' WHERE id=$1", appointment_id)
        if appt["google_calendar_event_id"]:
            try:
                await calendar_tool.delete_event(appt["google_calendar_event_id"])
            except Exception:
                pass
        return {"success": True, "message": "Appointment cancelled."}


async def reschedule_appointment(appointment_id: int, new_date: str, new_time: str):
    pool = await get_pool()
    async with pool.acquire() as conn:
        appt = await conn.fetchrow("SELECT * FROM appointments WHERE id=$1", appointment_id)
        if not appt or appt["status"] != "confirmed":
            return {"success": False, "message": "I don't have that information."}

        doctor = await conn.fetchrow("SELECT * FROM doctors WHERE id=$1", appt["doctor_id"])
        new_start = datetime.strptime(f"{new_date} {new_time}", "%Y-%m-%d %H:%M")
        new_end = new_start + timedelta(minutes=doctor["slot_duration_minutes"])

        conflict = await conn.fetchval(
            """SELECT id FROM appointments WHERE doctor_id=$1 AND status='confirmed'
               AND id != $2 AND start_time < $4 AND end_time > $3""",
            appt["doctor_id"], appointment_id, new_start, new_end,
        )
        if conflict:
            return {"success": False, "message": "That new slot is unavailable. Please choose another time."}

        await conn.execute(
            "UPDATE appointments SET start_time=$1, end_time=$2 WHERE id=$3",
            new_start, new_end, appointment_id,
        )
        if appt["google_calendar_event_id"]:
            try:
                await calendar_tool.update_event(appt["google_calendar_event_id"], new_start, new_end)
            except Exception:
                pass
        return {"success": True, "message": "Appointment rescheduled.", "date": new_date, "time": new_time}
