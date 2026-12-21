#!/usr/bin/env python3
"""Check a rendered xLights .fseq for the things viewers notice: darkness, flashing,
stillness, faded colour, off-palette colour, and props that sit dark or frozen.

    python3 fseq_check.py SHOW.fseq
    python3 fseq_check.py SHOW.fseq --models models.csv      # per-prop checks
    python3 fseq_check.py SHOW.fseq --json report.json       # machine-readable report
    python3 fseq_check.py NEW.fseq --diff OLD.fseq --models models.csv  # what changed, per prop

models.csv: one row per model, "name,start_channel,channel_count" (1-based start channel,
as xLights shows it). A header row is fine. Export it from xLights (Controllers/Layout ->
export models to CSV) and keep only those three columns, or write it by hand for your groups.

Needs numpy; compressed FSEQ v2 files also need `pip install zstandard`.
Channels are read as RGB triplets. Single-colour or relay channels make the colour figures
approximate, so give them their own lines in models.csv and read their numbers on their own.
"""
import argparse
import csv
import json
import struct
import sys
import zlib
from pathlib import Path

import numpy as np


# ---------------------------------------------------------------- reading

def read_fseq(path):
    """Return (frames uint8 [n_frames, n_channels], step_ms). Sparse ranges are expanded."""
    b = Path(path).read_bytes()
    if b[:4] not in (b'PSEQ', b'FSEQ'):
        sys.exit(f'{path}: not an FSEQ file')
    data_off = struct.unpack_from('<H', b, 4)[0]
    major = b[7]
    ch = struct.unpack_from('<I', b, 10)[0]
    n = struct.unpack_from('<I', b, 14)[0]
    if major == 1:
        step = struct.unpack_from('<H', b, 18)[0]
        raw = np.frombuffer(b, np.uint8, n * ch, data_off)
        return raw.reshape(n, ch), step
    step = b[18]
    ctype = b[20] & 0x0F
    nblocks = ((b[20] & 0xF0) << 4) | b[21]
    nsparse = b[22]
    blocks = [struct.unpack_from('<II', b, 32 + i * 8) for i in range(nblocks)]
    sp = 32 + nblocks * 8
    ranges = [(int.from_bytes(b[sp + i*6:sp + i*6 + 3], 'little'),
               int.from_bytes(b[sp + i*6 + 3:sp + i*6 + 6], 'little')) for i in range(nsparse)]
    width = sum(r[1] for r in ranges) if ranges else ch
    if ctype == 0:
        stored = np.frombuffer(b, np.uint8, n * width, data_off).reshape(n, width)
    else:
        if ctype == 1:
            try:
                import zstandard
            except ImportError:
                sys.exit('This FSEQ is zstd-compressed: pip install zstandard')
            dec = zstandard.ZstdDecompressor()
            unpack = lambda chunk: dec.decompress(chunk, max_output_size=n * width)
        elif ctype == 2:
            unpack = zlib.decompress
        else:
            sys.exit(f'Unknown compression type {ctype}')
        parts, pos = [], data_off
        for _frame, length in blocks:
            if length == 0:
                continue
            parts.append(unpack(b[pos:pos + length]))
            pos += length
        stored = np.frombuffer(b''.join(parts), np.uint8)[:n * width].reshape(n, width)
    if not ranges:
        return stored, step
    # with sparse ranges the header's channel count is the stored width; place each range at its real channel
    full = np.zeros((n, max(s + l for s, l in ranges)), np.uint8)
    col = 0
    for start, length in ranges:
        full[:, start:start + length] = stored[:, col:col + length]
        col += length
    return full, step


