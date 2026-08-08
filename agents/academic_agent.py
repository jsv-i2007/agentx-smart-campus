"""
Academic Agent
- Timetables
- Attendance tracking + eligibility calculation
- Examination schedules
- Elective recommendations (personalization using student interests)
- Attendance correction requests (SENSITIVE - gated by hardware security check)
"""
import json
from config import DATA_DIR
import noise_security

_students = json.loads((DATA_DIR / "students.json").read_text())
_courses = json.loads((DATA_DIR / "courses.json").read_text())
_attendance = json.loads((DATA_DIR / "attendance.json").read_text())
_exams = json.loads((DATA_DIR / "exams.json").read_text())


def get_student(student_id):
    return _students.get(student_id)


def get_timetable(student_id: str, day: str = None):
    student = get_student(student_id)
    if not student:
        return {"error": f"Unknown student_id {student_id}"}
    dept_table = _courses.get(student["department"], {}).get(str(student["year"]), {})
    if day:
        return {day: dept_table.get(day, [])}
    return dept_table


def get_attendance(student_id: str):
    student = get_student(student_id)
    if not student:
        return {"error": f"Unknown student_id {student_id}"}
    return _attendance.get(student_id, {})


def calc_attendance_eligibility(student_id: str):
    """Applies the 75% eligibility / 65-74% condonation / <65% detained rule."""
    att = get_attendance(student_id)
    if "error" in att:
        return att
    result = {}
    for course, pct in att.items():
        if pct >= 75:
            status = "Eligible"
        elif pct >= 65:
            status = "Condonation required"
        else:
            status = "Detained - below 65%"
        result[course] = {"attendance_pct": pct, "status": status}
    return result


def get_exam_schedule(course_code: str = None):
    if course_code:
        return [e for e in _exams if e["code"] == course_code]
    return _exams


def recommend_electives(student_id: str):
    """Personalized recommendation based on stated student interests."""
    student = get_student(student_id)
    if not student:
        return {"error": f"Unknown student_id {student_id}"}
    interests = set(student.get("interests", []))
    catalog = _courses.get("electives_catalog", [])
    scored = []
    for elective in catalog:
        overlap = interests.intersection(elective["tags"])
        scored.append({**elective, "match_score": len(overlap)})
    scored.sort(key=lambda e: e["match_score"], reverse=True)
    return scored


def request_attendance_correction(student_id: str, course_code: str, note: str):
    """
    SENSITIVE OPERATION - gated by the hardware presence/security check.
    Note: the orchestrator already blocks this tool entirely when the
    hardware gate is offline (it's not in PUBLIC_TOOLS), so this internal
    check is a defense-in-depth backstop, not the only line of defense.
    """
    allowed, reason = noise_security.check_sensitive_access()
    if not allowed:
        return {"status": "blocked", "reason": reason}
    return {
        "status": "submitted",
        "student_id": student_id,
        "course_code": course_code,
        "note": note,
        "message": "Attendance correction request forwarded to the department office.",
    }


TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_timetable",
            "description": "Get a student's class timetable, optionally for a specific day.",
            "parameters": {
                "type": "object",
                "properties": {
                    "student_id": {"type": "string"},
                    "day": {"type": "string", "description": "e.g. Monday. Omit for full week."},
                },
                "required": ["student_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_attendance",
            "description": "Get raw attendance percentages per course for a student.",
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
            "name": "calc_attendance_eligibility",
            "description": "Calculate exam eligibility status per course based on attendance rules (75% eligible, 65-74% condonation, <65% detained).",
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
            "name": "get_exam_schedule",
            "description": "Get upcoming exam schedule, optionally filtered by course code.",
            "parameters": {
                "type": "object",
                "properties": {"course_code": {"type": "string"}},
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "recommend_electives",
            "description": "Recommend elective courses personalized to a student's interests.",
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
            "name": "request_attendance_correction",
            "description": "Submit a request to correct/dispute attendance records. This is a SENSITIVE operation gated by the hardware physical-presence security check.",
            "parameters": {
                "type": "object",
                "properties": {
                    "student_id": {"type": "string"},
                    "course_code": {"type": "string"},
                    "note": {"type": "string"},
                },
                "required": ["student_id", "course_code", "note"],
            },
        },
    },
]

FUNCTIONS = {
    "get_timetable": get_timetable,
    "get_attendance": get_attendance,
    "calc_attendance_eligibility": calc_attendance_eligibility,
    "get_exam_schedule": get_exam_schedule,
    "recommend_electives": recommend_electives,
    "request_attendance_correction": request_attendance_correction,
}
