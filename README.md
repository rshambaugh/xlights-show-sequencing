# xLights show sequencing skill

**An AI helper for building xLights light shows.** You tell it what song you want; it reads your own
xLights layout, listens to the music, writes effects into a new copy of your sequence, checks its own
render, and asks before touching anything live. It learns your taste as you go: every quick tweak you
give it ("too busy on the windows", "never purple on the tree") becomes a rule it follows on the next
song.

It works with **Claude** (the Claude app or Claude Code) and **Cursor**, and there is a single-file
version for other AI tools.

> **Status: in testing (version 0.8.0, December 2026).** It works, and it is still rough. It uses a
> lot of AI usage: on Claude's $20-a-month plan you will likely hit your usage limit partway through a
> song. Making it lighter is the next goal. Your feedback decides what gets fixed next.

Not part of, or endorsed by, the xLights project.

---

## Contents

1. [What you need](#1-what-you-need)
2. [Download it (no GitHub account needed)](#2-download-it-no-github-account-needed)
3. [Install it](#3-install-it)
4. [Use it](#4-use-it)
5. [Leave feedback or report a problem](#5-leave-feedback-or-report-a-problem)
6. [Get told about new versions](#6-get-told-about-new-versions)
7. [What it can't do yet](#7-what-it-cant-do-yet)
8. [What's in the folder](#8-whats-in-the-folder)

---

## 1. What you need

- **xLights** with your show folder (the folder that has `xlights_rgbeffects.xml` in it). Tested
  with xLights 2026.21.
- **One of these AI tools:**
  - the Claude app (claude.ai, or Claude for Mac or Windows), or Claude Code, on a paid plan. A plan
    above the $20 one is recommended for now.
  - Cursor, with its Agent chat.
- **Python 3**, because the helper runs small programs to read your layout and check renders. Macs
  usually have it already. On Windows, install it from [python.org](https://www.python.org/downloads/)
  and tick "Add Python to PATH" during the install.
- Tested on a Mac. It should work on Windows; if it doesn't, please tell us (section 5).

## 2. Download it (no GitHub account needed)

1. On this page, find **Releases** in the column on the right-hand side (on a phone, scroll down
   to find it). Click the newest one, marked **Latest**.
2. Under **Assets**, click **`xlights-show-sequencing.zip`**. It downloads to your Downloads folder.

> **Don't use the green "Code" button.** Its "Download ZIP" gives you this whole project page, not
> the skill, and it won't install correctly.

> **Safari on a Mac** sometimes unzips downloads for you, so you get a folder called
> `xlights-show-sequencing` instead of a `.zip` file. That folder is fine for Claude Code and Cursor.
> For the Claude app you need the zip back: right-click the folder and choose **Compress**.

## 3. Install it

Pick the one AI tool you use.

### A. The Claude app (claude.ai, or Claude for Mac or Windows)

1. Open Claude and go to **Settings**.
2. Find the **Skills** section. In current versions it sits under **Capabilities**, and skills
   need code execution turned on there.
3. Choose **Upload skill** and pick `xlights-show-sequencing.zip` from your Downloads folder. Upload
   the zip itself; don't unzip it.
4. Make sure the new skill is switched **on**.

### B. Claude Code

The skill goes in a folder called `.claude/skills` in your home folder. The easiest way is to copy
one command into a terminal.

**Mac:** open the **Terminal** app (press Cmd+Space, type Terminal, press Return), paste this line,
and press Return:

```bash
mkdir -p ~/.claude/skills && unzip -o ~/Downloads/xlights-show-sequencing.zip -d ~/.claude/skills
```

**Windows:** open **PowerShell** (press the Windows key, type PowerShell, press Enter), paste this
line, and press Enter:

```powershell
Expand-Archive -Path "$HOME\Downloads\xlights-show-sequencing.zip" -DestinationPath "$HOME\.claude\skills" -Force
```

Then start Claude Code **in your show folder**, so it can see your xLights files.

### C. Cursor

Same as Claude Code, but the folder is `.cursor/skills`.

**Mac (Terminal):**

```bash
mkdir -p ~/.cursor/skills && unzip -o ~/Downloads/xlights-show-sequencing.zip -d ~/.cursor/skills
```

**Windows (PowerShell):**

```powershell
Expand-Archive -Path "$HOME\Downloads\xlights-show-sequencing.zip" -DestinationPath "$HOME\.cursor\skills" -Force
```

Then in Cursor: **File > Open Folder**, pick your show folder, and open the **Agent** chat. When
Cursor asks whether the agent may run commands and edit files, allow it for this folder: the helper
needs both.

### D. Any other AI tool

Download **`XLIGHTS_AI_PLAYBOOK.md`** from the same release, open it, copy everything in it, and
paste it into your AI tool's custom instructions or project instructions. This version can't run
the helper's programs, so it guides the AI instead of checking its work.

### Check it worked

Ask your AI: **"Do you have the xlights-show-sequencing skill?"** It should say yes and describe it.
If it says no, check that the folder ended up at `.claude/skills/xlights-show-sequencing/` (or
`.cursor/skills/...`) with a file called `SKILL.md` inside, then restart the app.

## 4. Use it

1. **Close the sequence in xLights first, or at least save it.** xLights rewrites the whole file
   when it saves, so the helper never edits a file xLights has open. It works in one draft copy
   ("Song - AI draft"), never in your file, saves a numbered version only when it shows you one,
   and stops if it sees unsaved changes.
2. In your AI chat, say something like: **"Let's sequence Carol of the Bells for my show. My show
   folder is ..."** and put the music file in the show folder.
3. The first time, it reads your layout, then asks **at most five quick questions**, one at a time:
   props that aren't up this year, colours, anything you never want, who sings. Then it builds a
   short passage for you to watch.
4. Open the new file it names in xLights, watch it with the music, and reply with plain tweaks:
   "the roofline is too busy", "more motion in the quiet part", "never white on the arches". Each
   tweak is saved as a rule in `SHOW_PLAYBOOK.md` in your show folder, in your words, and used on
   every later song.
5. It never touches your FPP player without your clear OK.

Tips:
- Start with one short song.
- Say **"show me some effects to rate on my mega tree"** (or any prop). It makes short samples,
  opens a page on your computer where you press Play and click love, too fast, never and so on,
  and remembers your answers for every song. On a Mac, open your show folder in xLights at least
  once first, so xLights is allowed to read it.
- When you have a minute, say "let me tell you about my layout" for a fuller prop-by-prop tour.
  It's optional.
- Shorter chats use less of your plan. When a chat gets long, start a new one: your rules are
  saved in the show folder.

## 5. Leave feedback or report a problem

Feedback goes in **Issues** on this page. Anyone can read them; you need a free GitHub account to
write one.

### Make a free GitHub account (once, about 2 minutes)

1. Go to [github.com/signup](https://github.com/signup).
2. Enter your email, a password and a username, and follow the steps. GitHub emails you a code to
   type in.
3. You can skip any questions about teams or plans. The free account is all you need.

### Write an issue

1. Come back to this page while signed in.
2. Click the **Issues** tab near the top of the page.
3. Click the green **New issue** button.
4. Pick **Something went wrong** or **Idea or request**, fill in the boxes, and click **Create**.
5. Screenshots help: drag a picture straight into a text box.

You'll get an email when someone replies.

**Please don't post:** your controllers' IP addresses, passwords or keys, or sequences you bought.
Purchased sequences belong to their vendors. A description or a screenshot is enough. If the
problem is with a check's result, ask your AI for the anonymous show check report
(`show_check.py --report-anon`). It has the scores and counts but no prop names, file paths or audio,
so it's safe to paste.

For general chat ("has anyone tried this with a matrix?"), use the **Discussions** tab instead of
Issues.

No account? Message Rob Shambaugh on Facebook in the xLights Insights group instead.

## 6. Get told about new versions

Signed in to GitHub, click **Watch** at the top of this page, then **Custom**, tick **Releases**, and
click **Apply**. GitHub emails you when a new version comes out. To update, download the new zip
(section 2) and install it the same way (section 3). The Terminal and PowerShell commands replace
the old version. In the Claude app, remove the old skill first, then upload the new zip.

## 7. What it can't do yet

- **Moving heads and other DMX fixtures.** It recognises them, leaves them alone and asks you. It
  doesn't sequence them.
- **Light on usage.** It isn't yet. See the status note at the top.
- **Windows** is untested.

## 8. What's in the folder

| File | What it does |
|---|---|
| `xlights-show-sequencing/SKILL.md` | The step-by-step workflow the AI follows |
| `xlights-show-sequencing/references/` | Deeper guides: interview, effects, xLights traps, singing faces, audio, FPP release |
| `xlights-show-sequencing/scripts/` | Small Python programs: read your layout, analyse the music, build and check sequences, check renders |
| `XLIGHTS_AI_PLAYBOOK.md` | The one-file version for other AI tools |
| `CHANGELOG.md` | What changed in each version |
| `tests/`, `tools/` | For people changing the skill: `python3 tests/run.py` runs the tests (needs numpy); `tools/package.sh` builds the zip; `tools/recipe_check.py` renders every recipe in xLights on a made-up show |

More detail on each file is in [`xlights-show-sequencing/README.md`](xlights-show-sequencing/README.md).

## License

MIT: free to use, change and share. See [LICENSE](LICENSE).
