#!/usr/bin/env python3
"""Run the Vamp plugins xLights itself uses (Queen Mary, Silvet) and write timing tracks.

    python3 vamp_analyse.py SONG.mp3 --out analysis/            # beats, bars, onsets, segments, notes, key
    python3 vamp_analyse.py STEM.wav --out analysis/ --only notes --prefix bells_

Writes Audacity label files xLights imports, on the file's clock:
  vamp_beats.txt     Queen Mary bar-and-beat tracker, labelled 1..4 (beat in bar)
  vamp_bars.txt      bar lines from the same tracker
  vamp_onsets.txt    Queen Mary note onsets
  vamp_segments.txt  Queen Mary segmenter (repeating sections, labelled A, B, C ...)
  notes.txt          Silvet note transcription: start, end, note name ("A4"); with --pitch-class just "A"
  key.txt            Queen Mary key detector changes
Compare vamp_beats with analyse_audio.py's beats: when two trackers agree, trust the grid; where they
differ, listen. notes.txt drives props tuned to notes (a 12-prop chromatic set: one prop per pitch class).

Needs the Vamp plugin pack (xLights: Tools > "Download Vamp plugins", or vamp-plugins.org pack) and a host:
  pip install numpy && pip install --no-build-isolation vamp     (plus soundfile; librosa decodes mp3)
Standard check: python3 check_setup.py
"""
import argparse
import sys
from pathlib import Path

import numpy as np

NAMES = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']


def labels(path, rows):
    Path(path).write_text(''.join(f'{s:.3f}\t{e:.3f}\t{l}\n' for s, e, l in rows))


def load(path, sr=44100):
    try:
        import soundfile as sf
        y, sr = sf.read(path, always_2d=True)
        return y.mean(1).astype(np.float32), sr
    except Exception:
        import librosa
        y, sr = librosa.load(path, sr=sr, mono=True)
        return y.astype(np.float32), sr


def ts(f):
    t = f.get('timestamp')
    return float(t) if t is not None else 0.0


def dur(f):
    d = f.get('duration')
    return float(d) if d is not None else 0.0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('audio')
    ap.add_argument('--out', default='analysis')
    ap.add_argument('--only', help='comma list: beats,onsets,segments,notes,key')
    ap.add_argument('--prefix', default='', help='file name prefix (e.g. a stem name)')
    ap.add_argument('--pitch-class', action='store_true', help='notes labelled C..B without the octave')
    a = ap.parse_args()
    try:
        import vamp
    except ImportError:
        sys.exit('No Vamp host: pip install numpy && pip install --no-build-isolation vamp (see check_setup.py)')
    have = set(vamp.list_plugins())
    want = set((a.only or 'beats,onsets,segments,notes,key').split(','))
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    y, sr = load(a.audio)
    P = a.prefix
    done = []

    def run(key, plugin, output, **params):
        if plugin not in have:
            print(f'skip {key}: plugin {plugin} not installed')
            return None
        r = vamp.collect(y, sr, plugin, output=output, parameters=params or {})
        return r.get('list') or []

    if 'beats' in want:
        r = run('beats', 'qm-vamp-plugins:qm-barbeattracker', 'beats')
        if r is not None:
            beats = [(ts(f), ts(f), (f.get('label') or '').strip()) for f in r]
            labels(out / f'{P}vamp_beats.txt', beats)
            ones = [b[0] for b in beats if b[2] == '1']
            labels(out / f'{P}vamp_bars.txt', [(t, ones[i + 1] if i + 1 < len(ones) else t, f'bar {i + 1}')
                                               for i, t in enumerate(ones)])
            if len(beats) > 2:
                bpm = 60 / np.median(np.diff([b[0] for b in beats]))
                done.append(f'beats {len(beats)} (about {bpm:.1f} BPM), bars {len(ones)}')
                # the other tracker's grid, if analyse_audio.py already wrote one here: half/double disagreement
                other = out / f'{P}beats.txt'
                if other.exists():
                    ts_other = [float(x.split('\t')[0]) for x in other.read_text().splitlines() if x.strip()]
                    if len(ts_other) > 2:
                        bpm2 = 60 / np.median(np.diff(ts_other))
                        r = bpm / bpm2
                        if 1.8 < r < 2.2 or 0.45 < r < 0.55:
                            print(f'WARNING: Vamp tracks about {bpm:.1f} BPM but {other.name} has about {bpm2:.1f}: one '
                                  f'tracker locked to half or double time. Tap along to decide which grid to use; '
                                  f'a drum stem (Demucs) usually tracks more cleanly on heavy or electronic songs.')
    if 'onsets' in want:
        r = run('onsets', 'qm-vamp-plugins:qm-onsetdetector', 'onsets')
        if r is not None:
            labels(out / f'{P}vamp_onsets.txt', [(ts(f), ts(f), 'onset') for f in r])
            done.append(f'onsets {len(r)}')
    if 'segments' in want:
        r = run('segments', 'qm-vamp-plugins:qm-segmenter', 'segmentation')
        if r is not None:
            rows = [(ts(f), ts(f) + dur(f), chr(65 + int(f['values'][0]) - 1) if len(f.get('values', [])) else
                     (f.get('label') or '?')) for f in r]
            labels(out / f'{P}vamp_segments.txt', rows)
            done.append(f'segments {len(rows)} ({" ".join(x[2] for x in rows)})')
    if 'notes' in want:
        r = run('notes', 'silvet:silvet', 'notes')
        if r is not None:
            rows = []
            for f in r:
                midi = int(round(69 + 12 * np.log2(float(f['values'][0]) / 440))) if len(f.get('values', [])) else None
                if midi is None:
                    continue
                name = NAMES[midi % 12] + ('' if a.pitch_class else str(midi // 12 - 1))
                rows.append((ts(f), ts(f) + dur(f), name))
            labels(out / f'{P}notes.txt', sorted(rows))
            done.append(f'notes {len(rows)}')
    if 'key' in want:
        r = run('key', 'qm-vamp-plugins:qm-keydetector', 'key')
        if r is not None:
            rows, last = [], None
            for f in r:
                lab = (f.get('label') or '').strip()
                if lab != last:
                    rows.append((ts(f), ts(f), lab))
                    last = lab
            labels(out / f'{P}key.txt', rows)
            done.append(f'key changes {len(rows)} (first: {rows[0][2] if rows else "-"})')
    print('; '.join(done) or 'nothing written')


if __name__ == '__main__':
    main()
