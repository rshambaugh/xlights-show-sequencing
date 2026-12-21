# What every xLights effect setting does

Read from the xLights render code. Use it to pick settings for a moment and a prop, then check
the render. `scripts/xsq_tool.py effects "Name"` prints the same for one effect, with ranges;
`scripts/xsq_tool.py recipes "build" "mega tree"` finds recipes by moment and prop. The owner's
playbook always wins. Notes marked (unverified) were not settled by the source.

This file is generated from `xlights-show-sequencing/references/effect-settings.json` by
`tools/build_docs.py`. Edit the JSON, then run the script.

## Adjust

Nothing of its own: it rewrites the brightness of the red, green and blue channels of whatever the layers below it are showing, for example capping brightness, inverting colours, or boosting one colour channel.

- **Action**: What to do to each chosen channel: None, Adjust By Value (add Value 1), Adjust By Percentage (add Value 1 percent), Set Minimum, Set Maximum, Set Range (clamp between Value 1 and 2), Shift With Wrap By Value, Prevent Range (push values out of Value 1-2), Reverse (photo negative). Use Set Maximum to tame a too-bright layer, Reverse for a negative flash.
- **Count** (0 to 10000): How many channels to adjust before stopping; 0 means no limit, all the way to the end of the prop.
- **NthChannel** (1 to 32): Step between adjusted channels, counting red, green, blue as three channels per pixel. 1 touches every channel; 3 touches one colour of every pixel; 6 touches one colour of every other pixel.
- **StartingAt** (1 to 100): First channel to adjust, counting from 1. With Nth Channel 3, starting at 1 picks red, 2 green, 3 blue on every pixel.
- **Value1** (-255 to 255): The amount, limit or lower bound for the action, on the 0-255 channel scale (negative values darken with the By Value and By Percentage actions). Results are clamped to 0-255.
- **Value2** (-255 to 255): Only used by Set Range and Prevent Range as the second bound; the two values are swapped if given in the wrong order.

Recipes:
- any section where a busy lower layer is too bright on one prop on matrix or mega tree: Action=Set Maximum, Value1=128, NthChannel=1, StartingAt=1, Count=0. Caps every channel at half brightness without re-sequencing the effects underneath; needs canvas mode on the Adjust effect's layer.
- single hit, a negative-image flash on matrix: Action=Reverse, NthChannel=1, StartingAt=1, Count=0. Inverts the picture underneath for a beat; needs canvas mode.

Traps:
- Without canvas mode on its layer (T_CHECKBOX_Canvas=1) Adjust has nothing below it to work on; xLights' own check warns it is unlikely to do anything useful. Choosing the effect in the panel turns canvas on, but a generated effect must set it itself.
- Shift With Wrap By Percentage has an empty branch in the render code and is not offered in the panel; it does nothing.
- Channels are counted red, green, blue per pixel, so Nth Channel 2 alternates colours across pixels rather than skipping pixels. On single-colour strings each pixel is one channel.

## Bars

Stripes of the palette colours fill the prop and scroll up, down, left or right, or mirror outward from (or inward to) a centre line.

- **Bars_3D**: Each bar fades from full brightness to dark across its width, so the bands look shaded and rounded instead of flat. Good for depth on trees and matrices.
- **Bars_BarCount** (1 to 50): Palette Rep: how many times the palette repeats across the prop, so bars on screen = selected colours x this. 1 gives wide bold bands, higher gives thin busy stripes; the panel caps it at 5.
- **Bars_Center** (-100 to 100): Where expand/compress mirror around (-100 = bottom or left edge, 0 = middle, 100 = top or right) and where Custom bars sit. Only used by the expand, compress and Custom directions; put a value curve on it to slide Custom bars.
- **Bars_Cycles** (0.0 to 50.0): How many times the full colour block scrolls past during the effect; time-based, so a longer effect moves slower at the same value. Tie it to the music, e.g. one cycle per bar for a groove, 4 or more for a fast run.
- **Bars_Direction** (up | down | expand | compress | Left | Right | H-expand | H-compress | Alternate Up | Alternate Down | Alternate Left | Alternate Right | Custom Horz | Custom Vert): How the bands move: up/down/Left/Right scroll smoothly; expand/compress and H-expand/H-compress mirror out from or in toward the Center Point; the Alternate choices jump one whole bar per step instead of gliding; Custom Horz/Vert do not move on their own.
- **Bars_Gradient**: Each bar blends smoothly into the next palette colour instead of a hard edge. On for soft flowing bands in calm parts, off for punchy separated stripes.
- **Bars_Highlight**: The leading row of each bar is drawn as a bright edge (white, or colour 1 if the next box is ticked). Makes the motion easier to read from the street.
- **Bars_UseFirstColorForHighlight**: Only with Highlight on: palette colour 1 becomes the edge colour and is taken out of the bars themselves. Silently ignored when only one colour is selected.

Recipes:
- steady verse groove (one or two bars) on mega tree: Bars_Direction=up, Bars_BarCount=2, Bars_Cycles=2.0, Bars_3D=1, Bars_Gradient=0, Bars_Highlight=0. Shaded bands climbing the tree, one cycle per bar keeps time with the groove; 2-3 palette colours give 4-6 stripes.
- drum fill or fast run on roofline: Bars_Direction=Right, Bars_BarCount=3, Bars_Cycles=8.0, Bars_Highlight=1, Bars_Gradient=0. On a line the left/right directions run along the string; many short bright-edged bars racing past match a fill.
- chorus downbeat hit (effect about one beat long) on matrix or window frame: Bars_Direction=expand, Bars_Center=0, Bars_BarCount=1, Bars_Cycles=1.0, Bars_Gradient=0. Bands burst outward from the middle once, a visual 'boom' on the hit.
- beat-by-beat accent over one bar on arches: Bars_Direction=Alternate Left, Bars_BarCount=1, Bars_Cycles=1.0. Alternate jumps one bar per step; with 4 palette colours and one cycle over a 4-beat effect the colours hop once per beat.

Traps:
- Palette Rep is built as a 1-50 slider but the panel resets its range to 1-5 (BARCOUNT_MAX is 5), and value curves on it clamp to 1-5.
- Cycles: the panel and value curves top out at 30 (300 with a divisor of 10), not the 50 in the catalog.
- Center Point does nothing for up, down, Left, Right or the Alternate directions; the panel greys it out.
- Custom Horz and Custom Vert ignore Cycles, so without a value curve on Center Point they are static stripes.
- With only one palette colour every bar is the same colour and the prop just looks solid; only 3D or Highlight show any motion. Use two or more colours.
- In up/down/expand/compress, the highlight row is drawn as the bar colour with its saturation removed (a whitened tint) rather than the chosen highlight colour unless the layer is blending with transparency; left/right use the real highlight colour (unverified on screen).
- Too many cycles for a short effect freezes it: when one cycle would last one frame or less, xLights holds the starting position for the whole effect.

## Butterfly

A full-prop moving colour field: swirling rainbow or palette bands (styles 1-5) or soft drifting plasma blobs (styles 6-10). Reads as texture, not as a shape, so it needs a prop with real width and height.

- **Butterfly_Chunks** (1 to 10): On styles 1-5, splits the colour ramp into this many bands so Skip can black some out; 1 means no gaps. On plasma styles 6-10 it sets how many colour bands the plasma has (higher = busier, tighter ripples).
- **Butterfly_Colors** (Rainbow | Palette): Rainbow paints the full hue wheel; Palette blends through your chosen colours instead. Only styles 1-5 read it: styles 6-9 always use their own fixed colours and style 10 always uses the palette.
- **Butterfly_Direction** (Normal | Reverse): Reverse runs the motion the other way. Only styles 1, 4 and 5 use it; on the other styles it changes nothing.
- **Butterfly_Skip** (2 to 10): With Chunks above 1 on styles 1-5, every band whose number divides by Skip is left dark, cutting black stripes into the pattern. 2 blacks out every other band (strong stripes); higher values leave fewer gaps. Ignored on plasma styles.
- **Butterfly_Speed** (0 to 100): How fast the pattern moves. 0-10 is a slow drift for quiet passages, 50+ churns for high energy. On plasma styles higher is also faster.
- **Butterfly_Style** (1 to 10): Picks the pattern formula. 1-5 are banded butterfly-wing patterns (1 and 5 swirl, 2 rings zooming in and out from the centre, 3 a grid of soft cells, 4 sharp repeating bands; these looks are unverified, read from the formulas); 6-10 are plasma clouds. Change it to get a different texture from the same effect.

Recipes:
- quiet verse or instrumental bed on matrix: Butterfly_Style=10, Butterfly_Chunks=2, Butterfly_Speed=8. Style 10 is a slow plasma in the song's own palette colours, a soft moving background.
- chorus with high energy on mega tree: Butterfly_Style=1, Butterfly_Colors=Palette, Butterfly_Chunks=6, Butterfly_Skip=2, Butterfly_Speed=45. Palette bands with every other band blacked out give strong moving stripes that read from the street.
- psychedelic bridge or breakdown on matrix: Butterfly_Style=8, Butterfly_Chunks=4, Butterfly_Speed=30. Style 8 is a full-spectrum plasma; more chunks make it busier for a trippy section.
- build into a drop on matrix: Butterfly_Style=2, Butterfly_Colors=Palette, Butterfly_Speed=60. Style 2 pulses rings out of the centre; pair a rising value curve on Speed with the build.

Traps:
- Styles 6-9 ignore the palette entirely (6 is red/green, 7 green/blue, 8 rainbow, 9 white/grey), so the song's colour scheme won't show.
- Style 10 with fewer than two palette colours renders solid black.
- Skip does nothing when Chunks is 1, and does nothing on styles 6-10.
- Direction only changes styles 1, 4 and 5.
- Speed 0 freezes styles 1-5 completely.
- On a single-line prop (roofline, outline) the pattern collapses to a colour smear that looks like random flicker.

## Candle

A flickering flame: by default the whole prop glows one warm orange-red that brightens and dips like a candle in a draught. With Per node on, every pixel flickers on its own, so a prop reads as a bed of embers or a field of tea lights.

- **Candle_FlameAgility** (1 to 10): How fast the visible flame chases its target brightness each frame (1-10). Low is a lazy, smooth sway; high is a snappy, jittery flicker.
- **Candle_WindBaseline** (0 to 255): The wind level the air settles back to between gusts (0-255). Low means mostly still air and a steady flame; high means constant draught and constant flicker.
- **Candle_WindCalmness** (0 to 10): Damps how often wind knocks the flame down (the wind is halved once per step, 0-10). 0 flickers hardest; around 8 or more the wind can no longer knock the flame down, so it burns almost steady.
- **Candle_WindVariability** (0 to 10): Chance each frame of a sudden gust (0-10, out of 255 per frame). 0 is no gusts; 10 gives frequent random bursts of hard flicker.
- **PerNode**: Off: one flame for the whole prop, every pixel the same colour at once. On: each pixel runs its own flame, giving a busy, glittery fire; use it on trees and matrices, leave it off for a single candle or window glow.
- **UsePalette**: Off: fixed orange-red flame colours. On: the colour slides from palette colour 1 (when the flame is knocked low) to palette colour 2 (when it burns high), so put the dim colour first and the bright colour second.

Recipes:
- quiet verse or intro on window outline or a single candle prop: PerNode=0, UsePalette=0, Candle_FlameAgility=2, Candle_WindBaseline=20, Candle_WindCalmness=3, Candle_WindVariability=3. One gentle warm flicker reads as candlelight without pulling focus from the song.
- slow ballad, hymn-like passage on mega tree or matrix: PerNode=1, UsePalette=1, Candle_FlameAgility=1, Candle_WindBaseline=30, Candle_WindCalmness=2, Candle_WindVariability=4. Per-pixel flames with a deep amber first and a pale gold second give a slow shimmering glow across the whole prop.
- tense or spooky bridge on roofline: PerNode=1, UsePalette=1, Candle_FlameAgility=7, Candle_WindBaseline=140, Candle_WindCalmness=0, Candle_WindVariability=9. Strong wind and fast agility turn the roofline into an agitated fire line; palette dark red then orange.

Traps:
- Use Palette with only one colour checked makes palette colour 2 black, and black is the colour of the brightest flame, so the prop goes dark exactly when it should be brightest. Always give two colours, dim first and bright second.
- Wind Calmness at about 8 or higher shifts the wind to zero, so the flame never gets knocked down and the effect looks like a steady solid colour.
- The flame updates once per frame, so the same settings flicker twice as fast in a 40 fps sequence as in a 20 fps one.
- With Per node off, every pixel is identical; on a large prop it reads as a dimming wash, not a fire.

## Circles

Round blobs of palette colour drifting across the prop and wrapping off one edge onto the other, or, in Radial mode, rings of colour rippling outward from a centre point.

- **Circles_Bounce**: Circles bounce off the edges instead of wrapping to the other side. Use when wrapping looks like circles popping in and out.
- **Circles_Bubbles**: Draws hollow rings instead of filled discs, with a set travel direction (meant to rise). Lighter, airier look.
- **Circles_Collide**: Has no collision logic in the render code; its only effect is to stop circles that straddle an edge from being drawn on both sides.
- **Circles_Count** (1 to 10): How many circles (1-10). In Radial 3D it sets how many rainbow bands fit across the radius instead; plain Radial ignores it.
- **Circles_Linear_Fade**: Circles get a soft edge that fades from the centre outward instead of a hard disc. Softer and less blocky on low-resolution props.
- **Circles_Plasma**: Turns circles into merging blobs (metaballs) that melt together where they overlap, mixing their colours. Liquid look for matrices.
- **Circles_Radial**: Switches to concentric rings in palette colour order rippling out from the centre; Count, Bounce and the other motion settings are skipped.
- **Circles_Radial_3D**: Like Radial but ignores the palette and draws cycling rainbow rings.
- **Circles_Random_m**: Read but commented out in the render code: it does nothing.
- **Circles_Size** (1 to 20): Circle radius in pixels for moving circles. In Radial modes it sets ring thickness: higher means more, thinner rings (ring height is prop height divided by size plus one).
- **Circles_Speed** (1 to 30): How fast circles move or rings ripple; scaled by frame time so it looks the same at any frame rate. 3-8 for calm drifting, 15+ for energetic.
- **SLIDER_Circles_XC** (-50 to 50): Horizontal centre of the radial rings, -50 to 50 as a share of half the width. Only used with Radial or Radial 3D.
- **TEXTCTRL_Circles_XC**: Text box twin of the horizontal centre; the render reads the slider key first and falls back to this one.
- **SLIDER_Circles_YC** (-50 to 50): Vertical centre of the radial rings, -50 to 50 as a share of half the height. Only used with Radial or Radial 3D.
- **TEXTCTRL_Circles_YC**: Text box twin of the vertical centre; the render reads the slider key first and falls back to this one.

Recipes:
- chorus downbeat, a ripple out from the middle on matrix: Circles_Radial=1, Circles_Size=6, Circles_Speed=20, SLIDER_Circles_XC=0, SLIDER_Circles_YC=0. Rings in palette order burst from the centre; keep the effect to a bar or less so it reads as a hit.
- quiet verse or intro on matrix: Circles_Count=5, Circles_Size=4, Circles_Speed=4, Circles_Bubbles=1, Circles_Linear_Fade=1. Few soft hollow rings drifting slowly; calm without going dark.
- groovy chorus on matrix: Circles_Count=4, Circles_Size=8, Circles_Speed=10, Circles_Plasma=1, Circles_Bounce=1. Merging blobs that mix the palette; bounce keeps them on the prop.
- playful bridge on mega tree: Circles_Count=6, Circles_Size=3, Circles_Speed=12, Circles_Bounce=1. Small bouncing discs read as balls rolling around the tree; each circle takes the next palette colour.

Traps:
- Random Motion does nothing (its line is commented out) and Collide has no collision code; do not promise either look.
- XC and YC are ignored unless Radial or Radial 3D is on.
- Radial 3D ignores the palette completely and draws rainbow; pick plain Radial if the owner has a colour scheme.
- Plasma computes every pixel against every circle each frame, so many circles on a big matrix renders slower (unverified how much).
- Bubbles are meant to rise, but the code doubles the angle when converting to radians, so they may drift sideways rather than up (unverified on screen).
- Moving circles start at random positions, so two renders of the same effect will not match exactly.

## Color Wash

The whole prop glows one colour at a time and blends smoothly through the palette over the effect; optional fades make it brightest in the middle (or at the edges).

- **ColorWash_CircularPalette**: Blends the last colour back into the first so repeated passes loop seamlessly. Turn it on whenever Count is more than 1, or the colour snaps from last back to first every pass.
- **ColorWash_Cycles** (0.1 to 20.0): Count: how many times it walks through the whole palette during the effect (0.1-20). Low is a slow drift for beds; raise it so colour changes land every beat or two when you want energy.
- **ColorWash_HFade**: Brightest in the middle column and fading to black at the left and right edges. A soft glow for matrices and wide groups.
- **ColorWash_ReverseFades**: Flips the fades: dark in the middle, bright at the edges. Does nothing unless Horizontal or Vertical Fade is on.
- **ColorWash_Shimmer**: Blanks every other frame, so the colour flickers very fast (half the frame rate: 10 flashes a second at 20 fps, 20 at 40 fps). Short bursts add tension; long bright stretches are harsh.
- **ColorWash_VFade**: Brightest in the middle row and fading to black at the top and bottom. With Horizontal Fade too you get a pillow of light in the centre.

Recipes:
- quiet intro or held note on whole-house group: ColorWash_Cycles=1, ColorWash_CircularPalette=0. One slow drift from the first colour to the last; keep the effect a bar or two and follow it with something different so it doesn't sit.
- verse bed with a little life on matrix: ColorWash_HFade=1, ColorWash_VFade=1, ColorWash_Cycles=2, ColorWash_CircularPalette=1. A glowing centre that changes colour, seamless because of the circular palette.
- build or riser (one bar) on mini trees or small props: ColorWash_Shimmer=1, ColorWash_Cycles=4, ColorWash_CircularPalette=1. Fast flicker plus quick colour changes builds tension; keep it short.
- chorus, colour change on every beat on window outlines: ColorWash_Cycles=2, ColorWash_CircularPalette=1. With 4 palette colours, 2 passes over a 2-bar effect changes colour roughly every beat, which keeps viewers watching.

Traps:
- With one palette colour it is a static solid fill; Count does nothing.
- Count above 1 without Circular Palette snaps from the last colour straight back to the first at the start of each pass.
- Reverse Fades on its own does nothing; it only flips Horizontal/Vertical Fade.
- On a prop one pixel tall, Vertical Fade divides by zero (the half-height is 0), so the result is undefined and likely dark; on one pixel wide the same applies to Horizontal Fade (unverified on screen).
- Too many cycles for a short effect freezes it: when one cycle would last one frame or less, xLights holds the starting position for the whole effect.

## Curtain

A solid sheet of the palette colours (blended across the prop) slides open or closed like a stage curtain, with an optional curved drape at its edge.

- **Curtain_Edge** (left | center | right | bottom | middle | top): Where the gap opens. left and right open from one side across the prop; center splits in the middle and parts both ways; bottom, middle and top do the same vertically. Pick center for a classic stage reveal.
- **Curtain_Effect** (open | close | open then close | close then open): open starts covered and clears; close starts empty and covers; open then close and close then open do both halves within one effect (each cycle when Repeat is on).
- **Curtain_Repeat**: On: the curtain cycles Speed times across the effect. Off: one pass that stops when done. Turn on for a rhythmic wipe on every beat or bar.
- **Curtain_Speed** (0.0 to 10.0): How many times the motion happens over the effect. Without Repeat, 1 takes the whole effect, 2 finishes halfway and then holds, and below 1 never finishes. With Repeat it is the number of full cycles.
- **Curtain_Swag** (0 to 10): How wide the curved drape at the moving edge is (0 = straight edge, 10 = a long sweeping curve). It only shows on props with more than one row.

Recipes:
- song opening or new section reveal on matrix: Curtain_Edge=center, Curtain_Effect=open, Curtain_Speed=1, Curtain_Swag=4. A stage-style part from the middle is the clearest 'here we go' moment.
- section ending or final note on window outline: Curtain_Edge=top, Curtain_Effect=close, Curtain_Speed=1, Curtain_Swag=0. Fills the window top to bottom as the phrase closes.
- steady beat in a verse on roofline: Curtain_Edge=left, Curtain_Effect=open then close, Curtain_Repeat=1, Curtain_Speed=4, Curtain_Swag=0. Set Speed to the number of bars in the effect so the wipe goes out and back once per bar.
- build into a chorus on mega tree: Curtain_Edge=bottom, Curtain_Effect=close, Curtain_Speed=1. Colour climbs the tree from the base as the build rises.

Traps:
- Without Repeat, a Speed below 1 means the curtain never fully opens or closes before the effect ends.
- Without Repeat, a Speed above 1 finishes early and then sits frozen for the rest of the effect.
- Swag is always 0 on a one-row prop such as a single roofline string.
- Swag length is worked out from the prop's width even for the vertical edges (bottom, middle, top), so on tall narrow props the vertical swag can look lopsided (unverified).

## DMX

Not a picture: it sets raw values (0-255) on the channels of a DMX fixture or channel-based model, such as a moving head's pan, tilt, dimmer, colour wheel or a floodlight's red, green and blue.

