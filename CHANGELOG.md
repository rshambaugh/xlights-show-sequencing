# Changes

## 0.8.2 (2026-12-21): no faces in songs without vocals

**Changed**
- **Singing faces stay out of instrumental songs** unless you ask for them. Before, an AI could
  leave the faces lit and blinking through a whole song with no vocals, which gives the faces nothing
  to sing. Now it asks you once whether you want the faces used some other way in that song, and
  records your answer in your playbook.

## 0.8.1 (2026-12-21): catch a show that never builds

A sequence can change its effect every bar, in several colours, and still look like the same thing
over and over. That happens when the whole display stays equally full all song, and every effect
is cut to the bar line instead of to the music. The checks passed sequences like that. Now they
catch them.

**New**
- **Show check: a display that never thins out or fills up fails.** In most shows the amount of
  the display that's lit swings a lot between the quiet passages and the big moments. The check
  fails a show where that amount barely moves all song and no bar ever goes quiet. Fix it by letting
  lulls thin out to one or two props, and keeping the whole display for the biggest moments.
- **Show check: effects cut to the bar grid fail.** When most effects last exactly one bar, the
  show ticks like a clock whatever the music does. The limit is 40% of effects. Shape effects to
  the phrase instead: long looks that build, short hits on the accents, and changes where the
  music changes.
- **Music check: quiet versus loud.** The phrase score's energy levels are now low, medium, high
  and peak. The check compares how much of the display is lit in each level's phrases. The loudest
  phrases should light at least 15 points more of the display than the quiet ones.
- **The phrase score is required for a full-song build.** The big looks come from the score, not
  from a rotation of a few effects across the same groups.

**Fixed**
- The music check crashed when the score's `sections_file` pointed at the song's
  `analysis/sections.txt`. It now explains that the field is for the display sections file
  (which groups make up each part of the display), or `null`.

**Where the limits came from:** three AI-built versions of one song that the owner rejected,
measured against two shows the same owner liked. The numbers are in
`references/sequencing-craft.md`. They come from one display, so treat a failure as a strong
prompt to look. Your own preferences beat any limit.

## 0.8.0 (2026-12-21): does the show answer the music?

**New**
- **The phrase score.** The AI now writes down what the music asks for at each moment
  (`analysis/phrase-score.json`): which part of the display leads each phrase, and where the look,
  the colour or the amount of light should change. `scripts/score_check.py` then checks the
  rendered show and reports each one as seen, missing or can't-tell, with what it measured. A
  missing change is a place to watch with the audio, not a failure. See
  `references/phrase-score.md`.
