"""
Events Agent
- Discover workshops/hackathons/club meets
- Register participants
- Calendar integration (mock)
- Reminders (mock, logged - would call a real notification API in production)
"""
import json
import uuid
from datetime import datetime
from config import DATA_DIR

_EVENTS_PATH = DATA_DIR / "events.json"
_REG_PATH = DATA_DIR / "registrations.json"
_CAL_PATH = DATA_DIR / "calendar_events.json"

_events = json.loads(_EVENTS_PATH.read_text())


def list_events(category: str = None, tag: str = None):
    results = _events
    if category:
        results = [e for e in results if e["category"].lower() == category.lower()]
    if tag:
        results = [e for e in results if tag.lower() in [t.lower() for t in e["tags"]]]
    return results


def recommend_events(interests):
    """Personalized recommendation - matches event tags against a list of interests."""
    if isinstance(interests, str):
        interests = [interests]
    interests_lower = {i.lower() for i in interests}
    scored = []
    for e in _events:
        overlap = interests_lower.intersection({t.lower() for t in e["tags"]})
        if overlap:
            scored.append({**e, "match_score": len(overlap)})
    scored.sort(key=lambda e: e["match_score"], reverse=True)
    return scored


def register_event(student_id: str, event_id: str):
    event = next((e for e in _events if e["event_id"] == event_id), None)
    if not event:
        return {"error": f"Unknown event_id {event_id}"}
    if event["seats_available"] <= 0:
        return {"status": "failed", "reason": "No seats available"}

    regs = json.loads(_REG_PATH.read_text() or "[]")
    if any(r["student_id"] == student_id and r["event_id"] == event_id for r in regs):
        return {"status": "already_registered", "event": event}

    event["seats_available"] -= 1
    _EVENTS_PATH.write_text(json.dumps(_events, indent=2))

    entry = {
        "registration_id": f"R{uuid.uuid4().hex[:6]}",
        "student_id": student_id,
        "event_id": event_id,
        "registered_at": datetime.utcnow().isoformat() + "Z",
    }
    regs.append(entry)
    _REG_PATH.write_text(json.dumps(regs, indent=2))
    return {"status": "registered", "registration": entry, "event": event}


def add_to_calendar(student_id: str, event_id: str):
    event = next((e for e in _events if e["event_id"] == event_id), None)
    if not event:
        return {"error": f"Unknown event_id {event_id}"}

    cal = json.loads(_CAL_PATH.read_text() or "[]")
    entry = {
        "calendar_entry_id": f"C{uuid.uuid4().hex[:6]}",
        "student_id": student_id,
        "event_id": event_id,
        "title": event["title"],
        "date": event["date"],
        "time": event["time"],
        "venue": event["venue"],
    }
    cal.append(entry)
    _CAL_PATH.write_text(json.dumps(cal, indent=2))
    return {"status": "added_to_calendar", "entry": entry}


def schedule_reminder(student_id: str, event_id: str, minutes_before: int = 60):
    """
    Mock reminder scheduling. In production this would call a push-notification
    or email API - for the proof-of-concept it logs the scheduled reminder so
    it's demoable end-to-end.
    """
    event = next((e for e in _events if e["event_id"] == event_id), None)
    if not event:
        return {"error": f"Unknown event_id {event_id}"}
    return {
        "status": "reminder_scheduled",
        "student_id": student_id,
        "event": event["title"],
        "remind_at": f"{minutes_before} minutes before {event['date']} {event['time']}",
    }


TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "list_events",
            "description": "List campus events, optionally filtered by category (workshop/hackathon/club) or tag.",
            "parameters": {
                "type": "object",
                "properties": {
                    "category": {"type": "string"},
                    "tag": {"type": "string"},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "recommend_events",
            "description": "Recommend events personalized to a list of student interests/tags.",
            "parameters": {
                "type": "object",
                "properties": {
                    "interests": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["interests"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "register_event",
            "description": "Register a student for an event by event_id.",
            "parameters": {
                "type": "object",
                "properties": {
                    "student_id": {"type": "string"},
                    "event_id": {"type": "string"},
                },
                "required": ["student_id", "event_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "add_to_calendar",
            "description": "Add a registered event to the student's calendar.",
            "parameters": {
                "type": "object",
                "properties": {
                    "student_id": {"type": "string"},
                    "event_id": {"type": "string"},
                },
                "required": ["student_id", "event_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "schedule_reminder",
            "description": "Schedule a reminder for an event, N minutes before it starts.",
            "parameters": {
                "type": "object",
                "properties": {
                    "student_id": {"type": "string"},
                    "event_id": {"type": "string"},
                    "minutes_before": {"type": "integer"},
                },
                "required": ["student_id", "event_id"],
            },
        },
    },
]

FUNCTIONS = {
    "list_events": list_events,
    "recommend_events": recommend_events,
    "register_event": register_event,
    "add_to_calendar": add_to_calendar,
    "schedule_reminder": schedule_reminder,
}
