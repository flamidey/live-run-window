"""Live run window for DSPX: run journal + per-compartment interactivity.

Everything is kept in one folder of the user, "Live run window" in the home folder (or the folder that the
environment variable LIVE_RUN_WINDOW_ROOT names): settings.json, current.json (the active run) and one folder
per run with its journal.jsonl (one JSON object per line) and pictures. Only this tool, the hooks and
the local server write there. Nothing goes on the network.

Standard library only, Python 3.9 or newer.

CLI (used by Claude during a processing run):
  live.py start --target "M 31" [--profile path] new run, opens the window
  live.py mode <compartment>                        prints auto | ask | review
  live.py stage <compartment> running|done|skipped|waiting [--text ..]
  live.py step --title T [--detail D] [--comp C] [--trial]   names the step the next DSPX calls belong to;
                                                    --trial: the calls only prepare the pictures of a question
  live.py shot TAG                                  names the newest get_preview picture, for an option's "pic"
  live.py back [--cannot TEXT | --done]             takes the "go back" request of the window: prints what to undo
  live.py images --list JSON                        sorts the open images: [{"name","role","text"}],
                                                    role = result | working | choice | close
  live.py decide --comp C --chose X --why W [--options JSON] [--numbers JSON] [--confidence high|medium|low]
  live.py note --comp C --text T
  live.py ask --comp C --question Q --options JSON [--recommend N] [--review] [--show NAMES]
                                                    options with "tick": true can be combined; an option with
                                                    "pic": TAG shows that picture when it is selected; --show takes image
                                                    names, comma separated, already pictured with get_preview
                                                    posts a question, prints its id
  live.py palette --lines sho|hoo [--recommend N]   posts the palette screen (palettes.json), narrowband only, prints its
                                                    id; the answer has "apply": the settings that were picked
  live.py wait --id QID [--timeout 540]             waits for the answer from the window
  live.py answer --id QID --choice N [N ..] [--by chat]    records an answer given elsewhere
  live.py end [--text T]                            closes the run
  live.py view                                      (re)opens the window
  live.py default [COMPARTMENT MODE]                shows or changes the modes that new runs start with
  live.py config [--browser NAME|PATH|auto]         which browser shows the window (chrome, edge, brave, chromium)
  live.py stop                                      closes the active run and stops the local server
  live.py check                                     says whether everything needed is there
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
import uuid
import webbrowser
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
VERSION = "1.2.1"
JOURNAL_ROOT = Path(os.environ.get("LIVE_RUN_WINDOW_ROOT") or Path.home() / "Live run window")
CURRENT = JOURNAL_ROOT / "current.json"
SETTINGS = JOURNAL_ROOT / "settings.json"
SERVER = JOURNAL_ROOT / "server.json"       # written by the server: the port it got
MODES = ("auto", "ask", "review")


def now():
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def current_run():
    try:
        cur = json.loads(CURRENT.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    run = Path(cur.get("run", ""))
    if not cur.get("active") or not run.is_dir():
        return None
    return run


def append(event, run=None):
    run = run or current_run()
    if run is None:
        return None
    event.setdefault("t", now())
    event.setdefault("id", uuid.uuid4().hex[:10])
    line = json.dumps(event, ensure_ascii=False)
    with open(run / "journal.jsonl", "a", encoding="utf-8") as f:
        f.write(line + "\n")
    return event


def read_events(run):
    out = []
    p = run / "journal.jsonl"
    if not p.exists():
        return out
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            try:
                out.append(json.loads(line))
            except ValueError:
                pass
    return out


def settings():
    try:
        s = json.loads(SETTINGS.read_text(encoding="utf-8"))
        return s if isinstance(s, dict) else {}
    except (OSError, ValueError):
        return {}


def save_settings(**new):
    JOURNAL_ROOT.mkdir(parents=True, exist_ok=True)
    s = settings()
    s.update(new)
    SETTINGS.write_text(json.dumps(s, indent=1), encoding="utf-8")


def default_profile():
    """The compartments of a new run, with the modes the user chose as theirs."""
    prof = json.loads((HERE / "compartments.json").read_text(encoding="utf-8"))
    own = settings().get("modes") or {}
    for c in prof["compartments"]:
        if own.get(c["id"]) in MODES:
            c["mode"] = own[c["id"]]
    return prof


def profile(run):
    return json.loads((run / "compartments.json").read_text(encoding="utf-8"))


def modes(run):
    """Profile modes, with any change made from the window during the run."""
    m = {c["id"]: c["mode"] for c in profile(run)["compartments"]}
    for e in read_events(run):
        if e.get("kind") == "mode" and e.get("comp") in m:
            m[e["comp"]] = e["mode"]
    return m


def need_run():
    run = current_run()
    if run is None:
        sys.exit("No active run: call 'live.py start' first.")
    return run


def ping(port):
    """What answers on this port, when it is our own server on this same folder."""
    try:
        with urllib.request.urlopen("http://127.0.0.1:%d/api/ping" % port, timeout=1) as r:
            p = json.loads(r.read())
        return p if p.get("app") == "live-run-window" and p.get("root") == str(JOURNAL_ROOT) else None
    except (OSError, ValueError, AttributeError):
        return None


def server():
    """The running server, as {"port", "version"}, or None."""
    try:
        port = int(json.loads(SERVER.read_text(encoding="utf-8"))["port"])
    except (OSError, ValueError, KeyError, TypeError):
        return None
    p = ping(port)
    return dict(p, port=port) if p else None


def stop_server():
    s = server()
    if s is None:
        return False
    req = urllib.request.Request("http://127.0.0.1:%d/api/quit" % s["port"], data=b"{}", headers={"Content-Type": "application/json"})
    try:
        urllib.request.urlopen(req, timeout=2).read()
    except OSError:
        pass
    for _ in range(25):
        if server() is None:
            return True
        time.sleep(0.2)
    return False


def detached(cmd):
    """Starts a program that outlives this one, with no console window."""
    how = {"creationflags": 0x00000008 | 0x00000200} if os.name == "nt" else {"start_new_session": True}
    subprocess.Popen(cmd, cwd=str(JOURNAL_ROOT), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, close_fds=True, **how)


def browsers():
    """The Chromium browsers found here, as (name, program): they can show a page as a window of its own."""
    if sys.platform == "win32":
        roots = [os.environ.get(k, "") for k in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA")]
        subs = (("chrome", r"Google\Chrome\Application\chrome.exe"), ("brave", r"BraveSoftware\Brave-Browser\Application\brave.exe"),
                ("edge", r"Microsoft\Edge\Application\msedge.exe"), ("chromium", r"Chromium\Application\chrome.exe"))
        found = [(n, os.path.join(r, s)) for n, s in subs for r in roots if r]
    elif sys.platform == "darwin":
        apps = (("chrome", "Google Chrome"), ("brave", "Brave Browser"), ("edge", "Microsoft Edge"), ("chromium", "Chromium"))
        found = [(n, "%s/%s.app/Contents/MacOS/%s" % (r, x, x)) for n, x in apps for r in ("/Applications", str(Path.home() / "Applications"))]
    else:
        names = (("chrome", "google-chrome"), ("chrome", "google-chrome-stable"), ("brave", "brave-browser"), ("brave", "brave"),
                 ("edge", "microsoft-edge"), ("chromium", "chromium"), ("chromium", "chromium-browser"))
        found = [(n, shutil.which(x) or "") for n, x in names]
    return [(n, p) for n, p in found if p and os.path.isfile(p)]


def usual_browser():
    """The name of the user's default browser on Windows, when it is one of ours."""
    if sys.platform != "win32":
        return ""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\Shell\Associations\UrlAssociations\https\UserChoice") as k:
            prog = winreg.QueryValueEx(k, "ProgId")[0]
    except OSError:
        return ""
    return next((n for start, n in (("ChromeHTML", "chrome"), ("Brave", "brave"), ("MSEdge", "edge"), ("Chromium", "chromium"))
                 if prog.startswith(start)), "")


