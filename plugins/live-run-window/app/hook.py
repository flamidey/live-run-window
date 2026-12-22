"""Claude Code PostToolUse hook of the live run window for DSPX: copies each DSPX connector call into the live journal.

Does nothing when no run is active, or for another Claude session than the one that drives the run. Never blocks Claude: any error is swallowed, exit 0.
"""
import base64
import json
import time
import os
import re
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

ACTIONS = {"run_process", "undo", "rename_image", "set_mask", "clear_mask", "open_image",
           "save_image", "edit_history", "wait_job", "get_job", "cancel_job", "run_session", "set_screen_stretch"}


def response_obj(resp):
    """The connector answers with JSON inside text blocks; find the first object."""
    if isinstance(resp, dict) and not ("content" in resp or "type" in resp):
        return resp
    texts = []
    if isinstance(resp, str):
        texts = [resp]
    elif isinstance(resp, dict) and isinstance(resp.get("content"), list):
        texts = [b.get("text", "") for b in resp["content"] if isinstance(b, dict)]
    elif isinstance(resp, list):
        texts = [b.get("text", "") if isinstance(b, dict) else str(b) for b in resp]
    elif isinstance(resp, dict) and "text" in resp:
        texts = [resp["text"]]
    for t in texts:
        t = (t or "").strip()
        if t.startswith("{"):
            try:
                return json.loads(t)
            except ValueError:
                pass
    joined = " ".join(texts).strip()
    return {"_text": joined[:400]} if joined else {}


def short_report(rep):
    if not isinstance(rep, dict):
        return None
    out = {}
    for k in ("summary", "state", "verdict"):
        if k in rep:
            out[k] = rep[k]
    issues = []
    for key in ("failed", "fails", "warned", "warnings", "checks"):
        v = rep.get(key)
        if isinstance(v, list):
            for c in v[:6]:
                if isinstance(c, dict):
                    i = {k: c.get(k) for k in ("id", "check", "verdict", "value", "limit", "reason", "unit") if k in c}
                    if key != "checks":
                        i.setdefault("verdict", "fail" if key.startswith("fail") else "warn")
                    issues.append(i)
    if issues:
        out["issues"] = issues
    for k in ("purpose", "doing_nothing"):
        if k in rep:
            out[k] = rep[k]
    return out or None


def keep_picture(resp, run):
    """Saves the picture of a get_preview answer next to the journal, for the questions of the window."""
    blocks = resp.get("content") if isinstance(resp, dict) else resp
    for b in blocks if isinstance(blocks, list) else []:
        if isinstance(b, dict) and b.get("type") == "image":
            data = b.get("data") or (b.get("source") or {}).get("data")
            raw = base64.b64decode(data or "")
            if raw[:2] == b"\xff\xd8":
                (run / "pictures").mkdir(exist_ok=True)
                name = uuid.uuid4().hex[:12] + ".jpg"
                (run / "pictures" / name).write_bytes(raw)
                return name
    return None


def main():
    try:
        data = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        return
    name = data.get("tool_name", "")
    m = re.search(r"dspx(?:[-_]\w+?)?__(\w+)$", name)       # the connector is called dspx, or dspx-beta for a Beta
    if not m:
        return
    import live
    run = live.current_run()
    if run is None or not mine(run, data.get("session_id")):
        return
    try:
        record(live, m.group(1), data)
    finally:
        tell_back(live)


def mine(run, sid):
    """False when pulse.py saw another session run live.py: that one drives the run."""
    try:
        owner = json.loads((run / "pulse.json").read_text(encoding="utf-8")).get("session")
    except (OSError, ValueError):
        return True
    return not owner or not sid or owner == sid


def checked(run, job):
    """Notes when Claude last saw this job wait for a click: without it the window cannot know the click is still needed."""
    tmp = run / ("checked.%d.tmp" % os.getpid())
    tmp.write_text(json.dumps({"job": job, "t": time.time()}), encoding="utf-8")
    os.replace(tmp, run / "checked.json")


def tell_back(live):
    """Back was pressed in the window: say so to Claude right after the call that just ended."""
    b = live.pending_back(live.current_run())
    if b:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": live.back_notice(b)}}))


def record(live, tool, data):
    inp = data.get("tool_input") or {}
    res = response_obj(data.get("tool_response"))
    ev = {"kind": "action" if tool in ACTIONS else "read", "tool": tool}
    for k in ("image", "process", "note", "name", "new_name", "path", "job_id", "mask", "purpose"):
        if k in inp:
            ev[k] = inp[k]
    if isinstance(res, dict):  # DSPX's own names and ids
        for k in ("image_id", "new_images", "mask_id", "step", "old_name", "file", "modified", "image_takes_file"):
            if k in res:
                ev[k] = res[k]
        if tool == "get_preview" and res.get("image"):
            ev["image"] = res["image"]
        if tool == "set_mask" and res.get("mask"):
            ev["mask_name"] = res["mask"]
        if tool in ("run_process", "wait_job") and res.get("process"):
            ev["ptitle"] = res["process"]
        if tool in ("list_images", "open_image", "wait_job") and isinstance(res.get("images"), list):
            ev["images"] = [{k: i.get(k) for k in ("id", "name", "modified") if k in i} for i in res["images"] if isinstance(i, dict)]
    if tool == "get_preview":
        try:
            pic = keep_picture(data.get("tool_response"), live.current_run())
            if pic:
                ev["pic"] = pic
        except (OSError, ValueError):
            pass
    if tool == "run_process" and inp.get("settings"):
        ev["settings"] = inp["settings"]
    if isinstance(res, dict):
        for k in ("status", "state", "outcome", "job_id", "process", "code", "message", "user_changed",
                  "changed", "error", "_text"):
            if k in res and k not in ev:
                ev[k] = res[k]
        rep = short_report(res.get("report"))
        if rep:
            ev["report"] = rep
        if tool == "check_image":
            rep = short_report(res)
            if rep:
                ev["report"] = rep
    if tool in ("wait_job", "get_job") and str(ev.get("state") or ev.get("status")) in ("waiting", "pending", "running"):
        checked(live.current_run(), ev.get("job_id"))
        return  # still waiting: nothing new to show
    if data.get("tool_response") and isinstance(data["tool_response"], dict) and data["tool_response"].get("isError"):
        ev["status"] = "error"
    live.append(ev)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
    sys.exit(0)