def read_models(path):
    """[(name, 0-based start, channel count, channels per node, is DMX)] from
    - our own CSV (name,start_channel,channel_count[,channels_per_node[,dmx]]; xlights_layout.py --csv writes it), or
    - xLights' own Export Models CSV (columns "Model Name", "Start Channel No", "Channel Count", "Channels Per Node")."""
    with open(path, newline='', encoding='utf-8-sig') as f:
        rows = list(csv.reader(f))
    head = next((i for i, r in enumerate(rows) if any(c.strip() == 'Model Name' for c in r)), None)
    out = []
    if head is not None:
        cols = {c.strip(): i for i, c in enumerate(rows[head])}
        kind_col = next((cols[c] for c in ('Display As', 'Type', 'Model Type') if c in cols), None)
        for r in rows[head + 1:]:
            try:
                cpn = int(float(r[cols['Channels Per Node']])) if 'Channels Per Node' in cols else 3
                dmx = kind_col is not None and r[kind_col].strip().lower().startswith('dmx')
                out.append((r[cols['Model Name']].strip(), int(float(r[cols['Start Channel No']])) - 1,
                            int(float(r[cols['Channel Count']])), cpn, dmx))
            except (KeyError, ValueError, IndexError):
                continue
        return out
    for row in rows:
        if len(row) < 3:
            continue
        try:
            cpn = int(row[3]) if len(row) > 3 and row[3].strip() else 3
            dmx = len(row) > 4 and row[4].strip() in ('1', 'true', 'yes')
            out.append((row[0].strip(), int(row[1]) - 1, int(row[2]), cpn, dmx))
        except ValueError:
            continue  # header
    return out


def models_from_layout(show, networks=None):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import xlights_layout
    L = xlights_layout.load(show, networks=networks)
    FACES.update(L['faces'])
    out = [(n, m['start'] - 1, m['channels'], m['channels_per_node'], bool(m.get('dmx')))
           for n, m in sorted(L['models'].items(), key=lambda kv: kv[1]['start'] or 0) if m['start'] and m['channels']]
    missing = [n for n, m in L['models'].items() if not (m['start'] and m['channels'])]
    if missing:
        why = (' The controllers file (xlights_networks.xml) was not found next to the layout, so models that start '
               'on a controller or universe could not be placed; pass --networks.') \
            if L['needs_networks'] and not L['networks_file'] else ''
        LAYOUT_WARNINGS.append(f"{len(missing)} of {len(L['models'])} models could not be placed on channels and are "
                               f"NOT checked ({', '.join(missing[:5])}{' ...' if len(missing) > 5 else ''}).{why}")
    return out


LAYOUT_WARNINGS = []


FACES = set()   # singing-face models: their colours come from the face definition, so they are not palette-checked


# ---------------------------------------------------------------- measuring

LIT = 20          # a channel value above this counts as lit
FADED_MAX = 128   # a lit pixel whose brightest channel is below this reads as faded


