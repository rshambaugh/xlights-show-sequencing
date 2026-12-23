# Sequencing craft

Defaults learned the hard way over a season of AI-assisted sequencing. The show owner's playbook
overrides any of them.

## Decide each effect

1. **What musical or lyric event starts it?**
   - Nothing changed: continue the current look, or leave the prop to another lead.
   - A specific word or punchline: give the prop that fits the lyric the first response.
   - A beat, fill or note: one readable accent. Pitched notes on individual props, percussion on banks.
   - A repeating riff or bar: a gesture that completes in the bar and repeats as a unit; reverse
     or change it when the arrangement answers.
   - A new phrase: hand focus to another prop, reverse direction, or change colour relationship.
   - A section or dramatic arrival: change the scale (whole-display statement, or a deliberate reduction).
2. **What else is visible?** Decide what faces, house, trees and yard each do. One main idea at a time.
3. **What ends it?** A traveling shape needs its full distance; a reveal can hold through the next
   downbeat; a hit can decay within the beat.
4. **Would another effect say it better?** Change effect types because the musical role changed.

## Motion

- Something on the display is moving nearly all the time (Single Strand, Marquee, Bars, Curtain,
  Wave, Pinwheel, Fan, Spirals, Shockwave, Butterfly, Galaxy...).
- Each moving effect plays at least a bar, usually 2-4. If a cut leaves less than a bar, merge or drop it.
- Flashes are rare and earned: stop hits, unison stabs, the very hardest hits spaced well apart,
  the end. Aim for well under ~20 whole-display flashes a minute.
- Shockwaves and ripples start only on the big BOOMs, snapped to the attack, never mid-bar.
- Spinning effects need dark areas so the motion reads; those gaps should be truly dark, not a faded wash.
- Fast runs: bands scroll across the display, one passing each point every 8th note, turning
  around each bar; escalate each repeat.

## Contrast and surprise

- Not every phrase needs the whole display. Switch focus among outlines, trees, yard props, faces.
  That makes the later whole-display reveal land.
- Change the second verse: same motif, different colour, direction, focus or density.
- Darkness is an effect when chosen: a 100-200 ms breath before a hard hit, a longer blackout on a
  real break. Accidental darkness is a bug.
- Count your vocabulary: approved shows tend to change look roughly every 2-3 s (around 20-30 looks
  a minute), and no handful of effects dominates. If five effects make up half the song, it will
  read as repetitive.

## Techniques learned from an owner's hand-built show

From one show owner's own 2025 mix (studied in the skill's first test). Treat them as a starting
vocabulary; the owner's own sequences always come first (SKILL.md, Step 0b).

- **One prop answers one rhythmic figure for a whole part.** The doors and windows hit on every beat
  of the drummer-boy figure (pum, pum, pum, pa-pa), back to back, each hit a decaying pulse
  (start 50, end 10). Give it motion inside the frame: each hit is a fast Fill round the frame that
  then fades, long hits one way, the quick pair back.
- **Walls breathe under a busy foreground.** A long two-colour Color Wash with VFade, about 9 cycles
  over 25 s, runs a whole verse while the windows carry the rhythm. Pick two colours that do not
  blend off-palette (white into red reads pink; white into gold does not).
- **A half-time pulse carries a groove.** Walls and roof lines lit on every second beat, fading
  (start 91, end 10). As a wipe across the house, alternating direction, it also keeps them moving.
- **Call and response travels the house.** Short (0.4 s) pulses hop between house sections (one end,
  the centre, the other end) on the off-beats, over the walls' own pulse.
- **Section seams get their own gesture:** a white/blue flash fading out to open, green Fireworks
  over the hand-off from a drop into a verse, a short Twinkle on the windows at a part change.
- **The finale explodes from the centre:** Ripple (Explode, Circle, Solid Both, 3D), white with one
  colour, then white with the next.
- Hand-placed hits can sit ~0.1 s off the beat. Keep the pattern, snap to the measured grid.

