from dataclasses import dataclass
from . import data_manager as dm
from .errors import ToolError
ROLES = ("teen", "parent", "coach")
@dataclass(frozen=True)
class Caller:
    caller_id: str
    role: str
    student_ids: frozenset
def authenticate(caller_id, role) -> Caller:
    if not isinstance(caller_id, str) or not caller_id.strip():
        raise ToolError("invalid_request", "caller_id is required and must be a string.")
    if role not in ROLES:
        raise ToolError("invalid_request", "role must be one of: teen, parent, coach.")
    cid = caller_id.strip()
    studs = dm.students()
    if role == "teen":
        if cid not in studs:
            raise ToolError("forbidden", "Caller could not be identified.")
        linked = {cid}
    elif role == "parent":
        parent = dm.parents().get(cid)
        if parent is None:
            raise ToolError("forbidden", "Caller could not be identified.")
        linked = {s for s in parent["student_ids"] if s in studs and cid in studs[s]["parent_ids"]}
    else:
        coach = dm.coaches().get(cid)
        if coach is None:
            raise ToolError("forbidden", "Caller could not be identified.")
        linked = {s for s in coach["student_ids"] if s in studs and studs[s]["coach_id"] == cid}
    return Caller(cid, role, frozenset(linked))