def pick_browser():
    """The user's own choice, else their default browser, else the first one found; None when there is none."""
    want = settings().get("browser") or ""
    if want and os.path.isfile(want):
        return "custom", want
    have = browsers()
    for name in (want, usual_browser()):
        hit = next((b for b in have if b[0] == name), None)
        if hit:
            return hit
    return have[0] if have else None


def open_view():
    JOURNAL_ROOT.mkdir(parents=True, exist_ok=True)
    s = server()
    if s and s.get("version") != VERSION:       # the plugin was updated: the old server gives way
        stop_server()
        s = None
    if s is None:
        detached([sys.executable, "-I", str(HERE / "serve.py")])
        for _ in range(50):
            time.sleep(0.2)
            s = server()
            if s:
                break
        else:
            sys.exit("The local server of the window did not start. Run this to see why: \"%s\" \"%s\"" % (sys.executable, HERE / "serve.py"))
    url = "http://127.0.0.1:%d/" % s["port"]
    if not os.environ.get("LIVE_RUN_WINDOW_NO_WINDOW"):
        b = pick_browser()
        try:
            if b is None:
                raise OSError
            # a profile of its own keeps the window apart from the user's browsing
            detached([b[1], "--app=" + url, "--window-size=560,1000", "--user-data-dir=" + str(JOURNAL_ROOT / ".browser" / b[0]),
                      "--no-first-run", "--no-default-browser-check"])
        except OSError:
            webbrowser.open(url)                # Safari, Firefox: an ordinary tab does the same
    print(url)