## Light-up words

When the lyric names something big (a place, a party, a shout-out, a title line), spell it across the
display: each key word lights its own part of the display on the word itself, so the house "says" the
line with the singer. For a four-word title, give each word one section in reading order (left, middle,
right, then the yard or the whole display on the last word), all in one accent colour, over a dimmer
bed. Then:

- Take the times from the sung words (`vocal_check.py words`), not the lyric sheet, so each light
  lands on the syllable. The light starts on the word's onset and holds for the word, not the bar.
- Use the same mapping every time the line returns, so viewers learn it and read it the second time.
  On the last chorus, escalate: brighter, a second colour, or the whole display on the final word.
- In a plan: one entry per word with `"at": "analysis/sung_words.txt"`, `"match": "^word$"`,
  `"length": "label"`, a target section and a `priority` above the bed.
- Keep it to the song's signature line. Spelling every line turns into flashing.

## Travel between sections

Cycling a hit through the sections (left, middle, right, all) on every kick makes the house dance
instead of blink. In a plan, `"cycle_targets"` with `"at": "analysis/kicks.txt"` does it; change the
order (reverse, outside-in) when the music changes, so the motion changes with it.

## Windows, doors and frames

- Move colour inside each frame: Single Strand around the perimeter, Bars with a gradient, Marquee,
  Curtain opening or closing. A row of solid frames switching on moves attention but each frame is static.
- Solid On is for a beat hit, a synchronised stab, or a held reveal.
- Door-shaped props are part of the window set. Don't leave one section at outline-only while the
  other windows play.
- Define sections the way the street sees them, edges included, so sweeps look continuous.

## Lulls

Pick a lead prop and give it quiet motion that leads the eye into the next phrase: a slow perimeter
chase, a gradient travelling between banks, a dim wash with a moving highlight. Keep it bright
enough to read from the street. Sparkle alone loses the audience.

## Big moments and endings

Reserve the widest sweeps and hardest hits for the few biggest moments. The ending is usually the
fullest, brightest part; a held final chord holds the light (with motion) for its whole sustain.

## Colour

- A few colours at a time, from the owner's palette: a few colours **on the display together**.
  It never means one colour for the whole yard. Give sections their own colour within the palette
  (left house one, garage another, tree a third) and move colours between sections across phrases.
  Save a whole-display one-colour moment for a big hit.
- Change colour on a section every bar or two. Longer holds lose the viewer unless the music holds
  too (a sustained note, a big ending). A moving effect in one colour still reads as a hold.

## Show check (`scripts/show_check.py`)

Run after `fseq_check.py`, before the owner sees anything. Where its limits came from, measured on
two real renders of the same house:

| | An AI-built sequence the owner rejected as the same effects over and over, one colour at a time | A show the same owner built and liked | Limit |
|---|---|---|---|
| Props on one effect family all song | 18 of 49 (every arch Morph only; whole house Shockwave only) | 0 of 44 | at most 10% |
| Largest family's share of effect time | 40% chase | 43% sweep | at most 50% |
| Whole display one colour (80%+ of lit pixels) | 58% of moments | 31% | at most 35% |
| Left, middle and right all the same colour | 94% of moments | 64% | at most 75% |
| A section holding one colour over 2 bars (share of its lit time) | 70% (longest 14 bars) | 31% | at most 50% |
| Street groups leading (share of the song) | 0%: never used | 3% (Left House, Right House) | fails only at 0%; a note under 10% |

Two more, from an AI-built sequence that passed every row above and still looked like "the same
thing over and over" to its owner. Every prop changed effect every bar, so no single prop repeated,
but the whole song had the same density and the same tick:

