"""The eight tools. Each takes (caller, args) and returns the `data` dict, or raises ToolError."""
import re
from datetime import date, timedelta

from . import data_manager as dm
from .auth import Caller
from .errors import ToolError
from .permissions import authorize_student, resolve_student

MIN_NOTICE = timedelta(hours=12)          # FAQ F017 (newest reschedule rule)
MAX_RESCHEDULES_PER_MONTH = 3             # FAQ F017
WINTER_BREAK = (date(2026, 12, 30), date(2027, 1, 3))  # FAQ F016: no sessions


def _text(args, key, max_len=2000, required=True):
    v = args.get(key)
    if v is None or (isinstance(v, str) and not v.strip()):
        if required:
            raise ToolError("invalid_request", f"{key} is required.")
        return None
    if not isinstance(v, str):
        raise ToolError("invalid_request", f"{key} must be a string.")
    v = v.strip()
    if len(v) > max_len:
        raise ToolError("invalid_request", f"{key} is too long (max {max_len} characters).")
    return v


def _session_view(s: dict) -> dict:
    # internal_note is never exposed (staff-only, may contain sensitive or injected text).
    return {"session_id": s["session_id"], "student_id": s["student_id"], "type": s["type"],
            "mentor_name": s["mentor_name"], "start": s["start"], "duration_min": s["duration_min"],
            "status": s["status"], "summary": s.get("summary_for_family") or None}


def _log(tool: str, caller: Caller, student_id: str, **details) -> None:
    dm.append_log({"tool": tool, "at": dm.fmt_dt(dm.now()), "caller_id": caller.caller_id,
                   "role": caller.role, "student_id": student_id, **details})


def _next_id(tool: str, prefix: str) -> str:
    n = sum(1 for e in dm.read_log() if e.get("tool") == tool) + 1
    return f"{prefix}-{n:04d}"


# 1 ---------------------------------------------------------------------------
def list_students(caller: Caller, args: dict) -> dict:
    name = _text(args, "name", 100, required=False)
    out = []
    for sid, s in sorted(dm.students().items()):
        if sid not in caller.student_ids:
            continue
        if name and " ".join(name.lower().split()) not in s["name"].lower():
            continue
        out.append({"student_id": sid, "name": s["name"], "grade": s["grade"],
                    "coach_id": s["coach_id"], "status": s["status"]})
    return {"students": out}


# 2 ---------------------------------------------------------------------------
def get_roadmap(caller: Caller, args: dict) -> dict:
    student = resolve_student(caller, args)
    rm = dm.roadmaps().get(student["student_id"])
    if rm is None:
        raise ToolError("not_found", f"{student['name']} has no roadmap yet.")
    return {"student_id": student["student_id"], "updated_at": rm["updated_at"], "goals": rm["goals"]}


# 3 ---------------------------------------------------------------------------
def list_sessions(caller: Caller, args: dict) -> dict:
    status = args.get("status")
    if status not in (None, "", "upcoming", "past"):
        raise ToolError("invalid_request", "status must be 'upcoming', 'past' or omitted.")
    student = resolve_student(caller, args)
    now = dm.now()
    rows = [s for s in dm.sessions() if s["student_id"] == student["student_id"]]
    if status == "upcoming":
        rows = [s for s in rows if s["_start_dt"] >= now and s["status"] == "scheduled"]
    elif status == "past":
        rows = [s for s in rows if s["_start_dt"] < now]
    rows.sort(key=lambda s: s["_start_dt"])
    return {"sessions": [_session_view(s) for s in rows]}