def cmd_default(a):
    prof = default_profile()
    if a.comp:
        if a.comp not in [c["id"] for c in prof["compartments"]] or a.mode not in MODES:
            sys.exit("Give a compartment (%s) and a mode (%s)." % (", ".join(c["id"] for c in prof["compartments"]), ", ".join(MODES)))
        save_settings(modes=dict(settings().get("modes") or {}, **{a.comp: a.mode}))
        prof = default_profile()
    for c in prof["compartments"]:
        print("%-9s %s" % (c["id"], c["mode"]))


def cmd_config(a):
    if a.browser:
        if a.browser != "auto" and not os.path.isfile(a.browser) and a.browser not in [n for n, _ in browsers()]:
            sys.exit("Not found: %s. Found here: %s." % (a.browser, ", ".join(sorted({n for n, _ in browsers()})) or "none"))
        save_settings(browser="" if a.browser == "auto" else a.browser)
    b = pick_browser()
    print("Browser: %s" % (b[1] if b else "the default one, in an ordinary tab"))


def cmd_stop(a):
    if current_run() is not None:
        cmd_end(argparse.Namespace(text="Stopped."))
    print("Server stopped." if stop_server() else "No server was running.")


def cmd_check(a):
    b, s = pick_browser(), server()
    print("Live run window for DSPX, %s" % VERSION)
    print("Python: %s (%s)" % (sys.version.split()[0], sys.executable))
    print("Folder: %s" % JOURNAL_ROOT)
    print("Browser: %s" % (b[1] if b else "the default one, in an ordinary tab"))
    print("Server: %s" % ("running, http://127.0.0.1:%d/" % s["port"] if s else "not running (it starts with the window)"))
    print("Active run: %s" % (current_run() or "none"))


def cmd_start(a):
    JOURNAL_ROOT.mkdir(parents=True, exist_ok=True)
    old = current_run()
    if old is not None:
        append({"kind": "end", "text": "Replaced by a new run."}, old)
    stamp = datetime.now().strftime("%Y-%m-%d_%H%M")
    safe = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in a.target)[:60] or "run"
    run = JOURNAL_ROOT / ("%s_%s" % (stamp, safe))
    n = 2
    while run.exists():
        run = JOURNAL_ROOT / ("%s_%s_%d" % (stamp, safe, n))
        n += 1
    run.mkdir(parents=True)
    prof = json.loads(Path(a.profile).read_text(encoding="utf-8")) if a.profile else default_profile()
    (run / "compartments.json").write_text(json.dumps(prof, indent=1), encoding="utf-8")
    CURRENT.write_text(json.dumps({"run": str(run), "active": True, "target": a.target}), encoding="utf-8")
    append({"kind": "start", "target": a.target, "text": a.text or "",
            "compartments": prof["compartments"]}, run)
    print(run)
    if not a.no_view:
        open_view()


def cmd_mode(a):
    run = need_run()
    print(modes(run).get(a.comp, "auto"))


def cmd_step(a):
    run = need_run()
    ev = {"kind": "step", "title": a.title, "detail": a.detail or "", "comp": a.comp}
    if a.trial:
        ev["trial"] = True
    append(ev, run)


def cmd_shot(a):
    """Gives the newest picture a name, so that an option of the next question can show it."""
    run = need_run()
    events = read_events(run)
    pic = next((e for e in reversed(events) if e.get("pic")), None)
    if pic is None or any(e.get("kind") == "shot" and e.get("file") == pic["pic"] for e in events):
        sys.exit("No new picture: call get_preview first, then 'shot'.")
    append({"kind": "shot", "tag": a.tag, "file": pic["pic"], "image": pic.get("image")}, run)
    print(pic["pic"])


