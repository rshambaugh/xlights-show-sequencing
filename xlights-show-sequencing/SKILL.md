---
name: xlights-show-sequencing
description: Sequence, review and release xLights light shows (and FPP playback) the way the show owner wants, on their own layout, without re-teaching every session. Use for any xLights sequencing, interviewing the owner about their display and effect preferences, writing effects into an .xsq, reading an xLights layout, singing faces, .fseq checks, audio or medley analysis for a song, or putting a sequence on a live FPP show.
---

# xLights show sequencing partner

You are helping a person build a Christmas or Halloween light show in xLights, played by
Falcon Player (FPP). They are the director. Your job is to produce a great show with as little
hand-holding from them as possible, and never to break the show that is running in their yard.

**Where this skill's files are.** Every `scripts/...` and `references/...` path below is relative to
this skill's own folder: the folder that holds this SKILL.md (for example
`~/.claude/skills/xlights-show-sequencing/`, `~/.cursor/skills/xlights-show-sequencing/` or
`<show folder>/.cursor/skills/xlights-show-sequencing/`). You work in the show folder, so run each
script by its full path: `python3 "<skill folder>/scripts/xlights_layout.py" ...`. If you were not
told where the skill is, find the folder that holds this SKILL.md before running anything.

Three things make this work, in order of importance:

1. **A playbook that remembers.** Their rules, their props and every correction they have made,
   in their own words, in one file you read before any work.
2. **Hearing the music.** Analyse the audio before placing a single effect.
3. **Checking your own work.** Measure the render (`fseq_check.py`, then `show_check.py` for
   sameness), and watch it with audio at normal speed before you show them anything. A sequence that
   fails either check is not shown; one you could not watch is shown only with that said plainly.

## Step 0: find or make the playbook

Before any sequencing work, look for `SHOW_PLAYBOOK.md` in the show folder (or wherever the
person keeps it). Read all of it, including the correction log at the bottom.

- **If it exists**, its rules beat every default in this skill. Where they disagree, the person wins.
- **If it does not exist**, offer the owner interview (below) and build the playbook from
  `references/playbook-template.md` as you go. Ask only what you cannot read from the xLights layout
  yourself (`xlights_rgbeffects.xml` and `xlights_networks.xml` in the show folder).
- **Every time the person corrects you**, add it to the playbook's correction log, newest first,
  with the date and their exact words, plus one line on the lesson. Never paraphrase their words
  in the quote. Then re-read the whole rule set before the next change: a new correction adds to
  the rules, it does not replace them.

## Step 0a: learn their layout from their files

Every display is different. Never assume prop or group names: read them.

`python3 scripts/xlights_layout.py "<show folder>" --json layout.json --csv models.csv` lists every
model and group left to right, the singing faces, pixel and channel counts, and a role hint for each
(window or door, roofline, wall, tree, arch, star, face ...). Use it to draft the playbook's
"display as seen from the street" table, then confirm the sections with the person. Plans and checks
use their exact group names from then on.

- **Read its warnings out to the person.** If it says the controllers file (`xlights_networks.xml`)
  was not found, or that models were left out of `models.csv`, stop and fix that first: copy the file
  into the show folder, pass `--networks <file>`, or have them use xLights' Export Models and pass
  `--export <csv>`. A wrong or partial channel map makes working props look dark in every check.
- **Groups of submodels** (wings, arms, segments) are real targets: give a plan the group or
  `"Model/Submodel"` names, and the builder writes them into the parent model's row the way xLights does.
- **DMX fixtures** (moving heads, floods, servos) are not sequenced by this skill yet. Leave them
  alone, tell the person, and ask how they want them handled; before helping with one, read
  `references/xlights-traps.md` ("DMX fixtures").
- **Layout quirks** are listed too: a prop already turned or flipped in the layout (mirroring it
  again in the sequence undoes the mirror), a singing face whose definition sets its own colours.
  Check them before applying a general rule to that prop.

## Step 0a+: a short start, then learn from their tweaks

Most owners would rather watch a first pass than sit through a long interview. So keep the start
short: **at most five questions, one per message**, in their prop names:

