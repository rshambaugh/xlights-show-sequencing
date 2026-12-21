# Effect guide: every xLights effect, and when and where it works

xLights has 56 effects, each with many settings and value curves, so the number of possible looks
is effectively endless. Nobody, person or AI, searches all of that. What narrows it is taste: the
owner's. This guide is a starting map, not a rulebook. **The owner's saved rules always win**, then
what their own sequences show, then a song brief if they gave one, then this guide.

Exact settings, ranges and choices for any effect: `scripts/xsq_tool.py effects "Name"` (read from
the xLights source; never guess a setting name, xLights silently ignores a wrong one). Which effects
this owner actually uses, and on what: `scripts/xsq_tool.py usage <their .xsq files>`.

## How to choose

1. **Start from their vocabulary.** Run `usage` on their own hand-built sequences (Step 0b). The
   effects they reach for are their style. Build mostly from those.
2. **Read the musical moment** (table below), then **check the prop's shape** (next section). An
   effect that suits the moment but not the prop turns into flicker.
3. **Use a song brief as a suggestion.** If the owner gives one (story, feel, movement, palette;
   many paste one from another AI), let it steer mood and colour per section. It never overrides
   their rules or their layout.
4. **Bring in one new effect at a time.** For an effect they never use, put it in one short passage,
   say what you tried and why, and ask. Save the verdict as a rule in their words ("Galaxy on the
   mega tree: yes, but only in choruses"). Never fill a song with effects they haven't seen.
5. **Change effects because the music changed**, not for variety alone. Do keep the viewer
   surprised: the same effect on the same prop for a whole song reads as a screensaver.
6. **Render and look** (Step 4). The catalog says what xLights accepts, not what looks good.

## Prop shape decides a lot

- **Lines and outlines** (rooflines, eaves, single strings, arches, candy canes, window frames):
  movement along the string. Single Strand, Marquee, Fill, Morph, Meteors, Bars, Color Wash, On,
  Twinkle, Shimmer, Strobe, Curtain. Picture-style effects look like random flicker here.
- **Trees, mega trees, spinners, stars**: rotation and radial motion read best. Spirals, Pinwheel,
  Fan, Galaxy, Garlands, Tree, Ripple, Shockwave, Meteors, Bars, Wave, Twinkle.
- **Matrices and big 2D groups** (a whole-house group drawn as one picture): anything, including
  the picture-style effects: Plasma, Fire, Butterfly, Kaleidoscope, Liquid, Life, Lines, Circles,
  Shape, Text, Pictures, Video, Shader, Warp, Fireworks, Snow Flakes, Snow Storm, Lightning.
  On a sparse 2D group only the pixels that exist light, so check the render.
- **Small single props** (bulbs, luminaries, mini trees): On, Color Wash, Twinkle, Shimmer,
  Candle, Strobe, Fill. Let groups of them make the pattern.
- **Singing faces and state props**: Faces and State (see `singing-faces.md`).
- **DMX fixtures** (moving heads, servos, other DMX): not sequenced by this skill. Ask the owner.

## Musical moment -> effects that often fit

| Moment | Often fits |
|---|---|
| Quiet intro, lull, held note | Color Wash (slow), Twinkle, Candle, Shimmer (low), Snow Flakes, Plasma (slow) |
| Steady groove, verse | Marquee, Single Strand, Bars, Wave, Spirals, Garlands |
| Build or riser | Fill, Morph, Curtain (open), Galaxy, brightness following the music |
| Downbeat, big hit, drop | Shockwave, Ripple, Fan, Fireworks, Strobe (brief), Shape, On (flash) |
| Fast run, drum fill | Single Strand chase, Morph sweeps, Meteors, Bars |
| Melody line, flowing vocal | Wave, Morph, Tendril, Spirograph, Liquid |
| Bells, sparkle, plucks | Twinkle, Shimmer, single props lit one per note |
| Storm, tension, rock | Lightning, Fire, Strobe, Shimmer |
| Celebration, finale | Fireworks, Shockwave, Pinwheel, every prop at once, then a held ending |
| Music the lights should follow by themselves | VU Meter, Music Effect (audio-driven) |
| Words or a message | Text (matrix only), light-up words (`sequencing-craft.md`) |

## Every effect in one line

Steady and colour
- **On**: solid colour, optionally fading start to end. The workhorse for hits and holds.
- **Off**: dark. Useful to cut a layer below.
- **Color Wash**: the palette blending over time across the prop. Beds and quiet sections.
- **Fill**: the prop fills from one end or direction. Builds and risers; great on lines.
- **Shimmer**: the whole prop flickers on and off. Sparkle and tension; keep it short when bright.
- **Strobe**: random pixels flash. High energy; brief, not for long stretches.
- **Twinkle**: random pixels twinkle. Calm, magical moments; bells.
- **Candle**: a warm flicker like a flame. Luminaries, small props, quiet songs.

Movement along a string
- **Single Strand**: chases, skips or built-in patterns along the string. Runs, fills, rooflines.
- **Marquee**: theatre-sign bands crawling along an outline. Steady rhythm on frames and doors.
- **Morph**: a head (with a tail) travelling from a start point to an end point. Sweeps and wipes.
- **Meteors**: streaks falling or flying with tails. Icicles, verticals, trees, descending lines.
- **Bars**: bands of the palette moving in a direction. Driving rhythm on almost any prop.
- **Curtain**: opens or closes like a stage curtain. Reveals and section starts.

Motion on trees and round props
- **Spirals**: barber-pole spirals. Continuous motion on mega trees.
- **Pinwheel**: arms rotating from the centre. Spinning builds; trees, stars, spinners.
- **Fan**: rays sweeping out from a point. Hits and builds.
- **Galaxy**: a spiral arm sweeping round. Dramatic builds.
- **Garlands**: swags stacking up the prop. Gentle, festive.
- **Tree**: branch-style pattern made for trees. It only moves with Show Lights on, and uses palette
  colour 1.
- **Ripple**: shapes expanding or imploding. Hits.
- **Shockwave**: a ring expanding from a point. Big hits and drops, best on whole-display groups.
- **Wave**: a moving wave (sine, triangle, and more). Flowing melodies; trees, arches as a group.

Picture-style (matrices and big 2D groups)
- **Plasma**: a flowing organic colour field. Ambient.
- **Fire**: flames. Intense or warm moments.
- **Butterfly**: psychedelic colour patterns. Textures.
- **Kaleidoscope**: mirrors the layers beneath it (it has no pattern of its own), and only with the
  layer's Canvas option on. Triangle or Square. Psychedelic sections.
- **Liquid**: a fluid particle simulation. Flowing; slow to render.
- **Life**: patterns from the Game of Life. Quirky texture.
- **Lines**: bouncing lines. Energetic.
- **Circles**: bouncing or radial circles. Playful.
- **Spirograph**: spirograph curves. Hypnotic.
- **Tendril**: a wiggly trailing line. Organic movement.
- **Shape**: shapes (stars, hearts, snowflakes, trees and more) growing or bursting. Themed hits.
- **Fireworks**: bursts that fall away. Climaxes.
- **Snow Flakes** / **Snow Storm**: falling or blowing snow. Winter songs, quiet passages.
- **Lightning**: bolts. Storms and huge hits.
- **Warp**: distorts what's on the layers beneath it. Transitions; needs something underneath.
- **Text**: scrolling or still text. Matrices with enough pixels to read.
- **Sketch**: draws a stored sketch path. Advanced.

Needs a file or a timing track
- **Pictures**, **Video**, **Glediator**, **Shader**: play an image, video, recorded pattern or
  shader file. Ask the owner which file; never invent one.
- **VU Meter**: dozens of audio-driven looks (spectrum, level, pulses on a timing track). Lets the
  lights follow the music by themselves; good for lulls between scripted moments.
- **Music Effect**: bars or patterns driven by the audio.
- **Piano** / **Guitar**: keys or strings light from a notes timing track.

Advanced and special
- **Faces**, **State**: singing faces and props with named states (`singing-faces.md`).
- **Duplicate**: copies another model's effects onto this one.
- **Adjust**: changes how the layers beneath it are drawn. Leave it unless the owner uses it.
- **DMX**, **Moving Head**, **Servo**: fixtures. Not sequenced by this skill; ask the owner.

## Settings

Each effect also has settings that change its character (speed, direction, count, thickness) and
most can follow a value curve over the effect's length. Before writing one, run
`xsq_tool.py effects "Name"` for its exact names, ranges and choices. A plan may name a setting
by its short name (`Galaxy_Revolutions` or `revolutions`), its label in the xLights panel, or the
full key; the builder refuses names and values xLights would ignore.
