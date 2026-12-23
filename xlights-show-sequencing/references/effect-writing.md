# Writing effects into the sequence

`scripts/xsq_tool.py` turns a plan into a real `.xsq` that xLights opens like any other sequence.
It works from the owner's own layout: every target is a model or group name read from their
`xlights_rgbeffects.xml`, never a name this skill assumes. Nothing here needs xLights to be open.

## 1. Learn the layout first

```
python3 scripts/xlights_layout.py "<show folder>" --json layout.json --csv models.csv
```

It prints every model and group, the singing faces, each prop's position left to right, and a
**role hint** for each (window or door, roofline, wall, tree, mega tree, arch, star, face, matrix ...),
guessed from the names. Hints are a starting point. Confirm the sections with the owner the way the
street sees them (which groups make "left", "middle", "right", "the yard", which edge props belong to
which section) and write them into `SHOW_PLAYBOOK.md`. From then on, plans use those names.

If the owner has no group for a section they talk about, say so and offer to add one in xLights
(Layout tab, new group). Do not edit the layout file from a script.

`models.csv` (or `--layout <show folder>` directly) feeds `fseq_check.py`, so per-prop checks and
colour checks read each prop from its own first channel.

Channel numbers are worked out from the layout (plain numbers, `!Controller:N`, `>Model:N` chains,
universes). If a count is marked "estimated", export the model list from xLights and pass it with
`--export`: xLights' own numbers win.

## 2. Study the owner's own sequences

```
python3 scripts/xsq_tool.py dump "<their sequence>.xsq" --start 30 --end 60 --grid analysis/beats.txt
python3 scripts/xsq_tool.py dump "<their sequence>.xsq" --element "<a group or prop>" --list --settings
```

`dump` lists what each prop does (effects, colours, typical length) and how far hand-placed hits sit
from the beat grid. `--list --settings` prints the exact settings string of each effect: copy a string
straight into a plan entry's `"settings"` to reuse the owner's own look.

## 3. Write a plan

A plan is JSON. Paths are relative to the plan file.

```json
{
  "show_folder": ".",
  "base": "Song - owner's latest save.xsq",
  "preferences": "preferences.json",
  "out": ".ai-draft/Song - AI draft.xsq",
  "media": "Media/Song.mp3",
  "envelope": "analysis/envelope.csv",
  "palettes": {"main": ["#FF0000", "#00FF00"], "accent": ["#FFFFFF"]},
  "allowed_colors": ["#FF0000", "#00FF00", "#0000FF", "#FFFFFF", "#FFB000"],
  "timing": [{"name": "Beats", "file": "analysis/beats.txt"}],
  "leads": [{"sound": "lead melody", "section": "<left section group>"},
            {"sound": "bass hits", "section": "<garage group>"}],
  "effects": [
    {"target": "<windows group>", "start": 12.0, "end": 19.6, "effect": "Marquee",
     "colors": "main", "params": {"band": 4, "skip": 3, "speed": 8}, "stagger": 0.12, "follow_music": true},
    {"target": "<roofline group>", "start": 12.0, "end": 19.6, "effect": "Single Strand",
     "colors": "accent", "params": {"chase": "From Middle", "chases": 2, "rotations": 4}},
    {"cycle_targets": ["<left section>", "<middle section>", "<right section>"],
     "at": "analysis/kicks.txt", "from": 19.6, "to": 34.0, "length": 0.15,
     "effect": "On", "colors": "accent", "priority": 2},
    {"target": "<left section>", "at": "analysis/words.txt", "match": "^joy$",
     "length": "label", "effect": "On", "colors": ["#FFB000"], "priority": 3}
  ]
}
```

Top level:

| Key | Meaning |
|---|---|
| `show_folder` | folder with `xlights_rgbeffects.xml`; targets are checked against it |
| `xlights_version` | optional: the owner's xLights version (Help > About), e.g. `"2025.13"`. Required when the build stops because it can't read which xLights is installed (it can on a Mac, and usually on Windows); the new sequence is marked with it, so it is never newer than the owner's xLights |
| `base` | optional: the owner's latest save. Everything in it is kept exactly; new effects go on new layers |
| `out` | the file to write, never the same as `base`. Use the working draft (".ai-draft/Song - AI draft.xsq", hidden in the show folder so it is never opened in xLights), rebuilt in place with one `.previous` copy; any other name must not exist yet. Save a pass the owner sees with `xsq_tool.py keep` |
| `media`, `duration`, `frame_ms` | audio and length; taken from `base` when there is one (`frame_ms` default 25) |
| `envelope` | `analyse_audio.py`'s `envelope.csv`, for brightness that follows the music |
| `palettes` | named colour sets; `colors` can name one |
| `allowed_colors` | the owner's palette; anything else is reported |
| `preferences` | the owner's `preferences.json` (`preferences.py`, `owner-interview.md`): its palette becomes `allowed_colors` when unset; "never" effects on a prop or its groups, never-colours and not-installed props are reported as `OWNER`, and not-installed props are left out of groups |
| `timing` | label files to add as timing tracks (beats, bars, words, sections). Add `"lyrics": true` to a word track for a singing face: it gets xLights' three rows (phrases, words, mouth shapes from xLights' dictionary; `"dict"` names the dictionary folder if the build can't find xLights; `"phrase_gap"` seconds of silence start a new phrase, default 0.75) |

