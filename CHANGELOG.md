# Changes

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