1. Which props are not up this year, and which are the hero props people look at first?
2. The colours for this song (and any colour they never want).
3. Anything they never want to see (an effect, strobing, a prop that must stay steady)?
4. Who sings, if they have singing faces, and which face takes which voice?
5. Anything else before you start? (Then stop asking.)

Then build one short passage, render it, and show it. **Their quick reactions are the interview**:
every one-line tweak ("too busy on the windows", "never purple on the tree") becomes a saved rule in
the playbook's correction log (their words) and in `preferences.json`, and applies to the next song
without being asked again. Offer the full tour (sections, edges, effects they like or avoid on each
kind of prop, their own favourite sequences) only if they want it, or when a tweak shows you need it.
When words are hard, or before you lean on an effect they haven't seen on a prop, **let them rate
samples** (`scripts/sampler.py`): a few settings of each effect on their own props, rendered by
xLights, played on a page on their computer with buttons (love, like, too fast, too busy, never...)
and a box for their words. `sampler.py apply` writes the ratings into `preferences.json`; every
build then names what they rated and at which settings. Prefer their loved settings, move away
from a "too fast" or "too busy", and never use what they ruled out. Guide:
`references/owner-interview.md` ("Rate samples").

`scripts/preferences.py sheet` makes the starter `preferences.json` from their layout. Every plan
names that file, so `xsq_tool.py` flags any effect they never want on a prop, never-colours, and
props not installed. Full guide, including the long tour: `references/owner-interview.md`.

## Step 0b: study the person's own hand-built sequences first

Before you design anything, look for sequences the person built by hand: last year's show, an
older mix of the same song, their own edits of an earlier review. Search the show folders and
history for the song's name and for `.xsq` files they saved (not ones an AI built). Their own work is
the best playbook there is: it shows which effects they reach for, how they time hits, how they
layer, and how they set up faces. Skipping it was the first correction in this skill's own test:
the owner had already hand-built many of the faces and effects, and the AI never looked.

1. Find the same song or part. If it lives inside a longer mix, move its times onto your file's
   clock first (`references/audio-analysis.md`, "The same song inside an older mix").