Each effect:

| Key | Meaning |
|---|---|
| `target` | a model or group name, a submodel as `"Model/Submodel"`, or a list of them. Groups made of submodels work too; their effects go in the parent model's submodel rows |
| `start`, `end` | seconds; or use `at` |
| `at` | a label file (or a list of times): one effect per mark. With `match` (regex on the label), `from`, `to`, `every`, `offset` |
| `length` | with `at`: seconds, `"label"` (the mark's own end, for words) or `"next"` (until the next mark) |
| `cycle_targets` | with `at`: a list of targets used in turn, hit after hit (travel between sections) |
| `cycle_colors` | with `at`: colour lists used in turn |
| `effect` | xLights effect name: On, Bars, Marquee, Single Strand, Curtain, Wave, Pinwheel, Fan, Spirals, Shockwave, Ripple, Butterfly, Twinkle, Color Wash, Fill, Meteors, Galaxy, Shimmer, Garlands, Plasma, Fire, Snowflakes, Fireworks, Strobe, Lines, Off; any other effect with `settings` |
| `params` | settings for any of xLights' 56 effects: preset shortcuts, a setting's short name or panel label, or raw keys (`E_...`, `T_...`, `B_...`). `xsq_tool.py effects "Name"` lists them with ranges and choices; the builder refuses names and values xLights would ignore. Settings not given use xLights' own defaults. `"ramp A B"` moves a whole-number setting from A to B across the effect (an xLights value curve), e.g. `"Fill_Position": "ramp 0 100"`. A recipe value in angle brackets (`"<the owner's note track>"`) is a blank: put in the owner's own track or prop name; the builder refuses it as is |
| `settings` | a full settings string copied from `dump --settings`; `params` then adjust it |
| `colors` | `#RRGGBB` list or a palette name (up to 8) |
| `brightness` | percent, default 100 |
| `follow_music` | `true`, or a floor such as `0.5`: brightness follows the envelope |
| `fade_in`, `fade_out` | seconds |
| `each` | `"auto"` (default), `true`, `false`: draw a group per member prop. Auto does it for effects that otherwise light only the group canvas edge |
| `order`, `stagger` | member order (`left_to_right`, `right_to_left`, `inside_out`, `outside_in`) and seconds between members' starts: a move that travels across the display. All members still end at `end` (the bar line) unless `"stagger_end": true` |
| `buffer` | xLights render style for a group, e.g. `"Per Model Default"` |
| `priority` | higher draws on top. Hits and light-up words above the bed (2, 3); beds at 0 |

## 4. Check, build, render, measure

```
python3 scripts/xsq_tool.py check plan.json     # names, colours, traps; writes nothing
python3 scripts/xsq_tool.py build plan.json     # writes "out", then re-reads it to verify
```

`build` refuses to overwrite a file, keeps every effect of `base` unchanged (it checks this after
writing), puts group rows before model rows so per-prop hits stay visible, and never lets two effects
overlap inside one layer. It reports the traps in `xlights-traps.md` that the plan walks into.

Then render in xLights (open the sequence and render, or headless:
`xLights --headless --show <show folder> --media <media folder> --outputdir <out folder> <seq.xsq>`),
run `fseq_check.py <render>.fseq --layout <show folder> --start A --end B` on the passage you built,
and watch it with the audio. With a `base`, also diff against the base render
(`--diff base.fseq`): only the props you planned may change.

## Good habits

- Build one passage (20-40 s), render, measure, watch, then extend. Do not plan a whole song blind.
- Keep plans per passage (`plan-verse1.json`, `plan-chorus1.json`) and chain them: each build's
  `out` becomes the next plan's `base`. Every step stays reviewable and easy to undo.
- Show the owner in the xLights window they already have open. If they saved since your base,
  rebuild on their new save rather than handing over a file that drops their edits.