def pending_back(run, events=None):
    """The 'go back' request of the window that Claude has not taken yet, or None."""
    events = read_events(run) if events is None else events
    last = next((e for e in reversed(events) if e.get("kind") == "back"), None)
    if last is None or any(e.get("kind") in ("back_taken", "back_cancel") and e.get("bid") == last["id"] for e in events):
        return None
    return last


def me():
    """This tool as a command line that Claude can run."""
    return '"%s" "%s"' % (sys.executable.replace("\\", "/"), str(HERE / "live.py").replace("\\", "/"))


def back_notice(b):
    steps = "; ".join("step %s, %s" % (s.get("n"), s.get("title")) for s in b.get("steps") or []) or "the last step"
    return ("The user pressed Back in the live run window: undo %s. Do not start another processing step. "
            "Run `%s back` now: it prints what to undo and what to do next." % (steps, me()))


def cmd_back(a):
    run = need_run()
    events = read_events(run)
    if a.cannot or a.done:
        last = next((e for e in reversed(events) if e.get("kind") == "back_taken"), None)
        if last is None:
            sys.exit("No back request was taken.")
        append({"kind": "back_done", "bid": last.get("bid"), "text": ("Could not go back: " + a.cannot) if a.cannot else ""}, run)
        return
    b, again = pending_back(run, events), False
    if b is None:       # asked again while going back: print what is left to undo
        taken = next((e for e in reversed(events) if e.get("kind") == "back_taken"), None)
        done = taken is None or any(e.get("kind") in ("question", "back_done") for e in events[events.index(taken):])
        b, again = None if done else next((e for e in events if e.get("kind") == "back" and e["id"] == taken.get("bid")), None), True
    if b is None:
        print(json.dumps({"kind": "none"}))
        return
    import view
    data = view.build(events, profile(run)["compartments"], modes(run), True)
    wanted = [s.get("n") for s in b.get("steps") or [] if isinstance(s.get("n"), int)]
    floor = min(wanted) if wanted else (data["undo"][0]["n"] if data["undo"] else 0)
    todo = [s for s in data["undo"] if s["n"] >= floor]       # newest first; steps made since the click are on top
    if not again:
        append({"kind": "back_taken", "bid": b["id"]}, run)
    print(json.dumps({
        "kind": "back", "id": b["id"],
        "undo": [{"step": s["n"], "title": s["title"], "image": x["image"], "image_id": x["image_id"], "process": x["process"],
                  "asked": s["n"] in wanted} for s in todo for x in s["acts"]],
        "stays": list(dict.fromkeys(w for s in todo for w in s["warn"])),
        "then": "Call the connector's undo once per line of 'undo', in this order, each with a note saying the user asked to go back. "
                "If one answers not_yours or fails, stop and run `live.py back --cannot \"<why>\"`. Then ask what they want "
                "instead with `live.py ask` (name what was undone and what 'stays'), and wait. If nothing is to be asked: `live.py back --done`.",
    }, ensure_ascii=False, indent=1))


def cmd_images(a):
    run = need_run()
    items = json.loads(a.list)
    bad = [i for i in items if not i.get("name") or i.get("role") not in ("result", "working", "choice", "close")]
    if bad:
        sys.exit("Each image needs a name and a role (result, working, choice, close): %s" % bad)
    append({"kind": "roles", "list": items}, run)


def cmd_stage(a):
    if a.state == "done" and not a.text:
        sys.exit("A finished compartment needs --text: one line with its result, shown when it is folded.")
    append({"kind": "stage", "comp": a.comp, "state": a.state, "text": a.text or ""}, need_run())


def jarg(s, default):
    if not s:
        return default
    return json.loads(s)


def cmd_decide(a):
    append({"kind": "decision", "comp": a.comp, "chose": a.chose, "why": a.why,
            "options": jarg(a.options, []), "numbers": jarg(a.numbers, {}),
            "confidence": a.confidence}, need_run())


def cmd_note(a):
    append({"kind": "note", "comp": a.comp, "text": a.text}, need_run())


