#!/usr/bin/env python3
"""Hear every sung word before syncing faces, then check the face timing against the vocal itself.

    python3 vocal_check.py words VOCALS.wav --out words.txt [--lyrics lyrics.txt] [--model small.en]
    python3 vocal_check.py snap words.txt --vocals VOCALS.wav --out words_snapped.txt
    python3 vocal_check.py faces SEQ.xsq --vocals VOCALS.wav [--track "Lead - Vocal Sync"] [--dict DIR] [--out report.md]

snap    Whisper's word times are rough (often 100-300 ms off). Moves each word's start onto the nearest
        vocal onset and ends it where the voice goes silent, using the same onsets and silence as
        `faces`, so the mouth opens on the syllable and closes in the gaps. Then build the face track
        from the snapped file (a plan timing entry with "lyrics": true).

words   Transcribes the VOCAL STEM (not the mix, not the lyric sheet) with Whisper, one mark per word
        with its own time, as a label file xLights imports as a timing track. With --lyrics it lists
        what the lyric sheet misses: ad-libs, "hey hey"s, echoes, repeated chants. Those are often
        where most of the owner's face corrections come from.
        Needs:  pip install openai-whisper   (or pass --whisper-json from any Whisper run with word timestamps)

faces   For every singing-face timing track in the sequence (phrase / word / phoneme layers), compares
        the marks with the vocal stem and reports:
          - words that start away from the vocal's own onset (late or early mouths)
          - words stretched across a silent gap (the mouth hangs open where nobody sings)
          - mouth shapes that do not match the word's vowel ("hey" shown as O instead of E)
          - sung passages no face covers (a chant sung twice but synced once, an ad-lib, an echo)
        Vowel shapes come from xLights' own dictionaries (standard_dictionary + phoneme_mapping), found
        in the xLights install or given with --dict.
        Needs:  pip install librosa numpy soundfile
"""
import argparse
import json
import os
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET

VOWEL_MOUTHS = {'AI', 'E', 'O', 'U', 'WQ'}
FAMILY = {'AI': 'open', 'E': 'open', 'O': 'round', 'U': 'round', 'WQ': 'round'}
OVERRIDES = {}      # word -> mouths the owner wants, from --prefer (their ear beats the dictionary)


def mmss(t):
    return f'{int(t // 60)}:{t % 60:05.2f}'


# ---------------------------------------------------------------- words

def transcribe(path, model_name, language):
    try:
        import whisper
    except ImportError:
        sys.exit('Whisper is not installed: pip install openai-whisper  (or run Whisper elsewhere with '
                 'word_timestamps=True and pass its JSON with --whisper-json)')
    model = whisper.load_model(model_name)
    return model.transcribe(str(path), word_timestamps=True, language=language, condition_on_previous_text=False)


def words_from_json(result):
    out = []
    for seg in result.get('segments', []):
        for w in seg.get('words', []):
            text = re.sub(r"[^\w']+", '', w.get('word', '')).lower()
            if text:
                out.append((float(w['start']), float(w['end']), text))
    return out


def norm_words(text):
    return [w for w in re.sub(r"[^\w'\s]+", ' ', text.lower()).split() if w]


