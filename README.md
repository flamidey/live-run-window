# Live run window for DSPX

A small window that sits next to [DSPX](https://www.deepskycolors.com/apps/dspx/) while Claude processes your astrophoto. It shows each step and the reason for it, lets you choose between options with pictures of your own image, and can go back. Unofficial: not made or supported by Deep Sky Colors or Anthropic.

![The palette question, with example pictures](docs/window.jpg)

You need DSPX, Claude Code (the Code tab of the Claude desktop app, or a terminal) and Python 3.9 or newer. [Details and what has been tested](plugins/live-run-window/README.md).

**This is a beta. Not tested yet:**

- macOS and Linux. It was tested on one Windows 11 computer, with DSPX Beta 50, in short runs.
- The Claude desktop app. The installation was tested with Claude Code in a terminal.
- Installing from this GitHub page. The same steps were tested from a folder on one computer.

## Download (no GitHub knowledge needed)

| | |
|---|---|
| **[Download the live run window](https://github.com/flamidey/live-run-window/releases/latest/download/live-run-window.zip)** | The window. Works on its own, with any image. |
| [Download the SHO workflow by Fabrice](https://github.com/flamidey/live-run-window/releases/latest/download/dspx-sho-workflow.zip) | Optional. One person's recipe for mono Ha, SII and OIII data. [About it](plugins/dspx-sho-workflow/README.md). |

1. Unzip. You get a folder with the same name as the zip.
2. Move that folder into `.claude/skills` in your home folder (create `skills` if it is not there). On Windows: `C:\Users\<you>\.claude\skills\`.
3. Start a new Claude Code session and say, for example: *"Process the image open in DSPX, with the live run window."*

## Or install with one command

In Claude Code in a terminal:

```
/plugin install live-run-window --marketplace flamidey/live-run-window
```

and, if you want the recipe too:

```
/plugin install dspx-sho-workflow --marketplace flamidey/live-run-window
```

Use the zip or the command, not both.

## Update

- **Installed from the zip:** download it again, delete the old folder in `.claude/skills`, and put the new one in its place. Your past runs are kept: they are in another folder.
- **Installed with the command:** type `/plugin`, open **Marketplaces**, select `live-run-window`, then **Update marketplace**. You can also turn on automatic updates there; they are off by default.

Then start a new Claude Code session.

## Problems and ideas

Open an [issue](https://github.com/flamidey/live-run-window/issues), and say which system you use (Windows, macOS, Linux). Reports from untested systems are welcome.

Licence: MIT, see [LICENSE](LICENSE).