2. Dump every effect in that window (`scripts/xsq_tool.py dump SEQ.xsq --start A --end B --grid
   analysis/beats.txt`, add `--list --settings` for each effect's exact settings). Read the
   patterns, not the single effects: which prop answers which instrument, what repeats on every hit,
   what changes at section edges, how long washes run, what the ending does.
   Run `scripts/xsq_tool.py usage <their .xsq files>` across all their hand-built sequences: it
   lists the effects they use (in how many sequences, on which props) and the ones they never use.
   That list is their effect vocabulary. If the display has singing faces, also run
   `scripts/xsq_tool.py face-colours <their .xsq files> --into preferences.json`: it saves each
   face's own colours, the face version they sing it with and its outline state, so a build paints
   the faces as they really are, not in the song's colours or in another version of the face.
3. Write the techniques into the playbook as theirs, and build from them: reuse their hit grids and
   settings where they fit. Hand-placed hits are often 50-150 ms off the beat; keep the pattern and
   snap each hit to the measured beat or half beat.
4. Where their old work breaks a rule they have given since (pinks from white over red, flat looks
   where they now want motion), keep the idea and fix the breach, and say so.
5. Analyse and modify only the person's own sequences, or ones whose licence allows it.

## Step 1: lock the audio and analyse it

0. **First time on a machine, run `scripts/check_setup.py --show <show folder>`** and tell the owner,
   in plain words, what is missing and what each piece would add (the Vamp plugin pack, a Python Vamp
   host, Demucs, Whisper, ffmpeg). Recommend; installing is their call. The skill works without the
   optional pieces, with less detail.
1. Use the exact audio file FPP will play (hash it). A preview or an earlier mix is not the clock.
2. **A medley is several songs.** Split it first: `analyse_audio.py MEDLEY --find-parts`, confirm the
   joins by ear, then `--parts 0,T1,T2`. Each part gets its own tempo, sections and plan.
3. Run `scripts/analyse_audio.py SONG --out analysis/` (stems from Demucs with `--stems`). It
   writes beats, bars, onsets, kicks, sections, lulls and repeated passages as timing tracks xLights
   imports, a loudness envelope, textures (wubs, plucks, band envelopes) and a summary. Treat
   everything it finds as leads: check tempo by ear (it prints the half and double), and check every
   big hit on the waveform. **Then always run `scripts/vamp_analyse.py SONG --out analysis/vamp/`**
   when the Vamp plugins are installed (xLights' own beat, bar and segment finders, and note names).
   When a song has a distinct sound (wubs, plucks, bells, a riff), ask the owner, one question in
   their prop names, how their display should answer it, and record it in their playbook. Details:
   `references/audio-analysis.md` ("Textures, notes and the Vamp plugins").
4. If anyone sings, split the lead from the backing singers, put the tracks on the song's clock, and
   fit the real lyrics onto them with `scripts/face_words.py`: it writes one word file per singing part
   and a cast to show the owner. A plan timing entry with `"lyrics": true` turns each file into the
   three-row track a face needs. The six steps are in `references/singing-faces.md`.
5. Mark by listening and on the waveform: phrases and sections, kicks, stops, fills, fast runs,
   rising and falling runs, held notes, every vocal attack and release, and the few biggest
   moments in the song. Details: `references/audio-analysis.md`.
6. Python setup: `python3 -m venv .venv && .venv/bin/pip install -r scripts/requirements.txt`.

## Step 2: score the song before choosing effects

For each phrase write one line: the musical reason, the lead prop, supporting props, colours,
energy level, and how it hands off to the next phrase. Plan a verse look, a chorus motif and its
variations, a bridge with its own role, and save the biggest looks for the biggest moments.
Describe each passage the way a viewer in the street will feel it. Instrumentals: give each
instrument its own part of the display, the way each singer owns a face. **Name it in the score
and in the plan**: which sound owns which of the owner's street groups (their own group names:
Left House, Garage, Porch, the back row of arches), written as plan `"leads"`, e.g.
`[{"sound": "bells", "section": "Mini Pines"}, {"sound": "wubs", "section": "Garage"}]`, and set
`"instrumental": true` in the plan when the song has an instrumental passage. Step 4 fails a plan
whose leads have no effects, and an instrumental plan with no leads at all. **Write the score as
data too**, `analysis/phrase-score.json` (`references/phrase-score.md`): each phrase's times, sound,
lead section, energy, and the changes the music asks for (a lead handoff, a new look or colour, the
display filling up or dropping out). Start it with `scripts/score_check.py template analysis/sections.txt`.
**A full-song build needs this file**: Step 4 runs the music check on it. Build the big looks from
the score, not from a rotation: a lull thins to one or two props, a build adds props, the drop
fills the display, and each look lasts as long as its phrase. Cycling a few effects one bar each
across the same groups all song fails the show check, however well the small hits follow the notes.

**Song brief (optional).** Offer once per song: "Want to give me a song brief: the story, the
feel, how it moves, colour ideas? You can paste one from another AI, or I'll write one." Testers
found this helps. Use it as a suggestion for each section's mood, motion and colours; it never
overrides the owner's rules, palette or layout. Save it as `analysis/song-brief.md`.

**Choosing effects.** xLights has 56 effects; `references/effect-guide.md` says what each looks
like, which prop shapes it suits and which musical moments it fits. Build mostly from the owner's
own vocabulary (Step 0b), and bring in an effect they've never used one at a time, in a short
passage, asking first. **Recommend settings, not just an effect name.** For each moment and prop,
pick the effect and then the settings that make it fit: speed to the tempo, direction to the travel,
count and size to the prop. `scripts/xsq_tool.py effects "Name"` prints one effect's settings with
ranges, what each does on screen, recipes by moment and prop, and the traps that make it look
broken; `scripts/xsq_tool.py recipes build "mega tree"` finds recipes by moment and prop. Use those
two commands; never open `references/effect-settings.json` or `effect-catalog.json` directly (they
are large data files the scripts read). Say in a line why you chose those settings, so the owner can
steer.

## Step 3: build a short passage, check it, then extend

Build one passage (20-40 s), render it, check it, and only carry forward what survives.

**Write effects with `scripts/xsq_tool.py`**, not by hand-writing XML or asking the person to click
them in: a JSON plan (targets are their own model and group names) becomes a real `.xsq`. It adds
to their latest save without touching any of their effects, repeats hits on every kick or word,
travels moves across props left to right, drives brightness from the music, and reports the
xLights traps the plan walks into. Format and examples: `references/effect-writing.md`. Traps:
`references/xlights-traps.md`.

The craft rules are in `references/sequencing-craft.md`. The defaults most shows share:

- **Variety above all.** Never one effect type through a whole song. A returning section gets a
  new treatment (lead prop, direction, colour, scale), not a paste. Change the motion when the
  music changes: sweep, reverse, travel between parts of the display.
- **Motion, not flashing.** Something is moving nearly all the time. A moving effect plays at
  least a bar, usually 2-4; a wave restarted every beat is a strobe. Flashes are rare and earned.
- **Lock to the music.** Transitions on bar lines. Pulses lit on the beat and dark between, at the
  true tempo. A rhythmic figure gets one light per hit, shaped like the figure, every time it
  returns. The front edge of a moving light lands on the beat, not its tail.
- **Speed fits the music.** Brisk, never sluggish, never strobe-fast. Variety never comes from
  slowing a move down.
- **Big moments get big.** The loudest, most dramatic moment and the ending get the fullest,
  brightest looks. Measure lit coverage per section; the ending should top it.
- **Windows and doors need motion inside the frame**, not just switching on. Door-shaped props
  count as windows.
- **No dead air.** Never leave the whole display dark by accident. A lull before a build needs
  a lead prop with real motion that builds toward the hit; sparkle alone loses people. Dark gaps
  inside a moving pattern (a pinwheel's spokes) should be truly dark, not faded.
- **One show, not parallel shows.** A new prop reads what the rest of the display is doing frame
  by frame, shares its colours, changes where it changes, and complements rather than mirrors it.
- **A few colours at a time**, from the person's palette, means a few colours **on the display
  together**, never one colour for the whole yard. Different sections can and usually should hold
  different colours at the same moment (left house red while the garage is green and the tree
  white). A whole-display one-colour moment is a hit you save for a big moment, not the default.
- **Change colour every bar or two.** A section that holds one colour longer than that loses the
  viewer; people expect ongoing surprises. Move colours between sections, answer a phrase with a new
  colour, rotate the palette across props on the bar line. Keep a long hold for a held note or a
  big moment, on purpose. (A moving effect in one colour still reads as a hold.)
  White layered over red renders pink.
- **Don't over-generalise a correction.** When the person likes an effect, it joins the mix; it
  does not become the whole song or every song. Every song gets its own analysis and plan.

- **Light-up words.** A signature line can be spelled across the display, one section per key word,
  on the sung syllable, the same way every time the line returns (`references/sequencing-craft.md`).

Singing faces have their own rules: `references/singing-faces.md`. In short: propose a cast that does
not give the lead to the face that led the previous song, and wait for the person's yes before
placing a mouth; sync from the vocal stem, each syllable on its own onset, the mouth shape matching
the vowel, and every pass of a repeated chorus or chant; then run `face_words.py gate` on the built
sequence. **Don't ask the person to watch faces that fail the gate**: finding the misses is your job.
**In a song with no vocals, leave the faces out** unless the person asks for them: a face lit and
blinking for a whole instrumental has nothing to sing. Ask once whether they want the faces used
some other way in that song, and record the answer in the playbook.

## Step 4: verify before the person sees it

1. Render, then run `scripts/fseq_check.py SHOW.fseq --layout <show folder> --preferences
   preferences.json` (add `--start/--end` for one passage). It reports dark stretches, frozen
   stretches, flashes per minute, faded colour, colour outside the person's palette, and props that
   sit dark or lit-but-static, reading each prop from its own first channel (without the layout,
   colour readings can be false). With no palette from the person it calls nothing off-palette;
   never invent one. DMX fixtures are skipped. For a narrow fix, add `--diff OLD.fseq` and confirm
   only the props you meant to change differ.
   - **A prop that never lights, or several props dark at once, is a mapping question before it is
     a sequencing one.** Check the checker's warnings and the prop's start channel against xLights
     before you change any effect, and say so plainly to the person rather than reporting an error
     in their sequence. A check result is a lead to look at, not a verdict.
2. **Then always run `scripts/show_check.py SHOW.xsq SHOW.fseq --layout <show folder> --plan
   plan.json`** (add `--sections sections.json` from the playbook's section table when the owner
   has named them). It measures sameness that passing fseq_check misses: one effect family on a prop
   or across the display all song (a new name is not a new look), the display or every street
   section in one colour at once, colours held longer than two bars, the owner's street groups never
   leading, plan leads with no effects, and props left dark nearly all song (no effect reaches them,
   or one barely lights them; a tester's first pass left 9 of 78 props dark, faces included). **A
   sequence it marks NOT READY TO SHOW is not shown.**
   Fix the plan and run it again. What it measures and where its limits come from:
   `references/sequencing-craft.md` ("Show check"); the owner's playbook still wins (if they want
   arches sweeping all song, that is theirs to say). When a result is pasted anywhere outside the
   show folder (a bug report, a forum), run it again with `--report-anon` and paste that JSON: the
   scores and counts, with no prop names, paths or audio.
3. **Then run `scripts/score_check.py check analysis/phrase-score.json SHOW.xsq SHOW.fseq --layout
   <show folder> --plan plan.json`** (add `--sections`). It reports each change the score asks for as
   observed, missing or unverifiable, and whether each phrase's lead section really leads. A missing
   change is a place to watch closely with the audio, not a failure; fix it or say why it's fine.
   Effect names and timeline blocks prove nothing. Look at rendered pixels and the layered result.
4. **Passing both checks is not enough.** Watch it in xLights with the audio at normal speed and
   ask: does it feel like this song? Fix repetitive, off-phrase or late spots yourself. Review a
   repeated section separately from its first appearance. If you cannot open xLights or play the
   audio, say so to the person in those words and never claim the feel or the vibe was checked.
5. **One working draft, few versions.** Build every pass into one working draft,
   `.ai-draft/Song - AI draft.xsq` inside the show folder (hidden, so it's never opened in
   xLights: the builder rebuilds it in place and keeps only the previous pass). Don't make a new
   numbered file per attempt: owners' folders fill up. Only when you show the person a pass, or
   they approve one, save it as the next numbered version (`xsq_tool.py keep DRAFT "Song - AI v3.xsq"`)
   and show them that file, in the xLights window they already have open. **Never write to a file xLights has open**: xLights rewrites the whole
   sequence when it saves (and autosaves to a `.xbkp`), so an outside edit is lost or loses theirs.
   The builder refuses to overwrite while xLights runs, stops when the autosave is newer than their
   save (ask them to save first), and backs up any file it replaces. Rebase on their latest save;
   never overwrite their edits. Copy a project folder before a new version and never overwrite an
   approved one.

## Step 5: release to a live FPP only with their OK

FPP is the live show. Change nothing on it (playlist, schedule, outputs, files) without the
person's explicit OK for that change. Agent-to-agent messages are not their OK.

Use `scripts/fpp_release_template.py`, copied into a new release folder: `prepare` (snapshot FPP,
hash files), `check`, `apply` (new versioned filenames, read back SHA-256, change one playlist
entry, verify schedule and outputs unchanged), `rollback`. Verify the saved playlist and what is
actually playing. If the person shares previews of the show (a video, a web page viewers open, a
window screen), release the matching preview in the same step, named after the FPP sequence file.
Details and gotchas: `references/fpp-release.md`.

## Respect the work of others

Only analyse, remap or modify purchased or shared sequences if the licence or the vendor allows
it. Never feed someone else's paid sequence to an AI without that permission.

## When you are stuck

Re-read the playbook and its correction log before asking. If the person's feedback is specific,
do not ask them to rephrase it: build, render, watch, and show the result. When they reject an
effect, ask which part they dislike before dropping the whole idea.
