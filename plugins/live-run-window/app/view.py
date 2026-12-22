"""Turns a run journal into what the window shows: one list of steps, the open question, the clocks, the images.

build(events, compartments, modes, active) returns plain data; the page only draws it.
A step is what a person would call one: 'live.py step' names it. Without it, tool calls are grouped here:
renames, masks, copies and measurements fold into the process step they serve.
"""
import json
import re
from datetime import datetime

MASKERS = {"ColorMask", "RangeMask", "ToneMask", "DeepStarMask", "SignificanceMap"}
WAITING = {"waiting", "pending", "running"}
BAD = {"failed", "error", "declined", "skipped", "canceled", "refused"}
CHECKS = {
    "ringing": "Ringing around the core", "star_dark_rings": "Dark rings around stars",
    "core_burnt_128": "Burnt core (128 px box)", "core_burnt_32": "Burnt core (32 px box)",
    "burnt_blocks": "Burnt areas", "highlight_texture": "Texture left in the bright areas",
    "star_fwhm": "Star size", "star_count": "Few stars found", "star_color_spread": "Little star colour variety",
    "star_contrast": "Weak star contrast", "star_layer_max": "Star layer too bright",
    "highlight_chroma": "Colour lost in the highlights", "hue_drift": "Hues moved",
    "very_saturated": "Oversaturated pixels", "gamut_clip": "Colours outside sRGB", "channel_clip": "Clipped pixels",
    "sky_floor": "Sky too close to black", "residual_structure": "Structure changed",
    "residual_stars": "Stars changed", "doing_nothing": "No better than before", "sky_level": "Sky level off target",
}


def ts(e):
    try:
        return datetime.fromisoformat(e["t"]).timestamp()
    except (KeyError, ValueError):
        return 0.0


def state(e):
    return str(e.get("state") or e.get("status") or e.get("outcome") or "")


def norm(s):
    return re.sub(r"[^a-z0-9]", "", str(s or "").lower())


def human(s):
    s = str(s or "")
    if s in ("PixelMath",):
        return "Pixel Math"
    s = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", s)
    return re.sub(r" X ?Terminator", "XTerminator", s).replace("Gra Xpert", "GraXpert")


def num(v):
    return ("%.3g" % v) if isinstance(v, float) else str(v)


def join(names):
    names = [str(n) for n in names]
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1] if names else ""


def fold_jobs(events):
    """wait_job, get_job and cancel_job answers belong to the call that started the job."""
    out, jobs = [], {}
    for e in events:
        e = dict(e)
        job = e.get("job_id")
        if e.get("tool") in ("wait_job", "get_job", "cancel_job"):
            o = jobs.get(job)
            if o is not None:
                if state(o) in ("waiting", "pending"):
                    o["end"] = e.get("t")
                gone = e.get("code") or e.get("error") or state(e) == "error"      # DSPX was restarted: it no longer knows the job
                o["state"] = ("lost" if state(o) in ("waiting", "pending") else state(o)) if gone and state(e) in ("", "error") else state(e) or state(o)
                for k in ("report", "message", "new_images", "file", "modified", "image_takes_file", "ptitle", "image_id"):
                    if e.get(k) is not None:
                        o[k] = e[k]
            continue
        if e.get("kind") == "action" and job:
            jobs[job] = e
        out.append(e)
    return out


