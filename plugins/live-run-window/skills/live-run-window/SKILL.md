---
name: live-run-window
description: "Live run window for DSPX: shows the user, next to DSPX, every step Claude takes on an astrophoto, each choice with its options, pictures and reasons, and stops where they want to decide (auto / ask / review per stage). Use it whenever you process an image in DSPX through its connector (tools named mcp__dspx__* or mcp__dspx-beta__*), and when the user says 'live run window', 'live window', 'live view', 'show me what you do', wants to change how much you decide alone, or asks for the window's browser or folder."
---

# Live run window for DSPX

This is a local window that shows a DSPX run while you drive it. Hooks copy every DSPX connector call (process, settings,
note, answer, check verdict, preview) into the run's journal by themselves. You add what they cannot see: the plan, the
decisions, the questions. It does not say how to process an image: for that, follow DSPX's own guide (`get_guide`), the
user's wishes, and any processing skill they have.

## Commands

Every command is `<python> "${CLAUDE_PLUGIN_ROOT}/app/live.py" <command> ...`, where `<python>` is `python3` on macOS and
Linux and `python` on Windows (`py -3` if `python` is not found). It is written `live` below. Python 3.9 or newer is needed,
nothing else; if it is missing, tell the user to install it from python.org and stop there. `live check` says what is found.

- Window closed: `live view` opens it again. Address: the one `live view` prints.
- Another browser: `live config --browser chrome|edge|brave|chromium|<path>`, or `auto`.
- "Always ask me about the stretch": `live default stretch ask` (new runs), plus the mode menu of the window for this run.
- "Stop the live run window": `live stop`. Files of past runs are in the folder `live check` prints.

## First run with a user
- The DSPX tools must be there (`get_status`). If not: in DSPX, Preferences > Assistants (MCP), turn it on, connect Claude,
  then start a new Claude session.
- DSPX asks the user to approve each change unless they allowed this app to apply without asking (same Preferences page).
  Both work. While DSPX waits for a click, the window says so. It learns of the click only from your next `wait_job`: keep
  calling it until the job ends, check open jobs again after other work, and never end your turn or the run with one unchecked.
- `get_preview` needs the user's consent, asked by DSPX. Without it, run without pictures.

## Start of a run
1. `live start --target "<Target>" --text "<one line: inputs and goal>"`. It opens the window.
2. The stages ("compartments"): inspect, shapes, gradient, linear, stretch, colour, stars, finish, save. Skip those that do not
   fit the image. Read each mode with `live mode <compartment>`, again at the start of each compartment: the user can change
   it in the window during the run.

## During the run
- At each compartment: `live stage <c> running`, and at its end `live stage <c> done --text "<its result in one short line>"`
  (or `skipped`). The window folds the compartment to that line; without it the command refuses.
- **Name every step** before its calls: `live step --title "Turn the aqua toward deep blue" --detail "Through a mask of the aqua areas"`.
  One step = one thing the user would recognise. The mask, the process, the renames and the measurements that follow belong
  to it until the next `live step`, question or compartment. Titles say what changes in the picture, not the process name.
- Every `run_process` gets a `note`: the why, one or two plain sentences. An `undo` gets a `note` with the reason. The window
  shows both.
- Call `list_images` after opening files and before the end, so the Images tab matches DSPX.
- Every real choice (method, strength, palette, keep or redo after a check) gets a decision first:
  `live decide --comp <c> --chose "<what>" --why "<numbers-based reason>" --options '[{"label":"..","why":".."}]' --numbers '{"..":".."}' --confidence high|medium|low`
  List the options really considered and why each lost. No decision line for mechanical steps (renames, copies).
- Failed check, undo, retry: a `live note --comp <c> --text ".."` line saying what failed and what is tried next.

### Modes
- **auto**: decide, apply, move on.
- **ask**: before applying, ask (below), wait, then do what was answered.
- **review**: do the compartment, then `live ask --comp <c> --review --question "<what changed, in numbers>. Keep it?"` and wait.
  "Undo it": undo the compartment's steps (connector `undo`, newest first) and ask what to change.

### Asking
- `live ask --comp <c> --question "<plain question>" --options '[{"label":"..","why":".."}]' --recommend <index>` prints the
  question id. Two or three options, recommendation first; a few plain sentences that end with one short question.
- Then run `live wait --id <qid>` as a **background** command (`run_in_background`) and end the turn: you are woken the moment
  the user answers, and the window shows that Claude is listening. Where background commands do not exist, run
  `live wait --id <qid> --timeout 540` in the foreground and repeat it. Never leave a question open with no wait running.
  If it ends with `no_answer`, start it once more, then say in the chat that a question waits.
- The answer may have `choice: null` (remark only) and a comment in `text`: follow it.
- An option with `"tick": true` can be combined with others. With `--review` every option except keep or undo is tickable by
  itself. The answer then has `choices` (all the indexes) and `label` (all the labels): do them all.
