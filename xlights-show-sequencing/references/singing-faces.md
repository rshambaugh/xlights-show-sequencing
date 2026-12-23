# Singing faces

Faces are where viewers look first and where show owners correct the most.

## Casting: propose, then wait for the owner's yes

- Find the faces in the layout (`xlights_layout.py` lists every model with a face definition) and
  keep a cast history in the playbook: which face led each song.
- For a new song, **propose** a cast before placing a single mouth: who leads each verse, who takes
  the bridge, which lines are a duet, which are "choir". Do not give the lead to the face that led the
  previous song in the show order, so the faces take turns across the night. Say why each face fits
  (range, character, the line itself).
- **Wait for the owner's yes.** `face_words.py parts` proposes who sings each line from the separated
  tracks (and, in a duet, from how high each voice sits). That is a proposal too: never sync on it
  before their yes. Build house and yard effects while you wait.
- "Choir" means all the faces together only when the owner says so, and only on the lines they mark.
  A prop named a quartet or choir is still one part. It must not sing a soloist's lines.
- Keep three decisions separate: who is singing, which mouth shape shows at each attack and
  release, and when the face is lit.

## Words and timing: known lyrics, fitted onto the separated voices

A transcription alone mishears, drops backing words and is often 100-300 ms off. Start from the real
lyrics and use transcriptions as witnesses. Six steps, all with `scripts/face_words.py` and
`scripts/vocal_check.py`:

1. **Split the voices.** Vocals out of the song (Demucs or any splitter), then the vocal track through a
   "karaoke" model that parts the lead from the backing singers (audio-separator with a mel-band
   roformer karaoke model works well). Two tracks: `lead.wav`, `backing.wav`.
2. **Put them on the song's clock.** `face_words.py clock --song SONG.mp3 --out stems/ raw/*.wav`.
   Tracks split from an MP3 often run 25 ms behind it, so every mouth and drum hit taken from them would
   be late. Do this for the drum track too, before `analyse_audio.py --stems`.
3. **Get the lyrics.** `face_words.py lyrics --title ... --artist ... --song SONG.mp3 --out
   analysis/lyrics.json` finds timed lyrics for a recording of the same length. Not there: ask the owner
   for an .lrc (`--lrc`). They are working notes: never publish them or put them in a shared file.
4. **Transcribe each track twice**, with two Whisper models (`vocal_check.py words stems/lead.wav --model
   small.en`, then `medium.en`; the same for backing), **and once more with a third model
   (large-v3-turbo) that you keep back as the judge** for step 6. Never give the judge to step 5.
5. **Make the parts.** `face_words.py parts ... --out analysis/parts` (add `--leads 2` for a duet). It
   casts whole lines, places each word, closes the mouth when the voice stops, and writes one word file
   per part plus `cast.tsv`. **Show the owner that cast** in plain words, especially lines marked "check",
   and wait for their yes. To change a line, edit the second column and run it again with `--cast`.
6. **Build, then gate the built sequence.** One plan `timing` entry with `"lyrics": true` per part
   (`{"name": "Lead", "file": "analysis/parts/lead.txt", "lyrics": true}`): it makes the phrase, word and
   phoneme rows the mouth reads, from xLights' own dictionary. Point each face's `TimingTrack` at its
   singer's track. Then:
   `face_words.py gate SEQ.xsq --song SONG.mp3 --lead stems/lead.wav --backing stems/backing.wav
   --lead-track "Lead" --backing-track "Group" --judge heard/judge-lead.txt heard/judge-backing.txt
   --lyrics analysis/lyrics.json`

**Never ask the owner to watch a sequence that fails the gate**, and never fix it word by word from
their notes: a miss they point out is a sign of a method or casting fault, so look for its cause across
the whole song. If a section still fails after you have tried, say which one and why before they watch.
"Not proven" means the judge heard too few words there: transcribe the full vocal with one more model and
pass it as another `--judge`. The gate cannot see the feel, or a mouth shape that reads wrong.

**Who sings what:**

- **Backing singers are not a choir of every face.** Separate faces take separate parts: the hook and the
  answers (`group.txt`) go to one set, harmonies (`harmony_*.txt`) to another, leads to their own faces.
  Everyone together only where the song really does that.
- In a chorus the group often sings the hook while the LEAD sings the bracketed ad-libs. The sheet's
  brackets don't decide it; the separated tracks do.
- **In a duet, pitch alone can't name the singer of a high line.** A man singing high shares his
  partner's notes, so `--leads 2` marks every high line "check". Look up who sings which verse, listen,
  and ask the owner about those lines by section before building.
- **Two leads in a chorus usually sing it together.** `parts --leads 2` measures whether the lead track holds
  two voices, and gives such lines, and any short solo between them, to `both`. Do not swap faces every
  line or two: viewers read it as confusion. Default to two lead faces plus one backing group; harmony
  faces are an extra to offer, not a default.
- **The backing part follows the backing singers' own notes**, not the sheet. `parts` cuts the backing track
  at each real dip and opens the mouths once per note: a dark, long note is an "ooh" (open through a change
  of pitch), a bright one takes the answer's word, or the word the lead sings with it. An answer the sheet
  lists once but two transcriptions hear again is added, on the rhythm of its other copies.
- The word files' fourth column holds the start of each later syllable, so "christmas" changes shape on
  "mas" and holds that vowel. Laid out evenly, a held word shuts the mouth in mid-note.
- The gate also fails a backing part that leaves notes with no mouth open or starts off its notes, and any
  face that shuts in the middle of a held note.
- **Short "ooh"s before the first line can be missing from both voice tracks**: a splitter files them with the
  instruments. Where the sheet lists one, `parts` finds its chord in the song and every copy of it that nobody
  else sings over. Give the gate `--lyrics` too: it then fails if any of them has a shut mouth. If the sheet
  lists none, ask the owner whether they hear any in the intro.
- One singer who records all the parts is the hardest case: the splitter tells singers apart partly by
  voice. Expect more lines marked "check".
- Without these tools, `vocal_check.py words` then `snap` still gives a usable single track, less exact.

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
- Show outline on (the build turns it on unless the plan or the owner's record, `faces.<name>.outline`,
  says off): with it off, a singing bulb is just floating eyes and a mouth, without its coloured body.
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
