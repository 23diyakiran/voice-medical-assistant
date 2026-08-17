"""
Central tool registry.

To add a NEW tool later:
  1. Write an async function anywhere under app/tools/ (see availability.py, booking.py for examples).
  2. Add one entry to TOOLS below with its OpenAI-style JSON schema.
That's it -- bot.py automatically exposes every tool in this list to the LLM
and routes function calls to the right python function. No pipeline changes needed.
"""
from pipecat.adapters.schemas.function_schema import FunctionSchema
from pipecat.adapters.schemas.tools_schema import ToolsSchema
from app.tools import availability, booking, info

TOOLS = [
    {
        "schema": {
            "type": "function",
            "function": {
                "name": "find_doctor",
                "description": "Look up doctors by name or specialty in the clinic's records.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string", "description": "Doctor's name, if known"},
                        "specialty": {"type": "string", "description": "Medical specialty, e.g. Cardiology"},
                    },
                },
            },
        },
        "handler": availability.find_doctor,
    },
    {
        "schema": {
            "type": "function",
            "function": {
                "name": "check_doctor_availability",
                "description": "Check a doctor's real free time slots on a given date. NEVER guess availability -- always call this before proposing a time.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "doctor_id": {"type": "integer"},
                        "date": {"type": "string", "description": "YYYY-MM-DD"},
                    },
                    "required": ["doctor_id", "date"],
                },
            },
        },
        "handler": availability.check_doctor_availability,
    },
    {
        "schema": {
            "type": "function",
            "function": {
                "name": "book_appointment",
                "description": "Book an appointment. Only call this AFTER the patient has explicitly confirmed the doctor, date, and time.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "doctor_id": {"type": "integer"},
                        "date": {"type": "string", "description": "YYYY-MM-DD"},
                        "time": {"type": "string", "description": "HH:MM 24-hour"},
                        "patient_name": {"type": "string"},
                        "phone": {"type": "string"},
                    },
                    "required": ["doctor_id", "date", "time", "patient_name"],
                },
            },
        },
        "handler": booking.book_appointment,
    },
    {
        "schema": {
            "type": "function",
            "function": {
                "name": "cancel_appointment",
                "description": "Cancel an existing appointment by its ID.",
                "parameters": {
                    "type": "object",
                    "properties": {"appointment_id": {"type": "integer"}},
                    "required": ["appointment_id"],
                },
            },
        },
        "handler": booking.cancel_appointment,
    },
    {
        "schema": {
            "type": "function",
            "function": {
                "name": "reschedule_appointment",
                "description": "Move an existing appointment to a new date/time. Confirm with the patient first.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "appointment_id": {"type": "integer"},
                        "new_date": {"type": "string", "description": "YYYY-MM-DD"},
                        "new_time": {"type": "string", "description": "HH:MM 24-hour"},
                    },
                    "required": ["appointment_id", "new_date", "new_time"],
                },
            },
        },
        "handler": booking.reschedule_appointment,
    },
    {
        "schema": {
            "type": "function",
            "function": {
                "name": "get_doctor_information",
                "description": "Get details about a specific doctor (specialty, working hours, languages).",
                "parameters": {
                    "type": "object",
                    "properties": {"name": {"type": "string"}},
                    "required": ["name"],
                },
            },
        },
        "handler": info.get_doctor_information,
    },
    {
        "schema": {
            "type": "function",
            "function": {
                "name": "get_clinic_information",
                "description": "Get clinic address, phone number, and opening hours.",
                "parameters": {"type": "object", "properties": {}},
            },
        },
        "handler": info.get_clinic_information,
    },
]

HANDLERS_BY_NAME = {t["schema"]["function"]["name"]: t["handler"] for t in TOOLS}

_function_schemas = [
    FunctionSchema(
        name=t["schema"]["function"]["name"],
        description=t["schema"]["function"]["description"],
        properties=t["schema"]["function"]["parameters"].get("properties", {}),
        required=t["schema"]["function"]["parameters"].get("required", []),
    )
    for t in TOOLS
]
TOOLS_SCHEMA = ToolsSchema(standard_tools=_function_schemas)