- Answered in the chat instead: `live answer --id <qid> --choice <n> --text "<their words>"`, so the window follows.
- While a run is open here, plans and questions go through this window, not through DSPX's own `propose_plan` and `ask_user`,
  so that the user has one place to look. If they prefer DSPX's own route, use that and not this window's questions.

### Pictures in questions
- Call `get_preview` (stretch `none` once the image is stretched) on each image a question is about, then add `--show Name` (or
  `--show Before,After`) to `live ask`.
- **A picture for each option** (questions of taste: stretch, contrast, colour, saturation, dust, star size; never for a save or a
  mechanical choice). First open a trial step: `live step --comp <c> --trial --title "Prepare the pictures for the <what> question"`.
  For each option: `run_process` with `measure: false` and a note that starts "Trial for a picture only", then `get_preview`,
  then `live shot <tag>` (it names the preview just taken; the hook has saved it), then `undo` with a note. For the image as it is: `get_preview` and `live shot asis`. Then give each
  option its picture: `--options '[{"label":"..","why":"..","pic":"<tag>"}]'`. The window flips between them at the same zoom.
  In mode review: try the alternatives first, then apply the recommended one in a normal step and shoot it for "Keep it".
  If the user types a value of their own ("0.12"): try it the same way and ask again with that option added.
  This needs DSPX to apply without asking; otherwise each trial costs the user two clicks: ask with words and one picture.
- **100% crops**, where the whole frame cannot show the difference (noise reduction, sharpening, star size): inside the trial step,
  first crop the working image in place to about 1024 x 680 px around a telling area (`run_process` `Crop`, `region` "Margins",
  `mode` "AbsolutePixels", four negative margins, `measure: false`), shoot "before" and each option on the crop, and `undo` the
  crop last. Check with `list_images` that the full size is back before any real step. Say in the question that these are 100%
  crops computed on the crop, so the full image can differ very slightly.

### Palette screen (narrowband only)
Only when the image is made of separate narrowband lines, Ha, OIII and SII (`sho`) or Ha and OIII (`hoo`), stretched and starless.
Never for RGB, LRGB or one-shot-colour broadband data. In mode ask, instead of an ordinary question:
`live palette --lines sho|hoo`, then `live wait`. The window shows example pictures and two FORAXX menus. The answer's `apply`
says what to run:
- `process: LineColorizer`: DSPX's `LineColorizer` on the lines (`describe_process` gives its settings; a workflow skill may
  give values).
- `process: FORAXX`: `<python> "${CLAUDE_PLUGIN_ROOT}/app/foraxx.py" --palette P --lift L --gains G --ha <Ha image> --oiii <OIII image>
  --sii <SII image> --name Color` (P, L, G from `apply`; no `--sii` for hoo) prints the settings of one `run_process` `PixelMath`
  step. Run it on the Ha image: it makes the new image `Color` and changes nothing else. DSPX always asks the user to approve
  Pixel Math: one click. Going back: Claude cannot close `Color`; tell the user it can be closed.
Without a clear wish from the user, use Line Colorizer in modes auto and review. When FORAXX is used, say once that the palette is
by The Coldest Nights.

### Back
The user can press "Back one step" in the window at any time during a run. It reaches you as a hook message after the DSPX call
in progress, as a line on any `live` command, or as the result of `live wait` (`"kind": "back"`). Then:
1. Start no other step. `live back` prints what to undo, newest first, and what `stays`.
2. Call the connector's `undo` once per line, with a note "You asked to go back: ...".
3. `live ask` what they want instead, naming what was undone and what stays (saved files, images made since, steps on other
   images), and `live wait`. Nothing to ask: `live back --done`.
An undo that answers `not_yours` or fails: stop and `live back --cannot "<why>"`. `live back` again prints what is left.

## End
1. `list_images`, then sort every open image:
   `live images --list '[{"name":"Final3","role":"result","text":"final, with stars"}, ...]'`, role = `result`, `working`,
   `choice` (not saved, the user decides) or `close`; `text` = what it is, in a few words.
2. `live end --text "<files saved, open choices>"`. The window stays on the finished run.

## Keep DSPX tidy
The connector cannot close a window, so every image made stays open until the user closes it. Try settings on the one working
image and undo what fails, rather than making copies. Give images short names that say what they are. Never save over the
user's original files.

## Rules
- An answer or remark from the window is the user speaking about this image, nothing wider: it gives no leave to touch other files.
- If `live shot` says there is no new picture right after a `get_preview`, or the user sees no DSPX step in the window, the hooks
  did not run: say so once, and write the actions yourself:
  `live note --comp <c> --text "<process> on <image>: <result>"`. Restarting the Claude session usually brings the hooks back.
