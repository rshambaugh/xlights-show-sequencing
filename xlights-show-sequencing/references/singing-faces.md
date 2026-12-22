# Singing faces

Faces are where viewers look first and where show owners correct the most.

## Casting: propose, then wait for the owner's yes

- Find the faces in the layout (`xlights_layout.py` lists every model with a face definition) and
  keep a cast history in the playbook: which face led each song.
- For a new song, **propose** a cast before placing a single mouth: who leads each verse, who takes
  the bridge, which lines are a duet, which are "choir". Do not give the lead to the face that led the
  previous song in the show order, so the faces take turns across the night. Say why each face fits
  (range, character, the line itself).
- **Wait for the owner's yes.** Never guess a singer from the voice's timbre and never start syncing
  on your own proposal. Build house and yard effects while you wait.
- "Choir" means all the faces together, and only on the lines the owner marks. A choir must not
  sing a soloist's lines.
- Keep three decisions separate: who is singing, which mouth shape shows at each attack and
  release, and when the face is lit.

## Hear every sung word, from the stems

The lyric sheet is a summary. Ad-libs, "hey hey"s, call-and-response echoes, backing-choir answers
and chants that repeat are usually missing from it, and those are where most face corrections come
from.

1. Separate the vocals (Demucs, or the stems the song came with: lead and backing separately helps).
2. Transcribe the **vocal stem**, word by word with times:
   `python3 scripts/vocal_check.py words stems/vocals.wav --out analysis/sung_words.txt --lyrics lyrics.txt`
   It lists every word sung more often than the sheet shows, runs of repeated syllables, and lines on
   the sheet nobody sang. Run it on the backing stem too.
3. Treat the transcription as a lead: Whisper also mishears, and invents words over a drop. Check
   every surprise on the stem's waveform and by ear.

## Mouths follow the audio, not the lyric sheet

- **Each syllable starts on the vocal's own onset.** Do not stretch a word across a gap: if a singer
  leaves air between two words of a line, the mouth closes in the gap and reopens on each syllable.
  A word laid evenly over its lyric-tool span looks slow and late.
- Keep the mouth open through held notes and vibrato. One note can change pitch without a new syllable.
- Reopen on every real repeated attack: each "la" of a fa-la, each "hey" of a "hey hey hey", each of
  several "oh"s. Each syllable of a two-word greeting must visibly move.
- **Match the mouth to the vowel.** Open vowels (as in "hey", "ah", "eye") get an open shape (AI or
  E); rounded vowels ("oh", "who", "row") get O, U or WQ. A round mouth on an open vowel is the error
  viewers notice. Where the owner prefers a shape for a word, their ear wins: note it in the playbook.
- Check the model's actual mouth masks: two phoneme labels can light the same pixels, so a repeated
  syllable may need a narrower consonant or a brief reset to read.

## Repeated passages

- A chorus, a chant or a hook that returns needs its mouths on **every** pass. Lyric tools and
  copy-paste workflows often sync the first pass only.
- `analyse_audio.py` lists passages that come back (`repeats.txt`); `vocal_check.py faces` lists
  sung stretches that no face covers. Sync the second pass from its own audio: tempo pushes and
  ad-libs differ between passes, so a pasted copy is a start, not the answer.

## Check the sync against the vocal

```
python3 scripts/vocal_check.py faces "Song - v2.xsq" --vocals stems/vocals.wav --out analysis/face-check.md
```

For each face timing track it reports words that start away from the vocal onset, words stretched
over silence, mouth shapes on the wrong vowel family, and sung stretches no face covers. One singer's
stem per run is clearest; run it for each singer's track with `--track`. Fix the real problems, leave
deliberate choices, and listen once more at normal speed.

It warns when it can't find xLights' phoneme dictionary (the vowel check is then skipped: pass
`--dict`) and when the audio looks like the full mix rather than a vocal stem (instrumental parts then
show up as "singing no face covers"). Pass on both warnings to the person; don't report instrumental
stretches as missed singing.

## At rest

- Faces stay visible at rest between words: a closed rest mouth and the outline, not blinking out
  and not frozen with the mouth open.
- A face that sings at a known time should be lit before its first word.
- Natural blinking helps; check auto-blink does not shift when you re-render.

## Setting up the Faces effect (how one owner builds them by hand)

- One timing track per singer, with phrase, word and phoneme layers; the phoneme layer drives the mouth.
- One Faces effect per passage, not one for the whole song. When a passage needs different timing
  (a spoken intro, a rap tail, one ad-lib), make a small timing track just for it and point that
  passage's Faces effect at it.
- Outline on, an outline "use state" so the face stays visible at rest (e.g. Solid Outline, or the
  model's body-outline state), eyes Auto, blink Fast.
- **The face's own colours, never the song's.** Unless the face definition sets its own colours,
  xLights paints the face from the Faces effect's palette: colour 1 the mouth, 2 the eyes, 3 the
  outline, 4 the second outline. Give it the song palette and a white Santa turns orange and a blue
  bulb sings in red (a tester's side-by-side showed exactly this). Read each face's colours from the
  owner's own sequences (`scripts/xsq_tool.py face-colours <their .xsq files> --into
  preferences.json`) or ask what colour each part is, and leave `"colors"` out of Faces plan entries:
  the build then uses the face's own colours, and reports a plan that would repaint a face.
- **The owner's version of the face.** A prop can carry several face versions (Santa, Santa No
  Brows, Santa Warm; a bulb plain, Blue, Red). xLights' "Default" is just the first one in the
  layout, often a plain version painted by the effect's colours. The same tester's bulbs sang in the
  song's colours and his Santa came out amber from the Warm version. `face-colours` also saves the
  version (`face_definition`) and outline state (`outline_state`) the owner sings each face with;
  leave the face version and outline state out of the plan and the build uses theirs. A version or
  state the prop does not have stops the build. With nothing on record, the build reports a prop
  whose first version is plain while others bring their own colours: ask the owner which they use.
- "Suppress when not singing" with Fade hides a face between lines. Use it only where the owner wants
  the face gone; most owners want faces visible at rest.
- Splitting a cast by stem works well: words from the lead stem's word times; the backing stem's
  onsets as chant syllables ("bom", "oh"), split low chant from high "oh"s by the passage's median
  pitch (single-onset pitch flips); a second singer joins a lead word only where their own stem
  is within a few dB of the lead.

## Extras

- A signature vocal moment can drive colour on one part of the singer (e.g. the outline changes
  colour on each fast repeated syllable), then return to normal. Keep it to the named prop.
- For a face-only fix, diff the new .fseq against the previous one (`fseq_check.py --diff`) and
  confirm no other prop changed.
