#!/usr/bin/env python3
"""Analyse a song before any effect is placed. Writes timing tracks xLights can import
(Audacity label files: in xLights, right-click a timing track area -> Import Timing Track
-> choose the .txt), plus a loudness envelope and a plain-language summary.

    python3 analyse_audio.py SONG.mp3 --out analysis/
    python3 analyse_audio.py SONG.mp3 --out analysis/ --stems stems/      # drums.wav, bass.wav, vocals.wav, other.wav
    python3 analyse_audio.py MEDLEY.wav --out analysis/ --find-parts      # suggest where the songs of a medley change
    python3 analyse_audio.py MEDLEY.wav --out analysis/ --parts 0,105.5,211.5   # analyse each part on its own

Writes (times are always on the clock of the file you gave, also for parts):
  beats.txt     one mark per beat           bars.txt      one mark per bar (4/4 assumed; --beats-per-bar)
  onsets.txt    strong attacks with strength sections.txt  section changes (verse/chorus boundaries, roughly)
  kicks.txt     low-band hits (the drum stem when --stems is given, else the mix below ~120 Hz)
  quiet.txt     lulls (where people lose interest if the lights idle)
  repeats.txt   passages that return (a chorus, a chant sung twice): "A 1:02-1:20 = B 2:31-2:49"
  envelope.csv  loudness 0-1 per sequence frame (default 25 ms), for brightness value curves
  bass.csv, mids.csv, highs.csv  the same per band (30-160 Hz, 160-1200 Hz, 1.5-8 kHz)
  wubs.txt      swells of a wobble or synth bass (span, size 0-1): grow lights with them, like a speaker
  plucks.txt    quiet high attacks between them (bells, plucks, chimes): one prop per pluck
  <stem>_onsets.txt per stem when --stems is given (the vocal stem's onsets are mouth-open candidates)
  summary.md    tempo (with its half and double), bar length, sections, repeats, loudest moments, lulls
  part<N>/      with --parts: the same files for each part, analysed on its own (a medley's songs have
                their own tempos; one tracker run over the whole file locks to the wrong one)

Get stems with Demucs:  pip install demucs && demucs -n htdemucs SONG.mp3
Needs: Python 3.9+ and  pip install librosa numpy soundfile  (see requirements.txt; a virtual environment
keeps it apart from other tools: python3 -m venv .venv && .venv/bin/pip install -r requirements.txt)
These are leads to check by ear and on the waveform, not answers: beat trackers can lock to
half or double the real tempo, and lyric/onset tools miss held notes and repeats.
"""
import argparse
from pathlib import Path

import numpy as np
import librosa

SR, HOP = 22050, 256


def labels(path, rows):
    """Audacity label format: start<TAB>end<TAB>label."""
    with open(path, 'w') as f:
        for start, end, text in rows:
            f.write(f'{start:.3f}\t{end:.3f}\t{text}\n')


def mmss(t):
    return f'{int(t // 60)}:{t % 60:05.2f}'


def onsets_of(y, sr, hop, min_strength, fmax=None):
    env = librosa.onset.onset_strength(y=y, sr=sr, hop_length=hop, fmax=fmax) if fmax else \
        librosa.onset.onset_strength(y=y, sr=sr, hop_length=hop)
    frames = librosa.onset.onset_detect(onset_envelope=env, sr=sr, hop_length=hop, backtrack=True, units='frames')
    if len(frames) == 0:
        return []
    peak = env.max() or 1
    times = librosa.frames_to_time(frames, sr=sr, hop_length=hop)
    out = []
    for t, f in zip(times, frames):
        s = float(env[min(f + 2, len(env) - 1)] / peak)   # strength just after the backtracked start
        if s >= min_strength:
            out.append((float(t), s))
    return out


def kicks_of(y, sr, min_gap=0.18):
    """Kick candidates: strong onsets in the band below ~120 Hz, at least min_gap apart."""
    lowpassed = librosa.effects.preemphasis(y, coef=-0.97)          # tilt toward the low end
    S = np.abs(librosa.stft(lowpassed, n_fft=2048, hop_length=HOP))
    freqs = librosa.fft_frequencies(sr=sr, n_fft=2048)
    band = S[(freqs >= 30) & (freqs <= 120)].sum(0)
    flux = np.maximum(0, np.diff(np.log1p(band), prepend=np.log1p(band[:1])))
    flux /= flux.max() or 1
    peaks = librosa.util.peak_pick(flux, pre_max=3, post_max=3, pre_avg=10, post_avg=10,
                                   delta=0.08, wait=int(min_gap * sr / HOP))
    times = librosa.frames_to_time(peaks, sr=sr, hop_length=HOP)
    level = np.percentile(band, 60)
    return [(float(t), float(flux[p])) for t, p in zip(times, peaks) if band[min(p + 2, len(band) - 1)] > level]