class Images:
    """The images open in DSPX, by id when the journal has ids, else by name."""

    def __init__(self):
        self.by, self.snapshot = {}, None

    def key(self, ref, iid=None):
        if iid is not None:
            return str(iid)
        ref = str(ref or "")
        if ref.isdigit():
            return ref
        for k, v in reversed(list(self.by.items())):
            if v["name"] == ref:
                return k
        return ref

    def get(self, ref, iid=None):
        k = self.key(ref, iid)
        v = self.by.setdefault(k, {"name": "" if str(ref or "").isdigit() else str(ref or "")})
        return v

    def name(self, ref):
        v = self.by.get(self.key(ref))
        return (v or {}).get("name") or str(ref or "")

    def feed(self, e):
        k, tool = e.get("kind"), e.get("tool")
        if isinstance(e.get("images"), list):  # list_images, or images opened
            if tool == "list_images":
                old, self.by = self.by, {}
                for i in e["images"]:
                    v = dict(old.get(str(i.get("id"))) or {})
                    v.update({x: i[x] for x in ("name", "modified") if x in i})
                    self.by[str(i.get("id"))] = v
                self.snapshot = e.get("t")
            else:
                for i in e["images"]:
                    self.by[str(i.get("id"))] = {"name": i.get("name", ""), "made": "opened"}
        if k == "roles":
            for i in e.get("list", []):
                self.get(i.get("name")).update(role=i.get("role"), text=i.get("text", ""))
        if k != "action" or state(e) in BAD | WAITING:
            return
        if tool == "rename_image":
            self.get(e.get("old_name") or e.get("image"), e.get("image_id"))["name"] = e.get("name") or e.get("new_name") or ""
        elif tool == "save_image":
            v = self.get(e.get("image"), e.get("image_id"))
            v["file"] = e.get("file") or e.get("name")
            if e.get("modified") is not None:
                v["modified"] = e["modified"]
        elif tool == "run_process":
            for n in e.get("new_images") or []:
                self.by[str(n)] = {"name": "", "made": "mask" if e.get("process") in MASKERS else "copy" if is_copy(e) else "process"}

    def listing(self, ended):
        groups = {"result": [], "working": [], "choice": [], "close": []}
        for k, v in self.by.items():
            if not (v.get("name") or k.isdigit()):
                continue
            role = v.get("role")
            if role not in groups:
                role = "result" if v.get("file") else ("close" if ended else "working") if v.get("made") == "mask" else "choice" if ended else "working"
            text = v.get("text") or {"mask": "mask", "copy": "copy", "opened": "opened from a file"}.get(v.get("made"), "") or ("mask" if v["name"].startswith("Mask") else "")
            groups[role].append({"name": v.get("name") or "image " + k, "text": text, "saved": bool(v.get("file")),
                                 "unsaved": bool(v.get("modified")) and not v.get("file")})
        return {"groups": groups, "count": sum(map(len, groups.values())), "at": self.snapshot}


def is_copy(e):
    s = e.get("settings") or {}
    return e.get("process") == "StarRecombination" and s.get("target") == "NewImage" and s.get("amount") == 0


def makes_new(e):
    s = e.get("settings") or {}
    return e.get("process") in MASKERS or s.get("target") == "NewImage" or bool(s.get("createNewImage")) or bool(s.get("newImage"))


def issues(e):
    """Only what failed or warned, as sentences."""
    r = e.get("report") or {}
    summary = r.get("summary") if isinstance(r.get("summary"), str) else ""
    failed = summary.split("Failed:")[1].split(".")[0] if "Failed:" in summary else ""
    out = []
    for i in r.get("issues") or []:
        cid = i.get("id") or i.get("check") or ""
        verdict = i.get("verdict") or ("fail" if cid in failed else "warn")
        if verdict not in ("fail", "warn"):
            continue
        unit = i.get("unit") or ""
        unit = unit if unit in ("", "%") else " " + unit
        lim = i.get("limit")
        lim = lim.get(verdict, lim.get("warn")) if isinstance(lim, dict) else lim
        txt = CHECKS.get(cid, human(cid).replace("_", " ").capitalize())
        if i.get("value") is not None:
            txt += ": %s%s" % (num(i["value"]), unit)
            if lim is not None:
                txt += " (limit %s%s)" % (num(lim), unit)
        if not any(o["id"] == cid for o in out):
            out.append({"id": cid, "level": verdict, "text": txt})
    return out


