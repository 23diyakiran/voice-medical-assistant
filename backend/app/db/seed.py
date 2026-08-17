"""
Seeds the database with sample clinic + doctor data so the agent has
something real to talk about (the assignment forbids hallucinated availability).
Run with:  python -m app.db.seed
"""
import asyncio
from datetime import time
from app.db.database import get_pool


async def seed():
    pool = await get_pool()
    async with pool.acquire() as conn:
        clinic_id = await conn.fetchval(
            """
            INSERT INTO clinics (name, address, phone, opening_time, closing_time, days_open)
            VALUES ($1, $2, $3, $4, $5, $6)
            RETURNING id
            """,
            "Sunrise Multispecialty Clinic",
            "MG Road, Bengaluru",
            "+91-9876543210",
            time(9, 0),
            time(18, 0),
            "Mon-Sat",
        )
        doctors = [
            ("Dr. Sharma", "Cardiology", "en,hi", 30, time(10, 0), time(16, 0)),
            ("Dr. Rao", "General Medicine", "en,hi,kn", 20, time(9, 0), time(17, 0)),
            ("Dr. Iyer", "Dermatology", "en,hi", 30, time(11, 0), time(15, 0)),
        ]
        for name, specialty, langs, dur, start, end in doctors:
            await conn.execute(
                """
                INSERT INTO doctors (name, specialty, clinic_id, languages,
                                      slot_duration_minutes, work_start, work_end, work_days)
                VALUES ($1,$2,$3,$4,$5,$6,$7,'Mon,Tue,Wed,Thu,Fri,Sat')
                """,
                name, specialty, clinic_id, langs, dur, start, end,
            )
    print("Seed complete.")


if __name__ == "__main__":
    asyncio.run(seed())