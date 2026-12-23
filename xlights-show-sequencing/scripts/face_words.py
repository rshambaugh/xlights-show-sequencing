#!/usr/bin/env python3
"""Who sings each line and when each word starts, for singing faces; then a gate on the finished sequence.

    python3 face_words.py lyrics --title "Song" --artist "Singer" --song SONG.mp3 --out analysis/lyrics.json
    python3 face_words.py clock  --song SONG.mp3 --out stems/ lead.wav backing.wav drums.wav
    python3 face_words.py parts  --song SONG.mp3 --lyrics analysis/lyrics.json --lead stems/lead.wav
            --backing stems/backing.wav --heard-lead a.txt b.txt --heard-backing c.txt d.txt
            --out analysis/parts [--leads 2] [--cast analysis/parts/cast.tsv]
    python3 face_words.py gate   SEQ.xsq --song SONG.mp3 --lead stems/lead.wav --backing stems/backing.wav
            --lead-track "Lead" --backing-track "Group" --judge judge.txt [--sections sections.txt]

lyrics  Public lyrics with times, from lrclib.net (sends only the title and artist). Word times when the
        site has them, else line times. Picks the entry whose length matches the recording. Also reads a
        local .lrc with --lrc. The words are the owner's working copy: don't publish them.
clock   Separated tracks can run behind the song: an MP3 starts with a sliver of silence that splitters keep
        and players drop (25 ms is typical). Measures it against the song file and writes corrected copies.
parts   Fits the known words onto the lead and backing tracks, casts WHOLE LINES (never single words) by which
        track really carries them, and writes one word file per part, plus cast.tsv, the cast to show the
        owner. Edit cast.tsv and pass it back with --cast to change who sings a line.
          lead.txt (or lead_high.txt / lead_low.txt with --leads 2: the higher and the lower voice)
          group.txt         lines and answers the backing track carries
          harmony_*.txt     lead lines the backing singers sing along with on other notes
        --heard-* are transcriptions of each track (vocal_check.py words, two different Whisper models).
        Words move to where two of them agree with each other but not with the fit.
gate    Reads the face tracks back out of the BUILT sequence and fails any section where the faces are off:
        words far from a transcription that was not used in the build (--judge), loud singing with a shut
        mouth, mouths moving on a silent track, one-word flickers, or everything early or late together.
        Exit 1 on a fail. Fix the method or the cast and rebuild; don't ask the owner to find the misses.

Needs: pip install librosa soundfile; for `parts` also torch torchaudio (it downloads a 360 MB speech
model once); pyyaml for word-timed lyrics; ffmpeg.
"""
import argparse
import hashlib
import json
import re
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np

HOP = 0.02                                   # seconds per loudness and pitch frame
LEVEL = -16.8                                # both voices are scaled so their loud singing sits here (dB)
WIN, MIN_SCORE, SHIFT_GAIN = 0.2, 0.15, 0.12
HOLD = 2.0                                      # a last word may ring on this long past its fitted end
LINE_WIN = 1.5                               # how far a word may sit from its guess when only the line is timed
SHIFTS = [0.0] + [s * d for d in (0.2, 0.35, 0.5, 0.65, 0.8) for s in (1, -1)]
FILL = {'oh', 'ooh', 'yeah', 'ay', 'hey', 'mm', 'whoa', 'uh', 'ah', 'la'}


def clean(w):
    return re.sub(r"[^a-z']", '', w.lower().replace('\u2019', "'"))


def norm(w):
    w = re.sub(r'[^a-z]', '', w.lower())
    return w[:-1] if w.endswith('ing') and len(w) > 4 else w


def read_words(p):
    """[(start, end, word)]; a fourth column, the starts of the word's later syllables, is left to `syllables`."""
    out = []
    for line in Path(p).read_text().splitlines():
        c = line.split('\t')
        if len(c) >= 3 and c[2].strip():
            out.append((float(c[0]), float(c[1]), c[2].strip()))
    return out


def write_words(p, ws, cuts=None):
    """cuts {(start, word): [starts of its second, third ... syllable]}, written as a fourth column."""
    rows = []
    for s, e, w in ws:
        c = [x for x in (cuts or {}).get((s, w), []) if s < x < e]
        rows.append(f'{s:.3f}\t{e:.3f}\t{w}' + ('\t' + ' '.join(f'{x:.3f}' for x in c) if c else '') + '\n')
    Path(p).write_text(''.join(rows))


def pairs(x, y, gate=0.9):
    """Match two word lists [(time, word)] in order: same word, within `gate` s; most matches, least offset."""
    x, y = sorted(x), sorted(y)
    n, m = len(x), len(y)
    D = [[0.0] * (m + 1) for _ in range(n + 1)]
    B = [[2] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            best, b = (D[i - 1][j], 1) if D[i - 1][j] >= D[i][j - 1] else (D[i][j - 1], 2)
            dt = abs(x[i - 1][0] - y[j - 1][0])
            if dt < gate and x[i - 1][1] == y[j - 1][1]:
                v = D[i - 1][j - 1] + 1 - 0.5 * dt / gate
                if v > best:
                    best, b = v, 3
            D[i][j], B[i][j] = best, b
    out, i, j = [], n, m
    while i and j:
        if B[i][j] == 3:
            out.append((x[i - 1][0], y[j - 1][0]))
            i, j = i - 1, j - 1
        elif B[i][j] == 1:
            i -= 1
        else:
            j -= 1
    return out[::-1]


# ---------------------------------------------------------------- lyrics

def split_line(words):
    """[(time or None, text)] of one line -> its lead words and its bracketed (usually backing) words."""
    out, back = {'lead': [], 'backing': []}, False
    for t, text in words:
        back = back or '(' in text
        if clean(text).strip("'"):
            out['backing' if back else 'lead'].append((t, clean(text)))
        if ')' in text:
            back = False
    return out


def parse_lrc(text):
    rows = []
    for line in text.splitlines():
        tags = re.findall(r'\[(\d+):(\d+(?:\.\d+)?)\]', line)
        body = re.sub(r'\[[^\]]*\]', '', line).strip()
        rows += [(int(m) * 60 + float(s), body) for m, s in tags]
    rows.sort()
    return [{'start': t, 'end': rows[k + 1][0] if k + 1 < len(rows) else t + 5,
             'words': [[None, w] for w in b.split()]} for k, (t, b) in enumerate(rows) if b]


def parse_lyricsfile(text):
    import yaml
    out = []
    for ln in yaml.safe_load(text)['lines']:
        ws = [[w['start_ms'] / 1000, w['text'].strip()] for w in ln.get('words') or []]
        if ws:
            out.append({'start': ln['start_ms'] / 1000, 'end': (ln.get('end_ms') or ln['start_ms'] + 5000) / 1000, 'words': ws})
    return out


def duration(p):
    r = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(p)],
                       capture_output=True, text=True, check=True)
    return float(r.stdout)


def cmd_lyrics(a):
    if a.lrc:
        lines, src = parse_lrc(Path(a.lrc).read_text()), a.lrc
    else:
        if not (a.title and a.artist):
            sys.exit('Give --title and --artist, or --lrc FILE.')
        u = 'https://lrclib.net/api/search?' + urllib.parse.urlencode({'track_name': a.title, 'artist_name': a.artist})
        req = urllib.request.Request(u, headers={'User-Agent': 'xlights-show-sequencing'})
        found = json.load(urllib.request.urlopen(req, timeout=30))
        found = [x for x in found if x.get('syncedLyrics')]
        if not found:
            sys.exit('No timed lyrics there for that title and artist. Ask the owner for the lyrics as an .lrc.')
        if a.song:
            d = duration(a.song)
            near = [x for x in found if abs(x['duration'] - d) <= 3]
            if not near:
                sys.exit(f'The recording is {d:.0f} s; the timed versions are '
                         f'{sorted({round(x["duration"]) for x in found})} s. Not the same recording: check the song.')
            found = sorted(near, key=lambda x: (not x.get('hasWordSync'), abs(x['duration'] - d)))
        x, lines = found[0], None
        if x.get('hasWordSync') and x.get('lyricsfile'):
            try:
                lines = parse_lyricsfile(x['lyricsfile'])
            except ImportError:
                print('pyyaml is not installed, so only the line times are used: pip install pyyaml')
        lines = lines or parse_lrc(x['syncedLyrics'])
        src = f'lrclib.net #{x["id"]} ({x["albumName"]}, {x["duration"]:.0f} s)'
    timed = any(w[0] is not None for ln in lines for w in ln['words'])
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps({'source': src, 'word_times': timed, 'lines': lines}, indent=1))
    print(f'{len(lines)} lines, {"word" if timed else "line"} times, from {src} -> {a.out}')


# ---------------------------------------------------------------- the separated tracks

def load(p, sr=16000):
    b = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(p), '-map', 'a:0', '-ac', '1', '-ar', str(sr), '-f', 'f32le', '-'],
                       capture_output=True, check=True).stdout
    return np.frombuffer(b, np.float32).copy()


def behind(y, mix, sr=16000):
    """Seconds the track y runs behind the song."""
    n = min(len(y), len(mix))
    size = 2 * n
    c = np.fft.irfft(np.fft.rfft(y[:n], size) * np.conj(np.fft.rfft(mix[:n], size)))
    r = int(0.5 * sr)                            # a splitter's delay is a fraction of a second
    k = int(np.argmax(np.r_[c[-r:], c[:r]])) - r
    return k / sr