def cmd_words(a):
    result = json.loads(Path(a.whisper_json).read_text()) if a.whisper_json else transcribe(a.vocals, a.model, a.language)
    words = words_from_json(result)
    with open(a.out, 'w') as f:
        for s, e, w in words:
            f.write(f'{s:.3f}\t{max(e, s + 0.04):.3f}\t{w}\n')
    print(f'{len(words)} sung words -> {a.out} (import into xLights as a timing track, then split to phonemes)')
    if a.lyrics:
        sheet = Counter(norm_words(Path(a.lyrics).read_text()))
        sung = Counter(w for _, _, w in words)
        extra = {w: n - sheet.get(w, 0) for w, n in sung.items() if n > sheet.get(w, 0)}
        print('\nSung more often than the lyric sheet shows (ad-libs, echoes, repeats, chants):')
        for w, n in sorted(extra.items(), key=lambda x: -x[1])[:30]:
            times = [mmss(s) for s, _, x in words if x == w][:6]
            print(f'  {w:14} +{n:<3} e.g. at {", ".join(times)}')
        # runs of the same word: "hey hey hey", "we we we"
        runs, cur = [], [words[0]] if words else []
        for prev, w in zip(words, words[1:]):
            if w[2] == prev[2] and w[0] - prev[1] < 0.6:
                cur.append(w)
            else:
                if len(cur) >= 3:
                    runs.append(cur)
                cur = [w]
        if len(cur) >= 3:
            runs.append(cur)
        if runs:
            print('\nRepeated-syllable runs (every one needs its own mouth opening):')
            for r in runs[:20]:
                print(f'  {mmss(r[0][0])}  "{" ".join(x[2] for x in r)}"  ({len(r)} times)')
        missing = {w: n - sung.get(w, 0) for w, n in sheet.items() if n > sung.get(w, 0)}
        if missing:
            print('\nOn the sheet but not heard (check by ear: sung differently, or Whisper missed it): '
                  + ', '.join(f'{w} x{n}' for w, n in sorted(missing.items(), key=lambda x: -x[1])[:20]))


# ---------------------------------------------------------------- faces

def find_dict(given):
    cands = [given] if given else []
    cands += ['/Applications/xLights.app/Contents/Resources/dictionaries', r'C:\Program Files\xLights\dictionaries',
              r'C:\Program Files (x86)\xLights\dictionaries', '/usr/share/xLights/dictionaries',
              '/usr/local/share/xLights/dictionaries', os.path.expanduser('~/xLights/dictionaries')]
    for c in cands:
        if c and (Path(c) / 'standard_dictionary').exists():
            return Path(c)
    return None


def load_dict(d):
    mapping, words = {}, {}
    for line in (d / 'phoneme_mapping').read_text(errors='ignore').splitlines():
        p = line.split('#')[0].split()
        if len(p) == 2 and p[0] != '.':
            mapping[p[0]] = p[1]
    for name in ('standard_dictionary', 'extended_dictionary', 'user_dictionary'):
        f = d / name
        if not f.exists():
            continue
        for line in f.read_text(errors='ignore').splitlines():
            if not line or line.startswith(';') or line.startswith('#'):
                continue
            p = line.split()
            if len(p) > 1:
                w = re.sub(r'\(\d+\)$', '', p[0]).lower()
                words.setdefault(w, [mapping.get(x, mapping.get(re.sub(r'\d', '', x), '?')) for x in p[1:]])
    return words


def face_tracks(root):
    """{track: (words [(s,e,label)], phonemes [(s,e,label)])} for timing elements with 3 layers."""
    out = {}
    for el in root.find('ElementEffects'):
        if el.get('type') != 'timing':
            continue
        layers = el.findall('EffectLayer')
        if len(layers) < 3:
            continue
        get = lambda L: [(int(e.get('startTime')) / 1000, int(e.get('endTime')) / 1000, (e.get('label') or '').strip())
                         for e in L.findall('Effect')]
        out[el.get('name')] = (get(layers[1]), get(layers[2]))
    return out