- **Every recipe was rendered in xLights.** All 171 recipes in the settings guide were rendered on
  a made-up show (`tools/recipe_check.py`, for people changing the skill): 148 light up and move,
  3 hold still on purpose, 20 need a picture, video or file of yours and were skipped, and none
  are dark. That run found and fixed these:
  - Fan, Galaxy and Shockwave lost their "Scale to Buffer" setting because new sequences were
    marked with an old xLights version. New sequences now take your layout's version, never newer
    than the xLights on your computer. Where it can't tell which xLights you have, it stops and asks you for
    your version.
  - Guitar, Piano and Text recipes now say which timing track they need, and the builder stops if
    a recipe's blank (like `<the owner's note track>`) wasn't filled in.
  - Settings can ramp across an effect (`"ramp 0 100"`), which two Fill recipes needed.
  - Text lyrics need a lyric track made by xLights' lyric import. That's now a listed trap.
  - The false "one row" warning on sideways Bars and Fill is gone.
- **Anonymous check report.** `show_check.py --report-anon` prints the scores and counts with no
  prop names, file paths or audio, so it's safe to paste into an issue.
- **Tests.** `python3 tests/run.py` runs 37 tests on five made-up layouts, including a privacy
  check of the whole repo.

**Changed**
- The download is smaller (211 KB, was 267 KB). The long settings guide moved out of the skill to
  `docs/effect-settings.md`. The AI reads effect settings with `xsq_tool.py effects "Name"`.
- SKILL.md is shorter. DMX, older mixes and the Vamp plugins moved into the reference guides.

**Fixed**
- The sampler's pixel view read 2026 layouts as one long line. It now reads xLights 2026's
  attribute names (strings, nodes, strands, direction).

## 0.7.2 (2026-12-21)

**Fixed**
- The sampler's `--video` option works. It was tested on a real show with xLights closed: it
  starts xLights in the background, saves xLights' own house-preview video of the samples (about
  7 seconds for 21 seconds of samples), and closes xLights again. It had failed with "Sequence
  not found" on show folders whose names have spaces.
- The rating page plays the house video beside a close-up of the prop's pixels, together. The
  house video is small (xLights records its preview pane at the size the background window
  opens), so the close-up is where the detail is.
- When xLights refuses a step, the sampler now says xLights' own reason.

## 0.7.1 (2026-12-21)

**Fixed** (from a review of 0.7.0)
- A sample round's name must be a plain folder name, so the sampler can't write or replace files
  outside the hidden samples folder.
- The rating page answers video jump requests correctly, including bad and past-the-end ones.
- The pixel view lays out matrices and trees the way xLights does: horizontal matrices on their
  side, and strings split into several strands.

## 0.7.0 (2026-12-21): see and rate effects

**New**
- `scripts/sampler.py`: the owner sees and rates effects before the AI uses them. It makes short
  samples of a few effects on the owner's own props, each in up to three versions (xLights' own
  starting settings, then the recipes from the settings guide that fit the prop). xLights renders
  them with no window, so the xLights you have open isn't touched. A page on your computer plays
  each one. Click any words that fit (love, like, too fast, too slow, too busy, too plain, too
  dark, not on this prop, never on this prop, never anywhere) and add your own. Each click saves
  at once.
- `sampler.py apply` writes the ratings into `preferences.json`, with a backup first. Every build
  after that names what you rated and at which settings, so the AI keeps what you loved, moves
  away from "too fast" or "too busy", and flags anything you ruled out (on one prop, or anywhere).
- The page draws each prop's pixels straight from the render; custom models keep their real
  shape. With `--video`, when xLights is closed, the sampler also asks xLights for its own
  house-preview video (not yet tested on a real show; the pixel view is).
- Renders are cached, and samples live in the show folder's hidden `.ai-draft/samples/` folder.

**Fixed**
- The working draft now lives in the hidden `.ai-draft` folder. A draft anywhere else is never
  rebuilt while xLights is open, since nothing can prove xLights doesn't have it open.

## 0.6.1 (2026-12-21): fewer files, and show check fixes from a second review

**Changed**
- Show folders no longer fill up with a file per attempt. The AI builds every pass into one working
  draft ("Song - AI draft.xsq"), kept with just the previous pass, and saves a numbered version
  (`xsq_tool.py keep`) only when it shows you one or you approve one. Numbered versions are never
  overwritten. Extra versions already in your folders are left alone.

**Fixed**
- Colours switching quickly (red, blue, red, blue) no longer count as one long hold. Only a short
  blip inside one colour is ignored.
- Bars counts as the look it makes: a chase when it scrolls, a burst when it expands from a centre,
  a texture when set to Custom (static stripes).
- Better guess at the owner's street groups: a group covering most of the display (All Lights, Whole
  House) is never counted as one section, and other groups are kept unless separate parts really
  cover them.
- Street groups now fail only when they never carry an effect; a low share is a note to ask the
  owner. The limit had been fitted too closely to one show.
- An instrumental plan (`"instrumental": true`) with no leads now fails, as the skill said it would.
- A Faces mouth shape copied from another effect is dropped when the plan points the face at a
  timing track, so the face sings.
- Faces' Transparent Black checkbox and level can both be set: `CHECKBOX_Faces_TransparentBlack`
  and `TEXTCTRL_Faces_TransparentBlack`.
- The show check's limits are now described as prompts from one house, not hard truth.

## 0.6.0 (2026-12-21): what every effect setting does

**New**
- `references/effect-settings.md`: for all 56 xLights effects, what it looks like from the street,
  what each of its settings changes on screen (low vs high, when to change it), starting settings
  for common moments and props, and traps (settings that do nothing, labels that say one thing and
  do another, combinations that look broken). Read from the xLights render code; anything the code
  didn't settle is marked (unverified).
- The skill now recommends settings, not just an effect, and says why in a line.
- `xsq_tool.py effects "Name"` now also prints what each setting does, the recipes and the traps.
  `xsq_tool.py recipes build "mega tree"` finds starting settings by moment and prop.

**Fixed**
- Effects built without a preset now get every setting xLights gives a new effect. Before, missing
  settings fell back to xLights' internal values, which often differ: a Shockwave ring never grew,
  a Wave was a flat line, a Morph ran from 0 to 0, a Twinkle used the old render method.
- The catalog's defaults now come from what xLights sets on a new effect, not only from the panel
  (Twinkle, Pinwheel, Shape, Fan, VU Meter and others).
- Kaleidoscope no longer offers "Hexagon": it's switched off in xLights and draws nothing.
- Singing faces never get a fixed mouth shape by default (it would make xLights ignore the lyric
  timing track).

## 0.5.1 (2026-12-21): colour changes every bar or two

- The show check now measures how long each part of the display keeps one colour, in bars (from
  the sequence's Bars or Beats timing track). It fails a sequence whose sections hold one colour
  longer than two bars for most of the time they're lit. People expect ongoing surprises; a long
  hold is for a held note or a big moment, on purpose.
- The skill's colour rules say the same: change a section's colour every bar or two.

## 0.5.0 (2026-12-21): a show check for sameness

A full-song test sequence passed every pixel check and still repeated the same few effects, held
one colour on the whole display, and never used the house's own section groups.
The rules already said variety and a few colours; nothing checked them. Now something does.

**New**
- `scripts/show_check.py SHOW.xsq SHOW.fseq --layout SHOW_FOLDER --plan plan.json` runs after
  `fseq_check.py`, every time, before you see a sequence. It fails a sequence that keeps props on
  one kind of look all song (it counts looks, not names: Marquee and Single Strand are both chases),
  lets one family fill the display, paints the whole display one colour most of the time, shows
  every street section the same colour at once, or never lets your street groups (left house,
  garage, porch) lead. Add `--sections` with your own section groups from your playbook.
- Instrumentals: the plan now names which sound owns which of your street groups (`"leads"`), and
  the check fails a lead with no effects or an instrumental with none named.

**Changed**
- "A few colours at a time" now says what it means: a few colours on the display together, never
  one colour for the whole yard. Sections can hold different colours at the same moment.
- Passing the checks isn't enough: the skill must watch the render with the music at normal speed,
  and if it can't, it has to tell you so and never claim the feel was checked.

## 0.4.0 (2026-12-21): every xLights effect

**New**
- The skill now knows all 56 xLights effects, not just the 26 it had shortcuts for. Every setting
  each effect saves (651 in all) was read from the xLights source, with its range and choices.
  `xsq_tool.py effects` lists them; `xsq_tool.py effects "Galaxy"` shows one effect's settings.
- A plan can use any effect and name a setting in plain words ("speed", "Flame Agility") as well
  as by its xLights key. The builder refuses misspelt settings, choices xLights doesn't have and
  values out of range, and suggests the right name, instead of writing something xLights would
  quietly ignore.
- `references/effect-guide.md`: what each effect looks like, which prop shapes it suits and which
  musical moments it often fits. It's a starting map; your own rules always win.
- `xsq_tool.py usage`: which effects your own sequences use, how often and on which props, and
  which you've never used. The skill builds mostly from your vocabulary and brings in a new
  effect one at a time, asking first.
- Optional song brief: paste a description of the song's story, feel, movement and colours (from
  another AI or your own notes), or ask for one. It's used as a suggestion, never a rule. Thanks
  to the tester who suggested it.

**Fixed**
- Fill effects carried a setting that belongs to Wave, which xLights ignored. Ripple's default
  draw style is now a name xLights recognises (same look as before).

## 0.3.0 (2026-12-21): first tester feedback

Thanks to the first tester, who has sequenced with AI for two years, for two detailed rounds of
feedback.

**Fixed**
- Start channels written as `#IP:universe:channel` now match the controller too, not just the
  universe. Shows that reuse universe numbers on several controllers were mapped wrong.