def cmd_clock(a):
    mix = load(a.song)
    Path(a.out).mkdir(parents=True, exist_ok=True)
    for p in a.tracks:
        d = behind(load(p), mix)
        dst = Path(a.out) / Path(p).name
        if dst.resolve() == Path(p).resolve():
            sys.exit('Choose an --out folder other than the one the tracks are in.')
        f = f'atrim=start={d:.6f},asetpts=PTS-STARTPTS' if d > 0 else f'adelay={-d * 1000:.3f}:all=1'
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(p)] + (['-af', f] if abs(d) > 0.001 else []) + [str(dst)], check=True)
        print(f'{Path(p).name}: {d * 1000:+.1f} ms behind the song' + (', corrected' if abs(d) > 0.001 else '') + f' -> {dst}')


def rms_db(y, frame=1024, hop=320):
    c = np.r_[0.0, np.cumsum(np.pad(y.astype(np.float64), frame // 2) ** 2)]
    i = np.arange(0, len(c) - frame, hop)
    return 20 * np.log10(np.sqrt(np.maximum(c[i + frame] - c[i], 0) / frame) + 1e-9)


def sung_band(y, lo=100, hi=1000, sr=16000):
    f = np.fft.rfft(y)
    hz = np.fft.rfftfreq(len(y), 1 / sr)
    return np.fft.irfft(f * ((hz > lo) & (hz < hi)), len(y))


def voices(song, lead, backing):
    """Both voices on the song's clock and at a fixed loudness, so the same limits suit every recording."""
    mix, y = load(song), {'lead': load(lead), 'backing': load(backing)}
    late = {k: behind(v, mix) for k, v in y.items()}
    # a near-silent track can't be measured; both come from one split, so use the louder one's delay
    d = late[max(y, key=lambda k: float(np.mean(y[k] ** 2)))]
    if abs(d) > 0.003:
        print(f'separated voices run {d * 1000:+.0f} ms behind the song: corrected here '
              f'(run `clock` on the other tracks before taking hits from them)')
    n = int(round(d * 16000))
    y = {k: (v[n:] if n > 0 else np.r_[np.zeros(-n, np.float32), v]) for k, v in y.items()}
    m = min(map(len, y.values()))
    y = {k: v[:m] for k, v in y.items()}
    loud = np.percentile(np.maximum(rms_db(y['lead']), rms_db(y['backing'])), 90)
    g = 10 ** ((LEVEL - loud) / 20)
    return {k: (v * g).astype(np.float32) for k, v in y.items()}


def _pitch(y):
    import librosa
    return librosa.pyin(y, fmin=70, fmax=900, sr=16000, hop_length=320)[0]


# ---------------------------------------------------------------- fitting known words onto a track

def bounded(em, ft, toks, refs, win, blank=0, sep=None):
    """Best path of the words' letters through the speech model's letter chances, each word's first letter
    within `win` of its expected time. em (frames, letters) log chances, ft frame times, toks one list of
    letter numbers per word. -> [(start, end, sureness, pushed against the window's edge)] or None."""
    seq, first = [], {}
    for k, w in enumerate(toks):
        if k and sep is not None:
            seq.append(sep)
        first[len(seq)] = k
        seq += w
    F, S = len(em), 2 * len(seq) + 1
    lab = np.array([blank if s % 2 == 0 else seq[s // 2] for s in range(S)])
    ok = np.ones((F, S), bool)
    for ti, k in first.items():
        ok[:, 2 * ti + 1] = np.abs(ft - refs[k]) <= win
    skip = np.array([s >= 2 and s % 2 == 1 and lab[s] != lab[s - 2] for s in range(S)])
    E = em[:, lab]
    V = np.full(S, -np.inf)
    V[0] = E[0, 0]
    if ok[0, 1]:
        V[1] = E[0, 1]
    B = np.zeros((F, S), int)
    at = np.arange(S)
    for f in range(1, F):
        p1 = np.where(ok[f], np.r_[-np.inf, V[:-1]], -np.inf)
        p2 = np.where(ok[f] & skip, np.r_[-np.inf, -np.inf, V[:-2]], -np.inf)
        c = np.stack([V, p1, p2])
        b = c.argmax(0)
        V = c[b, at] + E[f]
        B[f] = at - b
    s = S - 1 if V[-1] >= V[-2] else S - 2
    if not np.isfinite(V[s]):
        return None
    path = np.zeros(F, int)
    path[-1] = s
    for f in range(F - 1, 0, -1):
        path[f - 1] = s = B[f, s]
    out = []
    for ti, k in first.items():
        fr = [np.where(path == 2 * (ti + c) + 1)[0] for c in range(len(toks[k]))]
        sc = float(np.mean([np.exp(E[x, 2 * (ti + c) + 1]).max() for c, x in enumerate(fr)]))
        t = float(ft[fr[0][0]])
        out.append((t, float(ft[min(fr[-1][-1] + 1, F - 1)]), sc, bool(win - abs(t - refs[k]) < 0.025)))
    return out


def _fit(job):
    em, ft, toks, refs, timed, win, sep = job
    best = None
    for d in (SHIFTS if timed else [0.0]):
        r = bounded(em, ft, toks, [x + d for x in refs], win, sep=sep)
        if r:
            m = float(np.mean([x[2] for x in r]))
            if best is None or m > best[0] + (SHIFT_GAIN if best[1] == 0 else 0):
                best = (m, d, r)
    return best


def repair_repeats(runs, off=0.35):
    """A line sung three or more times keeps its rhythm. Where one copy's word sits more than `off` seconds from
    the others' rhythm (from the line's first word), use the others' rhythm. Changes runs; returns the count."""
    by, n = {}, 0
    for r in runs:
        if r['sheet'] == 'lead' and r['timed'] and len(r['words']) >= 3:
            by.setdefault(' '.join(r['words']), []).append(r)
    for copies in by.values():
        if len(copies) < 3:
            continue
        rel = np.array([[t - r['refs'][0] for t in r['refs']] for r in copies])
        med = np.median(rel, 0)
        for r, x in zip(copies, rel):
            for k in np.where(np.abs(x - med) > off)[0]:
                r['refs'][k] = float(r['refs'][0] + med[k])
                n += 1
    return n


def make_runs(lyrics):
    runs = []
    for li, ln in enumerate(lyrics['lines']):
        n = max(1, sum(len(clean(w)) + 2 for _, w in ln['words']))
        long = min(ln['end'] - ln['start'], 0.09 * n + 0.6)
        at, words, timed = 0, [], all(t is not None for t, _ in ln['words'])
        for t, w in ln['words']:                       # only the line is timed: guess by letters
            words.append((t if timed else ln['start'] + long * at / n, w))
            at += len(clean(w)) + 2
        for sheet, ws in split_line(words).items():
            if ws:
                # word times a tenth of a second apart are a sheet's filler, not singing: only the line is timed
                real = timed and not (len(ws) >= 3 and (ws[-1][0] - ws[0][0]) / (len(ws) - 1) < 0.13)
                runs.append({'line': li, 'sheet': sheet, 'timed': real, 'win': WIN if real else LINE_WIN, 'refs': [float(t) for t, _ in ws], 'words': [w for _, w in ws]})
    return runs


def lyric_offset(runs, heard):
    """Seconds the lyric file runs ahead of this recording, from the transcriptions (0 when under 0.3)."""
    mine = [(t, norm(w)) for r in runs if r['timed'] for t, w in zip(r['refs'], r['words'])]
    mine = mine or [(r['refs'][0], norm(r['words'][0])) for r in runs]
    d = [b - t for t, w in mine for h in heard for b, _, x in h if norm(x) == w and abs(b - t) < 12 and len(w) > 2]
    if len(d) < 20:
        return 0.0
    h, e = np.histogram(d, np.arange(-12, 12.01, 0.1))
    s = np.convolve(h, np.ones(3), 'same')
    k = int(np.argmax(s))
    c = float(np.median([x for x in d if e[k] - 0.1 <= x <= e[k + 1] + 0.1]))
    return c if abs(c) > 0.3 and s[k] > 2 * s[abs(e[:-1]) < 0.3].max() else 0.0


def seed_words(runs, heard):
    """Only the line is timed: put its words where the transcriptions hear them, the rest spaced between, and
    let the fit move them less. Changes runs."""
    loose = [r for r in runs if not r['timed']]
    mine = [(t, norm(w), r, k) for r in loose for k, (t, w) in enumerate(zip(r['refs'], r['words']))]
    got = {}
    for h in heard:
        at = {}
        for x, y in pairs([(t, w) for t, w, _, _ in mine], [(s, norm(w)) for s, _, w in h], 2.5):
            at[x] = y
        for t, _, r, k in mine:
            if t in at:
                got.setdefault((id(r), k), []).append(at[t])
    for r in loose:
        v = {k: got[id(r), k] for k in range(len(r['refs'])) if (id(r), k) in got}
        v = {k: float(np.median(x)) for k, x in v.items() if max(x) - min(x) < 0.4}
        good = [k for k in sorted(v) if all(v[j] < v[k] for j in v if j < k)]
        if good:
            move = np.interp(range(len(r['refs'])), good, [v[k] - r['refs'][k] for k in good])
            r['refs'] = [float(t + m) for t, m in zip(r['refs'], move)]
            for k in range(1, len(r['refs'])):
                r['refs'][k] = max(r['refs'][k], r['refs'][k - 1] + 0.1)
            r['win'] = 0.4 if len(good) >= 0.4 * len(r['refs']) else 0.8


def find_answers(runs, heard):
    """An answer the sheet lists once ("(I want to thank you)") often comes back unlisted. Where two transcriptions
    of the backing track hear its words again and no line there has them, add it. Changes runs; returns the count."""
    known = {tuple(r['words']): r for r in runs if r['sheet'] == 'backing' and len(r['words']) >= 3}
    n = 0
    for words in known:
        want, hits = [norm(w) for w in words], []
        for h in heard:
            x, got = [(s, norm(w)) for s, _, w in h], []
            for i, (t, w) in enumerate(x):
                if w != want[0]:
                    continue
                at, j = [t], i
                for k in want[1:]:
                    q = next((q for q in range(j + 1, min(j + 4, len(x))) if x[q][1] == k and x[q][0] - x[j][0] < 1.6), None)
                    if q is not None:
                        at.append(x[q][0])
                        j = q
                if len(at) >= 0.8 * len(want) and x[j][1] == want[-1]:
                    got.append((t, x[j][0]))
            hits.append(got)
        for a, b in (hits[0] if hits else []):
            same = [y for h in hits[1:] for _, y in h if abs(y - b) < 0.6]
            busy = any(r['refs'][0] - 1 < b and r['refs'][-1] + 1 > a and sum(norm(w) in [norm(z) for z in r['words']] for w in words) >= 0.8 * len(words) for r in runs)
            if same and not busy:
                step = min((b - a) / (len(words) - 1), 0.35)
                runs.append({'line': len(runs), 'sheet': 'backing', 'heard': True, 'timed': False, 'win': 0.8, 'words': list(words),
                             'refs': [float(b - step * (len(words) - 1 - k)) for k in range(len(words))]})
                n += 1
    runs.sort(key=lambda r: r['refs'][0])
    return n


def fit_runs(runs, Y, E, cache):
    key = hashlib.sha256(json.dumps([runs, WIN, LINE_WIN]).encode() + Y['lead'].tobytes() + Y['backing'].tobytes()).hexdigest()
    if cache.exists():
        old = json.loads(cache.read_text())
        if old['key'] == key:
            return old['runs']
    try:
        import torch
        import torchaudio
    except ImportError:
        sys.exit('Fitting words needs torch and torchaudio: pip install torch torchaudio')
    from concurrent.futures import ProcessPoolExecutor
    bundle = torchaudio.pipelines.WAV2VEC2_ASR_BASE_960H
    model, idx = bundle.get_model().eval(), {c: i for i, c in enumerate(bundle.get_labels())}
    jobs = []
    for r in runs:
        toks = [[idx[c] for c in w.upper() if c in idx] for w in r['words']]
        pad = 0 if r['timed'] else r['win']
        t0, t1 = max(0, r['refs'][0] - 1.4 - pad), r['refs'][-1] + 2.4 + pad
        for st in ('lead', 'backing'):
            y = Y[st][int(t0 * 16000):int(t1 * 16000)]
            if len(y) < 4000:
                y = np.zeros(4000, np.float32)
            with torch.inference_mode():
                em = torch.log_softmax(model(torch.tensor(y).unsqueeze(0))[0], -1)[0].numpy()
            jobs.append((em, t0 + np.arange(len(em)) * (len(y) / 16000) / len(em), toks, r['refs'], r['timed'], r['win'], idx['|']))
    with ProcessPoolExecutor(8) as ex:
        fits = list(ex.map(_fit, jobs, chunksize=4))
    for k, r in enumerate(runs):
        for st, f in zip(('lead', 'backing'), fits[2 * k:2 * k + 2]):
            i, j = int(r['refs'][0] / HOP), int((r['refs'][-1] + 0.4) / HOP)
            r[st] = {'db': float(np.mean(E[st][i:j])) if len(E[st][i:j]) else -90.0, 'score': f[0] if f else 0.0,
                     'shift': f[1] if f else 0.0, 'fit': f[2] if f else None}
    cache.write_text(json.dumps({'key': key, 'runs': runs}))
    return runs


# ---------------------------------------------------------------- casting

def span(r):
    return r['refs'][0], r['refs'][-1] + 0.4


def overlap(a, b):
    return min(a[1], b[1]) - max(a[0], b[0])


def cast_lines(runs):
    """Set r['who'] ('lead', 'backing' or None) for each line: one decision a line, so a face can't swap
    in and out inside it. The sheet's brackets only break a tie: in a chorus the brackets are often the
    LEAD's ad-libs over a hook the group sings."""
    for r in runs:
        d = r['lead']['db'] - r['backing']['db']
        if r['sheet'] == 'lead':                      # the lead sings his own line unless the backing clearly carries it
            r['who'] = 'lead' if d > -4 else 'backing'
        else:
            lean = r['lead']['score'] - r['backing']['score'] + 0.04 * float(np.clip(d, -15, 15))
            r['who'] = 'lead' if lean > 0.1 else 'backing'
        st = r[r['who']]
        if st['db'] < -38 or (st['db'] < -30 and st['score'] < MIN_SCORE):
            r['who'] = None
    adlibs = [q for q in runs if q['sheet'] == 'backing']
    for r in runs:                                    # an answer heard on the backing track is the group's
        if r.get('heard'):
            r['who'] = 'backing'
    for r in runs:                                    # one mouth can't sing two lines at once
        if r['sheet'] == 'lead' and r['who'] == 'lead' and r['lead']['db'] - r['backing']['db'] < 5:
            if any(q['who'] == 'lead' and overlap(span(r), span(q)) > 0.3 * (span(q)[1] - span(q)[0]) for q in adlibs):
                r['who'] = 'backing'
    votes = {}
    for r in runs:                                    # a repeated line keeps its singer: the copies vote
        if r['sheet'] == 'lead' and r['who']:
            votes.setdefault(' '.join(r['words']), []).append(r)
    for copies in votes.values():
        n = sum(r['who'] == 'backing' for r in copies)
        if len(copies) >= 3 and n != len(copies) / 2:
            for r in copies:
                r['who'] = 'backing' if n > len(copies) / 2 else 'lead'
    for q in adlibs:                                  # an ad-lib over a hook the group sings is the lead's, if he is sounding
        if q['who'] == 'backing' and q['lead']['db'] > -35:
            if any(r['sheet'] == 'lead' and r['who'] == 'backing' and overlap(span(r), span(q)) > 0 for r in runs):
                q['who'] = 'lead'
    return runs


def two_voices(runs, pitch, min_gap=4.0):
    """Two lead singers told apart by how high they sing: r['voice'] = 'high' / 'low', r['sure'].
    Returns the gap between the two in semitones (None when there is no clear gap)."""
    got = []
    for r in runs:
        r['voice'], r['sure'] = 'high', False
        i, j = int(span(r)[0] / HOP), int(span(r)[1] / HOP)
        p = pitch[i:j][~np.isnan(pitch[i:j])]
        if r['who'] == 'lead' and len(p) >= 8:
            r['pitch'] = float(np.median(12 * np.log2(p / 55)))
            got.append((r, len(p)))
    if len(got) < 4:
        return None
    x, w = np.array([r['pitch'] for r, _ in got]), np.array([n for _, n in got], float)
    lo, hi = np.percentile(x, 15), np.percentile(x, 85)
    for _ in range(30):
        up = x > (lo + hi) / 2
        if up.all() or not up.any():
            return None
        lo, hi = np.average(x[~up], weights=w[~up]), np.average(x[up], weights=w[up])
    if hi - lo < min_gap:
        return None
    mid = (lo + hi) / 2
    for r, _ in got:
        r['voice'] = 'high' if r['pitch'] > mid else 'low'
        # Only a low line is sure: the lower singer can also sing up high, on the same notes as the other one.
        r['sure'] = bool(r['pitch'] < mid - 0.2 * (hi - lo))
    known = [r for r, _ in got]
    for r in runs:                                    # too little pitch to tell: the nearest line's singer
        if r['who'] == 'lead' and 'pitch' not in r:
            r['voice'] = min(known, key=lambda q: abs(q['refs'][0] - r['refs'][0]))['voice']
    return float(hi - lo)


def line_words(r, st):
    """The line's words on one track: the fit where the voice places them surely, else the lyric's own times
    nudged like the rest of the line (word times), or spaced between the sure words (line times only)."""
    f, refs = r[st]['fit'], r['refs']
    if not r['timed']:
        if not f:
            s = list(refs)
        else:
            good = [k for k, x in enumerate(f) if x[2] >= MIN_SCORE and not x[3]]
            if not good:
                s = list(refs)
            else:
                s = [f[k][0] if k in good else refs[k] + float(np.interp(k, good, [f[g][0] - refs[g] for g in good])) for k in range(len(refs))]
    else:
        if not f or (len(refs) < 4 and r[st]['shift']) or abs(r[st]['shift']) > 0.2:
            f = [(x, x, 0, True) for x in refs]       # short or far-shifted fits aren't trusted
        good = [x[2] >= MIN_SCORE and not x[3] for x in f]
        nud = float(np.median([x[0] - y for x, y, g in zip(f, refs, good) if g])) if sum(good) >= 2 else 0.0
        s = [x[0] if g else y + nud for x, y, g in zip(f, refs, good)]
    for k in range(1, len(s)):
        s[k] = max(s[k], s[k - 1] + 0.08)
    return [(s[k], s[k + 1] if k + 1 < len(s) else s[k] + 0.6, w) for k, w in enumerate(r['words'])]


def harmony(r, fl, fb):
    """'high' / 'low' when the backing singers sing this lead line on other notes. A leak of the lead into
    the backing track copies the lead's notes, so it returns None."""
    i, j = int(span(r)[0] / HOP), int(span(r)[1] / HOP)
    m = ~np.isnan(fb[i:j]) & ~np.isnan(fl[i:j])
    if not len(m) or np.mean(~np.isnan(fb[i:j])) < 0.5 or m.sum() < 15 or r['lead']['db'] - r['backing']['db'] > 10:
        return None
    st = 12 * np.log2(fb[i:j][m] / fl[i:j][m])
    if np.mean(np.abs(st - 12 * np.round(st / 12)) < 0.5) >= 0.35:
        return None
    return 'high' if np.median(st) > 0 else 'low'


def tidy(ws):
    out = []
    for s, e, w in sorted(ws):
        if out and s - out[-1][0] < 0.08:
            continue
        if out and w == out[-1][2] and s - out[-1][0] < 0.33:       # a doubled word or fluttered "oh": one mouth
            out[-1] = (out[-1][0], max(e, out[-1][1]), w)
            continue
        if out and out[-1][1] > s:
            out[-1] = (out[-1][0], s, out[-1][2])
        out.append((s, e, w))
    return out


def fill(P, runs, E, heard):
    """Loud singing with no word on it: take the word a transcription heard there (only words the song has),
    then the words both singers share around a hook the group carries."""
    fr = lambda s, e: (int(s / HOP), max(int(e / HOP), int(s / HOP) + 3))
    vocab, n = {w for r in runs for w in r['words']}, {}
    T = {k: [(s, e, clean(w)) for s, e, w in v if clean(w) in vocab] for k, v in heard.items()}
    duo = (('lead', 'lead', 'backing', 'group'), ('group', 'backing', 'lead', 'lead'))
    for part, st, other, _ in duo:
        P[part] = tidy(P[part])
        both, add = P['lead'] + P['group'], []
        for s, e, w in T[st]:
            i, j = fr(s, e)
            free = all(s < a - 0.3 or s > a + (0.35 if x != w else 0.45) for a, _, x in P[part])
            taken = any(x == w and abs(a - s) < 0.5 for a, _, x in both)
            if free and not taken and len(E[st][i:j]) and E[st][i:j].mean() > -30 and E[st][i:j].mean() > E[other][i:j].mean():
                add.append((s, e, w))
        add = [x for x in add if not any(w == x[2] and abs(s - x[0]) < 0.8 for s, _, w in P[part])]
        P[part], n[part] = tidy(P[part] + add), len(add)
    before = {k: list(P[k]) for k in ('lead', 'group')}
    hook = [span(r) for r in runs if r['sheet'] == 'lead' and (r['who'] == 'backing' or r['backing']['db'] > r['lead']['db'] + 8)]
    near = lambda x, ys: any(abs(y[0] - x[1]) < 0.6 or abs(x[0] - y[1]) < 0.6 for y in ys if y is not x)
    for part, st, other, src in duo:
        add = []
        for s, e, w in before[src] + T[st]:
            i, j = fr(s, min(e, s + 0.6))
            free = all(e2 <= s + 0.05 or s2 >= min(e, s + 0.3) for s2, e2, _ in before[part] + add)
            if free and len(E[st][i:j]) and np.mean(E[st][i:j] > -27) > 0.6 and E[st][i:j].mean() > E[other][i:j].mean() - 5:
                add.append((s, e, w))
        add = [x for x in sorted(add) if any(a - 0.7 < x[0] < b + 1.5 for a, b in hook)]
        add = [x for x in add if near(x, add) or near(x, before[part])]     # a lone word is a flicker
        add = [x for x in add if not any(w == x[2] and (abs(e - x[0]) < 0.1 or 0 < s - x[0] < 0.35) for s, e, w in before[part])]
        n[part] += len(add)
        P[part] = tidy(P[part] + add)
        P[part] = [x for x in P[part] if not (E[st][slice(*fr(x[0], x[1]))] < -36).all()]
    return n


# ---------------------------------------------------------------- settling the words

def settle(ws, heard, y, follow=None):
    """1. Where two or more transcriptions agree with each other (each one's constant habit removed) and we
          are more than 0.13 s off, the word moves there, if the voice is sounding there.
       2. A line's first word starts where the voice comes in (sung band only: a breath is not a word).
       3. A filler crowded against another word goes; crowded words are spaced out.
    follow (before, after): a harmony takes the lead's moves instead of 1 and 2."""
    if not ws:
        return ws, 0
    db = rms_db(y, 480, 160)
    low = rms_db(sung_band(y), 480, 160)
    sung = lambda t: db[int(t * 100) + 2:int(t * 100) + 14].min(initial=0) > -36
    first = [k == 0 or ws[k][0] - ws[k - 1][1] > 0.25 for k in range(len(ws))]
    new, me = [w[0] for w in ws], [(s, norm(w)) for s, _, w in ws]
    if follow:
        to = {round(a, 3): b for a, b in pairs([(s, norm(w)) for s, _, w in follow[0]], [(s, norm(w)) for s, _, w in follow[1]], 0.7)}
        new = [to.get(round(s, 3), s) for s in new]
    else:
        got = {}
        for h in heard:
            p = pairs(me, [(s, norm(w)) for s, _, w in h])
            if len(p) >= 8:
                habit = np.median([x - t for x, t in p])
                for x, t in p:
                    got.setdefault(x, []).append(t + habit)
        moved = []
        for k, (s, _, _) in enumerate(ws):
            v = got.get(s, [])
            c = float(np.median(v)) if len(v) >= 2 else s
            if abs(c - s) > 0.13 and max(abs(x - c) for x in v) < 0.12 and sung(c) and not (first[k] and c < s):
                new[k] = c
                moved.append(k)
        for k in moved:                               # never past a neighbour nobody doubted
            lo = new[k - 1] + 0.1 if k else 0
            hi = new[k + 1] - 0.1 if k + 1 < len(ws) else 1e9
            if not lo <= new[k] <= hi:
                new[k] = min(max(new[k], lo), hi) if lo < hi else ws[k][0]
        for k in range(len(ws)):
            if first[k] or new[k] - new[k - 1] > 0.5:
                t = int(new[k] * 100)
                c = [n for n in range(max(12, t - 40), min(t + 30, len(low) - 12))
                     if low[n - 12:n].max() < -36 and low[n:n + 5].min() > -36 and low[n:n + 12].max() > -28]
                r = min(c, key=lambda n: abs(n - t)) / 100 if c else None
                if r and abs(r - new[k]) > 0.06 and (not k or r > new[k - 1] + 0.1) and (k + 1 == len(ws) or r < new[k + 1] - 0.08):
                    new[k] = r
    n = sum(abs(a - w[0]) > 0.02 for a, w in zip(new, ws))
    rows = sorted((new[k], new[k] + max(0.1, e - s), w) for k, (s, e, w) in enumerate(ws))
    out = []
    for k, (s, e, w) in enumerate(rows):
        before = k and s - rows[k - 1][0] < 0.15
        after = k + 1 < len(rows) and rows[k + 1][0] - s < 0.15 and norm(rows[k + 1][2]) not in FILL
        if not (norm(w) in FILL and (before or after)):
            out.append([s, e, w])
    for k in range(1, len(out)):                      # a crowded word borrows from the long one beside it
        if out[k][0] - out[k - 1][0] < 0.1:
            if k + 1 == len(out) or out[k + 1][0] - out[k][0] > 0.2:
                out[k][0] = out[k - 1][0] + 0.1
            elif k == 1 or out[k - 1][0] - out[k - 2][0] > 0.2:
                out[k - 1][0] = out[k][0] - 0.1
    for a, b in zip(out, out[1:]):
        a[1] = b[0] if b[0] - a[1] < 0.15 else a[1]
    return [tuple(x) for x in out], n


def snap(ws, y):
    """The last small move onto the voice's attack, and the mouth closing when the voice does."""
    import librosa
    from vocal_check import snap_words
    y = librosa.resample(y, orig_sr=16000, target_sr=22050)
    env = librosa.onset.onset_strength(y=y, sr=22050, hop_length=220)
    on = librosa.frames_to_time(librosa.onset.onset_detect(onset_envelope=env, sr=22050, hop_length=220, backtrack=True), sr=22050, hop_length=220)
    db = librosa.amplitude_to_db(librosa.feature.rms(y=y, frame_length=880, hop_length=220)[0] + 1e-9, ref=np.max)
    return snap_words(ws, sorted(on), db > -36, 220 / 22050, 0.05, 0.15)


def close_holds(new, raw, starts, follow=None):
    """A held last word stops where another singer's line takes over the track, not when the track goes quiet.
    new: snapped words, raw: the same words before snapping, starts: every line's start. A harmony (follow = the
    lead's finished words) lets go of a word when the lead does."""
    out = []
    for (s, e, w), (_, re_, _) in zip(new, raw):
        nxt = min((t for t in starts if t > s + 0.3), default=1e9)
        e = min(e, max(re_, min(nxt, re_ + HOLD)))
        if follow:
            f = min(follow, key=lambda x: abs(x[0] - s))
            if abs(f[0] - s) < 0.3:
                e = min(e, f[1])
        out.append((s, round(max(e, s + 0.08), 3), w))
    return out


def second_voice(y, f0):
    """Per frame, the share of the track's sound left once the tracked note's own harmonics are taken away
    (nan where the note isn't steady). One singer leaves about 5-12%; two at once leave 15% or more."""
    import librosa
    S = np.abs(librosa.stft(y, n_fft=4096, hop_length=320)) ** 2
    hz = librosa.fft_frequencies(sr=16000, n_fft=4096)
    band, db, out = (hz > 90) & (hz < 1500), rms_db(y), np.full(len(f0), np.nan)

    def rest(x, f):
        k = np.round(hz / f)
        return x[~((k >= 1) & (np.abs(hz - k * f) < np.maximum(0.03 * k * f, 9)))].sum() / x.sum()

    for t in range(3, min(len(f0) - 4, S.shape[1], len(db))):
        w = f0[t - 3:t + 4]
        if db[t] > -28 and not np.isnan(w).any() and np.ptp(12 * np.log2(w)) < 0.6:
            x = S[:, t] * band
            out[t] = min(rest(x, f0[t]), rest(x, f0[t] / 2) if f0[t] > 330 else 1)      # an octave slip is not a singer
    return out


def sing_together(runs, left, share=0.15, solo=8.0):
    """Lines where the lead track holds two voices go to both leads. So does a solo shorter than `solo` seconds
    beside them: a chorus that swaps faces every line or two is a duet, and swapping reads as confusion."""
    lines = sorted((r for r in runs if r['who'] == 'lead'), key=lambda r: r['refs'][0])
    for r in lines:
        x = left[int(r['refs'][0] / HOP):int((r['refs'][-1] + 0.5) / HOP)]
        x = x[~np.isnan(x)]
        if len(x) > 10 and np.median(x) >= share:
            r['voice'], r['sure'] = 'both', True
    k = 0
    while k < len(lines):
        j = k
        while j + 1 < len(lines) and lines[j + 1]['voice'] == lines[k]['voice'] and lines[j + 1]['refs'][0] - lines[j]['refs'][-1] < 4:
            j += 1
        beside = [q for q in (k - 1, j + 1) if 0 <= q < len(lines) and lines[q]['voice'] == 'both'
                  and abs(lines[q]['refs'][0] - lines[k if q < k else j]['refs'][-1 if q > j else 0]) < 6]
        if lines[k]['voice'] != 'both' and beside and span(lines[j])[1] - lines[k]['refs'][0] < solo:
            for r in lines[k:j + 1]:
                r['voice'], r['sure'] = 'both', False
            k = 0
            continue
        k = j + 1
    return sum(r['voice'] == 'both' for r in lines)


def backing_on(E):
    """Frames where the backing singers really sing: loud, and not just the lead leaking through."""
    n = min(map(len, E.values()))
    return (E['backing'][:n] > -31) & (E['backing'][:n] > E['lead'][:n] - 13)


def backing_notes(E, y):
    """The backing track's own notes [(start, end, bright)]: cut where the singers dip. bright is the sound above
    1300 Hz against the sound below it (dB): "ooh" is a dark vowel, under about -14; sung words sit above."""
    x = np.lib.stride_tricks.sliding_window_view(np.pad(y, 512), 1024)[::int(HOP * 16000)]
    S = (np.abs(np.fft.rfft(x * np.hanning(1024), axis=1)) ** 2).T
    hz = np.fft.rfftfreq(1024, 1 / 16000)
    hi, lo = S[(hz > 1300) & (hz < 5000)].sum(0), S[(hz > 100) & (hz <= 1300)].sum(0) + 1e-12
    db = E['backing']
    n = min(len(db), len(E['lead']), len(hi))
    on = (db[:n] > -33) & (db[:n] > E['lead'][:n] - 14)
    for order in (range(1, n), range(n - 2, -1, -1)):    # a note lasts until it fades, even when the lead gets louder
        step = -1 if order.step > 0 else 1
        for t in order:
            on[t] = on[t] or (on[t + step] and db[t] > -36 and db[t] > E['lead'][t] - 20)
    out = []
    for a, z in np.flatnonzero(np.diff(np.r_[0, on.astype(int), 0])).reshape(-1, 2):
        cuts = [a]
        for t in range(a + 6, z - 6):
            if t - cuts[-1] >= 6 and db[t] == db[t - 6:t + 7].min() and min(db[max(a, t - 15):t].max(), db[t:min(z, t + 15)].max()) - db[t] > 4:
                cuts.append(t)
        for s, e in zip(cuts, cuts[1:] + [z]):
            if e - s >= 5:
                out.append((round(s * HOP, 3), round(e * HOP, 3), float(10 * np.log10(hi[s:e].sum() / lo[s:e].sum() + 1e-9))))
    return out


def without_lead(song, lead):
    """The song with the lead voice taken out, whatever track a splitter put the rest in."""
    mix, v = load(song), load(lead)
    n = int(round(behind(v, mix) * 16000))
    v = v[n:] if n > 0 else np.r_[np.zeros(-n, np.float32), v]
    m = min(len(mix), len(v))
    return mix[:m] - v[:m]


def hidden_oohs(y, E, said):
    """Short sung chords a splitter files under the instruments [(start, end, bright)]. The sheet says where one is
    (said: start times of its wordless lines); its sound then finds the copies nobody wrote down. Only where both voice
    tracks are quiet, so nothing already sung is doubled. y: the song without the lead."""
    hop = int(HOP * 16000)
    x = np.lib.stride_tricks.sliding_window_view(np.pad(y, 1024), 2048)[::hop]
    hz = np.fft.rfftfreq(2048, 1 / 16000)
    C = np.abs(np.fft.rfft(x * np.hanning(2048), axis=1))[:, (hz > 180) & (hz < 1600)]
    n = min(len(C), *map(len, E.values()))
    quiet = lambda i: E['lead'][i + 2:i + 13].mean() < -45 and E['backing'][i + 2:i + 13].mean() < -36
    def rise(i):                                         # what starts here: the sound after, less the sound before
        d = np.maximum(0, C[i + 2:i + 13].mean(0) - C[i - 8:i - 1].mean(0))
        return d, float(np.linalg.norm(d))
    spots = [i for i in range(8, n - 13) if quiet(i)]
    R = {i: rise(i) for i in spots}
    seeds = set()
    for t in said:
        near = [i for i in spots if abs(i * HOP - t) < 0.5]
        if near:
            seeds.add(max(near, key=lambda i: R[i][1]))
    out = []
    for q in sorted(seeds):
        want, size = R[q][0] / (R[q][1] + 1e-9), R[q][1]
        like = {i: float(R[i][0] @ want) / (R[i][1] + 1e-9) for i in spots}
        for i in sorted(spots, key=lambda i: -like[i]):
            if like[i] < 0.85 or size <= 0:
                break
            if R[i][1] > 0.5 * size and all(abs(i * HOP - s) > 0.6 for s, _, _ in out):
                tone = C[i - 4:i + 14] @ want
                i += int(np.argmax(tone[4:] - tone[:-4])) - 2     # the attack: where the chord grows fastest
                ring = C[i:i + 31] @ want
                k = int(np.argmax(ring[:10]))
                off = np.flatnonzero(ring[k:] < 0.35 * ring[k])
                out.append((round(i * HOP, 3), round((i + min(max(k + (int(off[0]) if len(off) else 30), 15), 30)) * HOP, 3), DARK - 6.0))
    return sorted(out)


def wordless(runs):
    return [r['refs'][0] for r in runs if all(norm(w) in FILL or re.fullmatch(r'o+h+', norm(w)) for w in r['words'])]


DARK = -14                                          # dB: a backing note darker than this is an "ooh"


def group_words(notes, answers, lead):
    """The backing faces' words, one mouth opening per note they really sing. answers: fitted lines only they sing.
    lead: the lead's finished words. A dark or long unbroken note is an "ooh"; a bright one takes the answer's word there, else
    the word the lead sings with it, else it stays an "ooh". Returns (words, "ooh" count, words shared with the lead)."""
    out, ooh, shared, prev = [], 0, 0, None
    for s, e, bright in notes:
        def under(ws):
            got = []
            for a, b, w in ws:
                b = min(b, a + 3)
                if min(b, e) - max(a, s) >= min(0.08, 0.5 * (e - s)) and b > s + 0.05 and a < e - 0.08:
                    got.append([max(a, s) if a > s + 0.12 else s, e, w, a])
            return got
        ans, own = under(answers), under(lead)
        tail = e - s < 0.3 and prev and any(x[2:] == list(prev) for x in own)      # the end of the word before
        tail = tail or (e - s < 0.5 and any(abs(x[3] - s) < 0.12 for x in own))    # or its first, soft syllable
        if not ans and not tail and (bright < DARK or (e - s > 1.3 and len(own) >= 3)):
            own = []
        pick, with_lead = ans or own, bool(own and not ans)
        if ans and prev and prev[0] == 'ooh' and bright < DARK and s < answers[0][0]:
            pick = []
        if len(pick) > 1 and pick[0][3] < s - 0.1 and pick[1][0] < s + 0.15:
            pick = pick[1:]                              # the tail of the word before, not a new one
        if pick:
            pick[0][0] = s
            for k in range(1, len(pick)):
                pick[k][0] = max(pick[k][0], pick[k - 1][0] + 0.08)
            pick = [x for x in pick if x[0] < e - 0.05]
            for k, x in enumerate(pick):
                x[1] = pick[k + 1][0] if k + 1 < len(pick) else e
            for x in pick:
                if out and prev and prev[1] == x[3] and out[-1][2] == x[2] and x[0] - out[-1][1] < 0.3:
                    out[-1] = (out[-1][0], x[1], x[2])    # the same word's next syllable: one word, two notes
                else:
                    out.append((x[0], x[1], x[2]))
                    shared += with_lead
                prev = (x[2], x[3])
        elif e - s >= 0.25 or (out and s - out[-1][1] < 0.25):
            for q in np.array_split(np.arange(int(s / HOP), int(e / HOP) + 1), max(1, int(np.ceil((e - s) / 5)))):
                out.append((round(float(q[0]) * HOP, 3), round(min(float(q[-1] + 1) * HOP, e), 3), 'ooh'))
            ooh += 1
            prev = ('ooh', s)
    return [(round(float(a), 3), round(float(b), 3), w) for a, b, w in out], ooh, shared


def place_repeat(words, end, copies, notes):
    """An answer found by ear only, on the rhythm of its other copies ([starts] each): the start among the backing
    notes that puts the most words on notes and its last word near where the transcriptions hear it (`end`)."""
    rel = np.median([[t - c[0] for t in c] for c in copies], 0)
    starts = np.array([s for s, _, _ in notes])
    near = [s for s in starts if abs(s + rel[-1] - end) < 0.8]
    if not near:
        return []
    at = min(near, key=lambda s: sum(min(float(np.min(np.abs(starts - s - x))), 0.2) for x in rel) + 0.3 * abs(s + rel[-1] - end))
    t = [float(at + x) for x in rel]
    return [(t[k], t[k + 1] if k + 1 < len(t) else t[k] + 0.5, w) for k, w in enumerate(words)]


# ---------------------------------------------------------------- inside the word

def pieces(w):
    """A word's letters cut into sung syllables, each starting on its consonant: christmas -> christ, mas."""
    w = re.sub(r'[^a-z]', '', w.lower())
    v = [m.span() for m in re.finditer(r'[aeiou]+|(?<=[^aeiou])y', w)]
    if len(v) > 1 and w[v[-1][0]:] == 'e' and not w.endswith('le'):
        v.pop()                                      # a silent last e
    if len(v) > 1 and w.endswith('ed') and w[-3:-2] not in 'td' and v[-1][0] == len(w) - 2:
        v.pop()
    cut = [0] + [max(b[0] - 1, a[1]) for a, b in zip(v, v[1:])]
    return [w[i:j] for i, j in zip(cut, cut[1:] + [len(w)])]


def letter_chances(y):
    """(log chances per frame, frame times, letter numbers) from the speech model over a whole track."""
    import torch
    import torchaudio
    bundle = torchaudio.pipelines.WAV2VEC2_ASR_BASE_960H
    model, idx = bundle.get_model().eval(), {c: i for i, c in enumerate(bundle.get_labels())}
    ems, fts = [], []
    for t in np.arange(0, len(y) / 16000, 12.0):
        a, b = max(0, t - 1.5), min(len(y) / 16000, t + 13.5)
        x = y[int(a * 16000):int(b * 16000)]
        if len(x) < 4000:
            break
        with torch.inference_mode():
            em = torch.log_softmax(model(torch.tensor(x).unsqueeze(0))[0], -1)[0].numpy()
        ft = a + np.arange(len(em)) * (len(x) / 16000) / len(em)
        m = (ft >= t) & (ft < t + 12)
        ems.append(em[m])
        fts.append(ft[m])
    return np.concatenate(ems), np.concatenate(fts), idx


def syllables(ws, y, chances):
    """{(start, word): [start of its second, third ... syllable]}: fitted by letter, then moved onto the dip in
    the voice beside it. A word laid out evenly closes the mouth in the middle of a held note."""
    em, ft, idx = chances
    db, out = rms_db(y, 480, 160), {}
    for s, e, w in ws:
        ps = pieces(w)
        if len(ps) < 2 or e - s < 0.12 * len(ps):
            continue
        m = (ft >= s - 0.08) & (ft <= min(e, s + 0.7 * len(ps)) + 0.05)
        guess = [s + k * min(0.3, (e - s) / len(ps)) for k in range(len(ps))]
        f = bounded(em[m], ft[m], [[idx[c] for c in x.upper()] for x in ps], guess, 0.7 * len(ps)) if m.sum() > 2 * len(w) + 2 else None
        cut, last = [], s
        for k in range(1, len(ps)):
            t = f[k][0] if f else guess[k]
            i, j = int(max(last + 0.08, t - 0.12) * 100), int(min(e - 0.05, t + 0.08) * 100)
            if j > i + 2:
                q = i + int(np.argmin(db[i:j]))
                if min(db[max(q - 15, 0):q + 1].max(), db[q:q + 15].max()) - db[q] > 2:
                    t = q / 100
            t = min(max(t, last + 0.08), e - 0.05 * (len(ps) - k))
            cut.append(round(float(t), 3))
            last = t
        out[(s, w)] = cut
    return out


def let_go(ws, y, drop=15):
    """The mouth closes when the singer stops, not when the echo dies: a last word ends where the voice has
    fallen `drop` dB under the note it held and stays there."""
    db, out = rms_db(y, 800, 160), []
    for k, (s, e, w) in enumerate(ws):
        i, j = int(s * 100), min(int(e * 100), len(db))
        if (k + 1 == len(ws) or ws[k + 1][0] - e > 0.05 or e - s > 0.8) and j - i > 15:
            held = np.percentile(db[i:j], 80)
            up = np.flatnonzero(db[i:j] > held - drop)
            e = max(s + 0.1, min(e, (i + up[-1] + 1) / 100))
        out.append((s, round(float(e), 3), w))
    return out


def split_voices(ws, runs):
    """The lead's words -> {'high': [...], 'low': [...]}, each word to the singer of the line it is in."""
    lines = [r for r in runs if r['who'] == 'lead']
    out = {'high': [], 'low': []}
    for s, e, w in ws:
        r = min(lines, key=lambda r: (max(r['refs'][0] - 0.25 - s, s - r['refs'][-1] - 0.5, 0), w not in r['words'], abs(r['refs'][0] - s)))
        for v in (('high', 'low') if r['voice'] == 'both' else (r['voice'],)):
            out[v].append((s, e, w))
    return out


WHO = {'lead', 'lead_high', 'lead_low', 'both', 'group', 'none'}


def write_cast(p, runs, leads):
    rows = ['# who sings each line: lead, lead_high, lead_low, both (both leads), group, none. Edit the second column, '
            'then run parts again with --cast', '# start\twho\tsure\twords']
    for r in sorted(runs, key=lambda r: r['refs'][0]):
        who = {'lead': 'lead', 'backing': 'group', None: 'none'}[r['who']]
        sure = 'yes' if r['who'] and abs(r['lead']['db'] - r['backing']['db']) > 4 else 'check'
        if who == 'lead' and leads == 2:
            who = 'both' if r['voice'] == 'both' else 'lead_' + r['voice']
            sure = 'yes' if r['sure'] and sure == 'yes' else 'check'
        rows.append(f"{r['refs'][0]:.2f}\t{who}\t{sure}\t{' '.join(r['words'])}")
    Path(p).write_text('\n'.join(rows) + '\n')


def read_cast(p, runs):
    n = 0
    for line in Path(p).read_text().splitlines():
        c = line.split('\t')
        if line.startswith('#') or len(c) < 4:
            continue
        if c[1] not in WHO:
            sys.exit(f'{p}: "{c[1]}" at {c[0]} is not one of {sorted(WHO)}')
        m = sorted((r for r in runs if ' '.join(r['words']) == c[3] and abs(r['refs'][0] - float(c[0])) < 2),
                   key=lambda r: abs(r['refs'][0] - float(c[0])))
        if not m:
            sys.exit(f'{p}: no line at {c[0]} with those words. Change only the second column.')
        r, was = m[0], (m[0]['who'], m[0].get('voice'))
        r['who'] = {'group': 'backing', 'none': None}.get(c[1], 'lead')
        if c[1] in ('both', 'lead_high', 'lead_low'):
            r['voice'], r['sure'] = c[1].replace('lead_', ''), True
        n += was != (r['who'], r.get('voice'))
    return n


def cmd_parts(a):
    from concurrent.futures import ProcessPoolExecutor
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    lyrics = json.loads(Path(a.lyrics).read_text())
    Y = voices(a.song, a.lead, a.backing)
    E = {k: rms_db(v) for k, v in Y.items()}
    with ProcessPoolExecutor(2) as ex:
        pitch = ex.map(_pitch, [Y['lead'], Y['backing']])
        heard = {'lead': [read_words(p) for p in a.heard_lead], 'backing': [read_words(p) for p in a.heard_backing]}
        runs = make_runs(lyrics)
        n = repair_repeats(runs)
        off = lyric_offset(runs, heard['lead'] + heard['backing'])
        if off:
            print(f'the lyric times run {off:+.2f} s from this recording: shifted')
            for r in runs:
                r['refs'] = [t + off for t in r['refs']]
        extra = find_answers(runs, heard['backing'])
        if extra:
            print(f'{extra} answers the sheet leaves out were heard twice on the backing track and added')
        for sheet, hs in (('lead', heard['lead'] + heard['backing']), ('backing', heard['backing'] or heard['lead'])):
            seed_words([r for r in runs if r['sheet'] == sheet], hs)
        runs = cast_lines(fit_runs(runs, Y, E, out / 'fit.json'))
        fl, fb = pitch
    if n:
        print(f'{n} words in repeated lines moved to the rhythm of the other copies')
    if a.leads == 2:
        gap = two_voices(runs, fl)
        print(f'two leads: the voices sit {gap:.0f} semitones apart' if gap else
              'two leads: NOT told apart by pitch. Have the owner mark cast.tsv (lead_high / lead_low / both)')
        print(f'{sing_together(runs, second_voice(Y["lead"], fl))} lines sung by both leads together')
    if a.cast:
        print(f'{read_cast(a.cast, runs)} lines recast from {a.cast}')
    write_cast(out / 'cast.tsv', runs, a.leads)
    P = {'lead': [], 'group': [], 'harmony_high': [], 'harmony_low': []}
    siblings = lambda r: [q for q in runs if q['words'] == r['words'] and not q.get('heard') and q['who'] == 'backing']
    for r in runs:
        if not r['who']:                              # a fade-out: keep the words that can still be heard
            if not a.cast:
                P['lead'] += [x for x in line_words(r, 'lead') if E['lead'][int(x[0] / HOP):int(x[1] / HOP) + 2].mean() > -30]
            continue
        if not r.get('heard') or not siblings(r):
            P['lead' if r['who'] == 'lead' else 'group'] += line_words(r, r['who'])
        h = harmony(r, fl, fb) if r['who'] == 'lead' and r['sheet'] == 'lead' else None
        if h:
            P['harmony_' + h] += line_words(r, 'lead')
    n = fill(P, runs, E, {k: (v[0] if v else []) for k, v in heard.items()})
    P = {k: tidy(v) for k, v in P.items()}
    raw = P['lead']
    done, moved = {}, {}
    done['lead'], moved['lead'] = settle(raw, heard['lead'], Y['lead'])
    done['group'], moved['group'] = settle(P['group'], heard['backing'], Y['backing'])
    for k in ('harmony_high', 'harmony_low'):
        done[k], _ = settle(P[k], [], Y['lead'], follow=(raw, done['lead']))
    raws, starts = done, sorted(r['refs'][0] for r in runs if r['who'])
    done = {k: close_holds(snap(v, Y['backing' if k == 'group' else 'lead']), v, starts) if v else [] for k, v in raws.items()}
    for k in ('harmony_high', 'harmony_low'):
        if done[k] and done['lead']:
            done[k] = close_holds(done[k], raws[k], starts, done['lead'])
    done['lead'] = let_go(done['lead'], Y['lead'])
    answers, notes = [w for w in done['group'] if w[2] not in ('ooh', 'oh')], backing_notes(E, Y['backing'])
    for r in runs:
        if r.get('heard') and r['who'] == 'backing' and siblings(r):
            copies = []
            for q in siblings(r):
                got = [x[0] for x in answers if q['refs'][0] - 1 < x[0] < q['refs'][-1] + 1 and x[2] in q['words']]
                copies += [got] if len(got) == len(q['words']) else []
            answers += place_repeat(r['words'], r['refs'][-1], copies, notes) if copies else line_words(r, 'backing')
    answers.sort()
    begins = [s for s, _, _ in done['lead']]
    answers = [(s, min([e] + [max(b, s + 0.2) for b in begins if b > s + 0.15]), w) for s, e, w in answers]
    done['group'], n_ooh, shared = group_words(notes, answers, done['lead'])
    done['group'] = let_go(done['group'], Y['backing'])
    lost = hidden_oohs(without_lead(a.song, a.lead), E, wordless(runs))
    if lost:
        print(f'{len(lost)} "ooh"s the splitter left with the instruments: ' + ', '.join(f'{x[0]:.1f} s' for x in lost))
        done['group'] = sorted(done['group'] + [(s, e, 'ooh') for s, e, _ in lost if not any(x[0] < e and x[1] > s for x in done['group'])])
    print(f'backing singers: {len(done["group"])} mouth openings from their own notes: {n_ooh} "ooh"s, {shared} words with the lead, '
          f'{len(done["group"]) - n_ooh - shared} answers')
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(2) as ex:
        lc, bc = ex.map(letter_chances, [Y['lead'], Y['backing']])
    cuts = {**syllables(done['group'], Y['backing'], bc), **syllables(done['lead'], Y['lead'], lc)}
    gcuts = syllables(done['group'], Y['backing'], bc)
    if a.leads == 2:
        v = split_voices(done.pop('lead'), runs)
        done = {'lead_high': v['high'], 'lead_low': v['low'], **done}
    for k in ('lead', 'lead_high', 'lead_low', 'group', 'harmony_high', 'harmony_low'):
        if done.get(k):
            write_words(out / f'{k}.txt', done[k], gcuts if k == 'group' else cuts)
        elif (out / f'{k}.txt').exists():
            (out / f'{k}.txt').unlink()                # a part from an earlier run that no longer sings
    print(f'filled from the transcriptions: lead {n["lead"]}, group {n["group"]}; moved onto agreement or the voice: '
          f'lead {moved["lead"]}, group {moved["group"]}')
    for k, v in done.items():
        print(f'  {k}: {len(v)} words' + (f' -> {out / (k + ".txt")}' if v else ''))
    check = sum(line.split('\t')[2] == 'check' for line in (out / 'cast.tsv').read_text().splitlines() if not line.startswith('#'))
    print(f'cast -> {out / "cast.tsv"} ({check} lines marked "check"). Show the owner who sings what before building.')


# ---------------------------------------------------------------- the gate

def lag_ms(ts, y):
    """How late the words sit against the voice's own attacks, all slid together (ms; no transcription used)."""
    import librosa
    S = librosa.feature.melspectrogram(y=y, sr=16000, n_fft=400, hop_length=80, n_mels=40, fmin=100, fmax=7000)
    d = np.maximum(0, np.diff(librosa.power_to_db(S, top_db=60), axis=1, prepend=0)).mean(0)
    i = (np.array(ts) * 200).astype(int)
    i = i[(i > 70) & (i < len(d) - 70)]
    if len(i) < 30:
        return None
    sh = np.arange(-60, 61)
    m = np.array([d[i + s].mean() for s in sh])
    return int(sh[np.argmax(np.convolve(m, np.ones(5) / 5, 'same'))]) * -5


def gate_sections(W, E, matched, sections):
    """[(name, reasons, numbers)] for each section. W {'lead': words, 'backing': words}; E loudness per track;
    matched [(our time, offset from the judge)]."""
    n = min(map(len, E.values()))
    sing = {'lead': (E['lead'][:n] > -30) & (E['lead'][:n] > E['backing'][:n] - 4),
            'backing': backing_on(E)}                      # under the lead too: that is where the oohs are
    rows = []
    for name, a, b in sections:
        why, num = [], {}
        d = np.array([abs(x) for t, x in matched if a <= t < b])
        mine = [w for k in W for w in W[k] if a <= w[0] < b]
        num['matched'], num['words'] = len(d), len(mine)
        if len(d) >= 5:
            num['miss'], num['far'] = float(np.median(d)), float(np.mean(d > 0.25))
            if num['miss'] > 0.1 or num['far'] > 0.2:
                why.append(f'timing ({num["miss"] * 1000:.0f} ms typical, {num["far"]:.0%} over 250 ms)')
        elif len(mine) >= 10:
            why.append('timing not proven: the judge hears almost none of these words')
        for k in ('lead', 'backing'):
            m = np.zeros(n, bool)
            for s, e, _ in W[k]:
                m[int(s / HOP):int(e / HOP) + 1] = True
            miss = run = 0
            for x in np.r_[(sing[k] & ~m)[int(a / HOP):min(int(b / HOP), n)], False]:
                run, miss = (run + 1, miss) if x else (0, miss + (run if run * HOP >= 0.4 else 0))
            num['shut_' + k] = miss * HOP
            if miss * HOP > 1.0:
                why.append(f'{k}: {miss * HOP:.1f} s of loud singing with a shut mouth')
            q = [x for x in W[k] if a <= x[0] < b]
            sil = [x for x in q if (E[k][int(x[0] / HOP):max(int(x[1] / HOP), int(x[0] / HOP) + 2)] < -36).all()]
            stuck = [x for x in q if x[1] - x[0] > 6]
            if stuck:
                why.append(f'{k}: a mouth held open {max(x[1] - x[0] for x in stuck):.0f} s on one word')
            if q and len(sil) / len(q) > 0.05 and len(sil) > 1:
                why.append(f'{k}: {len(sil)} of {len(q)} words on a silent track')
        ph = []
        for x in W['backing']:
            if ph and x[0] - ph[-1][-1][1] < 0.6:
                ph[-1].append(x)
            else:
                ph.append([x])
        fl = sum(1 for q in ph if a <= q[0][0] < b and q[-1][1] - q[0][0] < 0.8)
        if fl > max(1, (b - a) / 12):
            why.append(f'{fl} flickers on the backing faces')
        rows.append((name, why, num))
    return rows


def shape_faults(words, mouths, db, notes=None):
    """What the word times can't show. Returns (closed, off, missed):
    closed: moments the mouth shuts inside a word while the voice holds a loud, steady note;
    off: a part that sings its own notes, and starts a word or "ooh" with no note of its own within 0.15 s;
    missed: its notes that no mouth opens for. notes: backing_notes, for that part only."""
    closed = []
    for s, e, w in words:
        inside = [m for m in mouths if s - 0.01 <= m[0] and m[1] <= e + 0.01]
        for k, (a, b, m) in enumerate(inside):
            if m != 'MBP' or k == 0 or k + 1 == len(inside):     # a lip closing at either end is right
                continue
            i, j = max(0, int((a - 0.1) / HOP)), int((b + 0.1) / HOP) + 1
            if j <= i or j >= len(db):
                continue
            before, after = db[max(0, i - 10):i + 1].max(), db[j - 1:j + 10].max()
            if min(before, after) > -32 and min(before, after) - db[i:j].min() < 2:       # no dip: still one note
                closed.append((a, w))
    if notes is None:
        return closed, [], []
    off = [(s, w) for k, (s, e, w) in enumerate(words)
           if (k == 0 or s - words[k - 1][1] > 0.1) and not any(abs(n[0] - s) < 0.15 for n in notes)]
    missed = [n[:2] for n in notes if n[1] - n[0] >= 0.3 and sum(max(0, min(e, n[1]) - max(s, n[0])) for s, e, _ in words) < 0.5 * (n[1] - n[0])]
    return closed, off, missed


def read_sections(p, end):
    if p:
        rows = [ln.split('\t') for ln in Path(p).read_text().splitlines() if ln.strip()]
        return [(c[2].strip(), float(c[0]), float(c[1])) for c in rows if len(c) >= 3]
    n = max(1, round(end / 22))
    return [(f'{k * end / n:.0f}-{(k + 1) * end / n:.0f} s', k * end / n, (k + 1) * end / n) for k in range(n)]


def cmd_gate(a):
    from xml.etree import ElementTree as ET
    from vocal_check import face_tracks
    found = face_tracks(ET.parse(a.xsq).getroot())
    tracks = {k: [(s, e, w.lower()) for s, e, w in v[0] if w] for k, v in found.items()}
    pick = lambda rx: [k for k in tracks if re.search(rx, k, re.I)] if rx else []
    names = {'lead': pick(a.lead_track), 'backing': pick(a.backing_track)}
    if not names['lead'] or (a.backing_track and not names['backing']):
        sys.exit(f'Track not found. The sequence has: {", ".join(tracks) or "no face tracks"}')
    Y = voices(a.song, a.lead, a.backing)
    E = {k: rms_db(v) for k, v in Y.items()}
    W = {k: sorted({w for t in v for w in tracks[t]}) for k, v in names.items()}
    mine = sorted({(s, norm(w)) for k in W for s, _, w in W[k]})
    matched = {}
    for j in a.judge:                                 # each word keeps the judge that places it closest
        p = pairs(mine, [(s, norm(w)) for s, _, w in read_words(j)])
        if p:
            habit = np.median([x - t for x, t in p])
            for x, t in p:
                if x not in matched or abs(x - t - habit) < abs(matched[x]):
                    matched[x] = x - t - habit
    notes = backing_notes(E, Y['backing']) if names['backing'] else None
    lost, shut = [], []
    if notes and a.lyrics:
        runs = make_runs(json.loads(Path(a.lyrics).read_text()))
        d = lyric_offset(runs, [read_words(j) for j in a.judge])
        lost = [n for n in hidden_oohs(without_lead(a.song, a.lead), E, [t + d for t in wordless(runs)])
                if not any(x[0] < n[1] and x[1] > n[0] for x in notes)]
        shut = [n[0] for n in lost if not any(min(e, n[1]) - max(b, n[0]) > 0.12 for b, e, _ in W['backing'])]
        print(f'"ooh"s left with the instruments: {len(lost)}, with a mouth open: {len(lost) - len(shut)}'
              + ('  FAIL at ' + ', '.join(f'{t:.1f} s' for t in shut) if shut else ''))
        notes = sorted(notes + lost)
    # those "ooh"s are proven by their own sound, so the rules about a silent backing track don't apply to them
    judged = {**W, 'backing': [w for w in W['backing'] if not any(abs(w[0] - n[0]) < 0.12 for n in lost)]}
    rows = gate_sections(judged, E, sorted(matched.items()), read_sections(a.sections, len(Y['lead']) / 16000))
    print(f'lead: {", ".join(names["lead"])}; backing: {", ".join(names["backing"]) or "none"}; '
          f'judged on {len(matched)} of {len(mine)} words')
    bad = int(bool(shut))
    for name, why, num in rows:
        t = f'{num["miss"] * 1000:3.0f} ms typical, {num["far"]:4.0%} over 250 ms (n {num["matched"]})' if 'miss' in num else f'(n {num["matched"]})'
        print(f'{name:14s} {t:46s} shut mouth {num["shut_lead"]:.1f}/{num["shut_backing"]:.1f} s   ' + ('FAIL: ' + '; '.join(why) if why else 'pass'))
        bad += bool(why)
    for t in names['lead'] + names['backing']:       # each singer alone: a weak part must not hide behind a good one
        d = [abs(matched[s]) for s, _, w in tracks[t] if s in matched and norm(w) not in FILL]
        if len(d) >= 8:
            far, miss = float(np.mean(np.array(d) > 0.25)), float(np.median(d))
            fail = far > 0.2 or miss > 0.1
            print(f'{t}: {miss * 1000:3.0f} ms typical, {far:4.0%} over 250 ms (n {len(d)})' + ('  FAIL' if fail else ''))
            bad += fail
        else:
            print(f'{t}: only {len(d)} words the judge can place, timing not proven')
    for k in ('lead', 'backing'):
        g = lag_ms([w[0] for w in W[k]], Y[k])
        if g is not None:
            print(f'{k}: all words together sit {g:+d} ms from the voice' + ('  FAIL' if abs(g) > 50 else ''))
            bad += abs(g) > 50
    for k in ('lead', 'backing'):
        own = notes if k == 'backing' and len(names[k]) == 1 else None
        for t in names[k]:
            closed, off, missed = shape_faults(tracks[t], [m for m in found[t][1] if m[2]], E[k], own)
            for what, x, most in (('mouth shuts in the middle of a held note', closed, max(1, 0.02 * len(tracks[t]))),
                                  ('starts with no note there', off, max(2, 0.05 * len(tracks[t]))),
                                  ('notes with no mouth open', missed, max(2, 0.05 * len(notes or [])))):
                if x:
                    print(f'{t}: {len(x)} {what}: ' + ', '.join(f'{q[0]:.1f} s' + (f' "{q[1]}"' if isinstance(q[1], str) else '') for q in x[:8])
                          + ('  FAIL' if len(x) > most else ''))
                    bad += len(x) > most
    print('GATE: ' + ('FAIL' if bad else 'PASS'))
    return 1 if bad else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('lyrics', help='timed lyrics for the song')
    p.add_argument('--title')
    p.add_argument('--artist')
    p.add_argument('--song', help='the recording, to match its length')
    p.add_argument('--lrc', help='use this .lrc file instead of the lyrics site')
    p.add_argument('--out', required=True)
    p = sub.add_parser('clock', help="put separated tracks on the song's clock")
    p.add_argument('tracks', nargs='+')
    p.add_argument('--song', required=True)
    p.add_argument('--out', required=True, help='folder for the corrected copies')
    p = sub.add_parser('parts', help='one word file per singing part')
    for x in ('--song', '--lyrics', '--lead', '--backing', '--out'):
        p.add_argument(x, required=True)
    p.add_argument('--heard-lead', nargs='*', default=[], help='transcriptions of the lead track, best first')
    p.add_argument('--heard-backing', nargs='*', default=[])
    p.add_argument('--leads', type=int, choices=(1, 2), default=1)
    p.add_argument('--cast', help='an edited cast.tsv')
    p = sub.add_parser('gate', help='check the faces in the built sequence; exit 1 on a fail')
    p.add_argument('xsq')
    for x in ('--song', '--lead', '--backing', '--lead-track'):
        p.add_argument(x, required=True)
    p.add_argument('--backing-track')
    p.add_argument('--judge', nargs='+', required=True, help='transcriptions NOT given to parts')
    p.add_argument('--lyrics', help="the lyrics file, to check the \"ooh\"s it lists")
    p.add_argument('--sections', help='start<TAB>end<TAB>name per line')
    a = ap.parse_args()
    return {'lyrics': cmd_lyrics, 'clock': cmd_clock, 'parts': cmd_parts, 'gate': cmd_gate}[a.cmd](a) or 0


if __name__ == '__main__':
    sys.exit(main())
