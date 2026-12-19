
_STUDENT = ("The student's id, e.g. 'ST012'. Optional only when the caller has exactly one linked student "
            "(a teen, or a parent/coach with one child); if several are linked and it is omitted, the tool "
        "returns needs_clarification listing them.")
TOOL_SPECS = [
    {"name": "list_students",
     "description": ("List the students the caller is allowed to act for: a teen sees only themself, a parent sees "
                     "their linked children, a coach sees their assigned students. Call this first to find a "
                     "student_id from a name. An empty list means nobody matched; it is not an error."),
     "parameters": {"type": "object", "properties": {"name": {"type": "string",
                    "description": "Optional, case-insensitive part of the student's name."}}, "required": []}},
    {"name": "get_roadmap",
     "description": ("Get one student's roadmap: goals and their milestones (status done / in_progress / "
                     "not_started, with due dates) and when the roadmap was last updated. Use for 'what goals are "
                     "done / what is left'. Returns not_found if the student has no roadmap yet."),
     "parameters": {"type": "object", "properties": {"student_id": {"type": "string", "description": _STUDENT}},
                    "required": []}},
    {"name": "list_sessions",
     "description": ("List a student's mentor sessions, earliest first, with session_id, start time (ISO-8601, IST), "
                     "status and family summary. 'upcoming' = still scheduled and not yet started; 'past' = already "
                     "started; omit status for all, including cancelled. Use the session_id it returns with "
                     "reschedule_session."),
     "parameters": {"type": "object", "properties": {
         "student_id": {"type": "string", "description": _STUDENT},
         "status": {"type": "string", "enum": ["upcoming", "past"], "description": "Optional filter."}},
         "required": []}},
    {"name": "get_progress",
     "description": ("Get a student's dated progress-log entries, earliest first. 'from' and 'to' are inclusive "
                     "YYYY-MM-DD dates and both optional. An empty list means no entries in that range."),
     "parameters": {"type": "object", "properties": {
         "student_id": {"type": "string", "description": _STUDENT},
         "from": {"type": "string", "description": "Start date, YYYY-MM-DD, inclusive."},
         "to": {"type": "string", "description": "End date, YYYY-MM-DD, inclusive."}}, "required": []}},
    {"name": "search_faqs",
     "description": ("Search programme FAQs (fees, refunds, rescheduling rules, workshops, support hours...). "
                     "Returns best match first, each with updated_at; mention the date when the answer depends on "
                     "policy. Only the newest version of a repeated question is returned. An empty results list "
                     "means no FAQ answers it: say so, do not guess."),
     "parameters": {"type": "object", "properties": {"query": {"type": "string",
                    "description": "The question in plain words."}}, "required": ["query"]}},
    {"name": "reschedule_session",
     "description": ("Move a scheduled session to a new time. ACTION: changes real data. Allowed only for a "
                     "session of a student the caller is linked to. Refused if the session is not 'scheduled', is "
                     "less than 12 hours away, the student is paused, the new time is less than 12 hours from now, "
                     "falls in the 30 Dec - 3 Jan winter break, clashes with the student's or mentor's other "
                     "session, or the student already rescheduled 3 sessions this month. Get session_id from "
                     "list_sessions; never guess it. Confirm the exact new time with the user first."),
     "parameters": {"type": "object", "properties": {
         "session_id": {"type": "string", "description": "e.g. 'S005'."},
         "new_datetime": {"type": "string", "description": "ISO-8601 WITH offset, e.g. '2026-12-28T17:30:00+05:30'."}},
         "required": ["session_id", "new_datetime"]}},
    {"name": "escalate_to_coach",
     "description": ("Create a task for the student's assigned coach (e.g. mentor change, academic worry). ACTION. "
                     "Teens and parents only. The coach is looked up from the student record; do not pass one. "
                     "Identical repeats are refused."),
     "parameters": {"type": "object", "properties": {
         "student_id": {"type": "string", "description": _STUDENT},
         "reason": {"type": "string", "description": "Short category, e.g. 'mentor_change'."},
         "summary": {"type": "string", "description": "What the coach needs to know, in the caller's words."}},
         "required": ["reason", "summary"]}},
    {"name": "log_feedback",
     "description": ("Record feedback or a complaint about a student's programme experience. ACTION. Allowed for "
                     "teens, parents and coaches linked to the student. Nothing is sent to anyone; it is only "
                     "recorded."),
     "parameters": {"type": "object", "properties": {
         "student_id": {"type": "string", "description": _STUDENT},
         "text": {"type": "string", "description": "The feedback, max 2000 characters."}}, "required": ["text"]}},
]

ERROR_HELP = ("Every response is {ok:true,data} or {ok:false,error:{code,message}}. Codes: forbidden (caller may not do "
              "this; do not retry with other ids), not_found (id does not exist or no data), invalid_request (fix the "
              "arguments or the rule that was broken, then retry), needs_clarification (ask the user the question in "
              "message).")
