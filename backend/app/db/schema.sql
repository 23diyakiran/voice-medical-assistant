-- Run this once against your Neon Postgres database.

CREATE TABLE IF NOT EXISTS clinics (
    id SERIAL PRIMARY KEY,
    name TEXT NOT NULL,
    address TEXT,
    phone TEXT,
    opening_time TIME NOT NULL DEFAULT '09:00',
    closing_time TIME NOT NULL DEFAULT '18:00',
    days_open TEXT DEFAULT 'Mon-Sat'
);

CREATE TABLE IF NOT EXISTS doctors (
    id SERIAL PRIMARY KEY,
    name TEXT NOT NULL,
    specialty TEXT NOT NULL,
    clinic_id INTEGER REFERENCES clinics(id),
    languages TEXT DEFAULT 'en,hi',
    slot_duration_minutes INTEGER NOT NULL DEFAULT 30,
    work_start TIME NOT NULL DEFAULT '09:00',
    work_end TIME NOT NULL DEFAULT '17:00',
    work_days TEXT NOT NULL DEFAULT 'Mon,Tue,Wed,Thu,Fri,Sat'
);

CREATE TABLE IF NOT EXISTS patients (
    id SERIAL PRIMARY KEY,
    name TEXT NOT NULL,
    phone TEXT,
    created_at TIMESTAMP DEFAULT now()
);

CREATE TABLE IF NOT EXISTS appointments (
    id SERIAL PRIMARY KEY,
    doctor_id INTEGER REFERENCES doctors(id) NOT NULL,
    patient_id INTEGER REFERENCES patients(id) NOT NULL,
    start_time TIMESTAMP NOT NULL,
    end_time TIMESTAMP NOT NULL,
    status TEXT NOT NULL DEFAULT 'confirmed', -- confirmed | cancelled | rescheduled
    google_calendar_event_id TEXT,
    created_at TIMESTAMP DEFAULT now(),
    UNIQUE (doctor_id, start_time)
);

CREATE INDEX IF NOT EXISTS idx_appt_doctor_time ON appointments(doctor_id, start_time);
