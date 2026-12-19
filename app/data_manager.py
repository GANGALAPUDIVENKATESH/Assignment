import json
import os
import re
import shutil
import threading
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from .errors import DataError
ROOT = Path(__file__).resolve().parent.parent
ORIG = ROOT / "data"
STATE = ROOT / "state"
LOG = ROOT / "actions_log.jsonl"
LOCK = threading.RLock()
IST = timezone(timedelta(hours=5, minutes=30))
FILES = ["students", "parents", "coaches", "roadmaps", "sessions", "progress_logs", "faqs", "meta"]
def reset() -> None:
    with LOCK:
        STATE.mkdir(exist_ok=True)
        for name in FILES:
            shutil.copyfile(ORIG / f"{name}.json", STATE / f"{name}.json")
        LOG.write_text("")

def ensure_state() -> None:
    if not all((STATE / f"{n}.json").exists() for n in FILES):
        reset()
def _load(name: str):
    path = STATE / f"{name}.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise DataError(f"{name}.json is missing or unreadable") from exc
def _write(name: str, obj) -> None:
    path = STATE / f"{name}.json"
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)
# ---------- time ----------
def parse_dt(value: str) -> datetime:
    """Parse an ISO-8601 datetime that carries a UTC offset. Naive values are rejected."""
    if not isinstance(value, str):
        raise ValueError("not a string")
    dt = datetime.fromisoformat(value.strip())
    if dt.tzinfo is None:
        raise ValueError("missing UTC offset")
    return dt

def fmt_dt(dt: datetime) -> str:
    return dt.astimezone(IST).isoformat()

def now() -> datetime:
    try:
        meta = json.loads((ORIG / "meta.json").read_text(encoding="utf-8"))
        return parse_dt(meta["now"])
    except (OSError, ValueError, KeyError) as exc:
        raise DataError("meta.json is missing or invalid") from exc

def parse_date_flexible(value: str) -> date:
    value = value.strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return date.fromisoformat(value)
    m = re.fullmatch(r"(\d{2})/(\d{2})/(\d{4})", value)
    if m:
        return date(int(m[3]), int(m[2]), int(m[1]))
    raise ValueError(value)

def clean_name(name: str) -> str:
    return " ".join(str(name).split()).title()
# ---------- cleaned views ----------
def students() -> dict:
    out = {}
    for s in _load("students"):
        sid = s["student_id"].strip().upper()
        out[sid] = {**s, "student_id": sid, "name": clean_name(s["name"])}
    return out
def parents() -> dict:
    return {p["parent_id"]: p for p in _load("parents")}

def coaches() -> dict:
    return {c["coach_id"]: c for c in _load("coaches")}

def roadmaps() -> dict:
    return {r["student_id"].strip().upper(): r for r in _load("roadmaps")}

def faqs() -> list:
    return _load("faqs")

def progress_logs() -> list:
    out = []
    for p in _load("progress_logs"):
        try:
            d = parse_date_flexible(p["date"])
        except (ValueError, KeyError):
            continue  # unparseable date: drop rather than guess
        out.append({"log_id": p["log_id"], "student_id": p["student_id"].strip().upper(),
                    "date": d.isoformat(), "text": p["text"]})
    return out

def raw_sessions() -> list:
    return _load("sessions")

def sessions() -> list:
    """Sessions de-duplicated by session_id, with start normalised to IST."""
    seen, out = set(), []
    for s in raw_sessions():
        if s["session_id"] in seen:
            continue
        seen.add(s["session_id"])
        s = dict(s)
        s["student_id"] = s["student_id"].strip().upper()
        s["_start_dt"] = parse_dt(s["start"])
        s["start"] = fmt_dt(s["_start_dt"])
        out.append(s)
    return out

def save_session_start(session_id: str, new_start: datetime) -> None:
    raw = raw_sessions()
    for s in raw:
        if s["session_id"] == session_id:  # also fixes duplicate rows
            s["start"] = fmt_dt(new_start)
    _write("sessions", raw)

# ---------- action log ----------
def read_log() -> list:
    if not LOG.exists():
        return []
    out = []
    for line in LOG.read_text(encoding="utf-8").splitlines():
        try:
            out.append(json.loads(line))
        except ValueError:
            continue
    return out


def append_log(entry: dict) -> None:
    with LOG.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