- **DMX1** (0 to 255): The value (0-255) sent to channel 1 of the model for the whole effect, or along a value curve if one is set. Its on-screen meaning depends on what the fixture uses channel 1 for (unverified per fixture).
- **DMX10** (0 to 255): The value (0-255) sent to channel 10 of the model for the whole effect, or along a value curve if one is set. Its on-screen meaning depends on what the fixture uses channel 10 for (unverified per fixture).
- **DMX11** (0 to 255): The value (0-255) sent to channel 11 of the model for the whole effect, or along a value curve if one is set. Its on-screen meaning depends on what the fixture uses channel 11 for (unverified per fixture).
- **DMX12** (0 to 255): The value (0-255) sent to channel 12 of the model for the whole effect, or along a value curve if one is set. Its on-screen meaning depends on what the fixture uses channel 12 for (unverified per fixture).
- **DMX13** (0 to 255): The value (0-255) sent to channel 13 of the model for the whole effect, or along a value curve if one is set. Its on-screen meaning depends on what the fixture uses channel 13 for (unverified per fixture).
- **DMX14** (0 to 255): The value (0-255) sent to channel 14 of the model for the whole effect, or along a value curve if one is set. Its on-screen meaning depends on what the fixture uses channel 14 for (unverified per fixture).
- **DMX15** (0 to 255): The value (0-255) sent to channel 15 of the model for the whole effect, or along a value curve if one is set. Its on-screen meaning depends on what the fixture uses channel 15 for (unverified per fixture).
- **DMX16** (0 to 255): The value (0-255) sent to channel 16 of the model for the whole effect, or along a value curve if one is set. Its on-screen meaning depends on what the fixture uses channel 16 for (unverified per fixture).
- **DMX17** (0 to 255): The value (0-255) sent to channel 17 of the model for the whole effect, or along a value curve if one is set. Its on-screen meaning depends on what the fixture uses channel 17 for (unverified per fixture).
- **DMX18** (0 to 255): The value (0-255) sent to channel 18 of the model for the whole effect, or along a value curve if one is set. Its on-screen meaning depends on what the fixture uses channel 18 for (unverified per fixture).
- **DMX19** (0 to 255): The value (0-255) sent to channel 19 of the model for the whole effect, or along a value curve if one is set. Its on-screen meaning depends on what the fixture uses channel 19 for (unverified per fixture).
- **DMX2** (0 to 255): The value (0-255) sent to channel 2 of the model for the whole effect, or along a value curve if one is set. Its on-screen meaning depends on what the fixture uses channel 2 for (unverified per fixture).
- **DMX20** (0 to 255): The value (0-255) sent to channel 20 of the model for the whole effect, or along a value curve if one is set. Its on-screen meaning depends on what the fixture uses channel 20 for (unverified per fixture).
- **DMX21** (0 to 255): The value (0-255) sent to channel 21 of the model for the whole effect, or along a value curve if one is set. Its on-screen meaning depends on what the fixture uses channel 21 for (unverified per fixture).
- **DMX22** (0 to 255): The value (0-255) sent to channel 22 of the model for the whole effect, or along a value curve if one is set. Its on-screen meaning depends on what the fixture uses channel 22 for (unverified per fixture).
- **DMX23** (0 to 255): The value (0-255) sent to channel 23 of the model for the whole effect, or along a value curve if one is set. Its on-screen meaning depends on what the fixture uses channel 23 for (unverified per fixture).
- **DMX24** (0 to 255): The value (0-255) sent to channel 24 of the model for the whole effect, or along a value curve if one is set. Its on-screen meaning depends on what the fixture uses channel 24 for (unverified per fixture).
- **DMX25** (0 to 255): The value (0-255) sent to channel 25 of the model for the whole effect, or along a value curve if one is set. Its on-screen meaning depends on what the fixture uses channel 25 for (unverified per fixture).
- **DMX26** (0 to 255): The value (0-255) sent to channel 26 of the model for the whole effect, or along a value curve if one is set. Its on-screen meaning depends on what the fixture uses channel 26 for (unverified per fixture).
- **DMX27** (0 to 255): The value (0-255) sent to channel 27 of the model for the whole effect, or along a value curve if one is set. Its on-screen meaning depends on what the fixture uses channel 27 for (unverified per fixture).
- **DMX28** (0 to 255): The value (0-255) sent to channel 28 of the model for the whole effect, or along a value curve if one is set. Its on-screen meaning depends on what the fixture uses channel 28 for (unverified per fixture).
- **DMX29** (0 to 255): The value (0-255) sent to channel 29 of the model for the whole effect, or along a value curve if one is set. Its on-screen meaning depends on what the fixture uses channel 29 for (unverified per fixture).
- **DMX3** (0 to 255): The value (0-255) sent to channel 3 of the model for the whole effect, or along a value curve if one is set. Its on-screen meaning depends on what the fixture uses channel 3 for (unverified per fixture).
- **DMX30** (0 to 255): The value (0-255) sent to channel 30 of the model for the whole effect, or along a value curve if one is set. Its on-screen meaning depends on what the fixture uses channel 30 for (unverified per fixture).
- **DMX31** (0 to 255): The value (0-255) sent to channel 31 of the model for the whole effect, or along a value curve if one is set. Its on-screen meaning depends on what the fixture uses channel 31 for (unverified per fixture).
- **DMX32** (0 to 255): The value (0-255) sent to channel 32 of the model for the whole effect, or along a value curve if one is set. Its on-screen meaning depends on what the fixture uses channel 32 for (unverified per fixture).
- **DMX33** (0 to 255): The value (0-255) sent to channel 33 of the model for the whole effect, or along a value curve if one is set. Its on-screen meaning depends on what the fixture uses channel 33 for (unverified per fixture).
- **DMX34** (0 to 255): The value (0-255) sent to channel 34 of the model for the whole effect, or along a value curve if one is set. Its on-screen meaning depends on what the fixture uses channel 34 for (unverified per fixture).
- **DMX35** (0 to 255): The value (0-255) sent to channel 35 of the model for the whole effect, or along a value curve if one is set. Its on-screen meaning depends on what the fixture uses channel 35 for (unverified per fixture).
- **DMX36** (0 to 255): The value (0-255) sent to channel 36 of the model for the whole effect, or along a value curve if one is set. Its on-screen meaning depends on what the fixture uses channel 36 for (unverified per fixture).
- **DMX37** (0 to 255): The value (0-255) sent to channel 37 of the model for the whole effect, or along a value curve if one is set. Its on-screen meaning depends on what the fixture uses channel 37 for (unverified per fixture).
- **DMX38** (0 to 255): The value (0-255) sent to channel 38 of the model for the whole effect, or along a value curve if one is set. Its on-screen meaning depends on what the fixture uses channel 38 for (unverified per fixture).
- **DMX39** (0 to 255): The value (0-255) sent to channel 39 of the model for the whole effect, or along a value curve if one is set. Its on-screen meaning depends on what the fixture uses channel 39 for (unverified per fixture).
- **DMX4** (0 to 255): The value (0-255) sent to channel 4 of the model for the whole effect, or along a value curve if one is set. Its on-screen meaning depends on what the fixture uses channel 4 for (unverified per fixture).
- **DMX40** (0 to 255): The value (0-255) sent to channel 40 of the model for the whole effect, or along a value curve if one is set. Its on-screen meaning depends on what the fixture uses channel 40 for (unverified per fixture).
- **DMX41** (0 to 255): The value (0-255) sent to channel 41 of the model for the whole effect, or along a value curve if one is set. Its on-screen meaning depends on what the fixture uses channel 41 for (unverified per fixture).
- **DMX42** (0 to 255): The value (0-255) sent to channel 42 of the model for the whole effect, or along a value curve if one is set. Its on-screen meaning depends on what the fixture uses channel 42 for (unverified per fixture).
- **DMX43** (0 to 255): The value (0-255) sent to channel 43 of the model for the whole effect, or along a value curve if one is set. Its on-screen meaning depends on what the fixture uses channel 43 for (unverified per fixture).
- **DMX44** (0 to 255): The value (0-255) sent to channel 44 of the model for the whole effect, or along a value curve if one is set. Its on-screen meaning depends on what the fixture uses channel 44 for (unverified per fixture).
- **DMX45** (0 to 255): The value (0-255) sent to channel 45 of the model for the whole effect, or along a value curve if one is set. Its on-screen meaning depends on what the fixture uses channel 45 for (unverified per fixture).
- **DMX46** (0 to 255): The value (0-255) sent to channel 46 of the model for the whole effect, or along a value curve if one is set. Its on-screen meaning depends on what the fixture uses channel 46 for (unverified per fixture).
- **DMX47** (0 to 255): The value (0-255) sent to channel 47 of the model for the whole effect, or along a value curve if one is set. Its on-screen meaning depends on what the fixture uses channel 47 for (unverified per fixture).
- **DMX48** (0 to 255): The value (0-255) sent to channel 48 of the model for the whole effect, or along a value curve if one is set. Its on-screen meaning depends on what the fixture uses channel 48 for (unverified per fixture).
- **DMX5** (0 to 255): The value (0-255) sent to channel 5 of the model for the whole effect, or along a value curve if one is set. Its on-screen meaning depends on what the fixture uses channel 5 for (unverified per fixture).
- **DMX6** (0 to 255): The value (0-255) sent to channel 6 of the model for the whole effect, or along a value curve if one is set. Its on-screen meaning depends on what the fixture uses channel 6 for (unverified per fixture).
- **DMX7** (0 to 255): The value (0-255) sent to channel 7 of the model for the whole effect, or along a value curve if one is set. Its on-screen meaning depends on what the fixture uses channel 7 for (unverified per fixture).
- **DMX8** (0 to 255): The value (0-255) sent to channel 8 of the model for the whole effect, or along a value curve if one is set. Its on-screen meaning depends on what the fixture uses channel 8 for (unverified per fixture).
- **DMX9** (0 to 255): The value (0-255) sent to channel 9 of the model for the whole effect, or along a value curve if one is set. Its on-screen meaning depends on what the fixture uses channel 9 for (unverified per fixture).
- **INVDMX1**: Inverts channel 1: sends 255 minus the slider or curve value. Use it when a fixture's channel works backwards (for example a tilt that points down at high values).
- **INVDMX10**: Inverts channel 10: sends 255 minus the slider or curve value. Use it when a fixture's channel works backwards (for example a tilt that points down at high values).
- **INVDMX11**: Inverts channel 11: sends 255 minus the slider or curve value. Use it when a fixture's channel works backwards (for example a tilt that points down at high values).
- **INVDMX12**: Inverts channel 12: sends 255 minus the slider or curve value. Use it when a fixture's channel works backwards (for example a tilt that points down at high values).
- **INVDMX13**: Inverts channel 13: sends 255 minus the slider or curve value. Use it when a fixture's channel works backwards (for example a tilt that points down at high values).
- **INVDMX14**: Inverts channel 14: sends 255 minus the slider or curve value. Use it when a fixture's channel works backwards (for example a tilt that points down at high values).
- **INVDMX15**: Inverts channel 15: sends 255 minus the slider or curve value. Use it when a fixture's channel works backwards (for example a tilt that points down at high values).
- **INVDMX16**: Inverts channel 16: sends 255 minus the slider or curve value. Use it when a fixture's channel works backwards (for example a tilt that points down at high values).
- **INVDMX17**: Inverts channel 17: sends 255 minus the slider or curve value. Use it when a fixture's channel works backwards (for example a tilt that points down at high values).
- **INVDMX18**: Inverts channel 18: sends 255 minus the slider or curve value. Use it when a fixture's channel works backwards (for example a tilt that points down at high values).
- **INVDMX19**: Inverts channel 19: sends 255 minus the slider or curve value. Use it when a fixture's channel works backwards (for example a tilt that points down at high values).
- **INVDMX2**: Inverts channel 2: sends 255 minus the slider or curve value. Use it when a fixture's channel works backwards (for example a tilt that points down at high values).
- **INVDMX20**: Inverts channel 20: sends 255 minus the slider or curve value. Use it when a fixture's channel works backwards (for example a tilt that points down at high values).
- **INVDMX21**: Inverts channel 21: sends 255 minus the slider or curve value. Use it when a fixture's channel works backwards (for example a tilt that points down at high values).
- **INVDMX22**: Inverts channel 22: sends 255 minus the slider or curve value. Use it when a fixture's channel works backwards (for example a tilt that points down at high values).
- **INVDMX23**: Inverts channel 23: sends 255 minus the slider or curve value. Use it when a fixture's channel works backwards (for example a tilt that points down at high values).
- **INVDMX24**: Inverts channel 24: sends 255 minus the slider or curve value. Use it when a fixture's channel works backwards (for example a tilt that points down at high values).
- **INVDMX25**: Inverts channel 25: sends 255 minus the slider or curve value. Use it when a fixture's channel works backwards (for example a tilt that points down at high values).
- **INVDMX26**: Inverts channel 26: sends 255 minus the slider or curve value. Use it when a fixture's channel works backwards (for example a tilt that points down at high values).
- **INVDMX27**: Inverts channel 27: sends 255 minus the slider or curve value. Use it when a fixture's channel works backwards (for example a tilt that points down at high values).
- **INVDMX28**: Inverts channel 28: sends 255 minus the slider or curve value. Use it when a fixture's channel works backwards (for example a tilt that points down at high values).
- **INVDMX29**: Inverts channel 29: sends 255 minus the slider or curve value. Use it when a fixture's channel works backwards (for example a tilt that points down at high values).
- **INVDMX3**: Inverts channel 3: sends 255 minus the slider or curve value. Use it when a fixture's channel works backwards (for example a tilt that points down at high values).
- **INVDMX30**: Inverts channel 30: sends 255 minus the slider or curve value. Use it when a fixture's channel works backwards (for example a tilt that points down at high values).
- **INVDMX31**: Inverts channel 31: sends 255 minus the slider or curve value. Use it when a fixture's channel works backwards (for example a tilt that points down at high values).
- **INVDMX32**: Inverts channel 32: sends 255 minus the slider or curve value. Use it when a fixture's channel works backwards (for example a tilt that points down at high values).
- **INVDMX33**: Inverts channel 33: sends 255 minus the slider or curve value. Use it when a fixture's channel works backwards (for example a tilt that points down at high values).
- **INVDMX34**: Inverts channel 34: sends 255 minus the slider or curve value. Use it when a fixture's channel works backwards (for example a tilt that points down at high values).
- **INVDMX35**: Inverts channel 35: sends 255 minus the slider or curve value. Use it when a fixture's channel works backwards (for example a tilt that points down at high values).
- **INVDMX36**: Inverts channel 36: sends 255 minus the slider or curve value. Use it when a fixture's channel works backwards (for example a tilt that points down at high values).
- **INVDMX37**: Inverts channel 37: sends 255 minus the slider or curve value. Use it when a fixture's channel works backwards (for example a tilt that points down at high values).
- **INVDMX38**: Inverts channel 38: sends 255 minus the slider or curve value. Use it when a fixture's channel works backwards (for example a tilt that points down at high values).
- **INVDMX39**: Inverts channel 39: sends 255 minus the slider or curve value. Use it when a fixture's channel works backwards (for example a tilt that points down at high values).
- **INVDMX4**: Inverts channel 4: sends 255 minus the slider or curve value. Use it when a fixture's channel works backwards (for example a tilt that points down at high values).
- **INVDMX40**: Inverts channel 40: sends 255 minus the slider or curve value. Use it when a fixture's channel works backwards (for example a tilt that points down at high values).
- **INVDMX41**: Inverts channel 41: sends 255 minus the slider or curve value. Use it when a fixture's channel works backwards (for example a tilt that points down at high values).
- **INVDMX42**: Inverts channel 42: sends 255 minus the slider or curve value. Use it when a fixture's channel works backwards (for example a tilt that points down at high values).
- **INVDMX43**: Inverts channel 43: sends 255 minus the slider or curve value. Use it when a fixture's channel works backwards (for example a tilt that points down at high values).
- **INVDMX44**: Inverts channel 44: sends 255 minus the slider or curve value. Use it when a fixture's channel works backwards (for example a tilt that points down at high values).
- **INVDMX45**: Inverts channel 45: sends 255 minus the slider or curve value. Use it when a fixture's channel works backwards (for example a tilt that points down at high values).
- **INVDMX46**: Inverts channel 46: sends 255 minus the slider or curve value. Use it when a fixture's channel works backwards (for example a tilt that points down at high values).
- **INVDMX47**: Inverts channel 47: sends 255 minus the slider or curve value. Use it when a fixture's channel works backwards (for example a tilt that points down at high values).
- **INVDMX48**: Inverts channel 48: sends 255 minus the slider or curve value. Use it when a fixture's channel works backwards (for example a tilt that points down at high values).
- **INVDMX5**: Inverts channel 5: sends 255 minus the slider or curve value. Use it when a fixture's channel works backwards (for example a tilt that points down at high values).
- **INVDMX6**: Inverts channel 6: sends 255 minus the slider or curve value. Use it when a fixture's channel works backwards (for example a tilt that points down at high values).
- **INVDMX7**: Inverts channel 7: sends 255 minus the slider or curve value. Use it when a fixture's channel works backwards (for example a tilt that points down at high values).
- **INVDMX8**: Inverts channel 8: sends 255 minus the slider or curve value. Use it when a fixture's channel works backwards (for example a tilt that points down at high values).
- **INVDMX9**: Inverts channel 9: sends 255 minus the slider or curve value. Use it when a fixture's channel works backwards (for example a tilt that points down at high values).

Recipes:
- any on the owner's own fixture model: . DMX is a fixture effect: the owner must set up the fixture model and tell you what each channel does before any values are chosen. No recipes are given.

Traps:
- Only the channels the model actually has are written; settings for channel numbers past the model's channel count are ignored.
- On an RGB-type model the channels are grouped in threes into one pixel's red, green and blue, so channel 1 is red of node 1, channel 4 is red of node 2, and so on.
- What each channel number does (pan, tilt, shutter, colour) depends entirely on the fixture's own channel chart, which the owner must set up in the model; never guess it.
- Inv sends 255 minus the value, so an inverted channel at 0 is fully on.

## Duplicate

An exact copy, frame by frame, of whatever effects sit on a chosen layer of another model, played on this model, optionally with this effect's own colours or layer settings swapped in.

- **Duplicate_Layer** (1 to 1000): Which layer of that model to copy, counting from 1. It must exist and hold effects.
- **Duplicate_Model**: Exact full name of the model, submodel or strand to copy (must already have effects). If the name does not exist xLights reports an error and nothing renders.
- **Duplicate_Override_Buffer**: Labelled 'Override duplicated Layer settings'; it replaces the copied effect's buffer settings (render style, rotation, zoom and other B_ settings) with this effect's own.
- **Duplicate_Override_Color**: Use this effect's colour settings other than the palette swatches (brightness, colour value curves and similar) instead of the copied ones.
- **Duplicate_Override_Palette**: Use this effect's own palette colours instead of the copied effect's. The main way to make a second prop echo the first in a different colour.
- **Duplicate_Override_Timing**: Labelled 'Override duplicated Layer Blending settings'; it replaces the copied effect's blending and transition settings (T_ settings) with this effect's own.

Recipes:
- chorus where two matching props should mirror each other in a contrasting colour on second mega tree or matching arch: Duplicate_Model=<exact name of the prop being copied>, Duplicate_Layer=1, Duplicate_Override_Palette=1. Same motion, different colours, and only one prop to edit when the sequence changes.

Traps:
- A Duplicate cannot copy another Duplicate: the render drops it and the prop stays dark.
- The key names do not match their labels: Override_Buffer is the layer (buffer) settings and Override_Timing is the blending settings.
- Renaming or deleting the source model breaks the copy; xLights' check reports the missing model or layer as an error.
- Duplicate copies the source frame by frame, so the Duplicate effect's own start and end only decide when copying happens, not how the copied effect is timed.

## Faces

Mouth shapes (and eyes, and optionally an outline) on a singing-face prop or a matrix face change with the lyrics, so the prop appears to sing.