def cmd_faces(a):
    import numpy as np
    import librosa
    root = ET.parse(a.xsq).getroot()
    tracks = face_tracks(root)
    if a.track:
        tracks = {k: v for k, v in tracks.items() if re.search(a.track, k, re.I)}
    if not tracks:
        sys.exit('No face timing tracks (phrase / word / phoneme layers) found in the sequence.')
    d = find_dict(a.dict)
    lexicon = load_dict(d) if d else {}
    warnings = []
    if not d:
        warnings.append('xLights\' phoneme dictionary was not found, so the VOWEL CHECK IS SKIPPED (mouth shapes are '
                        'not compared with the words). Pass --dict with the folder that holds standard_dictionary and '
                        'phoneme_mapping: in the xLights install, e.g. /Applications/xLights.app/Contents/Resources/'
                        'dictionaries on a Mac or C:\\Program Files\\xLights\\dictionaries on Windows.')
    y, sr = librosa.load(a.vocals, sr=22050, mono=True)
    hop = 220                                                      # 10 ms
    onset_env = librosa.onset.onset_strength(y=y, sr=sr, hop_length=hop)
    on = librosa.frames_to_time(librosa.onset.onset_detect(onset_envelope=onset_env, sr=sr, hop_length=hop,
                                                           backtrack=True), sr=sr, hop_length=hop)
    rms = librosa.feature.rms(y=y, frame_length=hop * 4, hop_length=hop)[0]
    db = librosa.amplitude_to_db(rms + 1e-9, ref=np.max)
    voiced = db > a.silence_db                                     # True where someone is singing
    vt = np.arange(len(voiced)) * hop / sr
    # a full mix carries bass and kick; a vocal stem has almost nothing below 120 Hz. Measured on real
    # songs: vocal stems 0.1-4% of their energy there, full mixes 38-67%. (How often a file is sounding
    # does not tell them apart: reverb keeps real vocal stems above -40 dB 85-92% of the time.)
    spec = np.abs(librosa.stft(y, n_fft=4096, hop_length=2048)) ** 2
    bass = float(spec[librosa.fft_frequencies(sr=sr, n_fft=4096) < 120].sum() / max(spec.sum(), 1e-12))
    looks_like_mix = bass > 0.15
    if looks_like_mix:
        warnings.append(f'{Path(a.vocals).name} has {bass:.0%} of its energy below 120 Hz (bass and drums), so it looks '
                        f'like the FULL MIX, not a vocal stem (a vocal stem is usually under 5%). Instruments then count '
                        f'as singing: the "singing no face covers" list will include instrumental parts, and the onset '
                        f'and gap checks are less reliable. Separate the vocals first (with Demucs or any stem splitter) '
                        f'and pass the vocal stem with --vocals.')
    for w in warnings:
        print(f'WARNING: {w}\n', file=sys.stderr)
    lines = [f'# Face timing check: {Path(a.xsq).name} against {Path(a.vocals).name}', '']
    lines += [f'**Warning:** {w}' for w in warnings] + ([''] if warnings else [])
    lines += [f'Vowel shapes from: {d or "nothing (no xLights dictionary found; vowel check skipped)"}', '']
    covered = np.zeros(len(voiced), bool)
    for name, (words, phon) in tracks.items():
        late, gaps, vowels = [], [], []
        for s, e, w in words:
            i0, i1 = int(s * sr / hop), int(e * sr / hop)
            covered[i0:i1] = True
            if not w or w.lower() in ('rest', 'sil'):
                continue
            if len(on):
                k = int(np.argmin(np.abs(on - s)))
                off = s - on[k]
                if abs(off) > a.max_offset and abs(off) < 0.5:
                    late.append((s, w, off))
            seg = voiced[i0:i1]
            if len(seg) > 1:
                run = best = 0
                for v in seg:
                    run = run + 1 if not v else 0
                    best = max(best, run)
                if best * hop / sr >= a.max_gap:
                    gaps.append((s, e, w, best * hop / sr))
            key = re.sub(r"[^\w']", '', w.lower())
            want = OVERRIDES.get(key) or ([m for m in lexicon[key] if m in VOWEL_MOUTHS] if key in lexicon else [])
            if want:
                got = [p for ps, pe, p in phon if ps >= s - 0.01 and pe <= e + 0.01 and p in VOWEL_MOUTHS]
                # compare open (AI, E) against rounded (O, U, WQ) shapes: that is the mistake viewers see
                if got and not ({FAMILY[m] for m in want} & {FAMILY[g] for g in got}):
                    vowels.append((s, w, '/'.join(dict.fromkeys(want)), '/'.join(dict.fromkeys(got))))
        lines += [f'## {name}: {len([w for w in words if w[2]])} words, {len(phon)} mouth marks', '']
        lines += [f'- {len(late)} words start more than {a.max_offset * 1000:.0f} ms from the vocal onset'
                  + (': ' + '; '.join(f'{mmss(s)} "{w}" {off * 1000:+.0f} ms' for s, w, off in late[:12]) if late else '')]
        lines += [f'- {len(gaps)} words stretched over a silent gap of {a.max_gap:.2f} s or more'
                  + (': ' + '; '.join(f'{mmss(s)} "{w}" ({g:.2f} s silent)' for s, e, w, g in gaps[:12]) if gaps else '')
                  + (' -> start each syllable on its own onset instead of stretching the word' if gaps else '')]
        lines += [f'- {len(vowels)} mouth shapes that do not match the vowel'
                  + (': ' + '; '.join(f'{mmss(s)} "{w}" wants {wa}, shows {g}' for s, w, wa, g in vowels[:12]) if vowels else ''), '']
    # sung but not covered by any face
    miss, start = [], None
    for i, (v, c) in enumerate(zip(np.append(voiced, False), np.append(covered, True))):
        if v and not c and start is None:
            start = i
        elif (not v or c) and start is not None:
            if (i - start) * hop / sr >= a.min_uncovered:
                miss.append((vt[start], vt[min(i, len(vt) - 1)]))
            start = None
    lines += ['## Singing that no face covers', '',
              '(an ad-lib, an echo, or a second pass of a chant synced only the first time; '
              'confirm by ear, then sync it or leave it out on purpose)'
              + ('. THIS LIST IS UNRELIABLE: the audio looks like the full mix, so instrumental parts show up here too'
                 if looks_like_mix else ''), '']
    lines += [f'- {mmss(s)} to {mmss(e)} ({e - s:.1f} s)' for s, e in miss] or ['- none']
    text = '\n'.join(lines) + '\n'
    print(text)
    if a.out:
        Path(a.out).write_text(text)


