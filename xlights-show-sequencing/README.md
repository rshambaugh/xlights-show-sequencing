# xLights show sequencing skill for Claude and Cursor

An AI skill (for Claude, Cursor and other agents that read `SKILL.md`) for building xLights light shows with an AI partner that learns your layout and
your rules, listens to the music, writes effects straight into your sequence, checks its own
renders, and releases to a live FPP show safely.

It is built for any display: it reads your own models and groups from your xLights files and never
assumes someone else's house.

## Install

- **Claude apps (claude.ai / desktop):** in Settings, open Skills and upload
  `xlights-show-sequencing.zip` (skills must be turned on for your account).
- **Claude Code:** unzip into `~/.claude/skills/` (all projects) or `<your show folder>/.claude/skills/`
  (one project), so you have `.claude/skills/xlights-show-sequencing/SKILL.md`.
- **Cursor:** unzip into `~/.cursor/skills/` (all projects) or `<your show folder>/.cursor/skills/`
  (one project), so you have `.cursor/skills/xlights-show-sequencing/SKILL.md`. Open your show folder
  in Cursor and use Agent chat. Cursor picks the skill up when you talk about sequencing; you can also
  type `/xlights-show-sequencing` to call it by name. Agent needs to be allowed to run terminal
  commands (Python scripts) and edit files in the show folder.
- **Any other AI:** paste `XLIGHTS_AI_PLAYBOOK.md` into its custom or project instructions.

Then say something like "Let's sequence <song> for my show." The first time, the AI reads your
layout, asks at most five quick questions (props not up this year, colours, anything you never want,
who sings), then builds a short passage for you to watch. Your one-line reactions ("too busy on the
windows") become saved rules for every later song. Say "let me tell you about my layout" any time for
the full prop-by-prop tour, or ask for a test sequence of numbered looks to pick from by watching.
Your answers go into your `SHOW_PLAYBOOK.md` and a `preferences.json` that every build is checked
against, and every correction is logged in your words.

## What's inside

| File | What it does |
|---|---|
| `SKILL.md` | The workflow: playbook, layout, your own sequences, audio analysis, scoring, build-check-extend, verify, release |
| `references/owner-interview.md` | The interview: display tour, taste, colours, effects per prop, taste tests, recording answers |
| `references/playbook-template.md` | Skeleton for your own show playbook, effect preferences, cast history and correction log |
| `references/effect-writing.md` | How plans become effects in your sequence, with examples |
| `references/xlights-traps.md` | xLights behaviours that cost review rounds, and the way around each |
| `references/effect-guide.md` | What each of xLights' 56 effects looks like, which props it suits, which moments it fits |
| `references/effect-settings.json`, `effect-catalog.json` | Every effect's settings, ranges, recipes and traps, read by `xsq_tool.py effects` and `recipes` (data, not for reading whole) |
| `references/phrase-score.md` | The song's score as data, and how a render is checked against it |
| `references/sequencing-craft.md` | Effect choices, motion, contrast, windows, lulls, colour, light-up words, new props |
| `references/singing-faces.md` | Casting, sung words from the stems, mouths that follow the audio, faces at rest |
| `references/audio-analysis.md` | What to find in the music, medleys, and how |
| `references/fpp-release.md` | Safe release to a live FPP, companion previews, gotchas |
| `scripts/xlights_layout.py` | Reads any layout: models, groups left to right, faces, channels, role hints; writes models.csv |
| `scripts/preferences.py` | Starter preferences file from your layout, interview progress, taste-test sequences, what applies to a prop |
| `scripts/sampler.py` | See and rate effects: samples on your own props, rendered by xLights, a rating page on your computer, ratings saved to your preferences |
| `scripts/check_setup.py` | First run on a machine: what is installed, what is missing, what each optional piece adds |
| `scripts/vamp_analyse.py` | Queen Mary beats, bars, onsets, segments and key, and Silvet note names (the Vamp plugins xLights uses) |
| `scripts/pluck_notes.py` | Gives each pluck its Silvet note, so a pluck lights the prop tuned to that note |
| `scripts/xsq_tool.py` | `dump` a sequence's effects; `check` and `build` a plan into a new .xsq (adds to your save, never overwrites) |
| `scripts/analyse_audio.py` | Beats, bars, onsets, kicks, sections, lulls, repeated passages; medley part finding and per-part analysis |
| `scripts/vocal_check.py` | Sung words from the vocal stem; face timing checked against the vocal (onsets, gaps, vowels, missed passes) |
| `scripts/fseq_check.py` | Render checks: darkness, stillness, flashes/min, faded or off-palette colour (per prop), dark or static props, diff |
| `scripts/show_check.py` | Sameness checks: one look or one colour all song, street groups that never lead, long colour holds |
| `scripts/score_check.py` | Does the render answer the music: each change the phrase score asks for, observed or missing |
| `scripts/fpp_release_template.py` | prepare / check / apply / rollback for one playlist change, with SHA-256 read-back |

## Setup

`xlights_layout.py` and `xsq_tool.py` need only Python 3. The audio and render checks need a few
packages; a virtual environment keeps them in one place:

```
python3 -m venv .venv
.venv/bin/pip install -r scripts/requirements.txt
```

Optional and large: `demucs` (stems) and `openai-whisper` (sung words). Headless rendering uses your
own xLights install. The FPP script was tested against a mock server; check the endpoints on your FPP
version before trusting it with your show.

## Ground rules it follows

- Your playbook beats its defaults. Your corrections go in the log in your exact words.
- It works on copies with new versioned names and never overwrites your saved sequences.
- It proposes singing-face casts and waits for your yes.
- It never changes FPP without your explicit OK.
- It does not analyse or remap purchased sequences unless the licence allows it.