| | Three AI versions the owner rejected (same song) | Two shows the owner liked | Limit |
|---|---|---|---|
| Display lit per bar, 10th to 90th percentile | 51-66%, 51-68%, 44-72% (spread 15-28 points) | 26-62%, 30-81% (36 and 51) | spread at least 30 points, unless some bars go quiet |
| Bars under 25% lit | 0% in all three | 9%, 4% | the flat check fails only when there are none |
| Effects exactly one bar long | 60%, 0%, 58% | 3%, 3% | at most 40% |

One more, from a song whose owner said "Just a bunch of moving lines, moving too fast" (then: "not slow. But
not as fast as it is now"). It fails only when both numbers are over, and rests on that one rejection:

| | The rejected version | Six other shows of the same owner | The rebuilt version | Limit |
|---|---|---|---|---|
| Looks that slide across a prop (chase, sweep, spin), share of effect time | 66% | 23-62% | 31% | 60% |
| How often a light flips on in the busiest chases | 5.8 a second | 1.5-4.5 | about 2 | 5 |

Give whole sections a look that does not travel: breathing colour, props trading colours on the bar, props
lighting one by one and staying, sparkle, rings from the door. Keep sliding lines for a phrase or two.

A display that is equally full all song can't build: the drop looks like the verse. Let lulls thin
out to one or two props and keep the whole display for the biggest moments. Effects cut to the bar
grid tick like a clock; shape them to the phrase instead (long looks that build, short hits on the
accents, changes where the music changes).

These limits come from one house. Treat a failure as a strong prompt to look, and a near-miss as
a reason to watch closely; the owner's own sections (`--sections`) beat the layout guess, and the
owner's playbook beats every limit.

Bar length for the colour-hold check comes from the sequence's Bars timing track, or its Beats
track (four beats to a bar) when there is no Bars track.

The family repetition counts look, not names: Marquee, Single Strand, Bars and Meteors are all a
chase along a line. Bars moving outward from a centre counts as a burst, and Bars set to Custom
(static stripes) as a texture. Both sequences have most props spending over 75% of their time in one family;
the check lists those for a second look rather than failing them, because an owner may want it.
- Saturated, full-brightness colours read from the street; deep half-brightness shades look faded.
- Layering white over red makes pink. Check the rendered composite, not the palette swatches.

## Adding a prop to an existing show

- Read what the existing display is doing frame by frame: where it's lit, its hits, holds and colours.
- Change looks only where the existing show changes, on the bar line.
- Complement, don't mirror. Share the active colours. If the prop count doesn't match (12 trees vs
  8 arches), don't map one to one and leave blanks.
- Preserve the owner's hand-made effects; verify their channels are unchanged after your edit.

## Instrumentals

No lyrics and no faces, so plan harder: give each instrument a part of the display (named in the
plan's `"leads"`, using the owner's own street groups, and checked by `show_check.py`), plan each
section's look on the phrase before building, detect musical ideas (stops, runs, falls), and give
the lead melody a prop that "sings" it (e.g. a tree that fills to the pitch).

## Distinct sounds (wubs, plucks, bells, a riff)

The analysis finds them; how the display answers them is the owner's call, not a default. Every
owner and every display is different. When a song has one, tell the owner what you hear and where,
ask one question about how their display should answer it (in their prop names), and record the
answer in their playbook so it carries to the next song with that sound.

What the plan tools can do once the owner has chosen:

- Follow each wub with an effect sized by the wub (`"at": "analysis/wubs.txt"`, `"size_from_label"`).
- Light one prop per pluck (`"cycle_targets"`), or the prop tuned to the note if the owner has props
  tuned to notes (`pluck_notes.py` + `"target_by_label"`).
- Props that only answer single notes sit dark most of the song: offer a moving bed at 60%+ under them.

One owner's answer, as an example only: he wanted the house to "look like a speaker, with the lights
growing to the wubs" and "individual objects lighting at each pluck" (a Shockwave from the centre of
the house per wub; a window, arch or note-tuned tree per pluck).

## Working loop

Build one short passage, render, measure, watch with audio at normal speed, fix, then extend.
When a pass is rejected, re-plan from the rules rather than patching a layer on top.
