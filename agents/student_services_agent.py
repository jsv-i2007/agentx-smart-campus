"""
Student Services Agent
- Hostel info
- Library info
- Scholarships (personalized eligibility check)
- Transport
- Clubs
- Grievances (with hardware-gated escalation for sensitive/security-flagged grievances)
"""
import json
import uuid
from datetime import datetime
from config import DATA_DIR
import noise_security
from agents.academic_agent import get_student

_services = json.loads((DATA_DIR / "services.json").read_text())
_GRIEVANCES_PATH = DATA_DIR / "grievances.json"


def get_hostel_info():
    return _services["hostel"]


def get_library_info():
    return _services["library"]


def get_transport_info():
    return _services["transport"]


def get_clubs(interest_tag: str = None):
    clubs = _services["clubs"]
    if interest_tag:
        return [c for c in clubs if interest_tag.lower() in [t.lower() for t in c["tags"]]]
    return clubs


def check_scholarship_eligibility(student_id: str):
    student = get_student(student_id)
    if not student:
        return {"error": f"Unknown student_id {student_id}"}
    cgpa = student["cgpa"]
    eligible = []
    for s in _services["scholarships"]:
        if "eligibility_cgpa" in s and cgpa >= s["eligibility_cgpa"]:
            eligible.append(s)
    return {"cgpa": cgpa, "eligible_scholarships": eligible, "all_scholarships": _services["scholarships"]}


def file_grievance(student_id: str, category: str, description: str, security_flagged: bool = False):
    """
    Files a grievance. If security_flagged=True (e.g. safety/tampering/harassment
    concern), it is treated as SENSITIVE and gated by the hardware presence check
    before being escalated. Note: the orchestrator already blocks this whole tool
    when the hardware gate is offline, since it touches a specific student's record -
    this internal check is a defense-in-depth backstop.
    """
    if security_flagged:
        allowed, reason = noise_security.check_sensitive_access()
        if not allowed:
            return {"status": "blocked", "reason": reason}

    grievances = json.loads(_GRIEVANCES_PATH.read_text() or "[]")
    entry = {
        "grievance_id": f"G{uuid.uuid4().hex[:6]}",
        "student_id": student_id,
        "category": category,
        "description": description,
        "security_flagged": security_flagged,
        "status": "open",
        "filed_at": datetime.utcnow().isoformat() + "Z",
    }
    grievances.append(entry)
    _GRIEVANCES_PATH.write_text(json.dumps(grievances, indent=2))
    return {"status": "filed", "grievance": entry}


TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_hostel_info",
            "description": "Get hostel blocks, curfew, mess timings, warden contact.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_library_info",
            "description": "Get library timings, borrowing limits, late fees.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_transport_info",
            "description": "Get campus bus routes and timings.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_clubs",
            "description": "List student clubs, optionally filtered by an interest tag (e.g. 'Machine Learning', 'Robotics').",
            "parameters": {
                "type": "object",
                "properties": {"interest_tag": {"type": "string"}},
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "check_scholarship_eligibility",
            "description": "Check which scholarships a student is eligible for based on their CGPA.",
            "parameters": {
                "type": "object",
                "properties": {"student_id": {"type": "string"}},
                "required": ["student_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "file_grievance",
            "description": "File a student grievance (hostel, library, academic, safety, etc). Set security_flagged=true for safety/tampering/harassment concerns - these require hardware physical-presence verification before filing.",
            "parameters": {
                "type": "object",
                "properties": {
                    "student_id": {"type": "string"},
                    "category": {"type": "string"},
                    "description": {"type": "string"},
                    "security_flagged": {"type": "boolean"},
                },
                "required": ["student_id", "category", "description"],
            },
        },
    },
]

FUNCTIONS = {
    "get_hostel_info": get_hostel_info,
    "get_library_info": get_library_info,
    "get_transport_info": get_transport_info,
    "get_clubs": get_clubs,
    "check_scholarship_eligibility": check_scholarship_eligibility,
    "file_grievance": file_grievance,
}
