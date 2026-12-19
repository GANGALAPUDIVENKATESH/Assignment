import logging
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from . import data_manager as dm
from .auth import authenticate
from .errors import DataError, ToolError
from .schemas import ERROR_HELP, TOOL_SPECS
from .tools import FUNCS
log = logging.getLogger("alcovia")
app = FastAPI(title="Alcovia assistant tools")
dm.ensure_state()

def _err(code, message, status=200):
    return JSONResponse({"ok": False, "error": {"code": code, "message": message}}, status_code=status)
@app.get("/tools")
def list_tools():
    return [{**t, "input_schema": t["parameters"], "errors": ERROR_HELP} for t in TOOL_SPECS]

@app.post("/reset")
def reset():
    dm.reset()
    return {"ok": True, "data": {"message": "Dataset restored and action log cleared."}}

@app.post("/tools/{tool_name}")
async def call_tool(tool_name: str, request: Request):
    if tool_name not in FUNCS:
        return _err("not_found", f"Unknown tool '{tool_name}'.", 404)
    try:
        body = await request.json()
    except ValueError:
        return _err("invalid_request", "Body must be valid JSON.")
    if not isinstance(body, dict):
        return _err("invalid_request", "Body must be a JSON object.")
    args = body.get("args")
    args = {} if args is None else args
    if not isinstance(args, dict):
        return _err("invalid_request", "args must be an object.")
    with dm.LOCK:
        try:
            caller = authenticate(body.get("caller_id"), body.get("role"))  # identity comes ONLY from the envelope
            return {"ok": True, "data": FUNCS[tool_name](caller, args)}
        except ToolError as e:
            return _err(e.code, e.message)
        except DataError as e:
            return _err("not_found", f"Required data is unavailable: {e}")
        except Exception:  # never leak internals or guess an answer
            log.exception("tool crashed")
            return _err("invalid_request", "The request could not be processed.", 500)
