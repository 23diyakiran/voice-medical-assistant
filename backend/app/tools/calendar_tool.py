"""
External API integration: Google Calendar.

This satisfies the assignment's "at least one external API/service integration"
requirement. It's wired as a plain module the booking tools call into -- if
ENABLE_GOOGLE_CALENDAR is false (no credentials yet), it's a safe no-op so the
rest of the app still works while you finish OAuth setup.

Setup:
1. Create a Google Cloud project, enable the Calendar API.
2. Create a Service Account, share your calendar with its email (Editor access).
3. Put the service account JSON contents into GOOGLE_CALENDAR_CREDENTIALS_JSON env var.
4. Set ENABLE_GOOGLE_CALENDAR=true
"""
import json
from datetime import datetime
from app.config import settings

_service = None


def _get_service():
    global _service
    if _service is not None:
        return _service
    if not settings.ENABLE_GOOGLE_CALENDAR or not settings.GOOGLE_CALENDAR_CREDENTIALS_JSON:
        return None

    from google.oauth2 import service_account
    from googleapiclient.discovery import build

    info = json.loads(settings.GOOGLE_CALENDAR_CREDENTIALS_JSON)
    creds = service_account.Credentials.from_service_account_info(
        info, scopes=["https://www.googleapis.com/auth/calendar"]
    )
    _service = build("calendar", "v3", credentials=creds)
    return _service


async def create_event(summary: str, start_dt: datetime, end_dt: datetime) -> str | None:
    service = _get_service()
    if service is None:
        return None
    event = {
        "summary": summary,
        "start": {"dateTime": start_dt.isoformat(), "timeZone": "Asia/Kolkata"},
        "end": {"dateTime": end_dt.isoformat(), "timeZone": "Asia/Kolkata"},
    }
    created = service.events().insert(calendarId=settings.GOOGLE_CALENDAR_ID, body=event).execute()
    return created.get("id")


async def delete_event(event_id: str):
    service = _get_service()
    if service is None or not event_id:
        return
    service.events().delete(calendarId=settings.GOOGLE_CALENDAR_ID, eventId=event_id).execute()


async def update_event(event_id: str, new_start: datetime, new_end: datetime):
    service = _get_service()
    if service is None or not event_id:
        return
    body = {
        "start": {"dateTime": new_start.isoformat(), "timeZone": "Asia/Kolkata"},
        "end": {"dateTime": new_end.isoformat(), "timeZone": "Asia/Kolkata"},
    }
    service.events().patch(calendarId=settings.GOOGLE_CALENDAR_ID, eventId=event_id, body=body).execute()