def rgb(frames, models=None):
    """Pixels [n_frames, n_pixels, 3]. With a model list, each model's pixels start on its own start
    channel (props often start on channels that are not a multiple of 3 from channel 1, and reading
    the file as triplets from channel 1 then mixes one pixel's blue with the next pixel's red, which
    shows up as false cyan, purple or pink). Single-colour and DMX channels are left out of colour."""
    if not models:
        usable = frames.shape[1] // 3 * 3
        return frames[:, :usable].reshape(frames.shape[0], -1, 3)
    parts = []
    for name, start, count, cpn, *rest in models:
        if cpn not in (3, 4) or start >= frames.shape[1] or name in FACES or (rest and rest[0]):
            continue
        seg = frames[:, start:min(start + count, frames.shape[1])]
        seg = seg[:, :seg.shape[1] // cpn * cpn].reshape(frames.shape[0], -1, cpn)[:, :, :3]
        parts.append(seg)
    return np.concatenate(parts, axis=1) if parts else rgb(frames)


def runs(mask, step_ms):
    """Longest run of True, in seconds, and where it starts."""
    best, best_at, cur = 0, 0, 0
    for i, v in enumerate(mask):
        cur = cur + 1 if v else 0
        if cur > best:
            best, best_at = cur, i - cur + 1
    return best * step_ms / 1000, best_at * step_ms / 1000


def hue_family(px):
    """Classify lit pixels [k,3] into colour families by hue and saturation."""
    f = px.astype(np.float32) / 255
    mx, mn = f.max(1), f.min(1)
    sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
    r, g, bl = f[:, 0], f[:, 1], f[:, 2]
    d = np.maximum(mx - mn, 1e-6)
    h = np.where(mx == r, ((g - bl) / d) % 6, np.where(mx == g, (bl - r) / d + 2, (r - g) / d + 4)) * 60
    fam = np.full(len(px), 'other', dtype=object)
    fam[sat < 0.25] = 'white'
    s = sat >= 0.25
    fam[s & ((h < 15) | (h >= 345))] = 'red'
    fam[s & (h >= 15) & (h < 35)] = 'orange'
    fam[s & (h >= 35) & (h < 65)] = 'gold/yellow'
    fam[s & (h >= 65) & (h < 165)] = 'green'
    fam[s & (h >= 165) & (h < 195)] = 'cyan'
    fam[s & (h >= 195) & (h < 255)] = 'blue'
    fam[s & (h >= 255) & (h < 290)] = 'purple'
    fam[s & (h >= 290) & (h < 345)] = 'pink/magenta'
    # pale pink: low-ish saturation, red-dominant (white over red makes this)
    pale = (sat >= 0.12) & (sat < 0.45) & (r > g + 0.08) & (r > bl + 0.02) & (bl > g)
    fam[pale] = 'pink/magenta'
    return fam


def measure(frames, step_ms, palette, models=None):
    n = frames.shape[0]
    fps = 1000 / step_ms
    px = rgb(frames, models)
    peak = px.max(2)                                  # [n, pixels]
    lit = peak > LIT
    lit_share = lit.mean(1)
    level = frames.mean(1) / 255
    change = np.abs(np.diff(frames.astype(np.int16), axis=0)).mean(1)
    change = np.concatenate([[0], change])

    # whole-display flashes: brightness jumps by >= 0.15 (of full) within 2 frames, then falls back within 0.5 s
    jump = np.zeros(n, bool)
    jump[2:] = (level[2:] - level[:-2]) >= 0.15
    flashes, last = 0, -10 ** 9
    for i in np.flatnonzero(jump):
        if i - last < 0.25 * fps:
            continue
        after = level[i:i + int(0.5 * fps) + 1]
        if after.min() <= level[i] - 0.10:
            flashes += 1
        last = i
    minutes = n * step_ms / 60000

    dark = lit_share < 0.01
    still = change < 0.05
    lit_peaks = peak[lit]
    faded = float(((lit_peaks < FADED_MAX)).mean()) if lit_peaks.size else 0.0

    # colour: sample at most ~400 frames to keep it quick
    idx = np.linspace(0, n - 1, min(n, 400)).astype(int)
    sample = px[idx][lit[idx]]
    fams = hue_family(sample) if len(sample) else np.array([])
    share = {k: round(float((fams == k).mean()), 4) for k in sorted(set(fams))} if len(fams) else {}
    off = {k: v for k, v in share.items() if k not in palette} if palette else {}   # no palette: nothing is off

    dark_s, dark_at = runs(dark[int(fps):max(int(fps) + 1, n - int(fps))], step_ms)
    still_s, still_at = runs(still & ~dark, step_ms)
    return {
        'duration_s': round(n * step_ms / 1000, 2), 'fps': round(fps, 2), 'channels': frames.shape[1],
        'mean_lit_share': round(float(lit_share.mean()), 3),
        'dark_frames_share': round(float(dark.mean()), 4),
        'longest_dark_s': round(dark_s, 2), 'longest_dark_at_s': round(dark_at + 1, 2),
        'longest_still_s': round(still_s, 2), 'longest_still_at_s': round(still_at, 2),
        'moving_frames_share': round(float((change >= 0.05).mean()), 3),
        'whole_display_flashes_per_min': round(flashes / max(minutes, 1e-6), 1),
        'faded_share_of_lit': round(faded, 3),
        'colour_share': share, 'off_palette_share': round(sum(off.values()), 4), 'off_palette': off,
    }


def per_model(frames, step_ms, models, palette=None):
    rows = []
    idx = np.linspace(0, frames.shape[0] - 1, min(frames.shape[0], 400)).astype(int)
    for name, start, count, cpn, *rest in models:
        if rest and rest[0]:
            rows.append({'model': name, 'dmx': True})     # pan/tilt/colour channels: pixel checks don't apply
            continue
        seg = frames[:, start:start + count]
        if seg.size == 0:
            rows.append({'model': name, 'error': 'its channels are past the end of this file: check its channel mapping'})
            continue
        lit = seg.max(1) > LIT
        # moving: at least 1% of the prop's channels change visibly within a quarter second
        # (a chase on a long outline changes only a few pixels per frame, so a per-frame mean would miss it)
        k = max(1, int(round(250 / step_ms)))
        s16 = seg.astype(np.int16)
        ch = (np.abs(s16[k:] - s16[:-k]) > 8).mean(1) if len(seg) > k else np.zeros(0)
        moving_inside = np.concatenate([np.zeros(min(k, len(seg)), bool), ch >= 0.01]) & lit
        # "static lit": lit and unchanged; doors/windows that only switch on show up here
        static_lit = lit & ~moving_inside
        off = 0.0
        if palette and cpn in (3, 4):
            px = seg[idx][:, :seg.shape[1] // cpn * cpn].reshape(len(idx), -1, cpn)[:, :, :3].reshape(-1, 3)
            px = px[px.max(1) > LIT]
            if len(px):
                fam = hue_family(px)
                off = float(np.isin(fam, list(palette), invert=True).mean())
        rows.append({
            'model': name,
            'dark_share': round(float(1 - lit.mean()), 3),
            'lit_share': round(float(lit.mean()), 3),
            'static_when_lit': round(float(static_lit.sum() / max(lit.sum(), 1)), 3),
            'longest_dark_s': round(runs(~lit, step_ms)[0], 1),
            'off_palette_share': round(off, 3),
        })
    return rows


def diff(a, b, models):
    n = min(len(a), len(b))
    if a.shape[1] != b.shape[1]:
        print(f'channel counts differ: {a.shape[1]} vs {b.shape[1]}')
    w = min(a.shape[1], b.shape[1])
    d = a[:n, :w] != b[:n, :w]
    out = {'frames_compared': n, 'channels_changed': int(d.any(0).sum())}
    if models:
        out['models'] = {name: int(d[:, s:s + c].any(1).sum()) for name, s, c, *_ in models if s < w}
    return out


# ---------------------------------------------------------------- report

def flag(r, limits):
    notes = []
    if r['longest_dark_s'] > limits.max_dark:
        notes.append(f"Whole display dark for {r['longest_dark_s']} s at {r['longest_dark_at_s']} s.")
    if r['longest_still_s'] > limits.max_still:
        notes.append(f"Nothing changes for {r['longest_still_s']} s at {r['longest_still_at_s']} s.")
    if r['whole_display_flashes_per_min'] > limits.max_flashes:
        notes.append(f"{r['whole_display_flashes_per_min']} whole-display flashes a minute: reads as a strobe.")
    if r['faded_share_of_lit'] > limits.max_faded:
        notes.append(f"{r['faded_share_of_lit']:.0%} of lit pixels are below half brightness: looks washed out from the street.")
    if r['off_palette_share'] > limits.max_off_palette:
        if r.get('colour_aligned'):
            notes.append(f"Off-palette colour {r['off_palette_share']:.1%}: {r['off_palette']}.")
        else:
            notes.append(f"Off-palette colour {r['off_palette_share']:.1%} read without a model list, so it may be false "
                         f"(pixels split from channel 1). Re-run with --layout SHOW_FOLDER or --models to confirm.")
    for m in r.get('models', []):
        if m['model'] not in FACES and m.get('off_palette_share', 0) > max(limits.max_off_palette, 0.05):
            notes.append(f"{m['model']}: {m['off_palette_share']:.0%} of its lit pixels are off-palette.")
    never = [m['model'] for m in r.get('models', []) if m.get('lit_share') == 0]
    if never:
        notes.append(f"{len(never)} prop(s) never light at all ({', '.join(never[:5])}{' ...' if len(never) > 5 else ''}). "
                     f"Before treating that as a sequencing problem, check each one's channel mapping: compare its "
                     f"start channel in models.csv with xLights (Layout tab, or Export Models and pass --models). "
                     f"Several props that never light usually means the map is wrong, not the sequence.")
    return notes


def palette_families(hexes):
    """The owner's palette as hex colours (preferences.json "palette") -> the colour families above."""
    px = []
    for h in hexes:
        h = h.strip().lstrip('#')
        if len(h) == 6:
            px.append([int(h[i:i + 2], 16) for i in (0, 2, 4)])
    return set(hue_family(np.array(px, np.uint8))) if px else set()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('fseq')
    ap.add_argument('--models', help="CSV: name,start_channel,channel_count[,channels_per_node], or xLights' Export Models CSV")
    ap.add_argument('--layout', help='show folder: read the model list straight from xlights_rgbeffects.xml')
    ap.add_argument('--start', type=float, help='check only from this time (s)')
    ap.add_argument('--end', type=float, help='check only up to this time (s)')
    ap.add_argument('--diff', help='an older FSEQ to compare against')
    ap.add_argument('--networks', help='with --layout: xlights_networks.xml, if it is not in the show folder')
    ap.add_argument('--palette', default='',
                    help='the owner\'s colour families (red, orange, gold/yellow, green, cyan, blue, purple, '
                         'pink/magenta, white), comma-separated. Default: none, so no colour is called off-palette')
    ap.add_argument('--preferences', help='preferences.json: use its "palette" (hex colours) when --palette is not given')
    ap.add_argument('--max-dark', type=float, default=2.0, help='seconds of whole-display darkness allowed')
    ap.add_argument('--max-still', type=float, default=4.0, help='seconds with no change allowed')
    ap.add_argument('--max-flashes', type=float, default=20.0, help='whole-display flashes a minute allowed')
    ap.add_argument('--max-faded', type=float, default=0.25, help='share of lit pixels below half brightness allowed')
    ap.add_argument('--max-off-palette', type=float, default=0.02)
    ap.add_argument('--json', help='write the report here too')
    a = ap.parse_args()

    frames, step = read_fseq(a.fseq)
    f0 = int((a.start or 0) * 1000 / step)
    f1 = int(a.end * 1000 / step) if a.end else frames.shape[0]
    full = frames
    frames = frames[f0:f1]
    palette = {p.strip() for p in a.palette.split(',') if p.strip()}
    if not palette and a.preferences:
        palette = palette_families(json.loads(Path(a.preferences).read_text()).get('palette') or [])
        if palette:
            print(f"palette from {a.preferences}: {', '.join(sorted(palette))}")
    models = read_models(a.models) if a.models else (models_from_layout(a.layout, a.networks) if a.layout else [])
    r = measure(frames, step, palette, models)
    r['colour_aligned'] = bool(models)
    if models:
        r['models'] = per_model(frames, step, models, palette)
    if a.diff:
        old, _ = read_fseq(a.diff)
        r['diff'] = diff(full, old, models)
    r['flags'] = flag(r, a)

    print(f"{Path(a.fseq).name}: {r['duration_s']} s, {r['fps']} fps, {r['channels']} channels")
    for w in LAYOUT_WARNINGS:
        print(f'WARNING: {w}')
    if not palette:
        print('  (no palette given, so colours are reported but none is called off-palette; '
              'pass --palette or --preferences to check the owner\'s colours)')
    for k in ('mean_lit_share', 'moving_frames_share', 'whole_display_flashes_per_min', 'faded_share_of_lit',
              'longest_dark_s', 'longest_still_s', 'off_palette_share'):
        print(f'  {k:32} {r[k]}')
    print('  colours:', ', '.join(f'{k} {v:.0%}' for k, v in sorted(r['colour_share'].items(), key=lambda x: -x[1])))
    if models:
        print('\n  per model                       dark   static-when-lit  longest dark (s)  off-palette')
        for m in r['models']:
            if 'error' in m:
                print(f"  {m['model'][:30]:30}  {m['error']}")
                continue
            if m.get('dmx'):
                print(f"  {m['model'][:30]:30}  DMX fixture: pixel checks skipped")
                continue
            warn = (' <- never lights: check its channel mapping first' if m['lit_share'] == 0 else
                    ' <- mostly dark' if m['dark_share'] > 0.6 else
                    ' <- lit but not moving' if m['static_when_lit'] > 0.6 else '')
            print(f"  {m['model'][:30]:30} {m['dark_share']:5.0%}   {m['static_when_lit']:5.0%}            "
                  f"{m['longest_dark_s']:6}            {m['off_palette_share']:5.0%}{warn}")
    if a.diff:
        print('\n  diff:', json.dumps(r['diff']))
    print('\nFlags:' if r['flags'] else '\nNo flags at the default limits.')
    for f in r['flags']:
        print('  -', f)
    if a.json:
        Path(a.json).write_text(json.dumps(r, indent=1))


if __name__ == '__main__':
    main()