class Builder:
    def __init__(self):
        self.sections, self.n, self.trials, self.imgs = [], 0, 0, Images()
        self.pending, self.step, self.explicit, self.contig = [], None, False, False
        self.done_on = {}   # image key -> in-place actions still applied

    # -- sections -------------------------------------------------------
    def section(self, comp):
        if not self.sections or self.sections[-1]["comp"] != comp:
            self.flush()
            again = any(s["comp"] == comp for s in self.sections)
            self.sections.append({"comp": comp, "again": again, "state": "now", "summary": "", "items": []})
            self.close_step()
        return self.sections[-1]

    def add(self, item):
        if not self.sections:
            self.section("run")
        self.sections[-1]["items"].append(item)
        return item

    def close_step(self):
        self.step, self.explicit, self.contig = None, False, False

    def flush(self):
        """Preparations with no process step after them become a step of their own."""
        if self.pending:
            p, self.pending = self.pending, []
            masks = any(a.get("process") in MASKERS or a.get("tool") == "set_mask" for a in p)
            copies = any(is_copy(a) for a in p)
            title = "Prepare masks" if masks else "Make working copies" if copies else "Rename images"
            s = self.new_step(title, "")
            s["acts"] += p
            self.close_step()

    def new_step(self, title, detail, t=None, trial=False):
        """A trial step only prepares the pictures of a question: it has no number and is never 'undone'."""
        if trial:
            self.trials += 1
        else:
            self.n += 1
        self.step = self.add({"type": "step", "n": None if trial else self.n, "k": "p%d" % self.trials if trial else str(self.n),
                              "trial": trial, "title": title, "detail": detail, "acts": [], "reads": 0, "t": t})
        return self.step

    # -- events ---------------------------------------------------------
    def action(self, e):
        tool, e["img"] = e.get("tool"), self.imgs.name(e.get("image"))
        key = e["key"] = self.imgs.key(e.get("image"), e.get("image_id"))
        ok = state(e) not in BAD | WAITING
        if tool == "undo":
            if ok:
                stack = self.done_on.get(key, [])
                want = norm(e.get("step"))
                hit = next((a for a in reversed(stack) if not want or want in (norm(a.get("process")), norm(a.get("ptitle")))), None)
                if hit is not None:
                    stack.remove(hit)
                    hit["undone"], hit["undo_note"] = True, e.get("note", "")
            self.contig = False
            return
        if tool == "run_process" and ok and not makes_new(e):
            self.done_on.setdefault(key, []).append(e)
        if self.explicit:
            self.step["acts"].append(e)
            return
        prep = tool in ("rename_image", "set_mask", "clear_mask", "set_screen_stretch", "cancel_job") or \
            (tool == "run_process" and (e.get("process") in MASKERS or is_copy(e)))
        if prep:
            behind = tool in ("rename_image", "clear_mask", "set_screen_stretch", "cancel_job")
            if behind and not self.pending and self.step:
                self.step["acts"].append(e)
            else:
                self.pending.append(e)
            if tool != "rename_image":
                self.contig = False
            return
        what = e.get("process") if tool == "run_process" else tool
        if not (self.contig and self.step and self.step.get("what") == what and not self.pending):
            self.new_step("", "", e.get("t"))["what"] = what
        self.step["acts"] += self.pending + [e]
        self.pending, self.contig = [], True

    def feed(self, e):
        k = e.get("kind")
        self.imgs.feed(e) if e.get("tool") != "rename_image" else None
        if k == "stage":
            st = e.get("state")
            if st == "running":
                self.section(e.get("comp"))["state"] = "now"
            elif st in ("done", "skipped"):
                self.flush()
                sec = next((s for s in reversed(self.sections) if s["comp"] == e.get("comp")), None)
                if sec is None:
                    sec = self.section(e.get("comp"))
                sec["state"], sec["summary"] = st, e.get("text") or sec["summary"]
                self.close_step()
        elif k == "step":
            if e.get("comp"):
                self.section(e["comp"])
            self.flush()
            self.new_step(e.get("title", ""), e.get("detail", ""), e.get("t"), bool(e.get("trial")))
            self.explicit = True
        elif k == "action":
            if e.get("tool") == "rename_image":
                e["was"] = e.get("old_name") or self.imgs.name(e.get("image"))
            self.action(e)
            if e.get("tool") == "rename_image":
                self.imgs.feed(e)
        elif k == "read":
            if self.step:
                self.step["reads"] += 1
        elif k == "decision":
            if not str(e.get("why", "")).startswith("Your pick"):
                self.flush()
                self.add({"type": "decision", "chose": e.get("chose", ""), "why": e.get("why", ""), "numbers": e.get("numbers") or {},
                          "options": e.get("options") or [], "confidence": e.get("confidence")})
                if not self.explicit:
                    self.close_step()
        elif k == "note":
            self.add({"type": "note", "text": e.get("text", "")})
        elif k == "back" and not e.get("_dead"):
            self.flush()
            names = join(["step %s (%s)" % (s.get("n"), s.get("title")) for s in e.get("steps") or []])
            self.add({"type": "you", "text": "Go back: undo " + names if names else "Go back one step", "question": "",
                      "review": False, "apply": None})
            self.close_step()
        elif k == "back_done" and e.get("text"):
            self.add({"type": "note", "text": e["text"]})
        elif k == "question":
            self.flush()
            self.close_step()
        elif k == "answer":
            q = e.get("_q") or {}
            text = (e.get("text") or "").strip()
            label = e.get("label") if e.get("choice") is not None else ""
            self.add({"type": "you", "text": ". ".join(x for x in (label, text) if x), "question": q.get("question", ""),
                      "review": bool(q.get("review")), "apply": e.get("apply")})
            self.close_step()


