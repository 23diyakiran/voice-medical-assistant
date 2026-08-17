from app.db.database import get_pool


async def get_doctor_information(name: str):
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow("SELECT * FROM doctors WHERE name ILIKE $1", f"%{name}%")
    if not row:
        return {"found": False, "message": "I don't have that information."}
    return {"found": True, "doctor": dict(row)}


async def get_clinic_information():
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow("SELECT * FROM clinics LIMIT 1")
    if not row:
        return {"found": False, "message": "No clinic data configured. Please contact support."}
    return {"found": True, "clinic": dict(row)}