- A missing `xlights_networks.xml` (controllers file) now gives a clear warning instead of quietly
  leaving models out. `models.csv` reports any model it couldn't place.
- Groups made only of submodels (wings, arms) now have members. Effects on submodels are written
  the way xLights saves them, inside the parent model's row.
- Wrong setting names that xLights silently ignored: Single Strand's Chase/Skips/FX tab, Lines
  speed, Wave count (now in xLights' own units) and the retired 3D-fade checkbox. All 153 setting
  names the builder writes were checked against the xLights source.
- The render check no longer assumes Christmas colours. It uses your palette, or calls nothing
  off-palette. It skips moving heads, and a prop that never lights points you to its channel
  mapping first instead of reporting a sequencing error.
- The vocal check warns when it can't find xLights' phoneme dictionary, and when it's given the
  full song instead of a vocal stem.

**New**
- Never edits a file xLights has open: it refuses to overwrite while xLights runs, stops when
  xLights' autosave is newer than your save, and backs up anything it replaces.
- Keeps DMX fixtures out of pixel groups, warns when a group contains one, and gives advice for
  testing their channels live.
- Lists layout quirks before applying general rules: props already turned or flipped in the
  layout, and singing faces that set their own colours.
- Warns when beat trackers disagree by half or double tempo (drum stem against the mix, Vamp
  against librosa).
- A shorter start: at most five questions, then a first passage to watch. Your quick tweaks
  become saved rules.

## 0.2.0 (2026-12-21): Cursor

- Works in Cursor as well as Claude: install steps, and the skill finds its own scripts from the
  show folder.

## 0.1.0 (2026-12-21): first share

- First version shared with testers.