def snap_words(marks, onsets, voiced, step, max_shift=0.25, max_gap=0.18, min_len=0.08):
    """Move each word's start to the vocal onset nearest it (within max_shift, never before the word
    before it ends), and end a word where the voice goes silent for max_gap or more, so the mouth opens
    on the syllable and closes in the gap instead of hanging open. Same onsets and silence as `faces`.
    marks [(start, end, word)], onsets sorted seconds, voiced bool per step seconds. Returns new marks."""
    out, prev_end = [], 0.0
    for k, (s, e, w) in enumerate(marks):
        nxt = marks[k + 1][0] if k + 1 < len(marks) else e + 1
        # an onset inside the word before (Whisper often runs a word long) may still start this one:
        # the word before is then cut back to it, keeping it at least min_len long
        floor = out[-1][0] + min_len if out else 0.0
        cand = [o for o in onsets if abs(o - s) <= max_shift and o >= floor and o < min(e, nxt) - min_len / 2]
        ns = min(cand, key=lambda o: abs(o - s)) if cand else max(s, prev_end)
        if out and ns < out[-1][1]:
            ps, _, pw = out[-1]
            out[-1] = (ps, round(ns, 3), pw)
        ne = max(e, ns + min_len)
        i0, i1 = int(ns / step), int(ne / step)
        run = 0
        for i in range(i0, min(i1, len(voiced))):
            run = run + 1 if not voiced[i] else 0
            if run * step >= max_gap:
                ne = max(ns + min_len, (i - run + 1) * step)
                break
        else:
            # Whisper ends a held note early: keep the mouth open while the voice still sings, up to the
            # next word (a gap shorter than max_gap is a breath inside the note, not its end)
            i, run = i1, 0
            lim = min(int(nxt / step), len(voiced))
            while i < lim:
                run = run + 1 if not voiced[i] else 0
                if run * step >= max_gap:
                    break
                i += 1
            ne = max(ne, (i - run) * step)
        ne = min(ne, nxt) if nxt > ns + min_len else ne
        out.append((round(ns, 3), round(ne, 3), w))
        prev_end = ne
    return out


