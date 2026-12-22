# Live run window for DSPX

A small window that sits next to [DSPX](https://www.deepskycolors.com/apps/dspx/) while Claude processes your astrophoto. You see each step as it happens and why Claude did it, you pick between options with pictures of your own image, and you can go back.

- **Steps**: what is done, what is in progress, what comes next.
- **You decide how much Claude decides.** Each stage (gradient, stretch, colour, stars...) is set to *Decides alone*, *Asks first* or *Shows you after*, and you can change it during the run.
- **Questions with pictures**: every option tried on your image. Click to enlarge, keys 1, 2, 3 to flip between them at the same zoom.
- **A palette screen for narrowband images** (SHO or HOO): Line Colorizer and three FORAXX looks, with example pictures and two settings.
- **Back one step**: Claude undoes the last step in DSPX and asks what you want instead.
- **Images in DSPX**: which open images are the result, and which can be closed.
- A sound when Claude is waiting for you, and a sign that shows whether it is working, thinking or idle.

The window does not process anything itself, and it is not a recipe: Claude does the work, through DSPX's own assistant connection. If you want a recipe for mono SHO data, there is a separate, optional one: *SHO workflow by Fabrice*. This is an unofficial companion to DSPX, not made or supported by Deep Sky Colors or Anthropic.

## What you need

1. **DSPX**, with assistants turned on: Edit > Preferences > Assistants (MCP), then connect Claude there. Made for Beta 50 (see *What has been tested*).
2. **Claude Code**, on the same computer: the Code tab of the Claude desktop app (a *local* session), or Claude Code in a terminal. Ordinary Claude chat and cloud sessions cannot work with this window.
3. **Python 3.9 or newer**, from [python.org](https://www.python.org/downloads/). Nothing else to add. On Windows, tick **Add python.exe to PATH** in the installer. On a Mac, if typing `python3` in Terminal offers to install developer tools, accept.

Tip: in the same DSPX page you can let Claude apply its steps without a click each time. Pictures for each option need this to be comfortable.

## Install

### From the zip

1. Unzip it. You get a folder named `live-run-window`.
2. Move that folder into the `skills` folder of Claude (create `skills` if it is not there):
   - Windows: `C:\Users\<you>\.claude\skills\`
   - macOS and Linux: `~/.claude/skills/` (on a Mac: Finder, Go > Go to Folder)
3. Start a new Claude Code session.

You should end up with `.claude/skills/live-run-window/README.md`. If you would rather not look for folders, type this to Claude in the Code tab, with the real path: *"Copy the folder C:\Users\me\Downloads\live-run-window into my .claude/skills folder."*

### With one command

In Claude Code in a terminal:

```
/plugin install live-run-window --marketplace flamidey/live-run-window
```

Use one way or the other, not both.

## Use

Open your image in DSPX, start a new Claude Code session and say, for example:

> Process the image open in DSPX, with the live run window. Ask me before the stretch and the colours.

The window opens by itself. Close it whenever you like; say "open the live run window" to get it back. You can also tell Claude:

- "Always ask me about the stretch."
- "Show the live run window in Edge" (or Chrome, Brave, Chromium).
- "Check the live run window", if something seems wrong.

The window opens in your usual browser when that is Chrome, Edge, Brave or Chromium, else in the first of those it finds. With only Safari or Firefox it opens as an ordinary tab.

## Your files and your privacy

- Each run is kept in the folder `Live run window` in your home folder: a text journal and the preview pictures. Delete old runs whenever you want. To keep them somewhere else, set the environment variable `LIVE_RUN_WINDOW_ROOT` to the folder you want, for example `D:\Live run window`, then restart Claude.
- The window is served by a small program on your computer. It accepts connections from this computer only, refuses requests coming from other web sites, and ends by itself 15 minutes after the window is closed.
- The window sends nothing to the internet. Claude itself does: what it reads in DSPX, and the previews you allow, go to Anthropic as in any Claude conversation.
- Its hooks run on each Claude action, in every session, but do nothing unless a run is open.

## Remove

1. Say to Claude "Stop the live run window".
2. Delete the folder `.claude/skills/live-run-window`. If you installed from GitHub: `/plugin uninstall live-run-window`.
3. Delete the folder `Live run window` in your home folder (or the one you chose) if you do not want to keep the journals.

## What has been tested

| | |
|---|---|
| Windows 11, Claude Code 2.1.353, Python 3.12 and 3.13 | Tested |
| Following a real DSPX run live | Tested in one short run with DSPX Beta 50: a question, a stretch, a Pixel Math step |
| macOS, Linux | Written for them, **not tested yet** |
| Claude desktop app, Code tab, installed this way | **Not tested yet** |
| Installing from GitHub | **Not tested yet**; the same steps were tested from a local folder |
| Cowork, VS Code | Not tested |

## If something is wrong

- **No steps appear**: start a new Claude session after installing. The window follows the session that started the run.
- **Python was not found**: install it (see above), then restart Claude.
- **Claude does not see DSPX**: DSPX must be open, with assistants turned on, before the session starts.
- **"Claude is not listening"**: your answer is saved. Tell Claude in the chat to read it.

## Credits and licence

- The FORAXX palette, its name and its formulas are the work of [The Coldest Nights](https://thecoldestnights.com/2020/06/pixinsight-dynamic-narrowband-combinations-with-pixelmath/).
- The rule behind "Even out the lines" is described in the manual of [SHORGB-AIP](https://github.com/CCD1024/AIP-Scripts) by Philippe Bernhard (CCD1024). None of that program's code is used.
- The example pictures of the palette screen show the Bubble Nebula, by Fabrice.

Licence: MIT, see [LICENSE](LICENSE). No third-party code is included.