- **Faces_EyeBlinkDuration** (Short | Normal | Long | Longer): How long each automatic blink lasts: Normal 100 ms, Long 200 ms, Longer 400 ms. 'Short' is not recognised by the code and behaves like Normal.
- **Faces_EyeBlinkFrequency** (Slowest | Slow | Normal | Fast | Fastest): How often Auto eyes blink: about every 8-9 s (Slowest), 6.25-7.25 s (Slow), 4.5-5.5 s (Normal), 2.75-3.75 s (Fast), 1-2 s (Fastest).
- **Faces_Eyes** (Open | Closed | Auto | (off)): Open, Closed, Auto (open, blinking during rests and gaps between words), or (off) for no eyes. Auto looks most alive.
- **Faces_FaceDefinition**: Which face set on the model to use: 'Default' (the model's first defined face), 'Rendered', or the exact name of a face defined on that prop in the layout. Read it from the layout; never invent one.
- **Faces_Fade**: With Suppress when not singing and Lead In/Out Frames set, the face fades in and out over those frames instead of switching on and off.
- **Faces_LeadFrames** (0 to 1000): With Suppress when not singing: keep the face lit this many frames before a phoneme starts and after it ends, so it doesn't blink off between close words.
- **Faces_Outline**: Also lights the face outline. On node-based faces the outline uses palette colour 3 unless the face defines its own colours.
- **Faces_Phoneme** (AI | E | FV | L | MBP | O | U | WQ | etc | rest | (off)): One fixed mouth shape held for the whole effect (AI, E, FV, L, MBP, O, U, WQ, etc, rest, (off)). If this key is present the timing track is ignored, so leave it out for lip-sync.
- **Faces_SuppressShimmer**: Phonemes whose name ends in '-shimmer' normally make the mouth flicker (lit 150 ms of every 200 ms); this turns that flicker off.
- **Faces_SuppressWhenNotSinging**: The face goes dark whenever the timing track's phoneme row has nothing at that moment, so it only lights while singing. Only works in timing-track mode, with a three-row lyric track.
- **Faces_TimingTrack**: Name of the lyric timing track to lip-sync from. It must be broken down into phrases, words and phonemes (three rows); xLights reads the mouth shapes from the third row.
- **CHECKBOX_Faces_TransparentBlack**: Picture (matrix) faces only: near-black pixels of the face images are left see-through so the layer below shows through.
- **TEXTCTRL_Faces_TransparentBlack** (0 to 300): Threshold for Transparent Black: pixels whose red+green+blue add up to this number or less become see-through (0 = only pure black; 300 of a possible 765 also drops dark greys).
- **Faces_UseState**: With Show outline on, the name of a model state whose (custom-coloured node-range) nodes are lit as the outline instead.

Recipes:
- any sung section (verse or chorus) on singing-face prop or matrix face: Faces_Eyes=Auto, Faces_EyeBlinkFrequency=Normal, Faces_EyeBlinkDuration=Normal, Faces_Outline=1, Faces_SuppressWhenNotSinging=1, Faces_LeadFrames=4, Faces_Fade=1. Lip-sync needs E_CHOICE_Faces_TimingTrack set to the owner's lyric track after it has been broken into phonemes, and no E_CHOICE_Faces_Phoneme key; the face definition comes from the prop's layout.
- instrumental break while the face stays on stage on singing-face prop: Faces_Phoneme=rest, Faces_Eyes=Auto, Faces_Outline=1. A closed mouth that keeps blinking reads as 'listening' rather than switched off.

Traps:
- There is no 'Auto' phoneme choice in the source. Automatic lip-sync means a three-row lyric timing track whose phoneme row xLights generated; 'Auto' exists only for Eyes.
- If E_CHOICE_Faces_Phoneme is present, even as the default 'AI', the timing track is never read; xLights itself writes only one of the two.
- A timing track without the phoneme (third) row renders the mouth at 'rest' for the whole effect, and Suppress when not singing keeps it dark.
- Node-based faces (single-node, node-range) do not render on a model group at all; only picture faces work on groups.
- Buffer rotation, zoom, sub-buffers or other transforms on a node-based face trigger a warning and may light the wrong nodes.
- Face picture files more than 10 times bigger than the prop make xLights resize heavily on every render (slow).
- Without a timing track, Eye Blink Duration is ignored and blinks are always about 100 ms.

## Fan

Spinning blades or rays from a centre point, like a ceiling fan or pinwheel, each blade striped through the palette colours. Blades can grow out at the start and shrink back at the end.

- **Fan_Accel** (-10 to 10): Positive starts slow and speeds up; negative starts fast and slows down; 0 is steady. Good for builds (positive) and landings (negative).
- **Fan_Blade_Angle** (-360 to 360): Twist from hub to tip in degrees. 0 gives straight spokes, 90 the default curve, high or negative values spiral strongly the other way.
- **Fan_Blade_Width** (5 to 100): How much of each blade's slice of the circle is lit. 100 = blades touch (no gaps); low values give thin spokes.
- **Fan_Blend_Edges**: Soft edges: each strip fades from its centre to its sides. Off gives hard-edged blades.
- **Fan_CenterX** (0 to 100): Horizontal position of the hub, 50 = centre. Move it to put the hub at a corner or edge.
- **Fan_CenterY** (0 to 100): Vertical position of the hub, 50 = centre.
- **Fan_Duration** (0 to 100): Percent of the effect the blades are at full length. The rest is split between growing out at the start and shrinking at the end; 100 means always full.
- **Fan_Element_Width** (5 to 100): How much of each strip is lit. 100 = solid; lower adds dark gaps inside the blade.
- **Fan_End_Radius** (0 to 2500): Outer radius of the blades. With Scale to Buffer on, 100 reaches the edge of the larger side and about 141 fills the corners; the default 10 is a small fan in the middle.
- **Fan_Num_Blades** (1 to 16): How many blades. 1-3 reads as bold sweeps; 8-16 becomes a busy pinwheel.
- **Fan_Num_Elements** (1 to 4): Splits each colour band in a blade into this many separate strips with gaps between.
- **Fan_Reverse**: Spins the other way.
- **Fan_Revolutions** (0 to 3600): Total rotation over the whole effect in degrees (360 = one turn). Because it is per effect, the same value spins faster on a shorter effect.
- **Fan_Scale**: On: radii are a percent of the prop size, so the look carries across props. Off: radii are in pixels, which is why the slider goes to 2500.
- **Fan_Start_Angle** (0 to 360): Rotates where the blades sit at the start, in degrees. Use it to line up blades between back-to-back Fan effects.
- **Fan_Start_Radius** (0 to 2500): Inner radius of the blades. 0-1 runs them right to the hub; higher leaves a hollow centre so it looks like a spinning ring.

Recipes:
- chorus downbeat or big hit on mega tree: Fan_Num_Blades=4, Fan_End_Radius=141, Fan_Start_Radius=0, Fan_Revolutions=360, Fan_Duration=60, Fan_Accel=-5, Fan_Blade_Width=50. Blades burst out, spin fast then slow, and pull back in: a hit that lands and settles.
- build into a drop on matrix: Fan_Num_Blades=8, Fan_End_Radius=141, Fan_Revolutions=1440, Fan_Accel=7, Fan_Duration=100, Fan_Blade_Angle=180. A twisted pinwheel that keeps speeding up matches rising tension.
- steady groove in a verse on matrix: Fan_Num_Blades=3, Fan_Start_Radius=60, Fan_End_Radius=100, Fan_Revolutions=720, Fan_Duration=100, Fan_Num_Elements=3, Fan_Element_Width=60. A hollow spinning ring of striped segments gives steady motion without filling the prop.
- big hit from a corner on matrix: Fan_CenterX=0, Fan_CenterY=0, Fan_End_Radius=250, Fan_Num_Blades=6, Fan_Revolutions=180, Fan_Duration=40. Rays sweep in from the corner like a searchlight burst; pair two mirrored corners on twin props.

Traps:
- The default End Radius of 10 (with Scale on) is only a small spot in the middle of the prop; raise it to 100 or more to fill it.
- Start Radius larger than End Radius is simply swapped, and equal radii draw a one-pixel ring or nothing.
- Revolutions is total degrees for the whole effect, not a speed: stretching the effect slows the spin.
- With Scale to Buffer off, radii are pixels, so a value tuned on a big matrix is far too large or small on another prop.
- On a single-line prop the blades become a moving dot pattern that reads as flicker.

## Fill

The prop fills with colour from one edge, like liquid rising in a glass. On its own it is a static solid fill; it only rises or drains when a value curve is put on Position.

- **Fill_Band_Size** (0 to 250): Splits the fill into stripes of each palette colour, this many pixels wide (0 = no stripes). Only shows when Change Color based on Time is on.
- **Fill_Color_Time**: Off (default): the fill is a gradient through the palette along the fill direction. On: the whole fill is one colour that blends through the palette over the effect's time, or palette stripes when Band Size is above 0.
- **Fill_Direction** (Up | Down | Left | Right): Which edge the fill grows from: Up starts at the bottom, Down at the top, Left at the right edge moving left, Right at the left edge moving right.
- **Fill_Offset** (0 to 100): Moves the starting edge of the fill in from its side, in pixels by default or in percent of the prop when Offset in Pixels is off. A value curve on it makes stripes crawl.
- **Fill_Offset_In_Pixels**: On (default): Offset counts pixels and wraps around the prop size. Off: Offset is a percentage of the prop's height or width.
- **Fill_Position** (0 to 100): How full the prop is, 0-100 percent; the default 100 is completely full. Put a rising value curve on it for a fill-up, a falling one for a drain.
- **Fill_Skip_Size** (0 to 250): Black gap in pixels between stripes. Like Band Size, it only shows when Change Color based on Time is on.
- **Fill_Wrap**: On (default): when Offset is set, the fill starts at the offset and wraps round past the far edge back to the start side. Off: it only fills from the offset to the far edge.

Recipes:
- build into a drop (last bar before it) on mega tree: Fill_Direction=Up, Fill_Position=ramp 0 100, Fill_Color_Time=0, Fill_Wrap=1. Position ramps 0 to 100 across the effect, so the tree fills bottom to top exactly on the build and is full on the drop. Start and end the effect on the build's bar lines.
- chorus downbeat hit, one beat long on roofline: Fill_Direction=Right, Fill_Position=100, Fill_Color_Time=0. A static full fill with a two-colour palette is a solid gradient flash across the house line on the hit.
- steady groove verse on matrix or window outline: Fill_Direction=Up, Fill_Position=100, Fill_Color_Time=1, Fill_Band_Size=3, Fill_Skip_Size=2, Fill_Wrap=1, Fill_Offset=ramp 0 100. Palette stripes with black gaps; Offset ramps 0 to 100 so the stripes climb continuously.

Traps:
- With default settings and no value curve, Fill is just a solid block of colour that never moves.
- Band Size and Skip Size do nothing unless Change Color based on Time is on: with it off, the gradient colour overwrites every band and gap.
- Change Color based on Time on with Band Size 0 and a one-colour palette is identical to a plain On effect.
- Left fills from the right edge toward the left and Right from the left edge toward the right; the name is the direction of travel, not the starting side.

## Fire

Flickering flames rising from one edge of the prop, dark red at the tips through orange to yellow at the base. It uses its own fire colours, not the palette.

- **Fire_GrowWithMusic**: Flame height follows the loudness of the music each frame (10 percent when silent up to 100 at full volume), replacing Height and Growth Cycles. Needs the song's audio.
- **Fire_GrowthCycles** (0.0 to 20.0): Number of times (0-20) the flames surge up and settle back during the effect, adding up to 50 points of height at each peak. 0 holds a steady height; match it to beats or bars for flames that breathe with the music.
- **Fire_Height** (1 to 100): How far the flames reach, as a percentage of the prop. Low (10-30) is a low smoulder along the edge; high (70-100) licks the whole prop.
- **Fire_HueShift** (0 to 100): Shifts the flame colours around the colour wheel by up to a full turn. Around 30-40 gives green flames, 50-70 blue to violet 'ice fire', higher values approach magenta and clip at red.
- **Fire_Location** (Bottom | Top | Left | Right): Which edge the flames grow from: Bottom, Top, Left or Right.

Recipes:
- intense rock chorus on matrix: Fire_GrowWithMusic=1, Fire_Location=Bottom, Fire_HueShift=0. Flames leap with each loud hit and drop back between them, so the prop reacts to the song by itself.
- warm, slow ballad verse on mega tree: Fire_Height=35, Fire_GrowthCycles=0, Fire_Location=Bottom. Low steady glow at the base reads as a hearth rather than an inferno.
- build into a drop, four surges across four bars on flat tree or matrix: Fire_Height=40, Fire_GrowthCycles=4, Fire_Location=Bottom. Each surge peaks once per bar when the effect spans exactly four bars.
- cold or eerie section on matrix: Fire_Height=60, Fire_HueShift=60, Fire_Location=Top. Blue-violet flames hanging down from the top look like icy drips rather than fire.

Traps:
- Fire ignores the colour palette entirely; the only colour control is Hue Shift.
- Grow with music silently overrides Height and Growth Cycles, and xLights warns when there is no audio to follow.
- With Growth Cycles above 0 the flame height can go past 100 percent at the peaks; a high Height plus cycles mostly just fills the prop.
- On a single line of pixels (a roofline or one string) there is no room for flames to rise; it shows as random red-orange flicker.

## Fireworks

Bursts of coloured sparks explode outward from points on the prop, fade as they spread and, with gravity, droop and fall like real fireworks.

- **FIRETIMING**: Fire bursts on the marks of a chosen timing track instead of at random times; Number of Explosions is then ignored.
- **FIRETIMINGTRACK**: Name of the timing track to fire on (beats, onsets or hand-placed hits). Required when Fire with timing track is ticked.
- **Fireworks_Count** (1 to 100): Sparks per burst (1-100). Low for sparse sparks on small props; high for a dense full burst on matrices and trees.
- **Fireworks_Explosions** (1 to 50): How many bursts, at random times spread over the effect (random mode only). Scale it to the effect length: several a second reads as a finale, one or two a bar as accents.
- **Fireworks_Fade** (1 to 100): How long sparks live: they fade to black after Fade/2 frames (50 = 25 frames, 1.25 s at 20 fps but only 0.6 s at 40 fps).
- **Fireworks_Gravity**: Sparks curve downward and fall like real fireworks; off, they fly straight out in all directions until they fade or leave the prop.
- **Fireworks_HoldColour**: Each burst keeps the palette colour it was born with; off, it follows that palette slot if the colour changes during the effect. Only matters with changing palette colours.
- **Fireworks_Sensitivity** (0 to 100): Trigger level (0-100) of loudness for Fire with music. Lower fires on quieter passages; higher only on the biggest hits.
- **Fireworks_UseMusic**: Fires when the song's loudness passes the Trigger level; while it stays loud it fires again every 20 frames (1 s at 20 fps, 0.5 s at 40 fps).
- **Fireworks_Velocity** (1 to 10): Burst speed, up to this many pixels per frame (1-10). 1-3 suits small props; higher on a small prop throws the sparks off the edge almost at once.
- **SLIDER_Fireworks_XLocation** (-1 to 100): Where bursts happen across the prop, in percent of width; -1 = a random spot in the middle half. Fix it (e.g. 50) to aim every burst at one place.
- **TEXTCTRL_Fireworks_XLocation**: Text-box twin of the X Location slider. xLights reads the slider key first and uses this only if the slider key is missing; keep both the same.
- **SLIDER_Fireworks_XVelocity** (-100 to 100): Sideways drift of the whole burst, like wind (-100 left to 100 right; 100 is 3 pixels a frame).
- **TEXTCTRL_Fireworks_XVelocity**: Text-box twin of the X Velocity slider; the slider key wins when both are present.
- **SLIDER_Fireworks_YLocation** (-1 to 100): Burst height in percent of the prop's height; -1 = a random height in the middle half.
- **TEXTCTRL_Fireworks_YLocation**: Text-box twin of the Y Location slider; the slider key wins when both are present.
- **SLIDER_Fireworks_YVelocity** (-100 to 100): Up or down drift of the whole burst (positive drifts up and fights gravity, negative pushes down).
- **TEXTCTRL_Fireworks_YVelocity**: Text-box twin of the Y Velocity slider; the slider key wins when both are present.

Recipes:
- finale or celebration (two bars) on matrix or mega tree: Fireworks_Explosions=8, Fireworks_Count=80, Fireworks_Velocity=4, Fireworks_Fade=60, Fireworks_Gravity=1, SLIDER_Fireworks_XLocation=-1, TEXTCTRL_Fireworks_XLocation=-1, SLIDER_Fireworks_YLocation=-1, TEXTCTRL_Fireworks_YLocation=-1. Lots of big drooping bursts at random spots reads as a real fireworks finale.
- drum hits through a chorus on matrix: Fireworks_UseMusic=1, Fireworks_Sensitivity=70, Fireworks_Count=50, Fireworks_Velocity=3, Fireworks_Fade=40, Fireworks_Gravity=1. A high trigger level fires only on the loud hits, so the bursts follow the drums.
- big single hit exactly on the downbeat on whole-house 2D group: FIRETIMING=1, SLIDER_Fireworks_XLocation=50, TEXTCTRL_Fireworks_XLocation=50, SLIDER_Fireworks_YLocation=60, TEXTCTRL_Fireworks_YLocation=60, Fireworks_Count=100, Fireworks_Velocity=6, Fireworks_Fade=80. Random mode can't hit a beat exactly; set E_CHOICE_FIRETIMINGTRACK to the owner's hit or beat track so one huge centred burst lands on the mark.
- build into a drop on matrix: Fireworks_Explosions=30, Fireworks_Count=25, Fireworks_Velocity=2, Fireworks_Fade=30, Fireworks_Gravity=0. Many small short-lived pops crackling faster reads as rising energy; switch to something big on the drop.

Traps:
- In timing-track mode a burst fires at both the start and the end of every mark. Isolated short marks give two bursts close together; back-to-back marks give one per boundary.
- In random mode the burst times are random and can bunch up or miss the beat; use a timing track for anything that must land on a hit.
- Fire with timing track ticked but no track chosen falls back to random mode, and the effect check reports an error. Fire with music with no audio loaded is also an error.
- Fade, Velocity and drift are per frame, so the same settings look faster and shorter-lived at 40 fps than at 20 fps.
- On a prop one pixel tall the bursts all start on that row and sparks leave it almost at once, so it reads as a brief flicker; use 2D props (unverified on screen).
- When a slider key and its text-box twin disagree, the slider value is used.

## Galaxy

A glowing spiral arm that sweeps round and outward (or inward) from a centre point, with a bright head and a tail fading through the palette colours.

- **Galaxy_Accel** (-10 to 10): Positive starts slow and speeds up; negative starts fast and slows down.
- **Galaxy_Blend_Edges**: On: the arm's faded edges are blended onto earlier coils and whatever is below. Off: the arm is drawn straight on, so overlapping coils overwrite each other (unverified how different it looks).
- **Galaxy_CenterX** (0 to 100): Horizontal position of the spiral's centre, 50 = middle.
- **Galaxy_CenterY** (0 to 100): Vertical position of the spiral's centre, 50 = middle.
- **Galaxy_Duration** (0 to 100): Head Duration: the bigger it is, the shorter the tail. 0 leaves a tail as long as the whole spiral; 100 leaves only the head.
- **Galaxy_End_Radius** (0 to 250): Radius the spiral reaches at its end; larger than Start makes it spiral outward. The default 10 stays tiny in the middle.
- **Galaxy_End_Width** (0 to 255): Thickness of the arm at the end radius; make it bigger than Start Width for an arm that fattens as it grows.
- **Galaxy_Inward**: Draws the spiral from the outside in, so the head is the newest, inner end.
- **Galaxy_Reverse**: Spins the other way (mirror image).
- **Galaxy_Revolutions** (0 to 3600): How far the arm winds over the effect, in degrees (360 = one turn). More turns = tighter coils and faster motion.
- **Galaxy_Scale**: On: radius and width are a percent of the prop. Off: they are pixels.
- **Galaxy_Start_Angle** (0 to 360): Rotates where the spiral starts, in degrees.
- **Galaxy_Start_Radius** (0 to 250): Radius where the spiral begins. With Scale on, 100 is the edge of the larger side.
- **Galaxy_Start_Width** (0 to 255): Thickness of the arm at the start radius. With Scale on, 100 equals the full size of the larger side, so 5-20 is typical.

Recipes:
- build into a chorus on mega tree: Galaxy_Start_Radius=1, Galaxy_End_Radius=120, Galaxy_Start_Width=5, Galaxy_End_Width=40, Galaxy_Revolutions=1080, Galaxy_Duration=20, Galaxy_Accel=5. A spiral that widens and speeds up toward the edge sells a rising build.
- drop or downbeat landing on matrix: Galaxy_Start_Radius=120, Galaxy_End_Radius=1, Galaxy_Start_Width=30, Galaxy_End_Width=5, Galaxy_Revolutions=720, Galaxy_Duration=50, Galaxy_Inward=1, Galaxy_Accel=-5. The arm whips in from the edge fast, then settles in the centre.
- long sustained chord or atmospheric intro on matrix: Galaxy_End_Radius=100, Galaxy_Start_Width=10, Galaxy_End_Width=20, Galaxy_Revolutions=360, Galaxy_Duration=0. One slow turn with a full-length tail draws a whole galaxy slowly.

Traps:
- Revolutions 0 renders nothing at all.
- The default End Radius 10 keeps the whole spiral as a small knot in the middle; raise it to around 100 to use the prop.
- Head Duration 100 leaves no tail, which looks like a dot circling rather than a galaxy.
- Revolutions is total for the effect, not a speed: a longer effect spins slower.
- Very high Revolutions with wide arms draws many overlapping steps and can render slowly on big matrices (unverified).

## Garlands

Rows of swagged garland lines drop in and stack up from one edge, like strands being hung one by one, until the prop is full; the rows are coloured as a gradient of the palette from one end to the other.

- **Garlands_Cycles** (0.0 to 20.0): How many times the fill-up repeats over the effect (0-20). 1 fills once by the end; 4 fills four times; 0 freezes it at the start.
- **Garlands_Direction** (Up | Down | Left | Right | Up then Down | Down then Up | Left then Right | Right then Left): Which edge the garlands stack against: Up piles from the bottom, Down from the top, Left and Right sideways. The 'then' choices fill and then empty again in each cycle.
- **Garlands_Spacing** (1 to 100): How far apart the rows start, as a percent of the prop's height (minimum 2 pixels). Low packs rows close so the stack builds quickly; high spreads them so each row falls a long way in.
- **Garlands_Type** (0 to 4): The garland shape, 0-4: 0 straight lines, 1 shallow scallops (2-pixel dip), 2 deeper scallops (4-pixel dip), 3 deep wide swags (6-pixel dip), 4 small zigzag notches. Deeper shapes need a taller prop to read.

Recipes:
- verse build over 4-8 bars on mega tree: Garlands_Type=2, Garlands_Spacing=10, Garlands_Cycles=1, Garlands_Direction=Up. Swags hang one at a time from the bottom up so the tree is decorated by the end of the phrase.
- bouncy chorus on matrix: Garlands_Type=3, Garlands_Spacing=20, Garlands_Cycles=2, Garlands_Direction=Up then Down. Fill-and-empty twice gives a pulse that can be lined up to phrase lengths.
- busy instrumental break on large house group or wide matrix: Garlands_Type=1, Garlands_Spacing=5, Garlands_Cycles=4, Garlands_Direction=Left then Right. Quick sideways stacking with shallow scallops keeps movement going without strobing.

Traps:
- Cycles 0 never moves: the rows sit where they start and most of the prop stays dark.
- On a one-pixel-high line (roofline, arch, single string) there is nothing to stack, so it looks like a single flash; use it on trees, matrices or tall groups.
- The swag dip is a fixed number of pixels (2-6), so on a short prop deep types look like jagged noise and on a very tall prop they look almost straight.

## Glediator

Plays back a pre-recorded pixel animation file (a raw .gled or .out file in full colour, or a .csv in shades of grey) on the prop, frame by frame.

- **Glediator_DurationTreatment** (Normal | Loop | Slow/Accelerate): What happens when the effect and the recording differ in length: Normal plays once at recorded speed then goes dark; Loop restarts it; Slow/Accelerate stretches or squeezes the recording to exactly fill the effect.
- **Glediator_Filename**: Path to the recorded file (.gled, .out or .csv), ideally inside the show folder. Missing file is an error; outside the show folder is a warning.

Recipes:
- any section the owner already has a recording for on matrix: Glediator_Filename=<path the owner gives>, Glediator_DurationTreatment=Slow/Accelerate. Fits the recording exactly to the section's length so it ends on the section change.

Traps:
- The .gled and .out readers assume the file was recorded at exactly this prop's width and height (3 bytes per pixel per frame); a file from a different size plays scrambled, and the log only notes the size 'looks suspicious'.
- A .csv file is played as greyscale (each value goes to red, green and blue alike), not in colour.
- In Normal mode, once the recording runs out the prop goes dark for the rest of the effect.
- Never invent a file name; ask the owner which recording to use.

## Guitar

Horizontal string lanes light up, as a solid bar or a vibrating wave, when notes from a note timing track play; higher fret positions light shorter lengths, like looking at a guitar neck from the side.

- **BaseWaveFactor** (1 to 100): Base Wavelength for Wave mode (the value is divided by 10). Lower gives tighter, wigglier waves; higher gives longer, smoother ones.
- **Collapse**: The lit string gets thinner over the note's length, like a vibration dying away.
- **Fade**: Each note fades out over its length instead of staying full bright until it ends.
- **Guitar_MIDITrack_APPLYLAST**: The timing track holding the notes. Labels can be note names (like E4), chord names, or string/fret codes like S1P3, typically from a MIDI or note-detection import; without it nothing lights.
- **Guitar_Type** (Guitar | Bass Guitar | Banjo | Violin): Instrument: sets how many string lanes there are and how notes are mapped onto strings and frets (Guitar, Bass Guitar, Banjo, Violin).
- **MaxFrets** (8 to 30): Fret Count: how many fret positions the width is split into (8-30). Fewer frets means bigger jumps in lit length between notes.
- **ShowStrings**: Idle strings are drawn as thin lines in their colour so the neck is always visible; off, only playing strings light.
- **StringAppearance** (On | Wave): On = a solid bar along the playing string; Wave = a moving sine-wave line that looks like a vibrating string.
- **StringWaveFactor** (0 to 100): Vary Wavelength By String for Wave mode (divided by 10): 0 = every string the same wavelength; higher makes each string's wave differ more.
- **VaryWaveLengthOnFret**: In Wave mode, each fret changes the wavelength a little (0.3 per fret) so notes along the neck look different.

Recipes:
- guitar solo or riff on matrix: Guitar_Type=Guitar, StringAppearance=Wave, ShowStrings=1, Fade=1, BaseWaveFactor=10, StringWaveFactor=20, MaxFrets=19, Guitar_MIDITrack_APPLYLAST=<the owner's note track for the guitar part>. Vibrating strings over a visible neck sell the guitar; set E_CHOICE_Guitar_MIDITrack_APPLYLAST to the owner's note track for that instrument.
- bass line in a verse on matrix or a stacked group of horizontal lines: Guitar_Type=Bass Guitar, StringAppearance=On, Collapse=1, MaxFrets=12, ShowStrings=0, Guitar_MIDITrack_APPLYLAST=<the owner's note track for the bass part>. Four thick lanes that thin out as each note decays follow the bass; needs a note track of the bass part.

Traps:
- It needs a timing track with note, chord or string/fret labels; a plain beat track with empty labels draws nothing.
- With Bass Guitar, chord-name labels are looked up in the guitar chord list (the code checks for 'Bass', not 'Bass Guitar'); single note labels are fine.
- Each string gets the prop height divided by the number of strings, so on a prop one pixel tall all lanes land on the same row.
- Base Wavelength, Vary Wavelength By String and Vary Wavelength By Fret only affect Wave mode.
- String/fret labels with a fret above Fret Count are dropped.

## Kaleidoscope

Takes a small patch of whatever is on the layers below and mirrors it outward again and again across the prop, like a kaleidoscope. It has no colours or motion of its own.

- **Kaleidoscope_Rotation** (0 to 359): Rotates the mirror lines in degrees. A value curve on it makes the whole pattern turn.
- **Kaleidoscope_Size** (2 to 100): Size of the source cell in pixels (not percent). Small values repeat a tiny patch many times for fine detail; large values repeat a big piece a few times.
- **Kaleidoscope_Type** (Triangle | Square): Shape of the mirror cell: Triangle (three-way mirroring) or Square (four-way tiling). Triangle looks more like a real kaleidoscope.
- **Kaleidoscope_X** (0 to 100): Horizontal centre of the source cell, as a percent of width. Move it to sample a different part of the layer below.
- **Kaleidoscope_Y** (0 to 100): Vertical centre of the source cell, as a percent of height.

Recipes:
- psychedelic bridge on matrix: Kaleidoscope_Type=Triangle, Kaleidoscope_Size=10, Kaleidoscope_X=50, Kaleidoscope_Y=50. Put a moving effect such as Plasma or Butterfly on the layer beneath and turn on Canvas; it turns into a mirrored mandala.
- chorus with busy texture on matrix: Kaleidoscope_Type=Square, Kaleidoscope_Size=6, Kaleidoscope_X=30, Kaleidoscope_Y=60. Square tiling of a small off-centre patch makes a tiled pattern from a simple effect below.
- instrumental break on mega tree: Kaleidoscope_Type=Triangle, Kaleidoscope_Size=20, Kaleidoscope_Rotation=45. A larger cell keeps the underlying effect recognisable while adding symmetry; add a value curve on Rotation for slow turning.

Traps:
- It only works with Canvas mode turned on in that layer's blending settings (layer setting T_CHECKBOX_Canvas=1); xLights warns that without it the effect does nothing.
- It needs a lit effect on a layer below it on the same prop; over an empty layer it shows nothing.
- Hexagon is listed as a choice but is not implemented in the render code, so it draws nothing.
- Size is in pixels, so the same value looks very different on a small prop and a big matrix.

## Life

Conway-style 'game of life': random coloured pixels breed, spread and die by simple neighbour rules, giving organic crawling clusters that change every generation.

- **Life_Count** (0 to 100): How many live cells it starts with, as a share of the prop: 100 seeds about half the pixels, 50 about a quarter, 0 just one cell. Changing it mid-effect reseeds from scratch.
- **Life_Seed** (0 to 4): Labelled Type: the rule set, 0-4. 0 is classic life (B3/S23); 1 is B35/S236; 2 is B357/S1358; 3 is B378/S235678; 4 is B25678/S5678, which spreads fastest and fills in. How each set looks beyond the rule is (unverified).
- **Life_Speed** (1 to 30): About how many generations per second (1-30), capped at one generation per frame. Low gives a slow evolving pattern; high is a fast churning texture.

Recipes:
- instrumental break on matrix: Life_Count=40, Life_Seed=0, Life_Speed=8. Classic rules at a moderate pace give recognisable crawling clusters on a dense grid.
- high-energy chorus on mega tree: Life_Count=30, Life_Seed=4, Life_Speed=20. The fast-spreading rule set at high speed fills the tree with busy moving colour.
- glitchy synth section on matrix: Life_Count=60, Life_Seed=2, Life_Speed=15. A chaotic rule set reads as digital noise that fits electronic textures (unverified look).

Traps:
- On a one-pixel-high line each cell has at most two live neighbours, so the classic rule (birth needs 3) dies out almost immediately and the prop goes dark.
- Count 0 seeds a single cell, which dies on the first generation: a blank effect.
- The pattern is random and not tied to the beat; it suits texture passages, not hits.
- The edges wrap around (left touches right, top touches bottom), so clusters crawl off one side and appear on the other.

## Lightning

A single jagged bolt in the first palette colour that zig-zags from the top down (or bottom up), redrawn with fresh random jags every frame so it crackles, optionally with a forked branch.

- **ForkedLightning**: Adds a second branch splitting off along the lower half of the bolt. Fuller, more dramatic strike.
- **Lightning_BOTX** (-50 to 50): Labelled 'X Movement': drifts the whole bolt sideways by a tenth of this many pixels per frame. Small values (1-3) sweep the bolt across; larger values push it off the prop within a fraction of a second.
- **Lightning_Direction** (Up | Down): Down starts the bolt at the top and strikes downward; Up starts at the bottom and climbs.
- **Lightning_TopX** (-50 to 50): Moves the bolt's starting point left or right of centre, in pixels (-50 to 50).
- **Lightning_TopY** (0 to 100): Moves the starting point inward in pixels: down from the top for Down, up from the bottom for Up.
- **Lightning_WIDTH** (1 to 7): Actual line thickness: draws this many pixels to each side of the bolt line, so 1 is about 3 pixels wide and 7 about 15.
- **Number_Bolts** (1 to 50): Labelled 'Number of Segments': how many zig-zag steps the bolt takes over the prop's height. More steps give a finer, more jagged bolt; keep it below the prop's height in pixels.
- **Number_Segments** (1 to 20): Labelled 'Width of Bolt' but it is really how far each zig-zag swings sideways, in pixels. 1-3 is a nearly straight bolt; 8+ a wild wide one.

Recipes:
- single huge hit or cymbal crash (effect 0.2-0.5 s) on matrix: Lightning_Direction=Down, Number_Bolts=12, Number_Segments=6, Lightning_WIDTH=1, ForkedLightning=1. A forked strike that appears and is gone with the hit; use white or pale blue as colour 1.
- storm section, several short strikes on accents on mega tree: Lightning_Direction=Down, Number_Bolts=8, Number_Segments=3, Lightning_WIDTH=2. Thicker, tighter bolt reads on a tree's coarse columns; place separate short effects on each accent and vary Top X between them.
- rising energy into a drop on matrix: Lightning_Direction=Up, Number_Bolts=10, Number_Segments=5, Lightning_WIDTH=1, Lightning_BOTX=2. A bolt climbing from the ground and sliding sideways feels like charge building.

Traps:
- Two labels are misleading: 'Number of Segments' is E_SLIDER_Number_Bolts and 'Width of Bolt' is E_SLIDER_Number_Segments (sideways jag); real thickness is E_SLIDER_Lightning_WIDTH.
- The bolt stays on screen for the whole effect, re-jagging every frame. For a flash, make the effect itself short; a long Lightning effect is a constantly sizzling line, not repeated strikes.
- If Number of Segments is larger than the prop's height in pixels the step size rounds to zero and the bolt collapses into a sideways scribble.
- Only the first palette colour is used.
- On a single-row prop (roofline, one string) there is no height for a bolt; it becomes a smear (unverified on screen).

## Lines

Straight-line shapes bounce around the prop like an old screensaver, each in its own palette colour, optionally leaving fading echo copies behind.

- **Lines_FadeTrails**: Echo copies get dimmer the older they are; off, every echo is full brightness, which looks busier. Only matters when Trails is above 0.
- **Lines_Objects** (1 to 20): How many separate bouncing shapes (1-20); each takes the next palette colour.
- **Lines_Segments** (2 to 6): Points: corners per shape (2-6). 2 is a single bouncing line, 3 a triangle, more gives tangled polygons.
- **Lines_Speed** (1 to 10): Pixels each corner moves per frame (1-10). Because it is per frame, the same value is twice as fast at 40 fps as at 20 fps.
- **Lines_Thickness** (1 to 10): Line thickness in pixels (1-10). 1-2 on small matrices; thicker reads better from the street on big ones.
- **Lines_Trails** (0 to 10): How many echo copies follow each shape (0-10). Echoes are one frame apart, so at low speed they bunch into a thick smear.

Recipes:
- energetic chorus (one or two bars) on matrix: Lines_Objects=3, Lines_Segments=3, Lines_Speed=3, Lines_Thickness=2, Lines_Trails=4, Lines_FadeTrails=1. Three coloured triangles with comet-like echoes fill the matrix with motion without turning to mush.
- quirky bridge or breakdown on whole-house 2D group: Lines_Objects=1, Lines_Segments=2, Lines_Speed=2, Lines_Thickness=3, Lines_Trails=6, Lines_FadeTrails=1. One thick line sweeping across the whole house is a simple, readable change of texture.
- fast drum fill on matrix: Lines_Objects=6, Lines_Segments=4, Lines_Speed=8, Lines_Thickness=1, Lines_Trails=0. Many fast thin shapes read as frantic energy; keep it to the length of the fill.

Traps:
- Speed and Trails count frames, so the look changes with the sequence frame rate.
- Trails at Speed 1 stack almost on top of each other and look like one thick line.
- Starting positions and angles are random, so two renders do not look identical (unverified whether the random seed is fixed).
- On a prop one pixel tall the shapes collapse to flickering segments along the line; Lines needs a 2D prop (unverified on screen).
- With more Objects than palette colours the colours repeat.

## Liquid

A physics simulation of coloured fluid: particles pour from up to four emitters, fall under gravity, splash and pool against the prop's edges.

- **BottomBarrier**: Adds a floor so liquid pools and fills up from the bottom (on by default). Off lets it drain out of the prop.
- **Despeckle** (0 to 4): Fills dark holes surrounded by lit pixels so the liquid looks solid. 0 is off; 1 fills only holes with no dark neighbours, 4 fills holes with up to three dark neighbours (more filling).
- **Direction1** (0 to 360): Emitter 1 spray direction in degrees: 0 right, 90 up, 180 left, 270 down.
- **Direction2** (0 to 360): Emitter 2 spray direction in degrees.
- **Direction3** (0 to 360): Emitter 3 spray direction in degrees.
- **Direction4** (0 to 360): Emitter 4 spray direction in degrees.
- **Enabled2**: Turns on emitter 2 (emitter 1 is always on). Each enabled emitter takes the next palette colour.
- **Enabled3**: Turns on emitter 3.
- **Enabled4**: Turns on emitter 4.
- **Flow1** (0 to 1000): Emitter 1 particles created per frame. Higher is a thicker stream and a heavier render.
- **Flow2** (0 to 1000): Emitter 2 particles per frame.
- **Flow3** (0 to 1000): Emitter 3 particles per frame.
- **Flow4** (0 to 1000): Emitter 4 particles per frame.
- **FlowMusic1**: Scales emitter 1's flow by the music's loudness each frame, so it gushes on loud parts and trickles on quiet ones.
- **FlowMusic2**: Emitter 2 flow follows music loudness.
- **FlowMusic3**: Emitter 3 flow follows music loudness.
- **FlowMusic4**: Emitter 4 flow follows music loudness.
- **HoldColor**: On: each particle keeps its emitter's colour. Off: every particle is drawn in the first palette colour.
- **LeftBarrier**: Adds a wall on the left edge.
- **LifeTime** (0 to 1000): How long each particle lives, in hundredths of a second (1000 = 10 seconds); 0 means forever. Short lifetimes make spray that vanishes instead of pooling.
- **Liquid_Gravity** (-100.0 to 100.0): Gravity strength; negative pulls the other way. 0 lets particles float along their launch direction.
- **Liquid_GravityAngle** (0 to 360): Direction gravity pulls in degrees: 0 is straight down, and turning it moves gravity round (90 pulls sideways). Animate it to slosh liquid around.
- **Liquid_SourceSize1** (0 to 100): Emitter 1 width. 0 is a point source; higher spreads it into a line across the spray direction (up to about a quarter of the prop at 100).
- **Liquid_SourceSize2** (0 to 100): Emitter 2 width (0 = point).
- **Liquid_SourceSize3** (0 to 100): Emitter 3 width (0 = point).
- **Liquid_SourceSize4** (0 to 100): Emitter 4 width (0 = point).
- **MixColors**: Particles that touch blend their colours, so streams from different emitters mix where they meet.
- **ParticleType** (Powder | Elastic | Spring | Tensile | Viscous | Static Pressure | Water | Reactive | Repulsive): The physics material: Elastic (default, bouncy), Powder, Spring, Tensile, Viscous, Static Pressure, Water, Reactive or Repulsive. Water and Viscous give the most liquid-like pour (unverified beyond the names).
- **RightBarrier**: Adds a wall on the right edge.
- **Size** (1 to 10000): Particle size (radius in thousandths of a pixel; 500 is about one pixel across). Bigger is chunkier liquid but renders more slowly.
- **TopBarrier**: Adds a wall along the top edge so liquid can't leave that way.
- **Velocity1** (0 to 1000): Emitter 1 launch speed; higher shoots particles farther before gravity takes over.
- **Velocity2** (0 to 1000): Emitter 2 launch speed.
- **Velocity3** (0 to 1000): Emitter 3 launch speed.
- **Velocity4** (0 to 1000): Emitter 4 launch speed.
- **WarmUpFrames** (0 to 500): Runs the simulation this many frames before the effect starts, so liquid is already flowing at the first frame.
- **X1** (0 to 100): Emitter 1 horizontal position, percent of width.
- **X2** (0 to 100): Emitter 2 horizontal position, percent.
- **X3** (0 to 100): Emitter 3 horizontal position, percent.
- **X4** (0 to 100): Emitter 4 horizontal position, percent.
- **Y1** (0 to 100): Emitter 1 vertical position, percent of height (100 = top).
- **Y2** (0 to 100): Emitter 2 vertical position, percent.
- **Y3** (0 to 100): Emitter 3 vertical position, percent.
- **Y4** (0 to 100): Emitter 4 vertical position, percent.

Recipes:
- flowing melody or vocal line on matrix: X1=50, Y1=100, Direction1=270, Velocity1=50, Flow1=20, ParticleType=Water, BottomBarrier=1, LifeTime=400, Despeckle=2. A single pour from the top that pools and drains away every few seconds; modest flow keeps rendering reasonable.
- chorus, two colours meeting on matrix: X1=0, Y1=80, Direction1=0, Velocity1=150, Flow1=15, Enabled2=1, X2=100, Y2=80, Direction2=180, Velocity2=150, Flow2=15, MixColors=1, LifeTime=500. Two streams fired at each other from the sides in palette colours 1 and 2 splash and blend in the middle.
- beat-driven groove on matrix: X1=50, Y1=0, Direction1=90, Velocity1=300, Flow1=30, FlowMusic1=1, LifeTime=150, BottomBarrier=0. A fountain from the bottom whose flow pumps with the music's loudness; short lifetime keeps it a spray.
- slow build on matrix: X1=50, Y1=100, Direction1=270, Flow1=10, LifeTime=0, BottomBarrier=1, WarmUpFrames=40. Particles live forever and the floor holds them, so the prop slowly fills up with colour over the section.

Traps:
- Slow to render: particle count is roughly lifetime in frames x total flow, capped at 100,000; xLights warns above that and starts deleting the oldest particles.
- Size above 1000 is flagged by xLights as slowing renders significantly.
- Flow Matches Music with no audio loaded makes the flow almost zero; xLights warns about it.
- With Hold Particle Color off and Mix Colors off, every emitter's particles are drawn in palette colour 1, so extra emitters don't add colour.
- Bottom Barrier is on by default; with Lifetime 0 the prop fills completely and turns into a solid block.
- With no barriers and gravity on, liquid falls out of the prop and the effect ends up empty.
- Turning on Enabled2-4 without moving their X/Y leaves them on top of other emitters, which just looks like one thicker stream.
- Picture-style effect: on a single-line prop it reads as random flicker.

## Marquee

Theatre-marquee chase: bands of palette colours run round the outline of the prop like bulbs on a cinema sign; on a single line it is a simple colour chase.

- **MarqueeXC** (-100 to 100): Slides the box left or right (-100 to 100), in percent of the width or in pixels when Offsets In Pixels is on.
- **MarqueeYC** (-100 to 100): Slides the box down or up (-100 to 100), in percent of the height or in pixels when Offsets In Pixels is on.
- **Marquee_Band_Size** (1 to 100): Length in pixels of each colour band (1-100). Small is a tight bulb-by-bulb chase; large is long blocks of colour.
- **Marquee_PixelOffsets**: Makes the X and Y center sliders count pixels instead of percent of the prop.
- **Marquee_Reverse**: Runs the chase the other way round the loop. Flip it on the answering phrase for call-and-response.
- **Marquee_ScaleX** (1 to 100): Width of the marquee box as a percent of the prop (1-100). The box shrinks toward the left edge, so recentre it with X-axis Center.
- **Marquee_ScaleY** (1 to 100): Height of the marquee box as a percent of the prop (1-100). It shrinks toward the bottom edge, so recentre it with Y-axis Center.
- **Marquee_Skip_Size** (0 to 100): Unlit gap in pixels after each band (0-100); the gap is transparent so lower layers show. 0 means colours touch end to end.
- **Marquee_Speed** (0 to 50): How fast the bands travel, in pixels per 5 frames (0-50). 0 is a static pattern; 3 is a calm crawl; 15 and up races.
- **Marquee_Stagger** (0 to 50): Shifts each inner ring along relative to the one outside it (0-50), so the bands form diagonal steps instead of lining up.
- **Marquee_Start** (0 to 100): Where along the loop the pattern begins (0-100). Use it to make two copies on neighbouring props start out of step.
- **Marquee_Thickness** (1 to 100): How many rings deep the border is, working inward from the edge (1-100). 1 is just the outline; large values fill a matrix with nested rectangles.
- **Marquee_WrapX**: Pixels pushed past the left or right edge by the center offset reappear on the other side instead of being lost.
- **Marquee_WrapY**: Pixels pushed past the top or bottom edge by the center offset reappear on the other side.

Recipes:
- steady verse on window outline or matrix border: Marquee_Band_Size=3, Marquee_Skip_Size=2, Marquee_Speed=3, Marquee_Thickness=1. A calm classic marquee frames the window without competing with the main props.
- upbeat chorus on roofline or arch: Marquee_Band_Size=4, Marquee_Skip_Size=4, Marquee_Speed=10, Marquee_Thickness=1. On a one-row prop only the bottom run is drawn, so this is a brisk colour chase along the line.
- big chorus or finale on matrix: Marquee_Band_Size=5, Marquee_Skip_Size=3, Marquee_Speed=6, Marquee_Thickness=4, Marquee_Stagger=2. Four nested rings stepped against each other look like a spinning sign.
- answer phrase after a call on matching arches or windows: Marquee_Band_Size=3, Marquee_Skip_Size=3, Marquee_Speed=5, Marquee_Reverse=1. Same chase reversed on the second phrase gives a clear back-and-forth.

Traps:
- Speed counts frames, not seconds, so the same value runs twice as fast in a 40 fps sequence as in a 20 fps one.
- Speed 0 is a frozen pattern, not a chase.
- On a matrix only the border ring lights; the middle stays empty unless Thickness is large, so it will not cover a matrix like a fill.
- Scale X and Scale Y shrink the box toward the bottom-left corner, not the center; without a center offset the box looks off to one side.
- With one palette colour and Skip Size 0 there is nothing to see moving: the outline is solid.

## Meteors

Streaks of light with fading tails falling, rising or flying sideways across the prop, or shooting out from (Explode) or into (Implode) a centre point; Icicles makes white drips with coloured tips.

- **FadeWithDistance**: Labelled 'Starfield simulation': for Implode and Explode, meteors move slowly near the centre and speed up toward the edges, like flying through stars.
- **Meteors_Count** (1 to 100): Density: each frame, each column (or row, for Left/Right) has a Count-in-200 chance of starting a new meteor. On a wide matrix even 20-30 is busy; on narrow props you need higher values.
- **Meteors_Effect** (Down | Up | Left | Right | Implode | Explode | Icicles | Icicles + bkg): Direction and style: Down, Up, Left, Right, Implode (fly into the centre), Explode (fly out from the centre), Icicles (drips with coloured tips), Icicles + bkg (same plus a fixed grid of light-blue dots).
- **Meteors_Length** (1 to 100): Tail length as a percentage of the prop's height (or width for Left/Right, or the distance to the far corner for Implode/Explode). Props under 10 pixels use Length/10 pixels instead.
- **Meteors_Speed** (0 to 50): Travel speed, roughly Speed x 5 pixels per second regardless of frame rate. 5-10 is gentle rain; 25+ is a fast streak; 0 freezes them.
- **Meteors_Swirl_Intensity** (0 to 20): Wiggles each meteor side to side as it travels, up to a quarter of the prop's width at 20. Only works for Down, Up, Left, Right and Icicles.
- **Meteors_Type** (Rainbow | Range | Palette): Colours: Rainbow (every tail pixel a random hue each frame, a glittery look), Range (each meteor a random blend between colours 1 and 2), Palette (each meteor one random palette colour).
- **Meteors_UseMusic**: Scales Count by the music's loudness each frame, so meteors pour out on loud passages and dry up in quiet ones. Needs the song's audio.
- **Meteors_WamupFrames** (0 to 100): Runs this many frames of the simulation before the effect starts, so it opens already full of meteors instead of empty. Use 20-50 when the effect starts on a downbeat.
- **Meteors_XOffset** (-100 to 100): Moves the Implode/Explode centre left or right, as a percentage of half the width.
- **Meteors_YOffset** (-100 to 100): Moves the Implode/Explode centre up or down, as a percentage of half the height.

Recipes:
- steady verse, gentle falling snow or rain on mega tree: Meteors_Effect=Down, Meteors_Type=Palette, Meteors_Count=8, Meteors_Length=20, Meteors_Speed=8, Meteors_WamupFrames=40. Sparse falling streaks that already fill the tree when the section starts.
- fast run or drum fill on roofline: Meteors_Effect=Left, Meteors_Type=Palette, Meteors_Count=40, Meteors_Length=10, Meteors_Speed=30. A single-row prop only has one row to spawn from, so Count must be high; short tails keep the streaks crisp.
- build into a drop on matrix: Meteors_Effect=Explode, Meteors_Type=Range, Meteors_Count=30, Meteors_Length=15, Meteors_Speed=15, FadeWithDistance=1. A starfield rushing outward builds a sense of speed; ramp Speed with a value curve for more lift.
- quiet wintry intro on icicles: Meteors_Effect=Icicles, Meteors_Type=Palette, Meteors_Count=15, Meteors_Length=40, Meteors_Speed=6. Drips of varying length with coloured tips suit icicle drops; keep the palette to icy colours.

Traps:
- Speed goes through whole-number maths per frame: at 40 frames a second Speed 1 never moves, and at 50 frames a second Speeds 1-2 never move. Odd low speeds also lose part of their speed.
- Swirl does nothing for Implode or Explode (the code says so), and the offsets and Starfield only apply to Implode and Explode.
- Implode and Explode start meteors along the prop's smaller dimension, so on a single row or string they are very sparse unless Count is high.
- Icicles + bkg always draws its dot grid in a fixed light blue, whatever the palette.
- Rainbow re-randomises every tail pixel's colour every frame, so it sparkles rather than showing smooth rainbow streaks.
- With Icicles the coloured tip comes from Range or Palette; with Rainbow the tip colour is never set (unverified what shows).
- Without Warm up frames every Meteors effect starts empty and takes a moment to fill, which looks late on a downbeat.

## Morph

A bright 'head' sweeps across the prop from a start line (or point) to an end line, dragging a fading coloured tail; repeated copies can ripple across one after another.

- **MorphAccel** (-10 to 10): Easing: positive starts slow and speeds up (good leading into a hit), negative starts fast and slows down (good coming off a hit), 0 is constant speed.
- **MorphDuration** (0 to 100): Head Duration: percent of the effect the head takes to cross; the rest of the time the tail drains out. 100 = head crosses over the whole effect, low = quick head and a long lingering tail, 0 = no head, just a tail block sweeping through.
- **MorphEndLength** (0 to 100): Head length, in pixels along the path, when the head arrives at the end; the head stretches or shrinks from the start length to this.
- **MorphStartLength** (0 to 100): Head length in pixels at the start of the sweep.
- **Morph_AutoRepeat**: Works out the number of repeated copies needed to fill the prop and overrides Repeat Count.
- **Morph_End_Link**: Makes the end a single point (end b = end a), so the sweep shrinks down to a point.
- **Morph_End_X1** (0 to 100): X of end point a, in percent of the prop's width or height (0-100).
- **Morph_End_X2** (0 to 100): X of end point b, in percent of the prop's width or height (0-100). Ignored when the end points are linked.
- **Morph_End_Y1** (0 to 100): Y of end point a (0 = bottom), in percent of the prop's width or height (0-100).
- **Morph_End_Y2** (0 to 100): Y of end point b, in percent of the prop's width or height (0-100). Ignored when the end points are linked.
- **Morph_Repeat_Count** (0 to 250): Extra copies of the sweep (0-250), each shifted Repeat Skip pixels sideways to the direction of travel.
- **Morph_Repeat_Skip** (1 to 100): Pixels between repeated copies (1-100).
- **Morph_Stagger** (-100 to 100): Delays each copy's start so the copies ripple one after another; negative reverses the order; 0 = all copies move together.
- **Morph_Start_Link**: Makes the start a single point (start b = start a), so the sweep grows out of a point.
- **Morph_Start_X1** (0 to 100): X of start point a, in percent of the prop's width or height (0-100).
- **Morph_Start_X2** (0 to 100): X of start point b, in percent of the prop's width or height (0-100). Ignored when the start points are linked.
- **Morph_Start_Y1** (0 to 100): Y of start point a (0 = bottom), in percent of the prop's width or height (0-100).
- **Morph_Start_Y2** (0 to 100): Y of start point b, in percent of the prop's width or height (0-100). Ignored when the start points are linked.
- **ShowHeadAtStart**: The head sits at full length on the start position before it moves (and while waiting on stagger) instead of growing in from nothing.

Recipes:
- fast run or drum fill (one beat to one bar) on roofline: Morph_Start_X1=0, Morph_Start_Y1=0, Morph_Start_X2=0, Morph_Start_Y2=100, Morph_End_X1=100, Morph_End_Y1=0, Morph_End_X2=100, Morph_End_Y2=100, MorphDuration=60, MorphStartLength=4, MorphEndLength=4, MorphAccel=0. A sweep from the left end to the right end of the line; a short effect makes it a fast zip with a tail.
- build into a drop on mega tree: Morph_Start_X1=0, Morph_Start_Y1=0, Morph_Start_X2=100, Morph_Start_Y2=0, Morph_End_X1=0, Morph_End_Y1=100, Morph_End_X2=100, Morph_End_Y2=100, MorphAccel=5, MorphDuration=80, MorphStartLength=1, MorphEndLength=10. A ring of light rising up the tree, speeding up and growing, lands on the drop.
- accent coming off a hit on arch: Morph_Start_Link=1, Morph_End_Link=1, Morph_Start_X1=0, Morph_Start_Y1=0, Morph_End_X1=100, Morph_End_Y1=0, MorphDuration=50, MorphStartLength=5, MorphEndLength=5, MorphAccel=-3. A single dot fired along the arch that starts fast and coasts to a stop.
- chorus ripple (one or two bars) on mega tree or matrix: Morph_Start_Link=1, Morph_End_Link=1, Morph_Start_X1=0, Morph_Start_Y1=0, Morph_End_X1=0, Morph_End_Y1=100, Morph_AutoRepeat=1, Morph_Repeat_Skip=4, Morph_Stagger=60, MorphDuration=40, MorphStartLength=3, MorphEndLength=3. A dot rises in every fourth column, each starting a little later, so a wave rolls across the prop.

Traps:
- If a coordinate or head-length key is missing, the renderer uses 0, not the panel defaults (X2 = 100, end Y = 100). Always write all eight coordinates and both head lengths, or the sweep collapses or points the wrong way.
- Palette order matters: 1 colour = everything; 2 = head colour 1, tail colour 2; 3 = head 1, tail blends 2 to 3; 4 or more = head blends 1 to 2 as it travels and the tail spans colours 3 onward. A dark colour 1 gives a dark head.
- On a prop one pixel tall the default bottom-to-top sweep lights the whole line at once; for a line, move along X instead.
- Head lengths are in pixels, so the same value looks long on a small prop and tiny on a big matrix.
- Auto Repeat sizes copies from the narrowest start or end span, which is 1 pixel for any line, so it puts a copy every Repeat Skip pixels; Skip 1 gives a copy in every column (solid-looking and slow to render).
- Stagger with many repeats shrinks each copy's share of the effect time, so each copy sweeps very fast.
- Head Duration 0 means no head colour at all; only the tail colours sweep through.

## Moving Head

Not a picture effect: it drives a DMX moving-head light's pan, tilt, colour, colour wheel and dimmer, so viewers see the fixture's beam move and change colour. The owner must set up the fixture as a DMX moving head model in xLights first.

- **AUTO_SHUTTER**: With colour-wheel colours, works the fixture's shutter automatically around colour changes (unverified beyond the code path).
- **MH1_Settings**: The command string for fixture 1 (pan, tilt, offsets, path, colour, dimmer, heads, groupings, cycles). The panel writes it; rendering reads only these MH1-MH8 strings, not the sliders.
- **MH2_Settings**: Command string for fixture 2 (same format as fixture 1).
- **MH3_Settings**: Command string for fixture 3.
- **MH4_Settings**: Command string for fixture 4.
- **MH5_Settings**: Command string for fixture 5.
- **MH6_Settings**: Command string for fixture 6.
- **MH7_Settings**: Command string for fixture 7.
- **MH8_Settings**: Command string for fixture 8.
- **MHCycles** (0 to 100): How many times the path, colour and dimmer patterns repeat across the effect (slider in tenths, up to 10).
- **MHGroupings** (1 to 6): How many heads form one fan group; the spread restarts for each group. 1 treats all selected heads as one group.
- **MHIgnorePan**: Follow the path's tilt only and keep pan fixed.
- **MHIgnoreTilt**: Follow the path's pan only and keep tilt fixed.
- **MHPan** (-1800 to 1800): Base pan (left-right aim) position; the panel shows it as -180 to 180 degrees.
- **MHPanOffset** (-1800 to 1800): Shown as Fan Pan: spreads the heads' pan apart around the group's centre, so a row of heads fans out.
- **MHPathDef**: Hidden store for the drawn movement path the heads follow; set by drawing in the panel.
- **MHPathScale** (-100 to 100): Size of the movement path: positive makes it bigger, negative makes it smaller.
- **MHTilt** (-1800 to 1800): Base tilt (up-down aim) position, -180 to 180 degrees.
- **MHTiltOffset** (-1800 to 1800): Shown as Fan Tilt: spreads the heads' tilt apart around the group's centre.
- **MHTimeOffset** (-1000 to 1000): Delays each head along the path compared with the previous one, so heads chase instead of moving together.

Recipes:
- any on DMX moving head: . No recipes: the owner must set up the fixture (model, channels, pan/tilt ranges) and design moves in the panel. This skill does not sequence DMX fixtures.

Traps:
- It renders only on a DMX moving head model; on any other prop it does nothing.
- Writing only the slider keys does nothing: the render reads the MH1-MH8 settings strings the panel builds.
- A fixture slot with an empty settings string is skipped, so that head doesn't move.

## Music Effect

A note-driven visualiser: the prop is split into columns, one per band of musical notes, and each time a note in that band sounds long enough a block of colour sweeps, bounces, collides or simply lights up in its column.

- **Music_Bars** (1 to 100): How many note-band columns (1-100); it is capped by the number of notes in the range and by the prop's width. Fewer bars means each reacts to a wider spread of notes.
- **Music_Colour** (Distinct | Blend | Cycle): Distinct splits the moving block into solid palette colours, Blend shades it through the palette, Cycle gives each new note event the next palette colour.
- **Music_EndNote** (0 to 127): Highest note listened to (0-127). If it is below Start Note the two are swapped.
- **Music_Fade**: Adds transparency: Morph and Bounce blocks fade along their length, Collide and Separate fade as they move, On fades out over each note.
- **Music_LogarithmicX**: Groups notes into bars on a logarithmic scale instead of equal counts per bar, changing which pitches share a column (unverified exact grouping).
- **Music_Offset** (0 to 100): Skips this many pixel columns from the left before the first bar (0-100); can take a value curve.
- **Music_Scale**: Stretches the bars across the full width of the prop. Off, each bar is one pixel column, so on a wide prop most of it stays dark.
- **Music_Scaling** (None | Individual Notes | All Notes): What Sensitivity is measured against: None uses the song's loudest moment; Individual Notes uses each column's own loudest point in this effect, so every column gets action; All Notes uses the loudest column in this effect.
- **Music_Sensitivity** (0 to 100): Loudness threshold a note must pass to trigger (0-100). Low catches quiet notes and gets busy; high only reacts to strong notes.
- **Music_StartNote** (0 to 127): Lowest note listened to, as a note number (0-127, 60 is middle C). Lower it to catch bass lines.
- **Music_Type** (Morph | Bounce | Collide | Separate | On): How a note is drawn in its column: Morph sweeps a block up through it, Bounce does the same but alternates up and down, Collide brings two halves in to meet in the middle, Separate pushes them out from the middle, On lights the whole column for the note's length.

Recipes:
- piano- or melody-led verse on matrix: Music_Bars=20, Music_Type=Morph, Music_StartNote=48, Music_EndNote=84, Music_Scale=1, Music_Scaling=Individual Notes, Music_Sensitivity=50, Music_Colour=Blend. Each melody note sweeps its own column, so the matrix plays along with the tune.
- chorus with full band on mega tree: Music_Bars=16, Music_Type=Collide, Music_StartNote=36, Music_EndNote=96, Music_Scale=1, Music_Scaling=All Notes, Music_Sensitivity=30, Music_Colour=Cycle, Music_Fade=1. Lots of triggers with changing colours per note keeps the tree busy and colourful.
- bass-heavy drop on matrix: Music_Bars=8, Music_Type=On, Music_StartNote=24, Music_EndNote=48, Music_Scale=1, Music_Scaling=Individual Notes, Music_Sensitivity=60, Music_Colour=Distinct. Wide columns that light fully on bass notes give big blocky hits.

Traps:
- No audio loaded means nothing renders at all.
- Notes shorter than 5 frames are ignored, so fast staccato parts and drum hits often show nothing; it suits sustained notes.
- Scale Bars off on a wide matrix lights only as many pixel columns as there are bars, leaving most of the prop dark.
- Scaling None compares against the whole song's loudest moment, so in a quiet passage nothing may pass the threshold; use Individual Notes there.
- On a one-row prop Morph, Bounce and Collide have no height to move in; use On or a taller prop.

## Off

Darkness, or, in its transparent styles, nothing at all so lower layers show through.

- **Off_Style** (Black | Transparent | Black -> Transparent | Transparent -> Black): Black forces every pixel of this layer black for the effect's length. Transparent changes nothing (lower layers show). Black -> Transparent turns black pixels from below into see-through ones, and Transparent -> Black fills see-through pixels with black; both only matter with canvas mode on.

Recipes:
- the beat of silence right before a drop on every prop (whole house): Off_Style=Black. A hard blackout on the top layer makes the drop hit harder than any effect could.

Traps:
- Black with canvas mode on does nothing extra and slows rendering; the transparent styles without canvas mode do nothing useful. xLights' check warns about both.
- An Off effect on a lower layer does not blank the prop if a higher layer is still lit; put the blackout on the top layer.
- Old sequences used a separate E_CHECKBOX_Off_Transparent key; xLights converts it on load, so never write that key.

## On

The whole prop lights one solid colour, optionally ramping brightness from a start level to an end level, repeating, flickering, or see-through.

- **Eff_On_End** (0 to 100): Brightness (0-100%) at the end of each cycle.
- **Eff_On_Start** (0 to 100): Brightness (0-100%) at the start of each cycle. Start 100 and End 0 is the classic hit-and-decay.
- **On_Cycles** (0.0 to 100.0): How many times the start-to-end ramp repeats during the effect, snapping back to the start level each time. Set it to the number of beats in the effect for a pulse on every beat.
- **On_Shimmer**: Alternates between palette colour 1 and colour 2 on every frame; with only one colour it blinks on and off every frame. A harsh strobe-like flicker, so keep it short.
- **On_Transparency** (0 to 100): How see-through the colour is (0-100%) so layers underneath show through; a value curve follows the repeating ramp.

Recipes:
- downbeat hit (effect about one beat long) on whole-house group: Eff_On_Start=100, Eff_On_End=0, On_Cycles=1. Everything flashes full and decays: the strongest, simplest hit.
- pulse on every beat through a chorus (two bars) on mega tree: Eff_On_Start=100, Eff_On_End=20, On_Cycles=8. Eight decaying pulses over eight beats keep the tree breathing with the song; change colours each bar so it doesn't go stale.
- build or riser (one bar) on mini trees: On_Shimmer=1, Eff_On_Start=30, Eff_On_End=100, On_Cycles=1. A flickering two-colour swell that gets brighter into the next section.
- held note or swell on window outlines: Eff_On_Start=40, Eff_On_End=100, On_Cycles=1, On_Transparency=0. A slow brighten that follows the note's swell.

Traps:
- Shimmer with one palette colour is a 50% on/off flash every frame (10-20 flashes a second), not a gentle sparkle.
- Cycles is a sawtooth: each cycle jumps back to the start level. For smooth up-and-down, use two effects or a value curve.
- Cycles 0 holds the start brightness for the whole effect.
- Too many cycles for a short effect freezes it: when one cycle would last one frame or less, xLights holds the starting position for the whole effect.

## Piano

A piano keyboard (or a row of bars) across the prop whose keys light up as notes play, driven by a notes timing track.

- **Piano_EndMIDI** (0 to 127): Highest note shown. The range is cut down if it has more keys than the prop has pixels across.
- **Piano_FadeNotes**: Pressed keys fade out over the note instead of staying fully lit until it ends.
- **Piano_MIDITrack_APPLYLAST**: The timing track that holds the notes (from importing notes or MIDI). Its marks' labels are note names or numbers; without a track nothing plays.
- **Piano_Scale** (0 to 100): How much of the prop's height the keyboard uses, in percent.
- **Piano_ShowSharps**: Draws the black keys (sharps and flats). Off shows white keys only, so sharp notes don't light.
- **Piano_StartMIDI** (0 to 127): Lowest note shown, as a MIDI number (60 is middle C). Set it to the lowest note in the track so keys aren't wasted.
- **Piano_Type** (True Piano | Bars): True Piano draws a keyboard with black keys on the top half; Bars gives every note its own vertical bar. Bars reads better on small or low-resolution props.
- **Piano_XOffset** (0 to 100): Shifts the keyboard right by a percent of the width.

Recipes:
- piano or keyboard solo on matrix: Piano_Type=True Piano, Piano_StartMIDI=48, Piano_EndMIDI=84, Piano_ShowSharps=1, Piano_Scale=100, Piano_MIDITrack_APPLYLAST=<the owner's note track>. Three octaves around middle C looks like a real keyboard; set the notes track in the Track choice.
- plucked melody or bells on matrix: Piano_Type=Bars, Piano_StartMIDI=60, Piano_EndMIDI=72, Piano_FadeNotes=1, Piano_ShowSharps=1, Piano_MIDITrack_APPLYLAST=<the owner's note track>. One octave of bars that fade gives a clear, plucky note display.
- simple melody on a small prop on window outline: Piano_Type=Bars, Piano_StartMIDI=60, Piano_EndMIDI=72, Piano_ShowSharps=0, Piano_MIDITrack_APPLYLAST=<the owner's note track>. White keys only keeps the bar count low enough for a low-resolution prop (unverified how it reads on an outline).

Traps:
- With no notes timing track chosen, xLights reports an error and no keys ever light.
- Palette order matters: colour 1 is white keys, 2 black keys, 3 pressed white keys, 4 pressed black keys. With fewer than four colours, pressed keys default to magenta.
- If the note range has more keys than the prop is wide, the top of the range is silently cut off.
- End MIDI below Start MIDI is forced up to Start, so only one key shows.
- With Show Sharps off, notes that are sharps or flats don't light at all.

## Pictures

Shows an image, animated GIF or numbered frame sequence on the prop, optionally scrolling, bouncing, zooming, waving or tiling across it. It needs an image file the owner supplies; without one the whole prop turns solid red.

- **LoopGIF**: On: the GIF plays at its own frame timing (times Frame Rate Adj) and loops. Off: the GIF is stretched so it plays exactly across the effect length.
- **PicturesEndXC** (-100 to 100): End left-right position for vector movement only; ignored by every other movement.
- **PicturesEndYC** (-100 to 100): End up-down position for vector movement only; ignored by every other movement.
- **PicturesXC** (-100 to 100): Shifts the image left or right (-100 to 100, percent of width or pixels); with vector movement it is the start position and value curves are not allowed.
- **PicturesYC** (-100 to 100): Shifts the image down or up (-100 to 100); with vector movement it is the start position.
- **Pictures_Direction** (none | left | right | up | down | up-left | down-left | up-right | down-right | peekaboo | wiggle | zoom in | peekaboo 90 | peekaboo 180 | peekaboo 270 | vix 2 routine | flag wave | up once | down once | vector | tile-left | tile-right | tile-down | tile-up): The motion: none holds it still; left, right, up, down and the diagonals scroll it across; up once and down once scroll in and stop; peekaboo variants rise in, pause and drop away; wiggle sways side to side; zoom in grows it from the corner; flag wave ripples it; vector glides from the start to the end position; tile- choices repeat the image and scroll the tiles; vix 2 routine plays an exported pixel routine file.
- **Pictures_EndScale** (0 to 1000): Size at the end (0-1000 percent), only with No Scaling. The growth follows the movement timing, so with Movement Speed above 1 it repeats.
- **Pictures_FrameRateAdj** (0.0 to 20.0): Playback speed for animated GIFs and numbered frames: 1 is normal, 2 is double, 0.5 half. With Loop off, it is how many times the whole GIF plays over the effect.
- **Pictures_PixelOffsets**: Makes the X and Y center sliders count pixels instead of percent of the prop.
- **Pictures_Shimmer**: Every frame, roughly half the lit pixels are randomly blacked out, so the picture glitters.
- **Pictures_Speed** (0.0 to 20.0): For scrolling moves, how many passes across the prop during the effect (1 = one crossing); for tile moves, pixels per frame; for up once and down once, above 1 finishes early and holds. 0 stops motion.
- **Pictures_StartScale** (0 to 1000): Size at the start as a percent of the image's own pixels (0-1000). Only used with No Scaling; set a different End Scale to grow or shrink it.
- **CHECKBOX_Pictures_TransparentBlack**: Black pixels in the image are not drawn, so effects on lower layers show through around the subject.
- **TEXTCTRL_Pictures_TransparentBlack** (0 to 300): Meant to be the darkness threshold (0-300, the sum of red, green and blue) below which pixels count as black. The renderer reads a different setting name, so in this source it has no effect and only pure black is transparent.
- **Pictures_WrapX**: Image pixels that move off the left or right edge reappear on the other side, making a seamless scrolling loop.
- **Scaling** (No Scaling | Scale To Fit | Scale Keep Aspect Ratio | Scale Keep Aspect Ratio Crop): No Scaling uses the image's own pixel size; Scale To Fit stretches it to the prop (may distort); Scale Keep Aspect Ratio fits it inside without distorting; the Crop version fills the prop and cuts off the overflow.
- **SuppressGIFBackground**: On (default): the GIF's background colour is not drawn, so only its foreground shows (unverified exact handling inside the GIF reader).

Recipes:
- intro title or song name on matrix: Pictures_Direction=none, Scaling=Scale Keep Aspect Ratio, CHECKBOX_Pictures_TransparentBlack=1. Owner supplies the image; it sits centred and undistorted with a background effect showing through the black.
- chorus with a recurring motif on matrix: Pictures_Direction=left, Pictures_Speed=1, Scaling=Scale Keep Aspect Ratio. Owner supplies the image; one clean pass across per effect, so set the effect length to the phrase.
- fun novelty section on matrix: Pictures_Direction=none, LoopGIF=1, Pictures_FrameRateAdj=1, Scaling=Scale To Fit. Owner supplies an animated GIF; it loops at its own pace for the whole passage.
- big downbeat reveal on matrix: Pictures_Direction=none, Scaling=No Scaling, Pictures_StartScale=20, Pictures_EndScale=100. Owner supplies an image sized to the matrix; it grows from small to full size over a short effect.

Traps:
- A missing or unreadable image file renders the whole prop solid red, which looks like an error on the house.
- Start and End Scale only apply with No Scaling; with any fit choice they are ignored.
- End X and End Y only do anything with the vector movement.
- Movement Speed 0 with a scrolling movement parks the image off the edge, so nothing shows.
- The transparent-black threshold box is not read by the renderer (it reads a differently named setting), so raising it does not make dark greys transparent.
- An image more than 10 times the prop's size makes xLights warn and slows rendering; ask the owner for one close to the prop's pixel size.
- It suits matrices and other dense 2D props; on lines and sparse props the picture is unreadable.

## Pinwheel

Spokes radiating from a centre point and spinning like a pinwheel, each arm in the next palette colour, optionally curved into a spiral by twist.

- **PinwheelXC** (-100 to 100): Moves the centre left or right, -100 to 100 as a share of half the width.
- **PinwheelYC** (-100 to 100): Moves the centre up or down, -100 to 100 as a share of half the height.
- **Pinwheel_3D** (None | 3D | 3D Inverted | Sweep): Shading across each arm's width: None is flat; 3D is bright in the middle fading to the edges; 3D Inverted is bright edges with a dark centre; Sweep ramps from dark to bright across the arm, like a comet edge.
- **Pinwheel_ArmSize** (0 to 400): Arm length as a percentage of the distance from centre to edge (old method) or to the corner (new method). Over 100 pushes the arm tips off the prop; under 100 leaves a dark ring outside.
- **Pinwheel_Arms** (1 to 20): Number of arms (1-20), evenly spaced; arms cycle through the palette colours. 3-6 reads on most props.
- **Pinwheel_Offset** (0 to 360): Starting angle in degrees, so two pinwheels on matching props can be set out of step.
- **Pinwheel_Rotation**: Labelled CCW and on by default: checked spins counter-clockwise, unchecked clockwise.
- **Pinwheel_Speed** (0 to 50): Spin rate, about Speed x 20 degrees per second regardless of frame rate: 10 is just over half a turn a second, 50 nearly three turns. 0 holds still.
- **Pinwheel_Style** (Old Render Method | New Render Method): Old Render Method draws arms as lines one degree apart; New Render Method fills every pixel, which gives smoother solid arms and reaches the corners of square props.
- **Pinwheel_Thickness** (0 to 100): How much of each arm's wedge is filled, 0 to 100 percent. 0 gives thin spokes; 100 fills the circle edge to edge so it becomes a spinning pie.
- **Pinwheel_Twist** (-360 to 360): Degrees each arm bends from centre to tip (-360 to 360). 0 is straight spokes; 90-180 makes curved spiral arms; the sign picks which way they curl.

Recipes:
- build into a chorus on mega tree: Pinwheel_Arms=4, Pinwheel_Speed=20, Pinwheel_Thickness=50, Pinwheel_Twist=90, Pinwheel_3D=3D, Pinwheel_Style=New Render Method. Curved shaded arms spinning steadily; ramp Speed up with a value curve over the build.
- celebration or finale on spinner or star: Pinwheel_Arms=6, Pinwheel_Speed=35, Pinwheel_Thickness=40, Pinwheel_3D=Sweep, Pinwheel_Style=New Render Method. Fast comet-edged spokes look like a spinning firework on round props.
- quiet verse on matrix: Pinwheel_Arms=3, Pinwheel_Speed=4, Pinwheel_Thickness=20, Pinwheel_Twist=180, Pinwheel_Style=New Render Method. Slow, thin, strongly curled arms give gentle motion without busyness.

Traps:
- In the old method with no transparency, 3D sets brightness to full at the arm's centre whatever the palette colour's brightness, so dim colours come out brighter than chosen.
- 3D, 3D Inverted and Sweep need some Thickness; at 0 each arm is a single line and the shading has nothing to show.
- Thickness 100 with many arms fills the whole circle and the spin becomes hard to see unless the arms differ in colour.
- The old method steps one degree at a time, so on very large props the gaps between those lines may show near the arm tips (unverified); prefer the new method there.
- On a single line of pixels a pinwheel is just flicker; it needs a two-dimensional prop.

## Plasma

A slowly swirling, lava-lamp-like field of blended colour fills the prop, with soft bands and ripples flowing through it.

- **Plasma_Color** (Normal | Preset Colors 1 | Preset Colors 2 | Preset Colors 3 | Preset Colors 4): Normal blends your palette colours; Preset Colors 1 is red-green-yellow, 2 is blue-green-cyan, 3 is a full rainbow, 4 is white and grey. The presets ignore the palette entirely.
- **Plasma_Line_Density** (1 to 10): How many colour bands run through the field (1-10). 1 is broad soft blobs; high values are many thin stripes that look noisy on small props.
- **Plasma_Speed** (0 to 100): How fast the pattern flows (0-100). Even 0 still drifts slowly; 50 and up is lively.
- **Plasma_Style** (1 to 10): Add Twist to Effect (1-10): strengthens the circular ripple term, so higher values add tighter swirling rings.

Recipes:
- quiet intro or ambient bed on matrix: Plasma_Color=Normal, Plasma_Speed=5, Plasma_Line_Density=1, Plasma_Style=1. Broad, slow colour blobs in the owner's palette; calm without being static.
- psychedelic bridge on whole-house 2D group: Plasma_Color=Preset Colors 3, Plasma_Speed=30, Plasma_Line_Density=3, Plasma_Style=4. Rainbow swirls across the whole house are a clear change of mood.
- chorus with energy on mega tree: Plasma_Color=Normal, Plasma_Speed=60, Plasma_Line_Density=4, Plasma_Style=2. Faster, tighter bands in the song's colours; keep it to a bar or two before switching.

Traps:
- With Normal and only one palette colour the prop is a solid fill; it needs two or more colours.
- The preset colour schemes ignore the palette, so the colours won't match the rest of the show.
- Speed counts frames, so the same value flows twice as fast at 40 fps as at 20 fps.
- There is no direction setting in use: the code reads a direction but always forces it to 0.

## Ripple

An outline shape (circle, star, heart, tree, snowflake and more) that expands out from or shrinks into a point, optionally trailed by echo rings that can fade, twist and drift.

- **RIPPLE_POINTS** (3 to 8): Number of points for Star, Polygon and Snow Flake (3-8).
- **Ripple3D**: Fades the echoes (or the Old line) so they get dimmer away from the main shape, giving depth.
- **Ripple_Cycles** (0.0 to 30.0): How many times the shape grows or shrinks over the effect. Set it to the number of beats or bars for a pulse in time.
- **Ripple_Direction** (-360 to 360): Direction of that Velocity trail in degrees.
- **Ripple_Draw_Style** (Old | Lines Inward | Lines Outward | Lines Both | Lines Inward Ripple | Lines Outward Ripple | Lines Both Ripple | Solid Inward | Solid Outward | Solid Both | Solid Inward Ripple | Solid Outward Ripple | Solid Both Ripple | Highlight Inward | Highlight Outward | Highlight Both | Highlight Inward Ripple | Highlight Outward Ripple | Highlight Both Ripple): Old is the original single growing outline stepping through palette colours. The others draw a main outline plus echoes: Lines = outline echoes, Solid = filled bands, Highlight = filled with outlines; Inward/Outward/Both says which side the echoes sit; 'Ripple' versions space echoes farther apart as they go.
- **Ripple_Movement** (Explode | Implode | None): Explode grows from the centre outward, Implode shrinks inward, None holds the shape at full size (in the newer draw styles).
- **Ripple_Object_To_Draw** (Circle | Square | Triangle | Star | Polygon | Heart | Tree | Candy Cane | Snow Flake | Crucifix | Present | SVG): The shape: Circle, Square, Triangle, Star, Polygon, Heart, Tree, Candy Cane, Snow Flake, Crucifix, Present or SVG. Themed shapes suit Christmas songs.
- **Ripple_Outline** (0.0 to 10.0): Thickness of the main shape's line as a percent of the prop size (newer styles only); 0 makes it a thin line.
- **Ripple_Rotation** (-360 to 360): Rotates the shape in degrees. In Old style only Star, Polygon and Snow Flake rotate.
- **Ripple_SVG**: The SVG file used when the object is SVG, for a custom shape.
- **Ripple_Scale** (0 to 500): Size of the shape at full growth in percent (newer styles only). Above 100 lets it grow past the prop's edge.
- **Ripple_Spacing** (0.1 to 40.0): Gap between echoes as a percent of the prop size (newer styles only). Small = tight bands, large = widely spaced rings.
- **Ripple_Thickness** (1 to 100): Shown as Ripples: in the newer styles, the number of echo copies around the main shape; in Old, the thickness of the line. More = bolder.
- **Ripple_Twist** (-45.0 to 45.0): Extra rotation added to each echo in degrees (newer styles only), so echoes spiral.
- **Ripple_Velocity** (0.0 to 30.0): Shifts each echo farther in one direction (newer styles only), so echoes trail off like a motion blur.
- **Ripple_XC** (-100 to 100): Moves the centre left or right (-100 to 100, 0 = middle).
- **Ripple_YC** (-100 to 100): Moves the centre down or up (-100 to 100, 0 = middle).

Recipes:
- chorus downbeat or big hit on matrix: Ripple_Object_To_Draw=Circle, Ripple_Movement=Explode, Ripple_Draw_Style=Lines Inward Ripple, Ripple_Thickness=6, Ripple3D=1, Ripple_Cycles=1, Ripple_Spacing=3. One fast burst with fading echoes behind it, on a short effect starting on the hit.
- steady beat in a verse on mega tree: Ripple_Object_To_Draw=Star, RIPPLE_POINTS=5, Ripple_Movement=Explode, Ripple_Draw_Style=Old, Ripple_Thickness=3, Ripple_Cycles=4. Set Cycles to the beats in the effect so a star bursts on each beat, changing palette colour as it goes.
- build into a drop on matrix: Ripple_Object_To_Draw=Snow Flake, RIPPLE_POINTS=6, Ripple_Movement=Implode, Ripple_Draw_Style=Highlight Outward, Ripple_Thickness=5, Ripple_Twist=8, Ripple_Cycles=2. Snowflakes collapsing inward with twisting filled echoes pull the eye in before the drop.
- themed lyric moment (gift, tree, heart) on matrix: Ripple_Object_To_Draw=Heart, Ripple_Movement=None, Ripple_Draw_Style=Solid Outward, Ripple_Thickness=4, Ripple_Scale=60, Ripple_Outline=2. A held filled heart with bands around it reads as a picture on the word.

Traps:
- SVG only works with a newer draw style; with Old it falls back to the old drawing of a circle.
- Old style ignores Scale, Spacing, Outline, Twist, Velocity and Direction, so changing them does nothing.
- In the newer styles colour 1 is the main shape, 2 the echo lines and 3 the fill; with one palette colour everything is the same colour and the echoes don't stand out.
- Points only matter for Star, Polygon and Snow Flake.
- Cycles counts across the whole effect, so stretching the effect slows each pulse.

## Servo

Not a picture: it drives one servo or motor channel (a moving head's pan or tilt, a skull's jaw, a prop's arm) from a start position to an end position, along a curve, or from singing phonemes.

- **16bit**: Writes the position as two channels (coarse on the chosen channel, fine on the next) for smoother motion. Advanced moving heads always use 16 bit.
- **Channel**: Which channel of the model to drive, chosen by the channel name the model gives it; the list comes from the owner's model, so the name must match exactly.
- **End**: Link marker on the end value, set on the first half of a split effect. The renderer does not read it (unverified how the editor uses it otherwise).
- **EndValue** (0.0 to 100.0): End position, 0-100 percent; the servo moves in a straight line from Start to End across the effect. Ignored when a value curve is used.
- **Servo** (0.0 to 100.0): Start position, 0-100 percent of the channel's set travel (its min and max limits). With a value curve it is the whole movement instead.
- **Servo_TimingTrack**: The name of the lyrics timing track to follow; it must have its phoneme layer filled in.
- **Start**: Link marker on the start value, set when an effect is split so the second part starts where the first ended. The renderer does not read it (unverified how the editor uses it otherwise).
- **Timing_Track**: Moves the servo from a lyrics timing track instead of Start and End: each mouth shape maps to a position (for example AI 90, E 70, O 50, MBP 10, rest 0), which makes a jaw talk.

Recipes:
- any on the owner's own fixture model: . Servo is a fixture effect: the owner must set up the servo or fixture model, its channel names and travel limits before any positions are chosen. No recipes are given.

Traps:
- Use Timing Track on with no track chosen, or a track name that does not exist, is flagged as an error and the servo stays at rest.
- On a plain channel model that is not a DMX servo or fixture, the 0-100 percent maps to output values 0-100, not 0-255.
- A value curve replaces both Start and End; End is ignored.
- Travel limits come from the owner's model setup; never assume a percent equals a safe physical angle.

## Shader

Whatever the chosen shader file draws: usually flowing generated patterns (plasma, tunnels, kaleidoscopes, noise). The file is set by E_0FILEPICKERCTRL_IFS, and each shader adds its own extra settings.

- **Shader_LeadIn** (0 to 1000): Number of frames to skip ahead at the start, so the shader opens mid-animation instead of at its first frame.
- **Shader_Offset_X** (-100 to 100): Pans the pattern left or right (-100 to 100, where 100 is half the prop).
- **Shader_Offset_Y** (-100 to 100): Pans the pattern up or down (-100 to 100, where 100 is half the prop).
- **Shader_Speed** (-1000 to 1000): Playback speed of the shader's clock, where 100 is normal, 200 double, 50 half, 0 frozen and negative runs it backward.
- **Shader_Zoom** (-100 to 100): Positive values zoom in up to ten times (bigger, simpler shapes, good for coarse props); negative values zoom out to show more of the pattern.

Recipes:
- flowing chorus once the owner has picked a shader file on matrix: Shader_Speed=150, Shader_Zoom=20, Shader_LeadIn=0. A little faster and zoomed in so the shapes are large enough to read on pixels; set E_0FILEPICKERCTRL_IFS to the owner's .fs file.

Traps:
- Needs a shader file (.fs) set in E_0FILEPICKERCTRL_IFS, which is not one of the listed settings; never invent one. A missing file renders the prop solid red, and a shader that cannot compile or no graphics context renders solid yellow.
- Zoom -100 sets the zoom factor to zero, which divides by zero in the shader's coordinate maths (unverified what shows); stay above about -90.
- Offset and zoom only work on shaders that use the adjusted coordinates xLights supplies; a shader that reads raw pixel positions ignores them (unverified per shader).
- Shader-specific settings are saved under renamed keys containing SHADERXYZZY; copy them from an effect the owner already made rather than guessing.

## Shape

Outlines of shapes (circles, stars, hearts, trees, snowflakes, candy canes, presents, emoji or your own SVG) pop up, grow or shrink, drift and fade out.

- **SVG**: Path of the owner's .svg file, drawn when Object to Draw is SVG. Use their file; never invent a path.
- **Shape_CentreX** (0 to 100): Spawn point across the prop in percent when Random Location is off; with a value curve, non-random shapes follow it live.
- **Shape_CentreY** (0 to 100): Spawn point up the prop in percent (0 = bottom) when Random Location is off; can be value-curved.
- **Shape_Char** (32 to 917631): Unicode code point of the emoji to draw (127876 is a Christmas tree). Only used when Object to Draw is Emoji.
- **Shape_Count** (1 to 100): How many shapes are alive at once in normal mode; as one dies a new one appears. Ignored in timing and music modes, which spawn one per trigger.
- **Shape_FadeAway**: Each shape dims to black over its lifetime; off, shapes stay full bright and then vanish. A missing key counts as on.
- **Shape_FilterLabel**: Only timing marks whose label contains this word (split on spaces, commas, colons and semicolons) spawn a shape; blank = every mark. Lets one track drive different shapes by label.
- **Shape_FilterReg**: Reg: treat the Filter Label as a regular expression instead of an exact word match.
- **Shape_FireTiming**: Spawn one new shape at the start of each mark on the chosen timing track instead of keeping Count shapes alive.
- **Shape_FireTimingTrack**: Name of the timing track to fire on. It must be a single-row track; a three-row lyric track is never matched.
- **Shape_Font**: Font used to draw emoji, stored as xLights' font description text. Copy it from an existing effect rather than typing one (unverified format).
- **Shape_Growth** (-100 to 100): How many pixels the size changes over a shape's life (-100 to 100). Positive grows like a ripple; negative shrinks to nothing.
- **Shape_HoldColour**: A shape keeps the palette colour it was born with; off, it follows its palette slot if that colour changes over time.
- **Shape_Lifetime** (1 to 100): How long each shape lives, as a percent of the whole effect length (1-100). Because it's a percent, stretching the effect makes every shape live longer.
- **Shape_ObjectToDraw** (Circle | Ellipse | Triangle | Square | Pentagon | Hexagon | Octagon | Star | Heart | Tree | Snowflake | Candy Cane | Random | Crucifix | Present | Emoji | SVG): Which shape to draw. Random picks one of the 13 built-in outlines per shape (never emoji or SVG); Emoji uses the Emoji character and font; SVG needs a file.
- **Shape_Points** (2 to 9): Points on a Star; for Ellipse it sets the height relative to the width (Points/10, so 5 = half as tall). Ignored by every other shape.
- **Shape_RandomInitial**: In normal mode the first batch of shapes starts at random ages and sizes, so they don't all pop at once at the start. A missing key counts as on.
- **Shape_RandomLocation**: Each new shape appears at a random spot; off, every shape appears at X/Y Center. A missing key counts as on.
- **Shape_Rotation** (0 to 360): Turns the shape 0-360 degrees; a value curve makes it spin.
- **Shape_Sensitivity** (0 to 100): Trigger level (0-100) of loudness for Fire with music. Higher fires only on big hits.
- **Shape_SkinTone** (Default | Light | Medium Light | Medium | Medium Dark | Dark): Skin tone for people and hand emoji only; ignored by other shapes.
- **Shape_StartSize** (0 to 100): Size in pixels (radius) when a shape appears (0-100).
- **Shape_Thickness** (1 to 100): Outline thickness in pixels (1-100); large values look filled. Snowflake and emoji ignore it.
- **Shape_UseMusic**: Spawn a shape whenever the song's loudness passes the Trigger level; while it stays loud it spawns again every 20 frames.
- **SLIDER_Shapes_Direction** (0 to 359): Travel direction in degrees: 0 right, 90 up, 180 left, 270 down.
- **TEXTCTRL_Shapes_Direction**: Text-box twin of the Direction slider; the slider key wins when both are present.
- **Shapes_RandomMovement**: Each shape gets a random direction and speed (up to 20), overriding Direction and Velocity.
- **SLIDER_Shapes_Velocity** (0 to 20): Pixels per frame each shape travels (0-20); 0 = shapes stay where they appear.
- **TEXTCTRL_Shapes_Velocity**: Text-box twin of the Velocity slider; the slider key wins when both are present.

Recipes:
- downbeat hits through a chorus on matrix: Shape_ObjectToDraw=Star, Shape_Points=5, Shape_FireTiming=1, Shape_RandomLocation=0, Shape_CentreX=50, Shape_CentreY=50, Shape_StartSize=2, Shape_Growth=40, Shape_Lifetime=10, Shape_Thickness=2, Shape_FadeAway=1. A star bursts out from the centre on every mark; set E_CHOICE_Shape_FireTimingTrack to the owner's single-row beat or hit track.
- quiet verse on whole-house 2D group: Shape_ObjectToDraw=Snowflake, Shape_Count=8, Shape_StartSize=3, Shape_Growth=5, Shape_Lifetime=30, Shape_RandomLocation=1, Shape_RandomInitial=1, Shape_FadeAway=1, SLIDER_Shapes_Direction=270, TEXTCTRL_Shapes_Direction=270, SLIDER_Shapes_Velocity=1, TEXTCTRL_Shapes_Velocity=1. Snowflakes appear all over the house and drift down slowly; straight down keeps velocity 1 moving (see traps).
- chorus following the music on mega tree: Shape_ObjectToDraw=Heart, Shape_UseMusic=1, Shape_Sensitivity=60, Shape_StartSize=5, Shape_Growth=30, Shape_Lifetime=15, Shape_Thickness=3, Shape_RandomLocation=1. Growing hearts pop on the loud moments, so the tree reacts to the song.

Traps:
- Fade Away, Random Location and Random initial sizes count as ON when the key is missing from the file, although the catalog lists 0 as their default. Write them explicitly.
- Shapes move in whole pixels per frame, rounded down per axis: Velocity 1 at 45 degrees moves 0 pixels, so it sits still. Use Velocity 2 or more on diagonals, or move straight along an axis.
- Fire with timing track only finds single-row timing tracks; a lyric track (three rows) never fires.
- With Fire with timing track or music on, Count is ignored and shapes start at Start Size (no random initial sizes).
- If the emoji code key is missing the renderer uses 65, the letter 'A', not the panel's Christmas-tree default.
- Lifetime is a percent of the effect length: the same 5% is a blink on a 2-second effect and 3 seconds on a 60-second one.
- Points only affects Star and Ellipse.
- On a prop one pixel tall, outline shapes only cross the line at a couple of pixels, so they read as random dots (unverified on screen).

## Shimmer

The whole prop flashes on and off together, stepping to the next palette colour on each flash, or sparkling with random palette colours pixel by pixel.

- **PRE_2017_7**: Uses the old pre-2017 timing, where colours and duty factor work differently. Only for keeping old sequences looking the same.
- **Shimmer_Cycles** (0.0 to 600.0): How many flashes over the whole effect. Match it to the beats in the effect to flash in time; very high values flash every other frame.
- **Shimmer_Duty_Factor** (1 to 100): Percent of each flash that is on. 50 is even on/off; 10-20 gives short strobe-like blips; 90 is mostly on with brief blackouts.
- **Shimmer_Use_All_Colors**: On: every pixel picks a random palette colour each frame, a busy sparkle. Off: the whole prop is one colour per flash, stepping through the palette.

Recipes:
- flash on every beat in a chorus on roofline: Shimmer_Cycles=16, Shimmer_Duty_Factor=40. Set Cycle Count to the beats in the effect so each beat flashes the next palette colour.
- tension or storm section on arch: Shimmer_Cycles=60, Shimmer_Duty_Factor=20. Fast short blips feel like nervous strobing; keep it to a bar or two.
- bells or sparkle accents on small single props (mini trees): Shimmer_Use_All_Colors=1, Shimmer_Cycles=8, Shimmer_Duty_Factor=70. Random palette colours per pixel give a glittery look on bell hits.

Traps:
- Cycle Count is per effect, not per second: the same value flashes faster on a short effect and slower on a long one.
- When Cycle Count is more than half the effect's frames, xLights stops using Duty Factor and just flashes on one frame, off the next.
- With one palette colour, Shimmer is only on/off flashing with no colour change.
- Bright full-prop flashing for long stretches is tiring to watch; keep it short.

## Shockwave

A ring of light bursts out from a center point and expands across the prop, like a ripple or blast wave, changing colour through the palette as it travels.

- **Shockwave_Accel** (-10 to 10): Timing of the expansion, -10 to 10: 0 is steady, positive starts slow and speeds up, negative bursts out fast and slows down.
- **Shockwave_Blend_Edges**: On (default): the ring is brightest in its middle and fades at its inner and outer edges for a soft glow. Off: hard-edged solid ring.
- **Shockwave_CenterX** (0 to 100): Left-right position of the ring's center, 0-100 percent of the width.
- **Shockwave_CenterY** (0 to 100): Up-down position of the center, 0-100 percent of the height (0 is the bottom).
- **Shockwave_Cycles** (1 to 100): How many rings fire one after another during the effect (1-100). Match it to the beats the effect covers.
- **Shockwave_End_Radius** (0 to 750): Ring size at the end (0-750). Make it larger than Start for an outward burst, smaller for an implosion; around 150 clears a square prop's corners from the center.
- **Shockwave_End_Width** (0 to 255): Thickness at the end (0-255). A wider end makes the ring swell as it expands.
- **Shockwave_Scale**: On (default): radius and width are percentages of the prop, so the same settings work on any size. Off: they are raw pixels.
- **Shockwave_Start_Radius** (0 to 750): Ring size at the start (0-750). With Scale to Buffer on, 100 reaches the edge from the middle of the prop's larger side; with it off, it is pixels.
- **Shockwave_Start_Width** (0 to 255): Thickness of the ring at the start (0-255); with Scale to Buffer on, 100 equals the prop's larger dimension.

Recipes:
- chorus downbeat or big hit on mega tree or matrix: Shockwave_CenterX=50, Shockwave_CenterY=50, Shockwave_Start_Radius=0, Shockwave_End_Radius=150, Shockwave_Start_Width=10, Shockwave_End_Width=30, Shockwave_Accel=-5, Shockwave_Blend_Edges=1, Shockwave_Scale=1, Shockwave_Cycles=1. A fast-out, slow-finish ring on a half-second to one-second effect lands like an explosion on the hit.
- four-on-the-floor kick pattern, one bar on matrix: Shockwave_Start_Radius=0, Shockwave_End_Radius=120, Shockwave_Start_Width=5, Shockwave_End_Width=15, Shockwave_Accel=0, Shockwave_Cycles=4, Shockwave_Scale=1. Four rings over a one-bar effect put one ripple on each beat.
- transition into a new section on whole-house group: Shockwave_CenterX=10, Shockwave_CenterY=20, Shockwave_Start_Radius=0, Shockwave_End_Radius=250, Shockwave_Start_Width=20, Shockwave_End_Width=40, Shockwave_Accel=3, Shockwave_Cycles=1. An off-center ring sweeps the house from one corner to the other, carrying the eye across the display.

Traps:
- If the radius and width keys are left out, the renderer treats them as 0, so the ring never grows and is a hairline; always write all four explicitly.
- Start Radius equal to End Radius gives a ring that sits still and only changes colour.
- The ring colour changes over time, not around the ring: with one palette colour it never changes.
- On a one-row line the ring becomes two dots moving apart; it reads best on 2D props and groups.

## Single Strand

Patterns that run along the length of a string: a moving chase of palette colours (Chase), fixed or marching stripes (Skips), or one of over a hundred built-in strip animations such as twinkles, comets and scanners (FX). Which one shows is set by E_NOTEBOOK_SSEFFECT_TYPE.

- **Chase_Group_All**: Treats every string of a multi-string prop as one long string, so the chase runs through them one after another instead of on all strings at once.
- **Chase_Offset** (-500.0 to 500.0): Shifts where the chase starts, in percent of one pass (50 starts it halfway; -500 to 500 covers up to five passes). Animate it with a value curve to move the Static types.
- **Chase_Rotations** (0.1 to 50.0): Labelled Cycles: how many complete passes the chase makes during the effect. Speed therefore depends on effect length; for one pass per beat make the effect N beats long and Cycles N.
- **Chase_Type1** (Left-Right | Right-Left | Bounce from Left | Bounce from Right | Dual Chase | From Middle | To Middle | Bounce to Middle | Bounce from Middle | Static Left-Right | Static Right-Left | Static Dual | Static From Middle | Static To Middle | Static Double-Ended): Chase direction and style: Left-Right, Right-Left, Bounce from Left or Right (back and forth), Dual Chase (both ways at once), From Middle or To Middle (mirrored), Bounce to or from Middle, and Static versions that hold still unless Offset is animated.
- **Color_Mix1** (1 to 100): Labelled Chase Size: length of each chase as a percentage of the string. 5-15 is a tight comet; 50+ is a long sweep; the palette colours are spread along it in bands.
- **FX_Intensity** (0 to 255): FX only: the animation's own intensity knob (0-255), usually density, size or amount depending on the animation.
- **FX_Speed** (0 to 255): FX only: the animation's own speed knob (0-255); 128 is the middle.
- **Fade_Type** (None | From Head | From Tail | Head and Tail | Middle): Brightness across the chase: None is solid; From Head and From Tail fade one end of the chase to make a comet tail (opposite ends); Head and Tail dims both ends; Middle dims the middle.
- **Number_Chases** (1 to 20): How many chases run evenly spaced along the string at once (1-20). More chases make a marching, repeating pattern; each chase is capped to its share of the string.
- **SingleStrand_Colors** (Rainbow | Palette): Palette draws the chase in bands of the palette colours; Rainbow ignores the palette and runs red through the spectrum along the chase.
- **SingleStrand_FX**: FX only: the built-in strip animation by exact name, for example Twinklefox, Meteor Smooth, Scanner, Chase Flash, Fire 2012, Bouncing Balls, Candle, Sparkle, Ripple. The list is read from the xLights source; an unknown name breaks the effect.
- **SingleStrand_FX_Palette**: FX only: colour scheme for the animation. '* Colors Only' (the panel default) uses your palette colours; Default lets each animation pick its own; named schemes such as Ocean, Lava, Rainbow, Fire or Icefire are fixed colour sets.
- **Skips_Advance** (0 to 100): Skips only: how many band-sized steps the pattern marches during the effect. 0 holds still; set it to the number of beats for one step per beat.
- **Skips_BandSize** (1 to 20): Skips only: number of lit pixels in each band; each band takes the next palette colour.
- **Skips_Direction** (Left | Right | From Middle | To Middle): Skips only: which way the stripes march (Left, Right, From Middle, To Middle). The middle choices mirror the pattern from the centre.
- **Skips_SkipSize** (0 to 20): Skips only: number of dark pixels between bands. 0 leaves no gap, giving solid stripes of colour.
- **Skips_StartPos** (1 to 20): Skips only: pixel where the first band begins (1-20), to shift the stripe pattern along the string.

Recipes:
- fast run or drum fill on roofline: SSEFFECT_TYPE=Chase, Chase_Type1=Left-Right, Color_Mix1=15, Number_Chases=1, Chase_Rotations=2, Fade_Type=From Head. A comet racing along the eaves twice over the fill; flip Fade_Type to From Tail if the bright end trails in preview.
- steady verse groove, one step per beat on arch: SSEFFECT_TYPE=Skips, Skips_BandSize=2, Skips_SkipSize=2, Skips_StartPos=1, Skips_Direction=Right, Skips_Advance=8. Marching coloured stripes that step in time over an 8-beat effect.
- build where the energy closes in on window outline: SSEFFECT_TYPE=Chase, Chase_Type1=Bounce to Middle, Color_Mix1=20, Number_Chases=1, Chase_Rotations=4, Fade_Type=Head and Tail. Two soft-edged chases meeting in the middle and bouncing back; raise Cycles with a value curve to accelerate.
- quiet verse or intro on single string or candy cane: SSEFFECT_TYPE=FX, SingleStrand_FX=Twinklefox, SingleStrand_FX_Palette=* Colors Only, FX_Intensity=128, FX_Speed=100. Gentle twinkles in the owner's colours, livelier than a solid wash.

Traps:
- The sub-type is the notebook key E_NOTEBOOK_SSEFFECT_TYPE (Chase, Skips or FX). Skips settings do nothing unless it is Skips, FX settings nothing unless it is FX; anything else renders a Chase.
- Static chase types sit still for the whole effect unless Chase_Offset is driven by a value curve.
- Cycles is passes per effect, not a speed: stretching the effect slows the chase.
- Chase Size larger than the string divided by Number Chases is clipped, so big chases plus many chases just merge into solid colour.
- An FX name or FX palette name that does not exactly match the built-in list breaks the effect (the lookup fails); copy names exactly, including the leading '* ' on the palette choices.
- Rainbow colours ignore the palette, and the FX named palettes other than the '*' ones ignore it too.

## Sketch

A line drawing made in xLights' sketch editor draws itself onto the prop stroke by stroke, each stroke in the next palette colour; with motion on, a moving piece of the line travels along the strokes instead.

- **MotionEnabled**: Off: the drawing draws in over the first part of the effect and then stays lit. On: a moving segment (Motion Percentage of the path long) travels along the strokes, drawing in at the front and erasing at the back.

Recipes:
- intro reveal of a picture (two bars or more) on matrix: MotionEnabled=0. The owner's sketch draws itself in and holds, like it's being drawn live; it needs a sketch already drawn in xLights' sketch editor on this effect.
- flowing melody line on matrix: MotionEnabled=1. A comet of light tracing the owner's drawing; a single closed shape loops round seamlessly.

Traps:
- The drawing itself lives in E_TEXTCTRL_SketchDef, which is not in the catalog. Without it the effect renders nothing. Make the sketch in xLights' sketch editor; never write that text by hand.
- Other real settings missing from the catalog: E_SLIDER_DrawPercentage (0-100, default 40: the share of the effect spent drawing in when motion is off), E_SLIDER_Thickness (1-25 pixels, default 1) and E_SLIDER_MotionPercentage (1-100, default 100: the length of the moving segment).
- The background picture file (E_FILEPICKER_SketchBackground) is only a tracing guide in the editor; it is never drawn on the prop.
- With motion on and a single closed path, only palette colour 1 is used.

## Snow Flakes

Small snowflake shapes drifting across the prop: either a fixed field blowing diagonally and wrapping around, or flakes falling from the top and optionally piling up at the bottom.

- **Falling** (Driving | Falling | Falling & Accumulating): Driving: the same set of flakes blows diagonally and wraps round forever. Falling: new flakes drop from the top and fall out. Falling & Accumulating: flakes pile up at the bottom like settling snow.
- **Snowflakes_Count** (1 to 100): Maximum flakes on the prop at once. 5-15 is a light flurry, 50+ a blizzard on a big matrix.
- **Snowflakes_Speed** (0 to 50): How fast flakes move. In Driving 0 holds them still; in the falling modes 0 drops one row every 30 frames and about 29 or more drops one row every frame.
- **Snowflakes_Type** (0 to 9): Flake shape: 0 is a random mix, 1 a single pixel, 2 a five-pixel plus, 3 a three-pixel dash, 4 and up larger multi-pixel flakes. Palette colour 1 is the flake centre and colour 2 its arms.
- **Snowflakes_WarmupFrames** (0 to 100): In the falling modes, runs this many frames before the start so snow is already falling (or piled) at the first frame. Driving ignores it.

Recipes:
- quiet intro or soft verse on matrix: Falling=Falling, Snowflakes_Count=12, Snowflakes_Speed=8, Snowflakes_Type=0, Snowflakes_WarmupFrames=60. Gentle mixed flakes already falling from the first frame set a calm winter mood.
- long winter song ending on matrix: Falling=Falling & Accumulating, Snowflakes_Count=25, Snowflakes_Speed=15, Snowflakes_Type=1. Snow slowly piles up across the final section, a visible story over time.
- upbeat winter chorus on mega tree: Falling=Driving, Snowflakes_Count=30, Snowflakes_Speed=25, Snowflakes_Type=2. Plus-shaped flakes blowing diagonally round the tree read as a blizzard.

Traps:
- In Driving mode any change to Count (for example a value curve on it) wipes and re-places every flake, so the snow jumps.
- In the falling modes Speed above about 29 looks the same as 29: flakes can't move more than one row per frame.
- Accumulating snow can fill the bottom solid on a long effect with a high Count.
- Bigger flake types on a small or one-row prop get clipped and look like random blobs.

## Snow Storm

Flakes with fading tails wander and drift around the prop in a random, wind-blown way, wrapping off one edge and onto the other; colours are picked between the first two palette colours.

- **Snowstorm_Count** (0 to 100): How many flakes there are (0-100), a fixed number whatever the prop size: sparse on a big matrix, crowded on a small prop. Changing it reseeds the storm.
- **Snowstorm_Length** (0 to 100): Length of each flake's fading tail in steps (0-100). Short is a quick twinkle of movement; long draws streaks.
- **Snowstorm_Speed** (1 to 50): Chance each frame that a flake moves, as speed out of 20 (1-50). 10 moves about every other frame; 20 and above all move every frame, so values above 20 look the same.

Recipes:
- quiet verse on matrix: Snowstorm_Count=30, Snowstorm_Length=30, Snowstorm_Speed=6. A light, slow drift adds winter texture without distracting from the vocals.
- instrumental interlude on mega tree: Snowstorm_Count=60, Snowstorm_Length=60, Snowstorm_Speed=12. Longer tails and more flakes fill the tree with swirling streaks.
- busy chorus background layer on whole-house group: Snowstorm_Count=100, Snowstorm_Length=20, Snowstorm_Speed=20. The most flakes at full speed with short tails gives an energetic flurry under other effects.

Traps:
- Speed above 20 changes nothing: every flake already moves every frame at 20.
- Movement is per frame, so a 40 fps sequence storms twice as fast as a 20 fps one with the same settings.
- Flakes wander in any direction rather than falling, so it does not look like snow falling straight down; for falling snow pick a different effect.
- Count is absolute, so 50 flakes nearly fills a small window frame but is barely visible on a large matrix.

## Spirals

Diagonal barber-pole stripes of palette colour wrapping around the prop and rotating, the classic mega tree look.

- **Spirals_3D**: Fades each stripe across its width so it looks rounded; which edge is bright depends on the sign of Spiral Wraps.
- **Spirals_Blend**: Colours the stripes with a gradient through the whole palette from bottom to top instead of each stripe in one colour.
- **Spirals_Count** (1 to 5): Labelled Palette Rep: how many times the palette's colour sequence repeats around the prop. Total stripes = palette colours x this number.
- **Spirals_Grow**: Stripes thicken into their gaps over the movement cycle.
- **Spirals_Movement** (-20.0 to 20.0): How many full turns the stripes rotate around the prop during the effect (-20 to 20). Negative turns the other way; 0 is still. Speed depends on effect length.
- **Spirals_Rotation** (-300 to 300): Labelled Spiral Wraps: how many columns (strings) the stripe slides sideways from bottom to top, so the number of full turns is this value divided by the prop's width in columns. Negative tilts the other way; 0 gives vertical stripes.
- **Spirals_Shrink**: Stripes thin out over the movement cycle; with Grow also on, they thicken then thin.
- **Spirals_Thickness** (0 to 100): How much of each stripe's slot is lit, 0-100 percent. Low gives thin lines with dark gaps; 100 fills the gaps for solid colour bands.

Recipes:
- chorus with continuous motion on mega tree: Spirals_Count=2, Spirals_Rotation=40, Spirals_Thickness=50, Spirals_Movement=4, Spirals_3D=1. Rounded stripes turning four times over the chorus; check that Rotation is one to two times the tree's string count for a good tilt.
- quiet verse on mega tree: Spirals_Count=1, Spirals_Rotation=20, Spirals_Thickness=25, Spirals_Movement=0.5. Thin slow stripes, half a turn over the whole verse.
- build into a drop on mega tree or tall pole: Spirals_Count=2, Spirals_Rotation=30, Spirals_Thickness=10, Spirals_Movement=3, Spirals_Grow=1. Stripes widen until the tree is nearly solid at the drop; add a value curve on Movement to accelerate.

Traps:
- Spiral Wraps is not a count of wraps: it is columns of sideways slide, so the same value gives many turns on a narrow prop and barely a tilt on a wide matrix. The panel shows the stored number divided by 10 (unverified).
- Stripe slot width is the prop width divided by (colours x Palette Rep) in whole pixels; if that is more stripes than the prop has columns it rounds to zero and the stripes pile on top of each other.
- Blend replaces each stripe's own colour, so with Blend on every stripe shows the same bottom-to-top gradient.
- Movement is turns per effect, so a long effect with Movement 1 crawls.

## Spirograph

A looping spirograph curve (the toy's flower-like loops) is drawn around the centre of the prop and rotates; it can breathe in and out.

- **Spirograph_Animate** (-50 to 50): Makes the petals grow (positive) or shrink (negative) steadily over time. Even 1 grows them about 20% a second; large values throw the pattern off the prop within a second.
- **Spirograph_Length** (0 to 50): How much of the curve is drawn (each unit is 18 degrees of travel; 20 = one full turn). Short gives a moving fragment, long gives the full flower.
- **Spirograph_R** (1 to 100): Size of the outer circle as a percent of half the prop's width. Bigger spreads the pattern out toward the edges.
- **Spirograph_Speed** (0 to 50): How fast the drawn section moves around the pattern (0 = frozen; 10 is about 200 degrees a second).
- **Spirograph_Width** (1 to 50): Line thickness in pixels (1-50). Thicker reads better from the street but renders much slower.
- **Spirograph_d** (1 to 100): How far the drawing point sits from the centre of the inner circle (percent of half-width). Bigger makes larger, loopier petals.
- **Spirograph_r** (1 to 100): Size of the inner rolling circle (percent of half-width); its ratio to R decides how many petals the pattern has. It is capped at R.

Recipes:
- flowing melody or vocal line on matrix or mega tree: Spirograph_R=60, Spirograph_r=25, Spirograph_d=40, Spirograph_Speed=10, Spirograph_Length=40, Spirograph_Width=2, Spirograph_Animate=0. A full looping flower that keeps turning, smooth enough to follow a melody.
- hypnotic bridge on matrix: Spirograph_R=80, Spirograph_r=30, Spirograph_d=60, Spirograph_Speed=5, Spirograph_Length=50, Spirograph_Width=1, Spirograph_Animate=1. Slow turning with petals that slowly swell; keep the effect a few seconds so they stay on the prop.
- fast run on matrix: Spirograph_R=50, Spirograph_r=10, Spirograph_d=30, Spirograph_Speed=40, Spirograph_Length=8, Spirograph_Width=2. A short fragment racing round the loops reads like a chase.

Traps:
- Length 0 draws nothing.
- Animate grows the petals without limit over the effect: anything above a few pushes the pattern off the prop very quickly.
- Width multiplies the work (more points times a wider stroke), so high widths on big matrices render slowly.
- Colours are chosen by distance from the centre in bands of (prop width / number of colours); on wide props most of the curve falls in the first band, so you mostly see colour 1.
- r larger than R is capped to R, which collapses the pattern to a simple circle of radius d.

## State

Lights named sections of a prop (for example the segments of a digit or the parts of a sign) according to a state definition set up on the model, either one fixed state or the states named on a timing track.

- **State_Color** (Graduate | Cycle | Allocate): Graduate blends through the palette over the effect; Cycle moves to the next palette colour at each timing mark; Allocate gives state 1 palette colour 1, state 2 colour 2, and so on.
- **State_Fade_Time** (0 to 1000): Milliseconds to fade each state in at the start of its timing mark and out at the end. 0 is a hard cut. Only works with a timing track.
- **State_Mode** (Default | Countdown | Time Countdown | Number | Iterate): Default shows the named states. Countdown reads the label as seconds and counts down on digit states; Time Countdown reads mm:ss or hh:mm:ss; Number shows a number with a decimal point; Iterate steps through the listed states across each timing mark. All but Default need a timing track.
- **State_State**: Pick one state to show for the whole effect. Leave it blank to follow the timing track instead.
- **State_StateDefinition**: Which state definition on the model to use. Without one set up on the model there is nothing to choose and the effect draws nothing.
- **State_TimingTrack**: The timing track whose mark labels name the states to show (several can be listed, separated by spaces or commas; * or <ALL> lights every state). Used only when State is blank.

Recipes:
- lyric-driven sign or word prop on prop with named states (sign, word board): State_Mode=Default, State_Color=Cycle, State_Fade_Time=100. Pick the model's state definition and a timing track whose labels name the states; each mark lights its state in the next palette colour with a short fade.
- countdown to show start or New Year on digit prop with digit states: State_Mode=Countdown, State_Color=Graduate. Label the timing mark with the number of seconds; the digits count down as the colour drifts through the palette.
- chase across parts of a prop on prop with named states: State_Mode=Iterate, State_Color=Allocate, State_Fade_Time=0. List several state names in each timing label; they light one after another across the mark, each in its own palette colour.

Traps:
- Needs a model with a state definition; on a prop without one it does nothing.
- If a state is picked in the State box, the timing track, Mode and Fade Time are all ignored.
- Countdown, Time Countdown and Number light states named by place value: ones 0-9, tens 10-90, hundreds 100-900, thousands 1000-9000, plus placeholders 00, 000, 0000, colon and dot. With other state names nothing lights.
- If the state definition turns on custom colours, the palette is ignored and each state uses its own colour (white if none set).
- xLights logs a warning that it may not work as expected on a transformed buffer (rotated, flipped and so on).

## Strobe

Random pixels flash on briefly in palette colours all over the prop, like camera flashes in a crowd; it is a scattered flash pattern, not the whole prop flashing at once.

- **Number_Strobes** (1 to 300): About how many new flashes start each frame (1-300). Low is an occasional sparkle; high is a dense crackle.
- **Strobe_Duration** (1 to 100): How many frames each flash stays lit (1-100). 1-3 is a sharp pop; 10 and up lingers and the prop gets fuller.
- **Strobe_Music**: Scales the number of flashes each frame by how loud the music is at that moment, so loud parts crackle and quiet parts go nearly dark.
- **Strobe_Type** (1 to 4): Flash shape, 1-4: 1 a single pixel; 2 the pixel plus two neighbours, randomly vertical or horizontal; 3 a plus sign; 4 randomly a plus or an X. Shapes 2-4 need a 2D prop to show.

Recipes:
- drop or chorus hit on mega tree: Number_Strobes=20, Strobe_Duration=2, Strobe_Type=1. Many short single-pixel pops read as an electric burst on a dense tree.
- loud, driving chorus on whole-house group: Strobe_Music=1, Number_Strobes=40, Strobe_Duration=3, Strobe_Type=3. Flash density follows the song's loudness, so the house breathes with the music.
- light accent under a verse on matrix: Number_Strobes=5, Strobe_Duration=6, Strobe_Type=4. A few star-shaped flashes add sparkle without taking over.

Traps:
- It does not flash the whole prop; for a whole-prop strobe use a different effect or short On effects on the beat.
- Duration counts frames, so flashes are half as long in a 40 fps sequence as in a 20 fps one.
- Reacts to music with no audio gives zero flashes, so the effect is blank.
- On a one-row line the up and down arms of types 2-4 fall off the prop.

## Tendril

A glowing, whip-like line (or a bundle of lines) that chases a moving point around the prop with springy, organic lag, like a ribbon on a stick. One colour at a time, shifting through the palette over the effect.

- **Tendril_Dampening** (0 to 20): How much each joint is dragged along by the one before it (0-20). Higher makes waves ripple down the tail like a whip.
- **Tendril_Friction** (0 to 20): How much speed each joint keeps per frame (0-20 maps to a narrow 0.4-0.6 range). Higher slides and overshoots more; lower is tighter and stiffer.
- **Tendril_Length** (5 to 100): Number of joints in each tendril; longer tails trail further behind the head.
- **Tendril_ManualX** (0 to 100): Manual movement only: target position across the prop, 0-100 percent. Drive it with a value curve to draw your own path.
- **Tendril_ManualY** (0 to 100): Manual movement only: target position up the prop, 0-100 percent.
- **Tendril_Movement** (Random | Square | Circle | Horizontal Zig Zag | Horiz. Zig Zag Return | Vertical Zig Zag | Vert. Zig Zag Return | Music Line | Music Circle | Manual): Path the head follows: Random jumps, Square (around the edges), Circle, Horizontal or Vertical Zig Zag, the Return versions (zig-zag one way, straight line back), Music Line or Music Circle (height or radius follows loudness), or Manual (follows Manual X and Y).
- **Tendril_Speed** (1 to 10): How often the head moves, 1-10: 10 moves every frame (smooth and fast), lower values move only every few frames, which gets jerky near 1.
- **Tendril_Tension** (0 to 39): How tightly the tail follows (0-39). High keeps the whole tendril close behind the head; low lets the tail end flop loosely.
- **Tendril_Thickness** (1 to 20): Line width in pixels. 1-2 for small props, 4+ to read on a coarse matrix.
- **Tendril_Trails** (1 to 20): How many tendrils follow the head together, each slightly springier than the last, so they fan out into a bundle.
- **Tendril_TuneMovement** (0 to 20): Size of each move: circle speed (3 degrees per step per unit), zig-zag frequency, square step size, random jump range. Higher is bigger, faster moves.
- **Tendril_XOffset** (-100 to 100): Shifts the path left or right, as a percentage of the width.
- **Tendril_YOffset** (-100 to 100): Shifts the path up or down, as a percentage of the height.

Recipes:
- flowing vocal melody on matrix: Tendril_Movement=Circle, Tendril_TuneMovement=6, Tendril_Speed=10, Tendril_Thickness=3, Tendril_Trails=4, Tendril_Length=60. A soft bundle of ribbons circling smoothly; the colour drifts through the palette across the phrase.
- verse where the lights should breathe with the singer on matrix: Tendril_Movement=Music Line, Tendril_TuneMovement=2, Tendril_Speed=10, Tendril_Thickness=2, Tendril_Trails=1. Sweeps side to side while its height follows the loudness; needs the song's audio.
- playful bridge on mega tree: Tendril_Movement=Horizontal Zig Zag, Tendril_TuneMovement=8, Tendril_Speed=9, Tendril_Thickness=2, Tendril_Dampening=15, Tendril_Tension=10. A loose whippy line zig-zagging up and down the tree.

Traps:
- Speed counts backward from 10: the head moves every (10 - Speed) frames, so Speed 1 updates only every ninth frame and looks stuttery.
- Tune Movement 0 with Vertical Zig Zag or Vert. Zig Zag Return divides by zero in the path maths (the horizontal versions guard against it); keep it at 1 or more (unverified on screen).
- Friction, Dampening and Tension are squeezed into narrow internal ranges, so small changes barely show; move them in big steps.
- The tendril is drawn as a smooth vector path, then copied into pixels; on a single string or roofline it is mostly invisible (unverified).
- Only one colour shows at any moment; it changes only by blending through the palette across the effect.

## Text

Words or numbers drawn in a font on the prop, static or scrolling, bouncing, flipping word by word, or counting down; mainly readable on matrices.

- **Text**: The words to show; type \n for a new line. Used before Text File and Lyric Track.
- **TextNoRepeat**: NoRep: scroll the text across once and leave it off the prop, instead of looping round again.
- **TextToCenter**: C: scrolling text stops when it reaches the middle and stays there; takes priority over No Repeat.
- **Text_Color_PerWord**: With several palette colours, change colour once per word; off, every letter takes the next colour.
- **Text_Count** (none | seconds | minutes seconds | to date \'d h m s\' | to date \'h:m:s\' | to date \'m\' or \'s\' | to date \'s\' | !to date!%fmt): Countdown mode: 'seconds' counts down from the number in Text; 'minutes seconds' from mm:ss (wrap extra words around it between slashes); the 'to date' options count to a date typed in Text using the computer's clock.
- **Text_Dir** (none | left | right | up | down | vector | up-left | down-left | up-right | down-right | wavey | word-flip | left-right | up-down): Movement: left/right/up/down scroll and loop; the four diagonals scroll diagonally; wavey zigzags; vector glides from Start X/Y to End X/Y over the effect; word-flip shows one word at a time; left-right and up-down bounce back and forth; none sits still at Start X/Y.
- **Text_Effect** (normal | vert text up | vert text down | rotate up 45 | rotate up 90 | rotate down 45 | rotate down 90): Letter layout: normal, stacked vertically (vert text up reads bottom to top, vert text down top to bottom), or rotated 45 or 90 degrees.
- **Text_File**: A text file whose lines are shown, used only when Text is empty. Must be the owner's file; never invent a path.
- **CHOICE_Text_Font** (Use OS Fonts): XL Font: 'Use OS Fonts' draws with the font picker's font. Any other value switches to xLights' own pixel fonts drawn by a different routine; only 'Use OS Fonts' is listed in the catalog.
- **FONTPICKER_Text_Font**: The system font (name, size, style) used with 'Use OS Fonts', stored as xLights' font description text. Copy it from an existing effect (unverified format).
- **Text_LyricTrack**: Show lyrics from a lyric timing track instead of fixed text. The value is the track name followed by ' - Phrases' or ' - Words'; used only when Text and Text File are empty.
- **Text_PixelOffsets**: Treat the X/Y position values as pixels instead of percent of the prop.
- **Text_Speed** (0 to 100): Scroll speed (0-100): about 2.5 pixels a second per unit (10 = about 25 pixels a second), the same at any frame rate. For word-flip it means how many times all the words go by during the effect.
- **Text_XEnd** (-200 to 200): Where vector movement ends across the prop (percent, or pixels with Offsets In Pixels). Only used by vector.
- **Text_XStart** (-200 to 200): Horizontal position offset: where static text sits, where vector starts, and an offset for the diagonals.
- **Text_YEnd** (-200 to 200): Where vector movement ends up or down the prop. Only used by vector.
- **Text_YStart** (-200 to 200): Vertical position offset: where static text sits and where vector starts.

Recipes:
- greeting between songs or over an intro on matrix: Text=Merry Christmas, Text_Dir=left, Text_Speed=10, Text_Effect=normal, TextNoRepeat=0, CHOICE_Text_Font=Use OS Fonts. A classic scrolling message; check the font height fits the matrix.
- sung lyrics on matrix: Text_Dir=none, Text_Speed=10, Text_Effect=normal, Text_LyricTrack=<the owner's lyric track> - Words, Text=. Leave the text empty and point Lyric Track at the owner's lyric track (phrase and word layers, from xLights' lyric import) so each word appears as it's sung.
- chorus title words on matrix: Text=JOY TO THE WORLD, Text_Dir=word-flip, Text_Speed=2, Text_Color_PerWord=1. One word at a time, twice through over the effect, each word a new colour.
- pre-show countdown on matrix: Text=10, Text_Count=seconds, Text_Dir=none. Counts 10 down to 0 once a second; make the effect at least 11 seconds long.

Traps:
- Text wins over Text File, which wins over Lyric Track: any text in E_TEXTCTRL_Text hides the file and the lyrics.
- Lyric Track needs a timing track with more than one row (phrases and words); the value must end in ' - Phrases' or ' - Words' exactly as xLights lists it.
- Speed means pixels-per-second for scrolling but number of passes for word-flip; 0 with word-flip shows only the first word.
- Without No Repeat or C, scrolling text loops, which can be distracting over a short effect.
- End X/Y do nothing unless Movement is vector.
- Rotated text (rotate up/down 45 or 90) is drawn by a separate routine: it uses only palette colour 1, ignores C and No Repeat, ignores Start X when static, and wavey, left-right and up-down fall back to static.
- On anything but a matrix of enough height the letters are unreadable; small fonts on low-resolution props smear.
- Lyric Track only reads a real xLights lyric track, one with phrase and word layers (made by xLights' lyric import or Papagayo); a single-layer label track shows nothing. Name it as xLights lists it: "<track> - Phrases" or "<track> - Words" (TextEffect.cpp).

## Tree

A mega-tree style pattern: the prop is shaded in horizontal bands of palette colour 1, each band bright at the bottom and darker at the top, like stacked tree branches. Optionally, rainbow garland lights fill in row by row.

- **Tree_Branches** (1 to 10): How many stacked branch bands from bottom to top. 3-5 reads clearly on a mega tree; 10 makes thin stripes.
- **Tree_ShowLights**: Adds zig-zag garland lights that fill in one branch at a time, alternating direction, each branch a different hue. Off leaves a still shaded tree.
- **Tree_Speed** (1 to 50): How fast the garland lights fill in. Only matters with Show Tree Lights on.

Recipes:
- warm, steady verse on mega tree: Tree_Branches=4, Tree_ShowLights=0. A calm shaded tree in the song's main colour, good under a sparkle layer.
- build through a section on mega tree: Tree_Branches=5, Tree_ShowLights=1, Tree_Speed=20. Garlands wrapping up the tree branch by branch match a rising section.
- simple bed for a matrix shaped like a tree on matrix: Tree_Branches=3, Tree_ShowLights=1, Tree_Speed=10. Draws a tree picture with lights filling in on a flat matrix (unverified how it reads).

Traps:
- Without Show Tree Lights the effect does not move, and Speed does nothing.
- Only palette colour 1 is used for the tree; the garland lights use their own fixed hues and ignore the palette.
- If Branches is not written to the file, xLights renders 1 branch, not the panel's default of 3.
- Garland lights sit on the bottom three rows of each branch: a branch must be at least two pixels tall to show any and four for the full zig-zag, so many branches on a short prop lose them.

## Twinkle

Lights across the prop fade up and down independently in palette colours, like classic twinkling string lights; the strobe option turns each twinkle into a single sharp blink.

- **Twinkle_Count** (2 to 100): Percent of the prop's lights that are twinkling at once (2-100). 5-15 is a gentle sprinkle; 50 and up is a busy shimmer.
- **Twinkle_ReRandom**: Old Render Method only: after each twinkle, a light gets a new random delay and colour (its position stays the same). The New Render Method ignores it.
- **Twinkle_Steps** (2 to 400): Length of one twinkle in frames, fading up for half and down for half (2-400). 30 at 20 fps is about 1.5 seconds; low values are quick glints, high values slow breathing.
- **Twinkle_Strobe**: Each light is only on for the single peak frame of its twinkle, so it blinks sharply instead of fading.
- **Twinkle_Style** (Old Render Method | New Render Method): Old Render Method twinkles a fixed, evenly spaced set of lights forever; New Render Method picks random lights and moves each twinkle to a new random light when it finishes, and copes with a value curve on Count.

Recipes:
- quiet verse or intro on rooflines and house outline: Twinkle_Style=New Render Method, Twinkle_Count=15, Twinkle_Steps=60. Slow, sparse twinkles give the classic soft holiday look under the vocals.
- chorus lift on mega tree: Twinkle_Style=New Render Method, Twinkle_Count=35, Twinkle_Steps=10. More lights and faster twinkles make the tree shimmer with energy.
- high-energy breakdown on arches: Twinkle_Style=New Render Method, Twinkle_Strobe=1, Twinkle_Count=20, Twinkle_Steps=6. Sharp single-frame blinks scattered on the arches read as fast sparkle.
- nostalgic, old-fashioned section on roofline: Twinkle_Style=Old Render Method, Twinkle_ReRandom=1, Twinkle_Count=25, Twinkle_Steps=40. Evenly spaced bulbs twinkling with changing colours recall traditional twinkle strings.

Traps:
- If the style key is left out, the renderer uses the Old Render Method, even though the xLights panel defaults new effects to New; always write it.
- With the Old Render Method, changing Count (for example with a value curve) restarts the whole twinkle pattern each time the count changes, which looks like a glitch.
- Old Render Method spaces its lights evenly, which can look like a regular grid or stripes on a matrix.
- Steps counts frames, so the same value twinkles twice as fast at 40 fps as at 20 fps.
- Re-Randomize does nothing with the New Render Method.

## VU Meter

Lights driven directly by the song or by a timing track: spectrum bars, a scrolling waveform, the whole prop flashing or changing colour on each beat, bars stepping along per beat, or a shape that swells with loudness. Over 40 types share one panel, and the same slider means different things per type.

- **Filter**: Timing Event types only react to marks whose label contains this word; blank reacts to every mark, and several words can be separated with ';'. Use it to fire only on marks labelled, say, 'kick'.
- **Regex**: Treat the Filter text as a regular-expression pattern instead of plain words.
- **SVGFile**: Picture file used when Shape is SVG.
- **VUMeter_Bars** (1 to 100): Means different things by type: number of frequency bars for Spectrogram, number of segments for Level Bar and Timing Event Bar, number of frames to fade or fall for Level Pulse, Level Jump, Timing Event Pulse and Jump, and history length for Volume Bars and Waveform.
- **VUMeter_EndNote** (0 to 127): Highest note included (84 is a high C around 1 kHz). Set a narrow range around the kick drum or a melody to react to just that.
- **SLIDER_VUMeter_Gain** (-100 to 100): Boosts or cuts the audio level before it is used: -100 silences, 0 leaves it, +100 doubles it (capped at full). Raise it for quiet songs that never trigger.
- **TEXTCTRL_VUMeter_Gain**: Text box twin of Gain; the render reads the slider key first.
- **VUMeter_LogarithmicX**: Spaces Spectrogram bands on a logarithmic scale, giving the bass and mids more of the width.
- **VUMeter_Sensitivity** (0 to 100): Also type-dependent: the loudness trigger level in percent for Level and Note types (lower triggers more often), frames to hold peaks for Spectrogram Peak, trail length for Spectrogram Line, brightness between marks for Timing Event Color, and a size scale for Level Shape (unverified how it scales).
- **VUMeter_Shape** (Circle | Filled Circle | Square | Filled Square | Diamond | Filled Diamond | Star | Filled Star | Tree | Filled Tree | Crucifix | Filled Crucifix | Present | Filled Present | Candy Cane | Snowflake | Heart | Filled Heart | SVG): Shape used by Level Shape: circles, squares, diamonds, stars, trees, crosses, presents, candy cane, snowflake, hearts (filled or outline), or SVG to use a picture file.
- **VUMeter_SlowDownFalls**: Spectrogram bars drop by 5 percent a frame instead of instantly, and Level Shape shrinks smoothly. Usually smoother; turn off for a twitchy, punchy look.
- **VUMeter_StartNote** (0 to 127): Lowest musical note (0-127, where 36 is a low C around 65 Hz) included for Spectrogram, Note and Dominant Frequency types. Raise it to ignore the bass.
- **VUMeter_TimingTrack**: Name of the timing track that drives Timing Event and Pulse types, for example a beat or bar track. Ignored by audio-only types.
- **VUMeter_Type** (Spectrogram | Spectrogram Peak | Spectrogram Line | Spectrogram Circle Line | Volume Bars | Waveform | Frame Waveform | On | Color On | Dominant Frequency Colour | Dominant Frequency Colour Gradient | Intensity Wave | Pulse | Level Bar | Level Random Bar | Level Color | Level Pulse | Level Jump | Level Jump 100 | Level Pulse Color | Level Shape | Timing Event Bar | Timing Event Bar Bounce | Timing Event Random Bar | Timing Event Bars | Timing Event Spike | Timing Event Sweep | Timing Event Sweep 2 | Timing Event Timed Sweep | Timing Event Timed Sweep 2 | Timing Event Alternate Timed Sweep | Timing Event Alternate Timed Sweep 2 | Timing Event Timed Chase From Middle | Timing Event Timed Chase To Middle | Timing Event Color | Timing Event Jump | Timing Event Jump 100 | Timing Event Pulse | Timing Event Pulse Color | Note On | Note Level Pulse | Note Level Jump | Note Level Jump 100 | Note Level Bar | Note Level Random Bar): Which look. Groups: Spectrogram types (frequency bars, peaks, lines; need a 2D prop), Volume Bars, Waveform, Intensity Wave (loudness history), On, Color On, Pulse (whole-prop brightness), Level types (react when loudness passes Sensitivity), Timing Event types (react to marks on a timing track), Note types (react to a frequency range), Dominant Frequency Colour (colour by pitch).
- **VUMeter_XOffset** (-100 to 100): Shifts Spectrogram and Level Shape drawing left or right, as a percentage of the width.
- **VUMeter_YOffset** (-100 to 100): Shifts Spectrogram, Waveform and Level Shape drawing up or down.

Recipes:
- chorus where colours should change on every beat on mega tree, arches or the whole house: VUMeter_Type=Timing Event Color, VUMeter_TimingTrack=<name of the beat timing track>, VUMeter_Sensitivity=100. The whole prop jumps to the next palette colour at every beat mark, which keeps colour changing constantly without placing hundreds of effects.
- drum hits in a driving verse on mega tree: VUMeter_Type=Level Pulse, VUMeter_Bars=8, VUMeter_Sensitivity=60, SLIDER_VUMeter_Gain=0. Flashes colour 1 on each loud hit and fades over 8 frames; lower Sensitivity if it misses hits.
- beat-by-beat build on roofline: VUMeter_Type=Timing Event Bar, VUMeter_TimingTrack=<name of the beat timing track>, VUMeter_Bars=8. Each beat lights the next eighth of the roofline in the next palette colour, so the eye walks along the house in time.
- instrumental break on matrix: VUMeter_Type=Spectrogram Peak, VUMeter_Bars=24, VUMeter_StartNote=36, VUMeter_EndNote=96, VUMeter_Sensitivity=10, VUMeter_SlowDownFalls=1, VUMeter_LogarithmicX=1, VUMeter_XOffset=0. A classic equaliser with peak dots that hold for 10 frames; reads well on a matrix, not on lines.

Traps:
- If a key is left out the render's own fallback applies, which differs from the panel: Type falls back to Waveform, Bars to 6, Start Note to 0 and End Note to 127. Always write Type and Bars.
- For most types Bars is capped at the prop's width in pixels, including Level Pulse and Level Jump where Bars is the fade length; on a narrow prop the fade gets cut short. Timing Event Pulse, Pulse Color, Jump and Jump 100 are not capped.
- Timing Event types only read a timing track that has exactly one layer; a lyrics track with phrase, word and phoneme layers is ignored and nothing fires.
- Timing Event types fire only on the exact frame a mark starts; marks that do not land on a frame boundary are missed (unverified how often xLights marks miss).
- Any non-zero Horizontal Offset on a Spectrogram type makes every bar one pixel wide.
- Audio types do nothing without the song's audio loaded; Gain -100 makes them dark.
- Level Color and Timing Event Bar show nothing until the first trigger, so the effect can look late at its start.

## Video

A video clip plays on the prop, scaled to fit it, so the prop shows moving pictures.

- **Duration**: Read-only display of the loaded video's length; the renderer never reads it.
- **SampleSpacing** (0 to 200): 0 scales the whole video to fit the prop. Above 0, the video is opened at full resolution and every Nth pixel is picked, for pixel-exact sampling on dense matrices.
- **SynchroniseWithAudio**: Use the sequence's own media file as the video (when the sequence's audio is itself a video file), starting at the matching point in the song. Overrides Start Time and Duration Treatment.
- **Video_AspectRatio**: Keep the video's proportions (black bars where it doesn't fit) instead of stretching it to fill the prop.
- **Video_CropBottom** (0 to 100): Percent of the video cut off the bottom (0 = none). Value curves on the crop edges pan or zoom across the picture.
- **Video_CropLeft** (0 to 100): Percent of the video cut off the left (0 = none).
- **Video_CropRight** (0 to 100): Right edge kept, in percent from the left (100 = no crop).
- **Video_CropTop** (0 to 100): Top edge kept, in percent from the bottom (100 = no crop).
- **Video_DurationTreatment** (Normal | Normal No Blue | Loop | Slow/Accelerate | Manual | Manual and Loop): What happens when the clip and effect lengths differ: Normal plays at real speed and shows solid blue after the clip ends; Normal No Blue shows nothing after the end; Loop restarts it; Slow/Accelerate stretches or squeezes it to fit the effect exactly; Manual plays at the Speed setting; Manual and Loop does that and wraps around.
- **Video_Filename**: Path of the owner's video file (usually in the show folder). Required; never invent a filename.
- **Video_Speed** (-10.0 to 10.0): Playback speed for Manual modes only (1 = normal, 0.5 = half speed, negative plays backwards). Ignored by the other duration treatments.
- **Video_Starttime** (0.0 to 0.2): Seconds into the clip to start from, to skip a slow opening.
- **CHECKBOX_Video_TransparentBlack**: Make near-black pixels of the video see-through so the layer below shows; good for clips shot on black.
- **TEXTCTRL_Video_TransparentBlack** (0 to 300): Threshold for Transparent Black: pixels whose red+green+blue add up to this or less become see-through (out of 765).

Recipes:
- intro or interlude clip on matrix: Video_DurationTreatment=Slow/Accelerate, Video_AspectRatio=1, Video_Starttime=0. The clip fits the effect exactly; needs E_FILEPICKERCTRL_Video_Filename set to the owner's video file.
- whole song with its music video on matrix: SynchroniseWithAudio=1, Video_AspectRatio=1. Plays the sequence's own media in sync with the song; only works when the sequence's media file is a video.
- looping background texture under other effects on whole-house 2D group: Video_DurationTreatment=Loop, CHECKBOX_Video_TransparentBlack=1, TEXTCTRL_Video_TransparentBlack=60. A clip shot on black loops while its dark parts let the layers below show; needs the owner's video file.

Traps:
- A missing or unreadable file paints the prop solid red; Normal paints it solid blue once the clip runs out. Both are xLights' warning colours, not part of the video.
- Nothing renders on a prop one pixel tall (xLights logs 'Cannot render video onto a 1 pixel high model').
- Start Time: the catalog's 0-0.2 range is the panel's placeholder before a video loads; the panel resets the limit to the video's length (the real value is in seconds).
- Speed does nothing unless Duration Treatment is Manual or Manual and Loop.
- Crop Top and Crop Right are 'edge kept' values where 100 means no crop; setting them to 0 crops away almost everything.
- Changing the prop size or crop with value curves reopens the video at the new size, which is slow.

## Warp

Distorts whatever the layers below are showing: water-drop rings, ripples, swirls, dissolves, circle reveals, wavy wobble, mirroring, copying or flipping. It adds no colour of its own.

- **TEXTCTRL_Warp_Cycle_Count**: How many back-and-forth cycles for the constant treatment, or how many drops for single water drop. This text value is the one xLights reads.
- **SLIDER_Warp_Cycle_Count** (1 to 10): Slider partner of the Cycle Count text box; the render reads the text box.
- **TEXTCTRL_Warp_Frequency**: How many rings or bands for ripple and banded swirl; higher is more, finer rings. This text value is the one xLights reads.
- **SLIDER_Warp_Frequency** (0 to 40): Slider partner of the Frequency text box; the render reads the text box.
- **TEXTCTRL_Warp_Speed**: Speed of the waves or swirl for water drops, ripple, circular swirl and wavy; higher is faster or tighter. This text value is the one xLights reads.
- **SLIDER_Warp_Speed** (0 to 40): Slider partner of the Speed text box; the render reads the text box, so set both to the same value.
- **Warp_Treatment_APPLYLAST** (constant | in | out): For ripple, dissolve, banded swirl, circle reveal, circular swirl and drop: in reveals the picture over the effect, out takes it away, constant goes back and forth Cycle Count times. Use in/out as transitions.
- **Warp_Type** (water drops | dissolve | circle reveal | banded swirl | ripple | single water drop | circular swirl | drop | wavy | sample on | mirror | copy | flip): The distortion. water drops and single water drop ripple outward like a drop in a pond; ripple, banded swirl and circular swirl twist the picture; dissolve and circle reveal fade it in or out; drop pulls it toward a point; wavy wobbles it; sample on fills the prop with the one colour found at X/Y; mirror, copy and flip reflect or repeat it.
- **SLIDER_Warp_X** (0 to 100): Horizontal centre of the distortion (or the mirror/flip line, or the sample point), percent of width.
- **TEXTCTRL_Warp_X**: Text partner of the X slider; read only if the slider key is missing.
- **SLIDER_Warp_Y** (0 to 100): Vertical centre of the distortion, percent of height.
- **TEXTCTRL_Warp_Y**: Text partner of the Y slider; read only if the slider key is missing.

Recipes:
- drop or downbeat over a busy layer on matrix: Warp_Type=single water drop, TEXTCTRL_Warp_Cycle_Count=1, SLIDER_Warp_Cycle_Count=1, SLIDER_Warp_X=50, SLIDER_Warp_Y=50. One splash ripples through whatever is underneath right on the hit; needs Canvas on and an effect on the layer below.
- section transition in on matrix: Warp_Type=circle reveal, Warp_Treatment_APPLYLAST=in, SLIDER_Warp_X=50, SLIDER_Warp_Y=50. The new section's picture opens from the centre as a growing circle.
- dreamy bridge on matrix: Warp_Type=wavy, TEXTCTRL_Warp_Speed=10, SLIDER_Warp_Speed=10. A slow wobble over a picture or colour wash feels like heat haze.
- symmetry for a chorus on matrix: Warp_Type=mirror, SLIDER_Warp_X=50, SLIDER_Warp_Y=100. Mirrors the left half onto the right, making any effect below symmetrical.

Traps:
- It only works with Canvas mode turned on in that layer's blending settings (layer setting T_CHECKBOX_Canvas=1); xLights warns that without it Warp does nothing.
- It needs an effect on a layer below on the same prop; over nothing it shows nothing.
- Speed, Frequency and Cycle Count are read from the TEXTCTRL keys only; writing just the SLIDER keys leaves them at 20, 20 and 1.
- If neither the SLIDER nor TEXTCTRL X/Y key is written, the centre defaults to 0 (a corner), not the panel's 50.
- Treatment does nothing for water drops, single water drop, wavy, sample on, mirror, copy and flip.
- Mirror with X at 100 (or flip with X at 0) changes nothing horizontally; the line has to sit inside the prop.

## Wave

A moving line shaped like a wave (smooth, triangle, square, shrinking or ivy-like) travels sideways across the prop; it can be mirrored top to bottom and filled with a solid colour, rainbow or palette shading.

- **Fill_Colors** (None | Rainbow | Palette): None draws the wave in palette colour 1; Rainbow runs hues through the wave's thickness; Palette shades through the palette across the thickness.
- **Mirror_Wave**: Adds a flipped copy below the center, so the wave opens and closes like a mouth or a symmetric pulse.
- **Number_Waves** (180 to 3600): How much wave fits across the width, in degrees: 180 is half a wave, 360 one full wave, 900 (default) two and a half. For ivy it is how many prop-widths the ivy grows across.
- **Thickness_Percentage** (0 to 100): Thickness of the wave line as a percent of half the prop's height (0-100). Low is a thin line; high is a fat ribbon.
- **Wave_Direction** (Right to Left | Left to Right): Right to Left (default) or Left to Right travel.
- **Wave_Height** (0 to 100): How tall the wave swings, percent of the prop's height (0-100). 0 is a flat line.
- **Wave_Speed** (0.0 to 50.0): How fast the wave travels (0-50), adjusted for frame rate. 0 freezes it; 10 is a steady roll; 30 and up races.
- **Wave_Type** (Sine | Triangle | Square | Decaying Sine | Fractal/ivy): Sine is a smooth curve, Triangle a zigzag, Square a stepped on-off line, Decaying Sine shrinks to a flat line over time, Fractal/ivy is a random branching line that grows across the prop.
- **Wave_YOffset** (-250 to 250): Shifts the whole wave up or down, in percent of half the prop's height (-250 to 250); use it to ride the wave along the top or bottom of a matrix.

Recipes:
- flowing verse on matrix: Wave_Type=Sine, Number_Waves=720, Thickness_Percentage=10, Wave_Height=60, Wave_Speed=8, Fill_Colors=Palette. Two smooth waves rolling at a moderate pace match a legato vocal line.
- punchy chorus on mega tree: Wave_Type=Square, Number_Waves=1080, Thickness_Percentage=20, Wave_Height=80, Wave_Speed=20, Mirror_Wave=1, Fill_Colors=Rainbow. Hard-edged, mirrored, fast square waves give a bold rhythmic pattern.
- song ending or fade-out on matrix: Wave_Type=Decaying Sine, Number_Waves=900, Thickness_Percentage=8, Wave_Height=100, Wave_Speed=10. The wave flattens out over the effect, which reads as the music winding down.
- mysterious bridge on matrix: Wave_Type=Fractal/ivy, Number_Waves=180, Thickness_Percentage=5, Wave_Speed=4, Wave_Direction=Left to Right. A branching line slowly grows across the matrix like a vine (exact look unverified).

Traps:
- If Number of Waves is left out, the renderer uses 1 degree across the whole width, which is a nearly flat line; always write it (180 or more).
- Wave Height 0 or Speed 0 gives a flat or frozen line.
- Decaying Sine flattens faster at higher Speed, so on a long effect it may be a flat line for most of its length.
- On a one-row prop there is no height to show a wave; use a matrix, tree or tall group.
- Fill None uses palette colour 1 even though the source comment calls it colour 2.