def textures_of(y, sr, frame_ms=25):
    """Band envelopes, wubs and plucks.

    bass/mids/highs: 0-1 level per frame in 30-160 Hz, 160-1200 Hz and 1.5-8 kHz (95th percentile = 1).
    wubs:   swells of a wobble or synth bass: peaks of the mid band while the bass is up, each spanning
            trough to trough, with a size 0-1 (how far it swells). Lights that grow and shrink with these
            make the display look like a speaker.
    plucks: short attacks in the high band at quieter moments, away from any wub peak: bells, plucked
            notes, chimes between the wubs. One prop per pluck reads well.
    """
    import scipy.signal as ss
    hop = max(1, int(sr * frame_ms / 1000))
    S = np.abs(librosa.stft(y, n_fft=2048, hop_length=hop))
    f = librosa.fft_frequencies(sr=sr, n_fft=2048)
    t = librosa.frames_to_time(np.arange(S.shape[1]), sr=sr, hop_length=hop)

    def band(lo, hi):
        db = 20 * np.log10(S[(f >= lo) & (f < hi)].sum(0) + 1e-6)
        db = ss.savgol_filter(db, 5, 2) if len(db) > 5 else db
        top = np.percentile(db, 95)
        return db, np.clip((db - (top - 30)) / 30, 0, 1)

    bass_db, bass = band(30, 160)
    mids_db, mids = band(160, 1200)
    highs_db, highs = band(1500, 8000)
    gap = max(1, int(0.08 * 1000 / frame_ms))
    pk, pr = ss.find_peaks(mids_db, prominence=3, distance=gap)
    tr, _ = ss.find_peaks(-mids_db, prominence=1)
    wubs = []
    for p, prom in zip(pk, pr['prominences']):
        if bass[p] < 0.5:
            continue
        a = tr[tr < p].max() if (tr < p).any() else max(0, p - gap)
        b = tr[tr > p].min() if (tr > p).any() else min(len(t) - 1, p + gap)
        wubs.append((float(t[a]), float(t[b]), float(t[p]), float(min(1.0, prom / 12))))
    peaks = np.array([w[2] for w in wubs])
    hp, hpr = ss.find_peaks(highs_db, prominence=4, distance=gap)
    local = ss.medfilt(mids, 41) if len(mids) > 41 else mids
    plucks = []
    for p, prom in zip(hp, hpr['prominences']):
        if peaks.size and np.abs(peaks - t[p]).min() < 0.06:
            continue
        if mids[p] > local[p] + 0.05 and bass[p] > 0.6:
            continue                                  # a loud full-band hit, not a pluck
        plucks.append((float(t[p]), float(min(1.0, prom / 15))))
    return t, bass, mids, highs, wubs, plucks