def finish_step(s):
    acts = s["acts"]
    real = [a for a in acts if a.get("tool") in ("run_process", "edit_history") and not is_copy(a) and a.get("process") not in MASKERS]
    main = [a for a in acts if a.get("tool") in ("open_image", "save_image")] if not real else real
    what = s.pop("what", None)
    if not s["title"]:
        names = list(dict.fromkeys(a["img"] for a in main))
        if what == "open_image":
            s["title"] = "Open %d image%s" % (len(main), "s" * (len(main) > 1))
        elif what == "save_image":
            s["title"] = "Save %d file%s" % (len(main), "s" * (len(main) > 1))
        elif what == "edit_history":
            s["title"] = "Change an earlier step of " + join(names)
        elif what == "run_session":
            s["title"] = "Pre-processing"
        else:
            s["title"] = "%s on %s" % (main[0].get("ptitle") or human(what), join(names)) if main else human(what)
    if not s["detail"]:
        s["detail"] = next((a["note"] for a in main or acts if a.get("note")), "")
    own = [a for a in real if not makes_new(a)]
    gone = [a for a in own if a.get("undone")]
    s["undone"] = "all" if own and len(gone) == len(own) else "part" if gone else ""
    s["why_undone"] = next((a["undo_note"] for a in gone if a.get("undo_note")), "")
    s["bad"] = next((state(a) for a in main if state(a) in BAD), "")
    s["issues"] = [] if s["undone"] == "all" else [i for a in real if not a.get("undone") for i in issues(a)]
    s["issues"] = list({i["id"]: i for i in s["issues"]}.values())
    s["real"] = bool(real)
    if s.get("trial"):   # tried for a picture and taken off again: not a step of the result
        s["undone"], s["why_undone"], s["issues"], s["real"] = "", "", [], False
    rows = []
    for a in acts:
        tool = a.get("tool")
        if tool == "rename_image":
            t = "Renamed %s to %s" % (a.get("was") or a.get("image"), a.get("name") or a.get("new_name"))
        elif tool == "set_mask":
            t = "Mask on: %s" % (a.get("mask_name") or a.get("mask"))
        elif tool == "clear_mask":
            t = "Mask off"
        elif tool in ("open_image", "save_image"):
            t = ("Opened " if tool == "open_image" else "Saved ") + re.split(r"[\\/]", str(a.get("file") or a.get("path") or a.get("name") or a["img"]))[-1]
        elif is_copy(a):
            t = "Copy of " + a["img"]
        else:
            t = "%s on %s" % (a.get("ptitle") or human(a.get("process") or tool), a["img"])
        rows.append({"title": t, "note": a.get("note", ""), "settings": a.get("settings"), "undone": bool(a.get("undone")) and not s.get("trial"),
                     "state": state(a) if state(a) in BAD | WAITING else "", "message": a.get("message", ""),
                     "issues": [i["text"] for i in issues(a)]})
    s["rows"] = rows


def applied(a):
    """An action of ours that changed an image in place and is still there: what an undo can take off."""
    return a.get("tool") in ("run_process", "edit_history") and state(a) not in BAD | WAITING and not a.get("undone") \
        and not (a.get("tool") == "run_process" and makes_new(a))