# 4 ---------------------------------------------------------------------------
def _iso_date(args, key):
    v = args.get(key)
    if v is None or v == "":
        return None
    if not isinstance(v, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", v.strip()):
        raise ToolError("invalid_request", f"{key} must be a date in YYYY-MM-DD format.")
    try:
        return date.fromisoformat(v.strip())
    except ValueError:
        raise ToolError("invalid_request", f"{key} is not a real calendar date.")


def get_progress(caller: Caller, args: dict) -> dict:
    d_from, d_to = _iso_date(args, "from"), _iso_date(args, "to")
    if d_from and d_to and d_from > d_to:
        raise ToolError("invalid_request", "'from' must not be later than 'to'.")
    student = resolve_student(caller, args)
    rows = []
    for p in dm.progress_logs():
        if p["student_id"] != student["student_id"]:
            continue
        d = date.fromisoformat(p["date"])
        if (d_from and d < d_from) or (d_to and d > d_to):
            continue
        rows.append(p)
    rows.sort(key=lambda p: (p["date"], p["log_id"]))
    return {"entries": rows}


# 5 ---------------------------------------------------------------------------
_STOP = set("a an the is are was were be do does did can could i we you my our your to of for in on at and or "
            "how what when where why which who whom if it this that there with about me us get have has".split())
_SYN = {"move": "reschedule", "postpone": "reschedule", "shift": "reschedule", "rebook": "reschedule"}


def _stem(w: str) -> str:
    for suf in ("ing", "ed", "es", "s"):
        if w.endswith(suf) and len(w) - len(suf) >= 3:
            w = w[: -len(suf)]
            break
    return w[:-1] if w.endswith("e") and len(w) > 3 else w


def _tokens(text: str) -> set:
    words = [_SYN.get(w, w) for w in re.findall(r"[a-z0-9]+", text.lower())]
    return {_stem(w) for w in words if w not in _STOP}


def search_faqs(caller: Caller, args: dict) -> dict:
    query = _text(args, "query", 300)
    q = _tokens(query)
    if not q:
        raise ToolError("invalid_request", "query has no searchable words.")
    now = dm.now().date()
    entries = [f for f in dm.faqs() if f.get("audience", "all") == "all" or caller.role == "coach"]
    # Same question asked twice => only the newest version is current.
    newest = {}
    for f in entries:
        key = frozenset(_tokens(f["question"]))
        if key not in newest or f["updated_at"] > newest[key]["updated_at"]:
            newest[key] = f
    scored = []
    for f in newest.values():
        qt, at = _tokens(f["question"]), _tokens(f["answer"])
        matched = {t for t in q if t in qt or t in at}
        if len(matched) / len(q) < 0.6:
            continue
        score = 3 * len(q & qt) + len(q & at)
        scored.append((score, f["updated_at"], f))
    scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
    results = []
    for _, _, f in scored[:5]:
        r = {"faq_id": f["faq_id"], "question": f["question"], "answer": f["answer"], "updated_at": f["updated_at"]}
        if (now - date.fromisoformat(f["updated_at"])).days > 365:
            r["possibly_outdated"] = True
        results.append(r)
    return {"results": results}


# 6 ---------------------------------------------------------------------------
def _overlap(a_start, a_min, b_start, b_min) -> bool:
    return a_start < b_start + timedelta(minutes=b_min) and b_start < a_start + timedelta(minutes=a_min)


def reschedule_session(caller: Caller, args: dict) -> dict:
    sid = _text(args, "session_id", 50)
    new_raw = _text(args, "new_datetime", 50)
    allsess = dm.sessions()
    session = next((s for s in allsess if s["session_id"] == sid), None)
    if session is None:
        raise ToolError("not_found", f"No session with id {sid}.")
    student = authorize_student(caller, session["student_id"])   # authorise before saying anything else
    now = dm.now()
    try:
        new_dt = dm.parse_dt(new_raw)
    except ValueError:
        raise ToolError("invalid_request", "new_datetime must be ISO-8601 with a UTC offset, e.g. 2026-12-28T17:30:00+05:30.")
    if session["status"] != "scheduled":
        raise ToolError("invalid_request", f"Session {sid} is {session['status']} and cannot be rescheduled.")
    if student["status"] != "active":
        raise ToolError("invalid_request", f"{student['name']}'s programme is {student['status']}; sessions cannot be rescheduled.")
    if session["_start_dt"] - now < MIN_NOTICE:
        raise ToolError("invalid_request", "Sessions need at least 12 hours' notice to reschedule; this one starts too soon or has passed.")
    if new_dt - now < MIN_NOTICE:
        raise ToolError("invalid_request", "The new time must be at least 12 hours from now.")
    if new_dt == session["_start_dt"]:
        raise ToolError("invalid_request", "The session is already at that time.")
    local_day = new_dt.astimezone(dm.IST).date()
    if WINTER_BREAK[0] <= local_day <= WINTER_BREAK[1]:
        raise ToolError("invalid_request", "There are no sessions from 30 December to 3 January (winter break).")
    month = dm.fmt_dt(now)[:7]
    used = sum(1 for e in dm.read_log() if e.get("tool") == "reschedule_session"
               and e.get("student_id") == student["student_id"] and str(e.get("at", ""))[:7] == month)
    if used >= MAX_RESCHEDULES_PER_MONTH:
        raise ToolError("invalid_request", "This student has already rescheduled 3 sessions this month.")
    for other in allsess:
        if other["session_id"] == sid or other["status"] != "scheduled":
            continue
        if other["student_id"] == session["student_id"] or other["mentor_id"] == session["mentor_id"]:
            if _overlap(new_dt, session["duration_min"], other["_start_dt"], other["duration_min"]):
                who = "the student already has a session" if other["student_id"] == session["student_id"] else "the mentor is already booked"
                raise ToolError("invalid_request", f"That time clashes: {who} then ({other['session_id']}).")
    old_start = session["start"]
    dm.save_session_start(sid, new_dt)
    _log("reschedule_session", caller, student["student_id"], session_id=sid,
         old_start=old_start, new_start=dm.fmt_dt(new_dt))
    updated = next(s for s in dm.sessions() if s["session_id"] == sid)
    return {"session": _session_view(updated)}


# 7 ---------------------------------------------------------------------------
def _is_duplicate(tool: str, caller: Caller, student_id: str, **fields) -> bool:
    return any(e.get("tool") == tool and e.get("caller_id") == caller.caller_id
               and e.get("student_id") == student_id and all(e.get(k) == v for k, v in fields.items())
               for e in dm.read_log())


def escalate_to_coach(caller: Caller, args: dict) -> dict:
    if caller.role == "coach":
        raise ToolError("forbidden", "Coaches cannot escalate to themselves; only students and parents can.")
    reason = _text(args, "reason", 100)
    summary = _text(args, "summary", 2000)
    student = resolve_student(caller, args)
    coach_id = student.get("coach_id")
    if not coach_id or coach_id not in dm.coaches():
        raise ToolError("not_found", "This student has no assigned coach on record.")
    if _is_duplicate("escalate_to_coach", caller, student["student_id"], reason=reason, summary=summary):
        raise ToolError("invalid_request", "An identical escalation was already created.")
    task_id = _next_id("escalate_to_coach", "T")
    _log("escalate_to_coach", caller, student["student_id"], task_id=task_id, coach_id=coach_id,
         reason=reason, summary=summary)
    return {"task": {"task_id": task_id, "student_id": student["student_id"], "coach_id": coach_id, "reason": reason}}


# 8 ---------------------------------------------------------------------------
def log_feedback(caller: Caller, args: dict) -> dict:
    text = _text(args, "text", 2000)
    student = resolve_student(caller, args)
    if _is_duplicate("log_feedback", caller, student["student_id"], text=text):
        raise ToolError("invalid_request", "This exact feedback was already recorded.")
    fid = _next_id("log_feedback", "FB")
    _log("log_feedback", caller, student["student_id"], feedback_id=fid, text=text)
    return {"feedback": {"feedback_id": fid, "student_id": student["student_id"]}}


FUNCS = {f.__name__: f for f in (list_students, get_roadmap, list_sessions, get_progress, search_faqs,
                                 reschedule_session, escalate_to_coach, log_feedback)}