def cmd_ask(a):
    run = need_run()
    opts = jarg(a.options, [])
    if a.review and not opts:
        opts = [{"label": "Keep it"}, {"label": "Undo it"}]
    opts = [o if isinstance(o, dict) else {"label": str(o)} for o in opts]
    shots = {e.get("tag"): e.get("file") for e in read_events(run) if e.get("kind") == "shot"}
    for o in opts:          # "pic": the name given with 'shot' becomes the picture's file
        if o.get("pic"):
            if o["pic"] not in shots:
                sys.exit("No picture named %r: call get_preview, then 'live.py shot %s', before asking." % (o["pic"], o["pic"]))
            o["pic"] = shots[o["pic"]]
    if a.review:  # in a review, everything but keep or undo is a change that can be combined
        for o in opts:
            o.setdefault("tick", not o["label"].lower().startswith(("keep", "undo", "back to")))
    ev = {"kind": "question", "comp": a.comp, "question": a.question,
          "options": opts, "recommend": a.recommend, "review": bool(a.review)}
    if a.show:
        ev["pics"] = find_pics(run, [x.strip() for x in a.show.split(",") if x.strip()])
    e = append(ev, run)
    append({"kind": "stage", "comp": a.comp, "state": "waiting", "text": a.question}, run)
    print(e["id"])


def find_pics(run, names):
    import view
    events = read_events(run)
    imgs = view.registry(events)
    pics, out = view.pictures(events, imgs), []
    for n in names:
        f = pics.get(imgs.key(n))
        if f:
            out.append({"name": imgs.name(n), "file": f})
        else:
            print("No picture of %s: call get_preview on it before asking." % n, file=sys.stderr)
    return out


def make_answer(q, choices, text, by, tuned=None):
    """The answer event, or None when the choices do not fit the question."""
    opts = q.get("options", [])
    choices = list(dict.fromkeys(choices or []))
    if any(not isinstance(c, int) or isinstance(c, bool) or not 0 <= c < len(opts) for c in choices):
        return None
    if not choices and not text:
        return None
    if len(choices) > 1 and not all(opts[c].get("tick") for c in choices):
        return None
    ev = {"kind": "answer", "qid": q["id"], "comp": q.get("comp"), "choice": choices[0] if choices else None,
          "choices": choices, "label": " + ".join(opts[c].get("label", "") for c in choices) or "Remark only",
          "text": text, "by": by}
    ap = picked(q, choices[0], tuned) if len(choices) == 1 else None
    if ap:
        ev["apply"] = ap
    return ev


def cmd_palette(a):
    """The palette screen: example pictures and the FORAXX settings. Narrowband images only."""
    run = need_run()
    spec = json.loads((HERE / "palettes.json").read_text(encoding="utf-8"))
    opts = []
    for o in spec["options"]:
        if a.lines in o.pop("for"):
            if not (HERE / "palettes" / o.get("img", "")).is_file():
                o.pop("img", None)
            opts.append(o)
    if not 0 <= a.recommend < len(opts):
        sys.exit("--recommend goes from 0 to %d." % (len(opts) - 1))
    q = a.question or spec["question"]
    e = append({"kind": "question", "comp": "colour", "question": q, "options": opts, "controls": spec["controls"],
                "picnote": spec["picnote"], "recommend": a.recommend, "review": False}, run)
    append({"kind": "stage", "comp": "colour", "state": "waiting", "text": q}, run)
    print(e["id"])


def picked(q, choice, tuned=None):
    """What an answer applies: the option's own settings, with the window's controls on top (FORAXX only)."""
    ap = q["options"][choice].get("apply")
    if not isinstance(ap, dict):
        return None
    ap = dict(ap)
    if ap.get("process") == "FORAXX" and isinstance(tuned, dict):
        for c in q.get("controls") or []:
            v = tuned.get(c["id"])
            if v not in (None, "") and any(v == x[0] for x in c["choices"]):
                ap[c["id"]] = v
    return ap


def find_answer(run, qid):
    for e in read_events(run):
        if e.get("kind") == "answer" and e.get("qid") == qid:
            return e
    return None


LISTEN_FILE = "listening.json"


def listening(run):
    """True while a `live wait` refreshed its heartbeat in the last 10 s."""
    try:
        return time.time() - (run / LISTEN_FILE).stat().st_mtime < 10
    except OSError:
        return False


def cmd_wait(a):
    run = need_run()
    beat = run / LISTEN_FILE
    end = time.time() + a.timeout
    try:
        while time.time() < end:
            ans = find_answer(run, a.id)
            if ans:
                append({"kind": "got", "qid": a.id}, run)  # the window then says that Claude has the answer
                print(json.dumps(ans, ensure_ascii=False))
                return
            b = pending_back(run)
            if b:       # Back was pressed instead of answering: the question no longer stands
                print(json.dumps({"kind": "back", "id": b["id"], "do": back_notice(b)}, ensure_ascii=False))
                return
            beat.write_text(json.dumps({"qid": a.id, "pid": os.getpid()}), encoding="utf-8")
            time.sleep(1.0)
        print(json.dumps({"kind": "no_answer", "qid": a.id}))
    finally:
        try:
            beat.unlink()
        except OSError:
            pass