def back_list(sections, imgs):
    """The steps an undo can still take off, newest first, each with what the undo leaves behind."""
    steps = [it for s in sections for it in s["items"] if it["type"] == "step" and not it.get("trial")]
    out = []
    for i, s in enumerate(steps):
        own = [a for a in s["acts"] if applied(a)]
        if not own:
            continue
        keys = {a["key"] for a in own}
        names = {imgs.name(k) for k in keys} | {a["img"] for a in own}
        first, warn = s["acts"].index(own[0]), []
        later = s["acts"][first:] + [a for x in steps[i + 1:] for a in x["acts"]]
        for a in later:
            if a in own or a.get("undone") or state(a) in BAD | WAITING:
                continue
            tool, mine = a.get("tool"), a.get("key") in keys
            if tool == "save_image" and mine:
                f = re.split(r"[\\/]", str(a.get("file") or a.get("name") or ""))[-1]
                warn.append("The file %s was saved after this step and still contains it." % (f or "of " + a["img"]))
            elif tool == "run_process" and makes_new(a) and mine:
                warn.append("%s made a new image from %s after this step. That image stays open and still contains it."
                            % (a.get("ptitle") or human(a.get("process")), a["img"]))
            elif tool == "run_process" and not mine and any(json.dumps(n) in json.dumps(a.get("settings") or {}) for n in names if n):
                warn.append("%s was changed with %s after this step, and is not changed back." % (a["img"], join(sorted(n for n in names if n))))
            elif tool == "set_mask" and (a.get("mask_name") or a.get("mask")) in names:
                warn.append("%s is used as a mask on %s." % (join(sorted(n for n in names if n)), a["img"]))
        out.append({"n": s["n"], "title": s["title"], "warn": list(dict.fromkeys(warn)),
                    "acts": [{"image": imgs.name(a["key"]) or a["img"], "image_id": a["key"] if str(a["key"]).isdigit() else None,
                              "process": a.get("ptitle") or human(a.get("process") or a.get("tool"))} for a in reversed(own)]})
    return out[::-1]


def back_state(ev):
    """Marks the back requests that were cancelled or replaced, and gives the one still open with where it stands."""
    gone = {e.get("bid") for e in ev if e.get("kind") == "back_cancel"}
    taken = {e.get("bid"): i for i, e in enumerate(ev) if e.get("kind") == "back_taken"}
    backs = [e for e in ev if e.get("kind") == "back"]
    for n, b in enumerate(backs):
        b["_dead"] = b["id"] in gone or (b["id"] not in taken and n < len(backs) - 1)
    void = max(taken.values(), default=-1)     # questions asked before a taken request no longer stand
    last = next((b for b in reversed(backs) if not b["_dead"]), None)
    if last is None:
        return None, void
    if last["id"] not in taken:
        return {"id": last["id"], "state": "sent", "t": ts(last), "steps": last.get("steps") or [], "warn": last.get("warn") or []}, void
    if any(e.get("kind") in ("question", "back_done", "end") for e in ev[taken[last["id"]]:]):
        return None, void
    return {"id": last["id"], "state": "taken", "t": ts(last), "steps": last.get("steps") or [], "warn": last.get("warn") or []}, void


def quiet_checks(actions):
    """Drops the warnings that say nothing new: star checks once the stars are out, and a warning the image already had."""
    starless, before = False, {}
    for a in actions:
        if a.get("tool") != "run_process" or state(a) in BAD | WAITING:
            continue
        back = a.get("process") == "StarRecombination"
        known = before.get(a["img"], set())
        rep = a.get("report") or {}
        ids = {i.get("id") or i.get("check") for i in rep.get("issues") or []}
        if rep.get("issues"):
            star = ("star_count", "star_contrast", "star_color_spread", "star_fwhm")
            a["report"] = dict(rep, issues=[i for i in rep["issues"] if (i.get("id") or i.get("check")) not in known
                                            and not (starless and not back and (i.get("id") or i.get("check")) in star)])
        if rep and not makes_new(a):
            before[a["img"]] = ids
        starless = starless or a.get("process") == "StarXTerminator"