def cmd_snap(a):
    import numpy as np
    import librosa
    marks = []
    for line in Path(a.words).read_text().splitlines():
        p = line.split('\t')
        if len(p) >= 3 and p[2].strip():
            marks.append((float(p[0]), float(p[1]), p[2].strip()))
    y, sr = librosa.load(a.vocals, sr=22050, mono=True)
    hop = 220
    env = librosa.onset.onset_strength(y=y, sr=sr, hop_length=hop)
    on = sorted(librosa.frames_to_time(librosa.onset.onset_detect(onset_envelope=env, sr=sr, hop_length=hop,
                                                                  backtrack=True), sr=sr, hop_length=hop))
    rms = librosa.feature.rms(y=y, frame_length=hop * 4, hop_length=hop)[0]
    voiced = librosa.amplitude_to_db(rms + 1e-9, ref=np.max) > a.silence_db
    new = snap_words(marks, on, voiced, hop / sr, a.max_shift, a.max_gap)
    moved = sum(1 for (s, _, _), (ns, _, _) in zip(marks, new) if abs(ns - s) > 0.02)
    trimmed = sum(1 for (_, e, _), (_, ne, _) in zip(marks, new) if ne < e - 0.02)
    Path(a.out).write_text(''.join(f'{s:.3f}\t{e:.3f}\t{w}\n' for s, e, w in new))
    print(f'{len(new)} words -> {a.out}: {moved} moved onto the vocal onset, {trimmed} ended where the voice goes '
          f'silent. Check by ear: a word with no onset near it keeps its time')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    w = sub.add_parser('words', help='transcribe the vocal stem, word by word')
    w.add_argument('vocals')
    w.add_argument('--out', default='sung_words.txt')
    w.add_argument('--lyrics', help='the lyric sheet as plain text, to list what it misses')
    w.add_argument('--model', default='small.en', help='Whisper model (tiny.en, base.en, small.en, medium.en, large-v3)')
    w.add_argument('--language', default='en')
    w.add_argument('--whisper-json', help='use this Whisper result instead of running Whisper')
    f = sub.add_parser('faces', help='check face timing tracks against the vocal stem')
    f.add_argument('xsq')
    f.add_argument('--vocals', required=True, help="the singer's stem (one singer per run is clearest)")
    f.add_argument('--track', help='regex: only timing tracks whose name matches')
    f.add_argument('--dict', help="folder with xLights' standard_dictionary and phoneme_mapping")
    f.add_argument('--max-offset', type=float, default=0.08, help='seconds a word may start from its onset')
    f.add_argument('--max-gap', type=float, default=0.18, help='seconds of silence allowed inside one word')
    f.add_argument('--min-uncovered', type=float, default=0.6, help='report sung stretches at least this long')
    f.add_argument('--silence-db', type=float, default=-40, help='below this (dB from the loudest) counts as silent')
    f.add_argument('--prefer', action='append', default=[],
                   help='owner\'s mouth for a word, e.g. --prefer hey=AI (repeatable; their ear beats the dictionary)')
    f.add_argument('--out', help='write the report here too')
    sn = sub.add_parser('snap', help='move each word onto its vocal onset and end it where the voice goes silent')
    sn.add_argument('words', help='word marks (from `words`)')
    sn.add_argument('--vocals', required=True)
    sn.add_argument('--out', required=True)
    sn.add_argument('--max-shift', type=float, default=0.25, help='seconds a word start may move')
    sn.add_argument('--max-gap', type=float, default=0.18, help='silence that ends a word')
    sn.add_argument('--silence-db', type=float, default=-40)
    a = ap.parse_args()
    for p in getattr(a, 'prefer', []):
        word, _, mouths = p.partition('=')
        OVERRIDES[word.lower()] = [m.strip().upper() for m in mouths.split('/') if m.strip()]
    {'words': cmd_words, 'faces': cmd_faces, 'snap': cmd_snap}[a.cmd](a)


if __name__ == '__main__':
    main()
