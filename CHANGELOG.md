# Changes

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
