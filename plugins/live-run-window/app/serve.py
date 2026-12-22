"""Local server for the live run window for DSPX.

Security: it listens on 127.0.0.1 only, so no other computer can reach it. Requests must name this
address (Host), which keeps out web pages that point their own domain name at this computer, and
requests sent by another site's page are refused. It serves its own files and the pictures of the
run on show, nothing else, and never runs a command from the page.
"""
import errno
import json
import re
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import live  # noqa: E402
import view  # noqa: E402
import winicon  # noqa: E402

PORTS = range(8790, 8810)       # the first free one is used
IDLE = 15 * 60                  # seconds without any window open before the server ends by itself
MAX_BODY = 64 * 1024
CSP = ("default-src 'none'; img-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; "
       "connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
_cache = {}
_seen = {"n": 0}                # requests so far


def shown_run():
    """The active run, else the last one."""
    run = live.current_run()
    if run is None:
        try:
            last = json.loads(live.CURRENT.read_text(encoding="utf-8")).get("run")
        except (OSError, ValueError):
            last = None
        run = Path(last) if last and Path(last).is_dir() else None
    return run


def built(run, active):
    st = (run / "journal.jsonl").stat()
    key = (str(run), st.st_mtime_ns, st.st_size, active)
    if _cache.get("key") != key:
        data = view.build(live.read_events(run), live.profile(run)["compartments"], live.modes(run), active)
        _cache.update(key=key, data=data, sig="%s-%s-%s-%s" % (run.name, st.st_mtime_ns, st.st_size, active))
    return _cache["sig"], _cache["data"]


def checked(run, data):
    """When Claude last saw the step on screen wait for a click in DSPX."""
    d = data.get("dspx")
    try:
        c = json.loads((run / "checked.json").read_text(encoding="utf-8"))
        return c["t"] if d and c["job"] == d["id"] else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def pulse(run):
    """What the hooks last saw of Claude: how long ago, whether its turn is open, and the call in progress."""
    try:
        p = json.loads((run / "pulse.json").read_text(encoding="utf-8"))
        now = time.time()
        return {"t": p["t"], "age": max(0.0, now - p["t"]), "turn": bool(p.get("turn")), "tool": p.get("tool") or "",
                "busy": max(0.0, now - p["since"]) if p.get("since") else None}
    except (OSError, ValueError, KeyError, TypeError):
        return None


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = sys.platform != "win32"       # on Windows it would let two programs share one port


class H(BaseHTTPRequestHandler):
    timeout = 30

    def log_message(self, *a):
        pass

    def send(self, code, body, ctype="application/json"):
        b = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype + ("" if ctype.startswith("image/") else "; charset=utf-8"))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", CSP)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def ours(self):
        """True for a request made to this address, and not by the page of another site."""
        port = self.server.server_address[1]
        hosts = ("127.0.0.1:%d" % port, "localhost:%d" % port)
        if self.headers.get("Host") not in hosts:
            return False
        origin = self.headers.get("Origin")
        if origin is not None and origin not in ["http://" + h for h in hosts]:
            return False
        return self.headers.get("Sec-Fetch-Site", "none") in ("none", "same-origin")

    def do_GET(self):
        if not self.ours():
            return self.send(403, "{}")
        path = self.path.split("?")[0]
        if path == "/api/ping":
            return self.send(200, json.dumps({"app": "live-run-window", "version": live.VERSION, "root": str(live.JOURNAL_ROOT)}))
        _seen["n"] += 1
        if path == "/":
            return self.send(200, (HERE / "viewer.html").read_bytes(), "text/html")
        if re.fullmatch(r"/icon-(16|32|48|256)\.png", path):
            return self.send(200, (HERE / "icons" / path[1:]).read_bytes(), "image/png")
        if path == "/favicon.ico":
            return self.send(200, (HERE / "icons" / "live-run-window.ico").read_bytes(), "image/x-icon")
        if re.fullmatch(r"/palettes/[a-z0-9_]+\.jpg", path) and (HERE / path[1:]).is_file():
            return self.send(200, (HERE / path[1:]).read_bytes(), "image/jpeg")
        if path.startswith("/pic/"):
            name, run = path[len("/pic/"):], shown_run()
            if run and re.fullmatch(r"[A-Za-z0-9_]+\.jpg", name) and (run / "pictures" / name).is_file():
                return self.send(200, (run / "pictures" / name).read_bytes(), "image/jpeg")
            return self.send(404, "{}")
        if path == "/api/state":
            ui = (HERE / "viewer.html").stat().st_mtime
            run, active = shown_run(), live.current_run() is not None
            if run is None:
                return self.send(200, json.dumps({"run": None, "ui": ui}))
            sig, data = built(run, active)
            st = {"run": run.name, "active": active, "listening": live.listening(run), "ui": ui, "sig": sig, "v": data,
                  "pulse": pulse(run) if active else None, "checked": checked(run, data)}
            return self.send(200, json.dumps(st, ensure_ascii=False))
        self.send(404, "{}")

    def do_POST(self):
        # JSON only: a form on another site cannot send it, and a script there would need our leave
        if not self.ours() or not (self.headers.get("Content-Type") or "").startswith("application/json"):
            return self.send(403, "{}")
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if not 0 <= n <= MAX_BODY:
                return self.send(413, "{}")
            body = json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            return self.send(400, "{}")
        if not isinstance(body, dict):
            return self.send(400, "{}")
        if self.path == "/api/quit":
            self.send(200, "{}")
            threading.Thread(target=self.server.shutdown, daemon=True).start()
            return
        run = live.current_run()
        if run is None:
            return self.send(409, json.dumps({"error": "no active run"}))
        if self.path == "/api/answer":
            qid, text = body.get("qid"), str(body.get("text", "") or "").strip()[:2000]
            choices = body.get("choices")
            if not isinstance(qid, str) or not isinstance(choices, list):
                return self.send(400, "{}")
            if live.find_answer(run, qid):
                return self.send(409, json.dumps({"error": "already answered"}))
            q = next((e for e in live.read_events(run) if e.get("id") == qid and e.get("kind") == "question"), None)
            ev = live.make_answer(q, choices, text, "window", body.get("tuned")) if q else None
            if ev is None:
                return self.send(400, "{}")
            live.append(ev, run)
            return self.send(200, "{}")
        if self.path == "/api/back":
            data = built(run, True)[1]
            if data["back"] and data["back"]["state"] == "taken":
                return self.send(409, json.dumps({"error": "Claude is already going back"}))
            count = body.get("count")
            if not isinstance(count, int) or isinstance(count, bool) or not 1 <= count <= len(data["undo"]):
                return self.send(400, "{}")
            steps = data["undo"][:count]
            live.append({"kind": "back", "by": "window", "steps": [{"n": s["n"], "title": s["title"]} for s in steps],
                         "warn": list(dict.fromkeys(w for s in steps for w in s["warn"]))}, run)
            return self.send(200, "{}")
        if self.path == "/api/back_cancel":
            b = live.pending_back(run)
            if b is None:
                return self.send(409, json.dumps({"error": "Claude already took it"}))
            live.append({"kind": "back_cancel", "bid": b["id"], "by": "window"}, run)
            return self.send(200, "{}")
        if self.path == "/api/mode":
            comp, mode = body.get("comp"), body.get("mode")
            if mode not in live.MODES or not isinstance(comp, str) or comp not in live.modes(run):
                return self.send(400, "{}")
            live.append({"kind": "mode", "comp": comp, "mode": mode, "by": "window"}, run)
            return self.send(200, "{}")
        self.send(404, "{}")


def watch(srv):
    """Ends the server when no window asked for anything for a while, or when the plugin's files are gone.

    Counts ticks, not clock time, so that a computer waking from sleep does not end it.
    """
    last, quiet = -1, 0
    while quiet < IDLE:
        time.sleep(5)
        quiet = quiet + 5 if _seen["n"] == last else 0
        last = _seen["n"]
        if not (HERE / "viewer.html").is_file():
            break
    srv.shutdown()


def bind():
    for port in PORTS:
        try:
            return Server(("127.0.0.1", port), H)
        except OSError as e:
            if e.errno not in (errno.EADDRINUSE, errno.EACCES) and getattr(e, "winerror", None) not in (10013, 10048):
                raise
    sys.exit("No free port between %d and %d." % (PORTS[0], PORTS[-1]))


if __name__ == "__main__":
    live.JOURNAL_ROOT.mkdir(parents=True, exist_ok=True)
    srv = bind()
    live.SERVER.write_text(json.dumps({"port": srv.server_address[1]}), encoding="utf-8")
    threading.Thread(target=watch, args=(srv,), daemon=True).start()
    threading.Thread(target=winicon.keep, daemon=True).start()
    srv.serve_forever()
    srv.server_close()
