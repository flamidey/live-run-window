"""Claude Code hook of the live run window for DSPX, for the window's working indicator: notes that Claude did something.

Runs on every tool call, turn start and turn end of every session, so it does as little as possible:
no run active, or another session than the one that drives the run: it exits at once. It writes one
small file, <run>/pulse.json, and nothing else. Never blocks Claude: any error is swallowed, exit 0.
"""
import json
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(os.environ.get("LIVE_RUN_WINDOW_ROOT") or Path.home() / "Live run window")


def main():
    cur = json.loads((ROOT / "current.json").read_text(encoding="utf-8"))
    run = Path(cur.get("run", ""))
    if not cur.get("active") or not run.is_dir():
        return
    data = json.loads(sys.stdin.read() or "{}")
    if not data:        # hooks.json tries python3, then python: the second one finds nothing to read
        return
    event, sid, tool = data.get("hook_event_name", ""), data.get("session_id", ""), data.get("tool_name", "")
    f = run / "pulse.json"
    try:
        p = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        p = {}
    cmd = str((data.get("tool_input") or {}).get("command", ""))
    if re.search(r"[/\\]app[/\\]live\.py", cmd):      # the session that runs live.py is the one that drives the run
        p["session"] = sid
    elif p.get("session") != sid:
        return
    now = time.time()
    p["t"] = now
    if event == "Stop":
        p.update(turn=False, tool="", since=None)
    elif event == "PreToolUse":
        p.update(turn=True, tool=tool, since=now)
    elif event == "PostToolUse":
        p.update(turn=True, tool="", since=None)
    else:
        p.update(turn=True)
    tmp = f.with_name("pulse.%d.tmp" % os.getpid())
    tmp.write_text(json.dumps(p), encoding="utf-8")
    os.replace(tmp, f)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
    sys.exit(0)
