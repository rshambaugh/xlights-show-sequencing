# xLights traps

Each of these cost at least one review round in real sequencing. `xsq_tool.py check` reports the
ones a plan walks into; the rest you catch by measuring the render and watching it.

## Rendering

- **Line effects on a group light only the group canvas edge.** Marquee, Single Strand, Fill,
  Curtain and Meteors on a group render across the group's combined canvas, so outlines in the middle
  of the group can sit dark for a whole verse. Draw them per prop (`"each": true`, the tool's default
  for these) or set the group's render style to "Per Model Default".
- **Fill Up/Down on a one-row prop renders nothing.** Plain arches, single strands and outlines are
  one row tall in their own buffer. Use Fill Left/Right, a Single Strand, or Bars left/right.
- **Meteors and Curtain inside a window or door outline read thin or almost nothing.** A frame is a
  line, not an area. Single Strand round the perimeter, Marquee or Bars move inside a frame better.
- **Single Strand alone reads thin.** One chase on a long outline is a few pixels. Use 2-4 chases, a
  wider band (colour mix), or layer it over a dim wash of the same colour.
- **A slow chase looks static.** One rotation over a whole phrase moves a pixel every few frames.
  `fseq_check.py` reports such props as "lit but not moving". Several rotations a bar read as motion.
- **Rows draw in order; a later row covers an earlier one.** A whole-display group row placed after a
  prop's own row hides the prop's hits wherever both are lit. Put group rows first and per-prop rows
  after them (the tool does), or give the hit a higher layer.
- **Layers: the top layer wins.** A hit placed on a layer under a bright bed does not show. Give hits
  a higher `priority` than the bed.
- **Blending effects mix their colours.** Colour Wash, Butterfly, Wave, Shockwave, Fan, Galaxy and
  Plasma fade between palette colours: white into red shows pink, red into green shows brown or
  orange. Pick pairs that blend inside the owner's palette, or one colour per effect.
- **White layered over red renders pink** on the house even when every swatch is on-palette. Check
  the rendered composite, not the palette.

- **A misspelt setting is silently ignored.** xLights renders the default when a key in a settings
  string doesn't match its control name, and the file still opens with no warning. Single Strand's
  chase size and count are `E_SLIDER_Color_Mix1` and `E_SLIDER_Number_Chases` (no `Chase_` in the
  name), so a chase written as `E_SLIDER_Chase_Color_Mix1=45` renders at 10%. Its Chase/Skips/FX tab
  is `E_NOTEBOOK_SSEFFECT_TYPE`. A value xLights shows in a text box beside a slider is usually saved
  under the slider's name (`E_SLIDER_Lines_Speed`, `E_SLIDER_Number_Waves`), sometimes in different
  units: Wave's slider stores 900 per wave. Copy keys from a
  sequence the owner saved by hand in xLights (`dump --list --settings`), and measure the render:
  when a prop lights much less (or more) than you planned, suspect the key before the effect.

## Timing

- **Beat trackers lock to half or double time**, especially in medleys and songs with a half-time
  feel. `analyse_audio.py` folds the tempo into 70-160 BPM by default and prints the other two
  candidates; tap along to decide.
- **One analysis over a medley gives one wrong tempo.** Split it into parts first (`--find-parts`, then
  `--parts`) and analyse each song on its own clock.
- **Judge timing by when the light is brightest, not when the block starts.** An effect that ramps
  up peaks late; start it earlier so its peak lands on the hit.
- **Frame length must match.** Sequences at 24 ms or 50 ms exist. When adding to a sequence, use its
  frame length (the tool takes it from `base`).

## DMX fixtures

Moving heads, floods and servos are listed as DMX by the layout reader. This skill does not sequence
them yet: their channels are pan, tilt, colour and dimmer, not pixels. Leave them alone, tell the
person, and ask how they want them handled (often they keep their own effects on those rows). If they
want help anyway, don't trust the fixture manual: ask them to test each channel live in the yard
first and write down the real values (pan and tilt limits, focus, colour-wheel order, gobo and prism
values), and keep lamp, reset and control channels at 0. DMX fixtures belong outside the pixel
groups: an "all lights" group with a moving head in it sends pixel colours to its motors. The layout
reader warns when one is in a group.

## Files and layout

- **Absolute media paths.** `.xsq` files store the audio path in full. On another machine, repoint
  `mediaFile` or xLights plays silence and renders on a guessed length.
- **A render with no lights usually means no controller.** A preview folder needs at least a Null
  ("No Output") controller covering every channel.
- **Layout saves can move channels.** After anyone saves the layout, re-run `xlights_layout.py` and
  compare channel starts before trusting old models.csv files or old renders.
- **Sequence names collide.** Never overwrite an approved sequence; every pass gets a new versioned
  name, and the owner's latest save is the base for the next pass.
- **Test overlays can map differently from the show.** A test pattern that lights correctly through
  a player's overlay or test mode can still mean the show file is wrong (some players reverse
  alternate runs of a vertical model). Test through the same mapping the show uses.

## Faces

- **Two phoneme labels can light the same mouth pixels** on some face models, so a repeated
  syllable may not visibly move. Check the model's mouth masks; use a narrower consonant shape or a
  one-frame rest between repeats.
- **Auto-blink can shift when you re-render.** Re-check faces after any re-render, not only after
  face edits.
- **"Suppress when not singing" hides a face between lines.** Most owners want faces visible at
  rest; use it only where they ask.

## Big hits on a house group

- **Ripple (Explode) on a whole-house group canvas renders as scattered dots**, because the house is
  outlines and the ring rarely lands on a pixel. For the biggest hit use a wide Shockwave from the
  centre (start width 80, end width 100, end radius 190, blend edges) or On with a decay.
- **Props that answer only single hits sit dark most of the song.** If the owner chose to light a
  prop per note or pluck, it needs a dim travelling bed (a Wave across the group at 60%) under the hits, or `fseq_check.py`
  reports them "mostly dark". Keep beds at 60% or more: dimmer reads washed out from the street.