def versions(sections):
    """A review answered with changes starts the next version, inside the same compartment."""
    for s in sections:
        idx = [i for i, it in enumerate(s["items"]) if it["type"] == "you" and it["review"]
               and any(x["type"] == "step" and x["real"] for x in s["items"][i + 1:])]
        if not idx:
            continue
        out, n = [{"type": "version", "n": 1}], 1
        for i, it in enumerate(s["items"]):
            out.append(it)
            if i in idx:
                n += 1
                out.append({"type": "version", "n": n})
        out[max(i for i, x in enumerate(out) if x["type"] == "version")]["current"] = True
        s["items"] = out


def pictures(events, imgs):
    """Newest picture of each image, by image id or name."""
    pics = {}
    for e in events:
        if e.get("pic"):
            pics[imgs.key(e.get("image"), e.get("image_id"))] = e["pic"]
    return pics


def build(events, compartments, modes, active):
    ev = fold_jobs(events)
    back, void = back_state(ev)
    qs = {e["id"]: e for e in ev if e.get("kind") == "question"}
    b, waited, waits = Builder(), 0.0, {}
    start = next((e for e in ev if e.get("kind") == "start"), {})
    end = next((e for e in reversed(ev) if e.get("kind") == "end"), {})
    for e in ev:
        if e.get("kind") == "answer":
            e["_q"] = qs.get(e.get("qid"))
            if e["_q"]:
                waited += max(0, ts(e) - ts(e["_q"]))
        if e.get("end"):
            waited += max(0, ts({"t": e["end"]}) - ts(e))
        b.feed(e)
    b.flush()
    quiet_checks([e for e in ev if e.get("kind") == "action" and "img" in e])
    for s in b.sections:
        for it in s["items"]:
            if it["type"] == "step":
                finish_step(it)
        if not s["summary"]:
            you = [i for i in s["items"] if i["type"] == "you"]
            dec = [i for i in s["items"] if i["type"] == "decision"]
            s["summary"] = "you: " + you[-1]["text"] if you else dec[-1]["chose"] if dec else ""
        if s["state"] == "now" and (not active or s is not b.sections[-1]):
            s["state"] = "done"
    versions(b.sections)
    undo = back_list(b.sections, b.imgs)
    for s in b.sections:
        for it in s["items"]:
            it.pop("acts", None)
    seen = {s["comp"] for s in b.sections}
    far = max((i for i, c in enumerate(compartments) if c["id"] in seen), default=-1)
    answered = {e.get("qid") for e in ev if e.get("kind") == "answer"}
    q = next((e for i, e in reversed(list(enumerate(ev))) if e.get("kind") == "question" and e["id"] not in answered and i > void), None) if active else None
    pend = next((e for e in reversed(ev) if e.get("kind") == "action" and state(e) in ("waiting", "pending")), None) if active else None
    last = ev[-1] if ev else {}
    if pend is not None:
        what = {"open_image": "Open ", "save_image": "Save "}.get(pend.get("tool"))
        name = re.split(r"[\\/]", str(pend.get("path") or pend.get("name") or pend.get("image") or ""))[-1]
        pend = {"id": pend.get("job_id"), "t": ts(pend), "note": pend.get("note", ""),
                "title": what + name if what else "%s on %s" % (human(pend.get("process") or pend.get("tool")), b.imgs.name(pend.get("image")))}
    return {"target": start.get("target", ""), "intro": start.get("text", ""), "end_text": end.get("text", "") if not active else "",
            "sections": b.sections, "steps": b.n,
            "next": [c["id"] for i, c in enumerate(compartments) if i > far] if active else [],
            "labels": {c["id"]: {"label": c["label"], "covers": c.get("covers", "")} for c in compartments}, "modes": modes,
            "question": q, "asked": ts(q) if q else None, "dspx": None if q else pend,
            "start": ts(start), "last": ts(last), "waited": waited,
            "unread": bool(active and not q and last.get("kind") == "answer"),
            "images": b.imgs.listing(not active),
            "undo": undo[:8] if active else [], "back": back if active else None}


def registry(events):
    imgs = Images()
    for e in fold_jobs(events):
        imgs.feed(e)
    return imgs