def repeats_of(y, sr, beats, min_beats=16, max_pairs=12):
    """Passages that come back: diagonal runs in a beat-synchronous recurrence matrix."""
    if len(beats) < 2 * min_beats:
        return []
    bf = librosa.time_to_frames(beats, sr=sr, hop_length=HOP)
    chroma = librosa.feature.chroma_cqt(y=y, sr=sr, hop_length=HOP)
    mfcc = librosa.feature.mfcc(y=y, sr=sr, hop_length=HOP, n_mfcc=13)
    F = np.vstack([librosa.util.normalize(librosa.util.sync(chroma, bf), axis=0),
                   0.5 * librosa.util.normalize(librosa.util.sync(mfcc, bf), axis=0)])
    R = librosa.segment.recurrence_matrix(F, width=min_beats // 2, mode='affinity', sym=True)
    R = librosa.segment.path_enhance(R, 7)
    nz = R[R > 0]
    if not nz.size:
        return []
    thr = np.percentile(nz, 75)
    n = R.shape[0]
    found = []
    for lag in range(min_beats, n):
        d = np.diagonal(R, offset=lag) > thr
        run = 0
        for i, v in enumerate(np.append(d, False)):
            if v:
                run += 1
            elif run:
                if run >= min_beats and lag >= run:     # the return starts after the first pass ends
                    s = i - run
                    found.append((run, s, lag))
                run = 0
    found.sort(reverse=True)
    keep = []
    ov = lambda p, q: max(0, min(p[1], q[1]) - max(p[0], q[0])) / max(1, min(p[1] - p[0], q[1] - q[0]))
    for run, s, lag in found:
        a, b = (s, s + run), (s + lag, s + lag + run)
        # skip a pair that mostly repeats one already kept (either side overlapping by half or more)
        if any((ov(a, k[1]) > .5 and ov(b, k[2]) > .5) or (ov(a, k[1]) > .5 and ov(b, k[1]) > .5)
               or (ov(a, k[2]) > .5 and ov(b, k[2]) > .5) for k in keep):
            continue
        keep.append((run, a, b))
        if len(keep) >= max_pairs:
            break
    t = lambda i: float(beats[min(i, len(beats) - 1)])
    return sorted(((t(a[0]), t(a[1]), t(b[0]), t(b[1])) for _, a, b in keep))


def tempo_track(y, sr, win_s=12.0):
    """Local tempo every few seconds, for finding where a medley changes song."""
    oenv = librosa.onset.onset_strength(y=y, sr=sr, hop_length=HOP)
    win = int(win_s * sr / HOP)
    tg = librosa.feature.tempo(onset_envelope=oenv, sr=sr, hop_length=HOP, aggregate=None, ac_size=win_s) \
        if hasattr(librosa.feature, 'tempo') else \
        librosa.beat.tempo(onset_envelope=oenv, sr=sr, hop_length=HOP, aggregate=None, ac_size=win_s)
    times = librosa.frames_to_time(np.arange(len(tg)), sr=sr, hop_length=HOP)
    step = max(1, win // 4)
    return times[::step], tg[::step]


def find_parts(y, sr, min_part=30.0):
    """Suggest boundaries where the local tempo or key moves and stays moved (a medley's song changes)."""
    dur = len(y) / sr
    times, tempi = tempo_track(y, sr)
    fold = lambda bpm: bpm * 2 if bpm < 80 else (bpm / 2 if bpm > 170 else bpm)   # compare across half/double
    tf = np.array([fold(float(x)) for x in tempi])
    bpm_at = lambda t0, t1: float(np.median(tf[(times >= t0) & (times < t1)])) if ((times >= t0) & (times < t1)).any() else 0.0
    chroma = librosa.feature.chroma_cqt(y=y, sr=sr, hop_length=HOP * 8)
    ct = librosa.frames_to_time(np.arange(chroma.shape[1]), sr=sr, hop_length=HOP * 8)
    # harmony novelty: how different the 8 s after a point sound from the 8 s before it, every second
    xs = np.arange(8.0, dur - 8.0, 1.0)
    nov = []
    for x in xs:
        a = chroma[:, (ct >= x - 8) & (ct < x)].mean(1)
        b = chroma[:, (ct >= x) & (ct < x + 8)].mean(1)
        nov.append(1 - float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-9)))
    nov = np.array(nov)
    if not len(nov):
        return []
    thr = max(0.02, 8 * float(np.median(nov)))
    cands = []
    for i, x in enumerate(xs):
        lo, hi = max(0, i - 10), min(len(nov), i + 11)
        key_move = nov[i] >= thr and nov[i] == nov[lo:hi].max()
        before, after = bpm_at(x - 12, x), bpm_at(x, x + 12)
        jump_tempo = before > 0 and after > 0 and abs(after - before) / before > 0.06 and \
            abs(bpm_at(x - 30, x) - bpm_at(x, x + 30)) / max(bpm_at(x - 30, x), 1) > 0.04
        if key_move or jump_tempo:
            cands.append((float(x), before, after, jump_tempo, key_move, nov[i]))
    out, last = [], -1e9
    for c in sorted(cands, key=lambda c: -c[5]):        # strongest first, then keep them apart
        if c[0] >= min_part and dur - c[0] >= min_part and all(abs(c[0] - o[0]) >= min_part for o in out):
            out.append(c[:5])
    return sorted(out)


