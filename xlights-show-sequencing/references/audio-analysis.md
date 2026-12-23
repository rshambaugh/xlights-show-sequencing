# Analysing a song before sequencing

The music is the score. Everything below happens before the first effect is placed.

## Lock the clock

- Use the exact file FPP will play. Hash it (`shasum -a 256`). A streaming preview, an earlier
  AI-music take, or a re-encode can be offset by tens of milliseconds.
- If the song is part of a medley, map stems and lyric times to the medley's clock, including fades.

## Medleys: split before you analyse

A medley is several songs with their own tempos, keys and structures. One beat tracker run over the
whole file locks to one tempo (often double one part's), and one set of sections blurs the joins.

1. `analyse_audio.py MEDLEY.wav --find-parts` suggests where the songs change (harmony and tempo
   shifts that stay shifted). A key change inside one song can show up too: confirm each join by ear.
2. `analyse_audio.py MEDLEY.wav --out analysis/ --parts 0,105.5,211.5` analyses each part on its own
   (`analysis/part1/`, `part2/` ...) and also writes whole-file tracks with every part's marks on the
   medley's clock, ready to import.
3. Plan each part as its own song: its own looks, its own biggest moment. Give the joins their own
   gesture (a seam), so the change of song reads on the house too.
- Normalise loudness for the show (about -18 LUFS is a common choice) before final timing, and keep
  timing sample-exact when you do.

## Stems

`pip install demucs && demucs -n htdemucs SONG.mp3` gives drums, bass, vocals and other.
**Put stems on the song's clock first:** `python3 scripts/face_words.py clock --song SONG.mp3 --out stems/
raw/*.wav`. Stems split from an MP3 often run 25 ms behind it, and so would every hit taken from them. A stem can carry bleed or reverb from another instrument;
confirm anything surprising on the raw mix.

## What to find

| Find | How | Use it for |
|---|---|---|
| Tempo, beats, bars | beat tracker, then tap along to confirm it is not half or double | Every transition lands on a bar line; pulses at the true tempo |
| Kicks | onsets on the drum stem below ~150 Hz | Signature moves that repeat on every kick through a drop |
| Hits and stops | strong mix onsets; a hard downbeat followed by drums and bass dropping out | One clean, matching move every time the idea returns |
| Fast runs | a stem whose 1.5-8 kHz band turns into a loud continuous wall (no dips) | The display "goes crazy" as a moving pattern, not a strobe |
| Rising / falling runs | pitch tracking (pyin on the vocal, basic-pitch on instruments): 4+ notes stepping one way | Fill up / drain the display top to bottom with the notes |
| Sections | novelty on chroma + timbre, snapped to bars, then named by ear | Each section gets its own visual job |
| Lulls | smoothed loudness well under the song's typical level for 2 s+ | A lead prop with motion that builds into the next hit |
| Biggest moments | loudest onsets + dramatic lyric moments + the ending | Reserve the fullest looks for these |
| Vocal attacks, holds, repeats | the vocal stem's waveform and spectrogram, not the lyric sheet | Faces: open on each attack, hold through vibrato |

`scripts/analyse_audio.py` does the first pass and writes Audacity-style label files that xLights
imports as timing tracks: beats, bars, onsets, kicks, sections, lulls and repeated passages, plus the
loudness envelope.

- **Tempo:** it folds the tracked tempo into 70-160 BPM (`--tempo-range`) and prints the half and double;
  tap along before you trust any of them. Heavy and electronic tracks fool trackers most: with
  `--stems` it re-tracks the drum stem and warns when the two disagree by half or double, and
  `vamp_analyse.py` warns the same way against `beats.txt` in the same folder. If the owner already
  has a hand-made rhythm map for the song (their own timing track, or a community beat map they
  have the right to use), line it up with the audio and prefer it for hits and drops.
- **Kicks:** from the drum stem when you give `--stems`, otherwise from the mix below ~120 Hz. The
  stem is cleaner; the mix version is good enough to place signature moves on every kick.
- **Repeated passages** (`repeats.txt`): passages whose harmony and timbre come back. Songs repeat a
  lot, so read these as leads: they tell you where a look or a face sync must be done again.
- **Sung words:** `vocal_check.py words` transcribes the vocal stem (see singing-faces.md).

## Textures, notes and the Vamp plugins

- **Textures:** `analyse_audio.py` also writes `wubs.txt` (bass swells, labelled by size) and
  `plucks.txt` (quiet high notes between them), with `bass.csv`, `mids.csv` and `highs.csv`
  envelopes an effect can follow (plan `"envelope"`, `"size_from_label"`).
- **Always run `vamp_analyse.py SONG --out analysis/vamp/`** when the Vamp plugins are installed:
  the Queen Mary beat, bar, onset, segment and key finders xLights itself uses, and Silvet note
  names (`notes.txt`; run it on a stem for a clean line). Where two beat trackers agree, trust the
  grid; where they differ, listen.
- **Notes drive props tuned to notes:** a plan's `"target_by_label": {"C": "prop", ...}` lights the
  prop tuned to each note, and `pluck_notes.py` gives each pluck its note. Only if the owner has
  props tuned to notes.
- **A distinct sound** (wubs, plucks, bells, a riff): tell the owner and ask how their display
  should answer it, one question, in their prop names, and record the answer in their playbook.
  Never assume another owner's answer (`sequencing-craft.md`, "Distinct sounds").

## The same song inside an older mix

When the owner's hand-built version of a song lives inside a longer mix, find its offset:
cross-correlate the two audio files' onset envelopes (a lag of 0 s confirms the same audio), then
move every time onto your file's clock before you dump or reuse their effects.

## Setting up the tools

`python3 -m venv .venv && .venv/bin/pip install -r scripts/requirements.txt` gives librosa, numpy,
soundfile and zstandard in one place. Add `demucs` for stems and `openai-whisper` for sung words when
you need them (both are large). The layout reader and the effect writer need only Python 3.

## Let the waveform drive brightness

A look at one steady level for a whole phrase looks flat. Measure the loudness envelope per
sequence frame (25 ms is xLights' default), scale it between the song's 10th and 99.5th percentile,
and drive each effect's brightness with a value curve: the mix for the house, the instrument that
leads for the prop that follows it, a floor (say 45%) so nothing drops out. Strong hits lift the
brightness of the moving picture for a moment instead of flashing the whole display.

## Check before trusting

- Automatic timings are leads. Inspect a short window before, at and after each big hit: the visual
  change must start on the audible attack.
- Judge timing by when a light is brightest, not when the effect block starts. An effect that ramps
  up from dim peaks late.
- Detect musical ideas (stops, runs, falls, call-and-response), not raw onsets. Raw onsets
  over-trigger and produce a strobe.
