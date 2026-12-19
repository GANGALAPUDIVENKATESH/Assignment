from . import data_manager as dm
from .auth import Caller
from .errors import ToolError
def normalise_id(raw) -> str:
    if not isinstance(raw, str) or not raw.strip():
        raise ToolError("invalid_request", "student_id must be a non-empty string.")
    return raw.strip().upper()

def authorize_student(caller: Caller, raw_id) -> dict:
    """Return the student record, or raise not_found / forbidden. Call this BEFORE reading any student data."""
    sid = normalise_id(raw_id)
    student = dm.students().get(sid)
    if student is None:
        raise ToolError("not_found", f"No student with id {sid}.")
    if sid not in caller.student_ids:
        raise ToolError("forbidden", "You are not authorised to access this student.")
    return student

def resolve_student(caller: Caller, args: dict) -> dict:
    """student_id given -> authorise it. Omitted -> use the caller's only student, else ask."""
    raw = args.get("student_id")
    if raw is None or raw == "":
        ids = sorted(caller.student_ids)
        if not ids:
            raise ToolError("forbidden", "No students are linked to this caller.")
        if len(ids) == 1:
            return authorize_student(caller, ids[0])
        studs = dm.students()
        options = ", ".join(f"{i} ({studs[i]['name']})" for i in ids)
        raise ToolError("needs_clarification",
                        f"Which student? student_id is required because several are linked: {options}.")
    return authorize_student(caller, raw)