def analyse(y, sr, out, a, offset=0.0, name='song'):
    """Analyse one song (or one part). All written times have `offset` added."""
    out.mkdir(parents=True, exist_ok=True)
    dur = len(y) / sr
    hop = HOP
    o = lambda t: t + offset

    tempo, beat_frames = librosa.beat.beat_track(y=y, sr=sr, hop_length=hop)
    tempo = float(np.atleast_1d(tempo)[0])
    low = librosa.onset.onset_strength(y=y, sr=sr, hop_length=hop, fmax=150)
    lo_bpm, hi_bpm = a.tempo_range
    tempo_note = ''
    if tempo > hi_bpm and len(beat_frames) > 4:
        # trackers often lock to double time: keep every other beat, on the phase with more kick energy
        ph = max((0, 1), key=lambda p: low[np.clip(beat_frames[p::2], 0, len(low) - 1)].mean())
        beat_frames, tempo = beat_frames[ph::2], tempo / 2
        tempo_note = f' The tracker found {tempo * 2:.1f}; halved to stay in {lo_bpm}-{hi_bpm} (--tempo-range).'
    elif tempo < lo_bpm and len(beat_frames) > 1:
        mids = ((beat_frames[:-1] + beat_frames[1:]) // 2)
        beat_frames, tempo = np.sort(np.concatenate([beat_frames, mids])), tempo * 2
        tempo_note = f' The tracker found {tempo / 2:.1f}; doubled to stay in {lo_bpm}-{hi_bpm} (--tempo-range).'
    beats = librosa.frames_to_time(beat_frames, sr=sr, hop_length=hop)
    labels(out / 'beats.txt', [(o(t), o(t), str(i % a.beats_per_bar + 1)) for i, t in enumerate(beats)])
    phase = max(range(a.beats_per_bar),
                key=lambda p: low[np.clip(beat_frames[p::a.beats_per_bar], 0, len(low) - 1)].mean() if len(beat_frames) > p else 0)
    ones = beats[phase::a.beats_per_bar]
    labels(out / 'bars.txt', [(o(t), o(ones[i + 1]) if i + 1 < len(ones) else o(t), f'bar {i + 1}') for i, t in enumerate(ones)])

    ons = onsets_of(y, sr, hop, a.min_onset)
    labels(out / 'onsets.txt', [(o(t), o(t), f'{s:.2f}') for t, s in ons])

    fh = int(sr * a.frame_ms / 1000)
    rms = librosa.feature.rms(y=y, frame_length=fh * 2, hop_length=fh)[0]
    db = librosa.amplitude_to_db(rms + 1e-9)
    lo, hi = np.percentile(db, 10), np.percentile(db, 99.5)
    env = np.clip((db - lo) / max(hi - lo, 1e-6), 0, 1)
    np.savetxt(out / 'envelope.csv', np.c_[o(np.arange(len(env)) * a.frame_ms / 1000), env],
               delimiter=',', header='time_s,level', comments='', fmt='%.3f')

    feats = np.vstack([librosa.feature.chroma_cqt(y=y, sr=sr, hop_length=hop * 4),
                       librosa.feature.mfcc(y=y, sr=sr, hop_length=hop * 4, n_mfcc=13)])
    feats = librosa.util.normalize(feats, axis=1)
    k = max(2, min(12, int(dur // 20)))
    bounds = librosa.segment.agglomerative(feats, k)
    btimes = librosa.frames_to_time(bounds, sr=sr, hop_length=hop * 4)
    snapped = sorted({float(ones[np.argmin(np.abs(ones - t))]) if len(ones) else float(t) for t in btimes} | {0.0})
    sec_rows = []
    for i, t in enumerate(snapped):
        end = snapped[i + 1] if i + 1 < len(snapped) else dur
        f0, f1 = int(t * 1000 / a.frame_ms), max(int(end * 1000 / a.frame_ms), int(t * 1000 / a.frame_ms) + 1)
        sec_rows.append((o(t), o(end), f'S{i + 1} energy {env[f0:f1].mean():.2f}'))
    labels(out / 'sections.txt', sec_rows)

    smooth = np.convolve(env, np.ones(20) / 20, 'same')
    quiet = smooth < 0.35
    lulls, start = [], None
    for i, q in enumerate(np.append(quiet, False)):
        if q and start is None:
            start = i
        elif not q and start is not None:
            if (i - start) * a.frame_ms >= 2000:
                lulls.append((o(start * a.frame_ms / 1000), o(i * a.frame_ms / 1000), 'lull'))
            start = None
    labels(out / 'quiet.txt', lulls)

    stem_notes, drums = [], None
    if a.stems:
        for p in sorted(Path(a.stems).glob('*.wav')):
            ys, _ = librosa.load(p, sr=sr, mono=True, offset=offset, duration=dur)
            so = onsets_of(ys, sr, hop, a.min_onset if p.stem != 'vocals' else 0.15)
            labels(out / f'{p.stem}_onsets.txt', [(o(t), o(t), f'{s:.2f}') for t, s in so])
            stem_notes.append(f'- {p.stem}: {len(so)} onsets -> {p.stem}_onsets.txt')
            if p.stem == 'drums':
                drums = ys
    kicks = kicks_of(drums if drums is not None else y, sr)
    labels(out / 'kicks.txt', [(o(t), o(t) + 0.1, 'kick') for t, _ in kicks])
    # heavy and electronic tracks often fool a tracker into half or double time: cross-check on the drums
    if drums is not None:
        dt = float(np.atleast_1d(librosa.beat.beat_track(y=drums, sr=sr, hop_length=hop)[0])[0])
        r = dt / tempo if tempo else 1
        if 1.8 < r < 2.2 or 0.45 < r < 0.55:
            tempo_note += (f' WARNING: the drum stem tracks at {dt:.1f} BPM, {"double" if r > 1 else "half"} the '
                           f'{tempo:.1f} used here. One of them has locked to half or double time: tap along to decide, '
                           f'then rerun with --tempo-range around the right one.')
    elif tempo_note:
        tempo_note += ' A drum stem (--stems) gives a cross-check.'
    if 'WARNING' in tempo_note or (tempo_note and drums is None):
        print(f'{name}: tempo check:{tempo_note}')

    tt, bass, mids, highs, wubs, plucks = textures_of(y, sr, a.frame_ms)
    for nm, lv in (('bass', bass), ('mids', mids), ('highs', highs)):
        np.savetxt(out / f'{nm}.csv', np.c_[o(tt), lv], delimiter=',', header='time_s,level', comments='', fmt='%.3f')
    labels(out / 'wubs.txt', [(o(s), o(e), f'wub {z:.2f}') for s, e, _, z in wubs])
    labels(out / 'plucks.txt', [(o(s), o(s), f'pluck {z:.2f}') for s, z in plucks])

    reps = repeats_of(y, sr, beats) if not a.no_repeats else []
    labels(out / 'repeats.txt', [(o(a0), o(a1), f'returns at {mmss(o(b0))}-{mmss(o(b1))}') for a0, a1, b0, b1 in reps])

    loudest = sorted(ons, key=lambda x: -x[1])[:10]
    bar_s = 60 / tempo * a.beats_per_bar if tempo else 0
    md = [f'# Analysis of {name}', '',
          f'- Length {mmss(dur)}' + (f' (from {mmss(offset)} to {mmss(offset + dur)} of the file)' if offset else '') +
          f'; tempo about {tempo:.1f} BPM. Could also be {tempo / 2:.1f} or {tempo * 2:.1f}: tap along to decide. '
          f'A bar is about {bar_s:.2f} s at {tempo:.1f}.{tempo_note}',
          f'- {len(beats)} beats, {len(ones)} bars, {len(ons)} onsets at strength >= {a.min_onset}, {len(kicks)} kick candidates'
          + (' (from the drum stem).' if drums is not None else ' (from the mix below 120 Hz; a drum stem is cleaner).'),
          f'- First beat at {mmss(o(beats[0])) if len(beats) else "n/a"}; check the intro by ear before trusting it.',
          f'- {len(wubs)} wubs (bass swells, wubs.txt; bass.csv/mids.csv/highs.csv are the band envelopes) and '
          f'{len(plucks)} plucks (quiet high attacks between them, plucks.txt).', '',
          '## Sections (snapped to bar lines; name them verse/chorus/bridge by listening)', '']
    md += [f'- {mmss(s)} to {mmss(e)}: {t}' for s, e, t in sec_rows]
    md += ['', '## Passages that come back (sync or light every pass, not only the first)', '']
    md += [f'- {mmss(o(a0))}-{mmss(o(a1))} returns at {mmss(o(b0))}-{mmss(o(b1))}' for a0, a1, b0, b1 in reps] or ['- none found']
    md += ['', '## Strongest hits (candidates for the biggest looks)', '']
    md += [f'- {mmss(o(t))} strength {s:.2f}' for t, s in sorted(loudest)]
    md += ['', '## Lulls (give a lead prop real motion that builds into what follows)', '']
    md += [f'- {mmss(s)} to {mmss(e)}' for s, e, _ in lulls] or ['- none found']
    if stem_notes:
        md += ['', '## Stems', ''] + stem_notes
    (out / 'summary.md').write_text('\n'.join(md) + '\n')
    return '\n'.join(md)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('audio')
    ap.add_argument('--out', default='analysis')
    ap.add_argument('--stems', help='folder with drums.wav, bass.wav, vocals.wav, other.wav (Demucs output)')
    ap.add_argument('--frame-ms', type=int, default=25, help='sequence frame length (xLights default 25 ms / 40 fps)')
    ap.add_argument('--beats-per-bar', type=int, default=4)
    ap.add_argument('--min-onset', type=float, default=0.25, help='keep onsets at least this strong (0-1)')
    ap.add_argument('--parts', help='medley: part start times in seconds, "0,105.5,211.5" (or a label file)')
    ap.add_argument('--find-parts', action='store_true', help='medley: suggest part boundaries and stop')
    ap.add_argument('--no-repeats', action='store_true', help='skip the repeated-passage search (slow on long files)')
    ap.add_argument('--tempo-range', default='70,160',
                    help='halve or double a tracked tempo outside this BPM range (most songs; set 1,999 to keep it)')
    a = ap.parse_args()
    a.tempo_range = tuple(float(x) for x in a.tempo_range.split(','))

    out = Path(a.out)
    y, sr = librosa.load(a.audio, sr=SR, mono=True)
    dur = len(y) / sr

    if a.find_parts:
        sug = find_parts(y, sr)
        print(f'{Path(a.audio).name}: {mmss(dur)}. Suggested part boundaries (check each by ear):')
        for t, b, af, tj, km in sug:
            why = ' and '.join(x for x, on in (('tempo', tj), ('key/harmony', km)) if on)
            print(f'  {mmss(t)} ({t:.1f} s): {why} change, about {b:.0f} -> {af:.0f} BPM')
        if not sug:
            print('  none found; if it is a medley, mark the joins by ear and pass --parts')
        print('Then: --parts 0,' + ','.join(f'{t:.1f}' for t, *_ in sug))
        return

    if not a.parts:
        print(analyse(y, sr, out, a, 0.0, Path(a.audio).name))
        return

    if Path(a.parts).exists():
        starts = [float(l.split()[0]) for l in Path(a.parts).read_text().splitlines() if l.strip()]
    else:
        starts = [float(x) for x in a.parts.split(',') if x.strip()]
    starts = sorted(set([0.0] + starts))
    bounds = starts + [dur]
    index = [f'# {Path(a.audio).name}: {len(starts)} parts, each analysed on its own', '']
    merged = {k: [] for k in ('beats', 'bars', 'onsets', 'kicks', 'sections', 'quiet', 'repeats')}
    for i, (s, e) in enumerate(zip(bounds, bounds[1:]), 1):
        part = out / f'part{i}'
        seg = y[int(s * sr):int(e * sr)]
        text = analyse(seg, sr, part, a, s, f'part {i} of {Path(a.audio).name}')
        tempo_line = text.splitlines()[2]
        index.append(f'- Part {i}, {mmss(s)} to {mmss(e)}: {tempo_line[2:]} -> {part}/')
        for k in merged:
            merged[k] += (part / f'{k}.txt').read_text().splitlines()
    out.mkdir(parents=True, exist_ok=True)
    for k, rows in merged.items():          # whole-file tracks, each part's marks on the file's clock
        (out / f'{k}.txt').write_text('\n'.join(rows) + ('\n' if rows else ''))
    env_rows = ['time_s,level']             # each part normalised to its own loudness range
    for i in range(1, len(starts) + 1):
        env_rows += (out / f'part{i}' / 'envelope.csv').read_text().splitlines()[1:]
    (out / 'envelope.csv').write_text('\n'.join(env_rows) + '\n')
    labels(out / 'parts.txt', [(s, e, f'part {i}') for i, (s, e) in enumerate(zip(bounds, bounds[1:]), 1)])
    index += ['', 'Whole-file beats.txt, bars.txt, kicks.txt ... in this folder join the parts on the file clock. '
              'The envelope stays per part (part<N>/envelope.csv).']
    (out / 'summary.md').write_text('\n'.join(index) + '\n')
    print('\n'.join(index))


if __name__ == '__main__':
    main()