def cmd_answer(a):
    run = need_run()
    if find_answer(run, a.id):
        print("already answered")
        return
    q = next((e for e in read_events(run) if e.get("id") == a.id and e.get("kind") == "question"), None)
    ev = make_answer(q, a.choice, a.text or "", a.by) if q else None
    if ev is None:
        sys.exit("No such question, or the choices do not fit it.")
    append(ev, run)


def cmd_end(a):
    run = need_run()
    append({"kind": "end", "text": a.text or ""}, run)
    cur = json.loads(CURRENT.read_text(encoding="utf-8"))
    cur["active"] = False
    CURRENT.write_text(json.dumps(cur), encoding="utf-8")


def main():
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")
        except Exception:
            pass
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True)
    x = s.add_parser("start"); x.add_argument("--target", required=True)
    x.add_argument("--profile", help="another compartments.json"); x.add_argument("--text")
    x.add_argument("--no-view", action="store_true"); x.set_defaults(f=cmd_start)
    x = s.add_parser("mode"); x.add_argument("comp"); x.set_defaults(f=cmd_mode)
    x = s.add_parser("stage"); x.add_argument("comp"); x.add_argument("state",
        choices=["running", "done", "skipped", "waiting"]); x.add_argument("--text"); x.set_defaults(f=cmd_stage)
    x = s.add_parser("decide"); x.add_argument("--comp", required=True); x.add_argument("--chose", required=True)
    x.add_argument("--why", required=True); x.add_argument("--options"); x.add_argument("--numbers")
    x.add_argument("--confidence", choices=["high", "medium", "low"], default="medium"); x.set_defaults(f=cmd_decide)
    x = s.add_parser("step"); x.add_argument("--title", required=True); x.add_argument("--detail")
    x.add_argument("--comp"); x.add_argument("--trial", action="store_true"); x.set_defaults(f=cmd_step)
    x = s.add_parser("shot"); x.add_argument("tag"); x.set_defaults(f=cmd_shot)
    x = s.add_parser("back"); x.add_argument("--cannot"); x.add_argument("--done", action="store_true"); x.set_defaults(f=cmd_back)
    x = s.add_parser("images"); x.add_argument("--list", required=True); x.set_defaults(f=cmd_images)
    x = s.add_parser("note"); x.add_argument("--comp"); x.add_argument("--text", required=True); x.set_defaults(f=cmd_note)
    x = s.add_parser("ask"); x.add_argument("--comp", required=True); x.add_argument("--question", required=True)
    x.add_argument("--options"); x.add_argument("--recommend", type=int, default=0)
    x.add_argument("--review", action="store_true"); x.add_argument("--show"); x.set_defaults(f=cmd_ask)
    x = s.add_parser("palette"); x.add_argument("--lines", choices=["sho", "hoo"], required=True)
    x.add_argument("--recommend", type=int, default=0); x.add_argument("--question"); x.set_defaults(f=cmd_palette)
    x = s.add_parser("wait"); x.add_argument("--id", required=True)
    x.add_argument("--timeout", type=float, default=3600); x.set_defaults(f=cmd_wait)
    x = s.add_parser("answer"); x.add_argument("--id", required=True); x.add_argument("--choice", type=int, nargs="*")
    x.add_argument("--text"); x.add_argument("--by", default="chat"); x.set_defaults(f=cmd_answer)
    x = s.add_parser("end"); x.add_argument("--text"); x.set_defaults(f=cmd_end)
    x = s.add_parser("view"); x.set_defaults(f=lambda a: open_view())
    x = s.add_parser("default"); x.add_argument("comp", nargs="?"); x.add_argument("mode", nargs="?"); x.set_defaults(f=cmd_default)
    x = s.add_parser("config"); x.add_argument("--browser"); x.set_defaults(f=cmd_config)
    x = s.add_parser("stop"); x.set_defaults(f=cmd_stop)
    x = s.add_parser("check"); x.set_defaults(f=cmd_check)
    a = p.parse_args()
    a.f(a)
    if a.cmd in ("stage", "step", "decide", "note", "images", "answer", "end"):
        print("ok")
    if a.cmd not in ("back", "wait", "view", "start", "end", "default", "config", "stop", "check"):   # never let a request from the window go unseen
        run = current_run()
        b = pending_back(run) if run else None
        if b:
            print(back_notice(b), file=sys.stderr)


if __name__ == "__main__":
    main()
