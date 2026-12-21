# <Show name> playbook

Read this before any sequencing or FPP work. If this page and <owner> disagree, <owner> wins:
add the correction to the log at the bottom, in their words.

## 1. What makes a show good, in <owner>'s words

<!-- Their taste, quoted where possible. Examples of the kind of thing that belongs here:
- Variety above all: keep the viewer surprised.
- Use animated lines almost all the time; solid looks only for beat hits.
- Never total darkness; lulls before a build need real, enticing motion.
- Pulses lit on the beat and dark between, at the true tempo.
- The biggest moments of each song get every light. -->

## 2. Palette

<!-- e.g. Christmas colours only: red, green, blue, white, gold. No pinks. -->

## 3. The display as seen from the street

<!-- Name the sections people see (left / middle / right, yard, roof), which xLights models and
groups make up each one, and which edge props belong to which section. Note props that count as
the same kind (e.g. doors are windows). Note props that are planned but not installed: never
sequence those. -->

| Section | Models and groups (edges included) |
|---|---|
| | |

<!-- Start from `scripts/xlights_layout.py <show folder>`: it lists every model and group, left to
right, with a role hint. Confirm each section with <owner> and use these exact group names in plans.
Note any group that should exist but doesn't (ask <owner> to add it in xLights). -->

## 3b. Effect preferences by prop

<!-- From the owner interview (references/owner-interview.md) and every correction since. Their words
in quotes. The same answers live in preferences.json, which every plan names so the tools check them.
Props not up this year go in the last row: never sequence them. -->

| Group or prop | Likes | Avoid | Never | Their words, direction, speed, job in the show |
|---|---|---|---|---|
| | | | | |
| Not installed this year: | | | | |

## 4. Singing faces

<!-- Faces and their xLights models, which states/outlines to use, their look at rest.
Casting is decided per song by <owner>: propose a cast, wait for their yes, keep each song's cast here. -->

| Song (show order) | Lead | Others / choir lines | Approved by <owner> on |
|---|---|---|---|
| | | | |

<!-- Mouth preferences in <owner>'s words, e.g. a word they want shown with a particular shape. -->

## 4b. Signature lines and light-up words

<!-- Lines that get spelled across the display, which section lights on which word, and the colour. -->

## 5. How to build a song here

<!-- Folder layout, where audio and stems live, render command, preview folder with a Null
controller, how many xLights windows to use, how to hand a review over. -->

Headless render (adjust paths):
`xLights --headless --show <show folder> --media <media folder> --outputdir <out> <seq.xsq>`

## 6. FPP

<!-- Address, model, FPP version, playlists and schedule, which output config endpoint to watch,
where release folders live, any quirks seen (e.g. saved playlist loads at the next loop). -->

- Change nothing on FPP without <owner>'s explicit OK.

Companion previews (video, web page, window screen ...): where each lives, how it is updated, and
that each is named after the FPP sequence file it shows.

## 7. Pitfalls we have hit

<!-- Anything that cost a round: wrong media path, dark export, mapping surprises, etc. -->

## 8. Correction log

Newest first. Date, <owner>'s exact words in quotes, then one line: the lesson.

- YYYY-MM-DD, <song>: "<their words>". Lesson: ...
