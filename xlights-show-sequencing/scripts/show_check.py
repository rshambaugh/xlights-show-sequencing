#!/usr/bin/env python3
"""Does the sequence look like a show, or the same thing over and over? Run it after fseq_check.py and
before the owner sees anything. It fails a sequence that:

  1. keeps one effect family on a prop all song, or lets one family fill the display (Marquee and Single
     Strand are both chases; changing the effect name without changing the look does not count as variety);
  2. paints the whole display one colour most of the time;
  3. shows the same colour on every street section at the same moment, or lets a section hold one
     colour for more than two bars most of the time (viewers expect a change every bar or two);
  4. never lets the owner's street groups (left house, garage, porch...) lead; and, when the plan names
     which sound owns which section (plan "leads"), leaves any of those groups without effects.

    python3 show_check.py SHOW.xsq SHOW.fseq --layout SHOW_FOLDER
    python3 show_check.py SHOW.xsq SHOW.fseq --layout SHOW_FOLDER --plan plan.json
    python3 show_check.py SHOW.xsq SHOW.fseq --layout SHOW_FOLDER --sections sections.json --json report.json
    python3 show_check.py SHOW.xsq SHOW.fseq --layout SHOW_FOLDER --report-anon

sections.json (optional, from the owner's playbook section 3): {"Left": ["Left House", "Porch"], ...}.
Each value lists models and/or groups. Without it the display is split into left, middle and right
thirds by where props sit in the layout, and "street groups" are groups whose props sit in one part
of the display (not ones that span all of it).

Passing this is not the same as a good show. It catches sameness, not feel. The skill still has to
watch the render with the music at normal speed, and must say so when it could not.
Exit code 1 means NOT READY TO SHOW.

--report-anon prints one JSON object and nothing else. It keeps the schema version, the layout
category and counts, the check scores, and the flag kinds. It leaves out file paths, prop and group
names, sequence names, and audio filenames, so the summary can be pasted into a bug report.
"""
import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from fseq_check import read_fseq, hue_family, LIT   # noqa: E402
import xlights_layout                               # noqa: E402

# What a viewer sees, not what the effect is called. Same family = same look from the street.
FAMILIES = {
    'steady wash': ['On', 'Color Wash'],
    'chase along a line': ['Single Strand', 'SingleStrand', 'Marquee', 'Bars', 'Meteors'],
    'sweep or wipe': ['Morph', 'Fill', 'Curtain', 'Wave'],
    'sparkle': ['Twinkle', 'Shimmer', 'Strobe', 'Candle', 'Snow Flakes', 'Snow Storm', 'Snowflakes', 'Snowstorm'],
    'spin': ['Spirals', 'Pinwheel', 'Fan', 'Galaxy', 'Spirograph', 'Garlands', 'Tree'],
    'burst': ['Ripple', 'Shockwave', 'Fireworks', 'Shape', 'Lightning', 'Circles', 'Bars expanding'],
    'texture': ['Plasma', 'Fire', 'Butterfly', 'Kaleidoscope', 'Liquid', 'Life', 'Lines', 'Tendril', 'Warp',
                'Sketch', 'Bars static'],
    'music-driven': ['VU Meter', 'Music', 'Piano', 'Guitar'],
    'picture or text': ['Pictures', 'Video', 'Glediator', 'Shader', 'Text'],
}
FAMILY_OF = {e.lower(): f for f, es in FAMILIES.items() for e in es}
NOT_A_LOOK = {'off', 'faces', 'state', 'duplicate', 'adjust', 'dmx', 'moving head', 'servo'}

# Limits. Each one fails a real AI-built sequence its owner rejected as the same effects over and over
# in one colour, and passes a show the same owner built and liked. Measured numbers for both are in
# references/sequencing-craft.md ("Show check").
ROW_MIN_SECONDS = 60       # rows with less effect time than this are not judged on repetition
ONE_LOOK_ROWS_MAX = 0.10   # at most this share of judged rows may use ONE effect family the whole song
ROW_FAMILY_WARN = 0.75     # a row whose top family holds more than this is listed for the owner to look at
DISPLAY_FAMILY_MAX = 0.50  # one family may hold at most this share of all effect time
ONE_COLOUR_SHARE = 0.80    # a moment is "one colour" when one colour family is this share of lit pixels
ONE_COLOUR_MAX = 0.35      # at most this share of lit moments may be one colour
SECTIONS_SAME_MAX = 0.75   # at most this share of moments may show every street section in the same colour
HOLD_SHARE = 0.60          # a section "holds" a colour while that colour is at least this share of its lit pixels
HOLD_BARS = 2              # a colour held longer than this many bars on a section counts as a long hold
HOLD_LONG_MAX = 0.50       # at most this share of the sections' lit time may sit in long holds
FLAT_SPREAD_MIN = 0.30     # the display's lit share per bar should range at least this much (10th to 90th percentile)
QUIET_BAR = 0.25           # a bar is quiet when under this share of the display's pixels is lit
CLOCKWORK_MAX = 0.40       # at most this share of effects may last exactly one bar
TRAVEL = ('chase along a line', 'sweep or wipe', 'spin')       # looks that slide across a prop
TRAVEL_MAX = 0.60          # travelling looks may hold more than this share of effect time only when they are not fast
CHASE_PACE_MAX = 5.0       # flips a second: how often a light goes off and on in the busiest quarter of the chases
STREET_LEAD_MIN = 0.01     # street groups that (almost) never carry an effect fail: they never lead
STREET_LEAD_LOW = 0.10     # below this, a note asks the owner (street groups are guessed from the layout)
SAMPLE_S = 0.25


def family(name):
    n = (name or '').strip().lower()
    if n in NOT_A_LOOK:
        return None
    return FAMILY_OF.get(n, n)          # an effect not listed above is its own family


def read_rows(xsq):
    """{row name: [(effect, start s, end s)]} for every model or group row (timing tracks skipped)."""
    root = ET.parse(xsq).getroot()
    db = root.find('EffectDB')
    db = [x.text or '' for x in db] if db is not None else []
    rows = defaultdict(list)
    for el in root.find('ElementEffects'):
        if el.get('type') != 'model':
            continue
        for L in el.findall('EffectLayer') + el.findall('SubModelEffectLayer'):
            row = el.get('name') if L.tag == 'EffectLayer' else f"{el.get('name')}/{L.get('name')}"
            for e in L.findall('Effect'):
                rows[row].append((look_name(e, db), int(e.get('startTime')) / 1000, int(e.get('endTime')) / 1000))
    return rows


def look_name(e, db):
    """The effect's name, except where its settings change the look: Bars moving outward from a centre is a
    burst, and Bars set to Custom Horz/Vert (which ignore Cycles) are static stripes, not a chase."""
    name = e.get('name')
    if name == 'Bars':
        ref = e.get('ref')
        s = db[int(ref)] if ref and ref.isdigit() and int(ref) < len(db) else ''
        m = re.search(r'E_CHOICE_Bars_Direction=([^,]*)', s)
        d = (m.group(1) if m else 'up').lower()
        if d.startswith('custom'):
            return 'Bars static'
        if 'expand' in d or 'compress' in d:
            return 'Bars expanding'
    return name


def effect_mix(rows):
    per_row, total = [], Counter()
    for row, effs in rows.items():
        t = Counter()
        for name, a, b in effs:
            f = family(name)
            if f:
                t[f] += max(0.0, b - a)
        total.update(t)
        secs = sum(t.values())
        if secs >= ROW_MIN_SECONDS:
            top, top_s = t.most_common(1)[0]
            per_row.append({'row': row, 'seconds': round(secs, 1), 'top_family': top,
                            'top_share': round(top_s / secs, 3), 'families': len(t), 'effects': len(effs)})
    all_s = sum(total.values()) or 1
    return per_row, {f: round(s / all_s, 3) for f, s in total.most_common()}


def pixel_models(L):
    """Placed RGB props (no groups, no DMX, no singing faces), left to right."""
    out = []
    for n, m in L['models'].items():
        if (m['start'] and m['channels'] and not m['dmx'] and m['channels_per_node'] in (3, 4)
                and n not in L['faces'] and m.get('active', True)):
            out.append(n)
    return sorted(out, key=lambda n: L['models'][n]['x'])


def expand(L, names):
    """Group and model names -> placed model names."""
    out = []
    for n in names:
        if n in L['groups']:
            out += [x.split('/', 1)[0] for x in L['groups'][n]['models']]
        elif n.split('/', 1)[0] in L['models']:
            out.append(n.split('/', 1)[0])
    return list(dict.fromkeys(out))


def default_sections(L, props):
    xs = np.array([L['models'][n]['x'] for n in props])
    lo, hi = np.percentile(xs, 2), np.percentile(xs, 98)
    cut1, cut2 = lo + (hi - lo) / 3, lo + 2 * (hi - lo) / 3
    return {'left third': [n for n in props if L['models'][n]['x'] < cut1],
            'middle third': [n for n in props if cut1 <= L['models'][n]['x'] < cut2],
            'right third': [n for n in props if L['models'][n]['x'] >= cut2]}


def street_groups(L, props, sections_file):
    """Groups that are one part of the street view. From the owner's sections when given. Otherwise, from the
    layout: a group that mixes prop kinds (walls, roof, windows) and does not hold two separate such groups
    (Left House, Garage, Porch, but not Whole House), or a group that is part of one kind (Windows - Top, Back Row arches,
    but not every arch). Singing faces don't count."""
    if sections_file:
        return sorted({n for names in sections_file.values() for n in names if n in L['groups']})
    role = {n: L['models'][n]['role'] for n in props}
    by_role = {}
    for n, r in role.items():
        by_role.setdefault(r, set()).add(n)
    mem = {g: {n for n in expand(L, [g]) if n in role} for g in L['groups']}
    mixed = {g for g, m in mem.items() if len({role[n] for n in m}) >= 2}
    out = []
    for g, m in mem.items():
        if len(m) < 2:
            continue
        kinds = {role[n] for n in m}
        if 'face' in kinds:
            continue
        if g in mixed:
            if len(m) >= 0.8 * len(role):       # most of the display (All Lights): not a part of it
                continue
            parts = [mem[h] for h in mem if h != g and len(mem[h]) >= 2 and mem[h] < m]
            # a whole display is made of separate parts that together cover most of it
            # (Left House + Right House, or Left + Middle + Right): any 2 or 3 of them that don't overlap
            parts = sorted(parts, key=len, reverse=True)[:40]
            whole = any(len(set().union(*c)) >= 0.8 * len(m)
                        for r in (2, 3) for c in combinations(parts, r)
                        if all(not (a & b) for a, b in combinations(c, 2)))
            if not whole:                       # Whole House holds Left House and Right House: not a part
                out.append(g)
        elif m < by_role[next(iter(kinds))]:
            out.append(g)
    return sorted(out)


def slices(L, names, n_channels):
    out = []
    for n in names:
        m = L['models'][n]
        s = m['start'] - 1
        c = min(m['channels'], n_channels - s)
        if c > 0:
            out.append((s, c, m['channels_per_node']))
    return out


def pixels(frame, sl):
    parts = [frame[s:s + c][:c // cpn * cpn].reshape(-1, cpn)[:, :3] for s, c, cpn in sl]
    return np.concatenate(parts) if parts else np.zeros((0, 3), np.uint8)


def dominant(px):
    lit = px[px.max(1) > LIT]
    if len(lit) == 0:
        return None, 0.0, 0.0
    fam = Counter(hue_family(lit).tolist())
    colour, k = fam.most_common(1)[0]
    return colour, k / len(lit), len(lit) / len(px)


def colour_sameness(frames, step, L, props, sections):
    every = max(1, int(round(SAMPLE_S * 1000 / step)))
    all_sl = slices(L, props, frames.shape[1])
    sec_sl = {k: slices(L, v, frames.shape[1]) for k, v in sections.items() if v}
    lit_moments = one = same = both_lit = 0
    states = {k: [] for k in sec_sl}           # each section's colour at each sample, for colour holds
    for i in range(0, len(frames), every):
        f = frames[i]
        doms = {k: dominant(pixels(f, sl)) for k, sl in sec_sl.items()}
        for k, (c, sh, lf) in doms.items():
            states[k].append(None if c is None or lf < 0.05 else (c if sh >= HOLD_SHARE else 'mixed'))
        colour, share, lit_frac = dominant(pixels(f, all_sl))
        if colour is None or lit_frac < 0.02:
            continue
        lit_moments += 1
        one += share >= ONE_COLOUR_SHARE
        lit_secs = [d[0] for d in doms.values() if d[0] and d[2] >= 0.05]
        if len(lit_secs) == len(sec_sl) >= 2:
            both_lit += 1
            same += len(set(lit_secs)) == 1
    return {'moments_lit': lit_moments,
            'one_colour_share': round(one / max(lit_moments, 1), 3),
            'moments_all_sections_lit': both_lit,
            'sections_same_colour_share': round(same / max(both_lit, 1), 3)}, states


def bar_seconds(xsq, given=None):
    """Seconds per bar: --bar-seconds, else the sequence's own Bars timing track, else its Beats track x 4."""
    if given:
        return given, 'given'
    root = ET.parse(xsq).getroot()
    gaps = {}
    for el in root.find('ElementEffects'):
        if el.get('type') != 'timing':
            continue
        t = sorted({int(e.get('startTime')) for Lr in el.findall('EffectLayer') for e in Lr.findall('Effect')})
        g = [b - a for a, b in zip(t, t[1:]) if b > a]
        if len(g) >= 8:
            gaps[(el.get('name') or '').lower()] = float(np.median(g)) / 1000
    for name, s in gaps.items():
        if 'bar' in name or 'measure' in name:
            return s, f'timing track "{name}"'
    for name, s in gaps.items():
        if 'beat' in name:
            return 4 * s, f'timing track "{name}" x 4'
    return 2.0, 'no Bars or Beats timing track, so 2 s is assumed; pass --bar-seconds'


def colour_holds(states, bar_s):
    """How long each section keeps one colour. A colour that comes back after less than half a second of
    something else is still the same hold (a sparkle accent is not a colour change). Only a blip with the
    SAME colour on both sides is folded in: red and blue alternating fast are many changes, not one hold."""
    out = {}
    for k, seq in states.items():
        runs = []                               # [state, samples]
        for s in seq:
            if runs and runs[-1][0] == s:
                runs[-1][1] += 1
            else:
                runs.append([s, 1])
        merged = []
        for i, (s, n) in enumerate(runs):
            nxt, nxt_n = runs[i + 1] if i + 1 < len(runs) else (None, 0)
            if (merged and n * SAMPLE_S < 0.5 and s is not None and merged[-1][0] is not None
                    and merged[-1][0] == nxt and merged[-1][1] * SAMPLE_S >= 0.5 and nxt_n * SAMPLE_S >= 0.5):
                merged[-1][1] += n              # a blip inside one hold: fold it in
            elif merged and merged[-1][0] == s:
                merged[-1][1] += n
            else:
                merged.append([s, n])
        lit = sum(n for s, n in merged if s is not None) * SAMPLE_S
        holds = [n * SAMPLE_S for s, n in merged if s not in (None, 'mixed')]
        long_s = sum(h for h in holds if h > HOLD_BARS * bar_s)
        out[k] = {'lit_s': round(lit, 1), 'held_long_share': round(long_s / max(lit, 1e-6), 3),
                  'longest_hold_bars': round(max(holds, default=0) / bar_s, 1),
                  'median_hold_bars': round(float(np.median(holds)) / bar_s, 2) if holds else 0}
    return out


def bar_coverage(frames, step, L, props, bar_s):
    """Share of the display's pixels lit in each bar (8 samples a bar)."""
    sl = slices(L, props, frames.shape[1])
    per_bar = max(1, int(round(bar_s * 1000 / step)))
    out = []
    for i in range(0, len(frames) - per_bar + 1, per_bar):
        lit = [pixels(frames[j], sl).max(1) > LIT for j in range(i, i + per_bar, max(1, per_bar // 8))]
        out.append(float(np.mean(lit)) if lit and len(lit[0]) else 0.0)
    return out


def dynamics(cov):
    """How much the display's fullness changes over the song: spread of per-bar lit share and quiet bars."""
    if not cov:
        return {'bars': 0, 'lit_median': 0, 'lit_p10': 0, 'lit_p90': 0, 'spread': 0, 'quiet_share': 0}
    c = np.array(cov)
    p10, p90 = np.percentile(c, 10), np.percentile(c, 90)
    return {'bars': len(c), 'lit_median': round(float(np.median(c)), 3), 'lit_p10': round(float(p10), 3),
            'lit_p90': round(float(p90), 3), 'spread': round(float(p90 - p10), 3),
            'quiet_share': round(float(np.mean(c < QUIET_BAR)), 3)}


def clockwork(rows, bar_s):
    """Share of effects (with a look) whose length is one bar, within 10%."""
    lens = [b - a for effs in rows.values() for name, a, b in effs if family(name)]
    if not lens:
        return 0.0
    return round(float(np.mean([abs(x - bar_s) <= 0.1 * bar_s for x in lens])), 3)


def restless(L, rows, frames, step, plan=None):
    """How fast the chases run: over each prop's 4 s windows that are mostly chase, how many times a second its
    moving lights go from off to on; the 75th percentile. (Over every window it can't tell a frantic show from a
    calm one: pines and arches blinking on the beat drown the difference.) Faces are left out."""
    w, rates, chased = int(4000 / step), [], defaultdict(list)
    for r, effs in rows.items():
        spans = [(a, b) for name, a, b in effs if family(name) == TRAVEL[0]]
        for n in expand(L, [r]) if spans else ():
            chased[n] += spans
    for n in display_props(L, plan):
        m = L['models'][n]
        s, c, k = m['start'] - 1, m['channels_per_node'], m['nodes']
        if any(name == 'Faces' for name, _, _ in rows.get(n, [])) or s + k * c > frames.shape[1]:
            continue
        x = frames[:, s:s + k * c].reshape(len(frames), k, c).max(axis=2).astype(np.int16)
        for i in range(0, len(x) - w, w):
            q, t0, t1 = x[i:i + w], i * step / 1000, (i + w) * step / 1000
            if q.max() < 40 or sum(max(0, min(b, t1) - max(a, t0)) for a, b in chased[n]) <= 2:
                continue
            on = q > np.maximum(q.max(axis=0), 40) * 0.5
            flips = (on[1:] & ~on[:-1]).sum(axis=0) / 4
            rates.append(float(np.median(flips[flips > 0])) if flips.any() else 0.0)
    return round(float(np.percentile(rates, 75)), 2) if rates else 0.0


BARELY_LIT = 0.10      # a prop lit for less of the song than this sits dark nearly all song
LEFT_DARK_MAX = 0.10   # more than this share of the display's props left dark: not ready (a tester: "Lots of the
                       # models aren't being used at all")


def display_props(L, plan=None):
    """Installed, switched-on pixel props with at least 3 lights, singing faces included (not DMX, not ones
    the owner lists as not installed in the plan's preferences)."""
    gone = set()
    if plan:
        P = json.loads(Path(plan).read_text())
        if P.get('preferences'):
            pp = Path(plan).parent / P['preferences']
            if pp.exists():
                gone = set(json.loads(pp.read_text()).get('not_installed') or [])
    out = []
    for n, m in L['models'].items():
        if (m['start'] and m['channels'] and not m['dmx'] and m['channels_per_node'] in (3, 4) and m.get('active', True)
                and (m['nodes'] or 0) >= 3 and n not in gone):
            out.append(n)
    return out


def left_dark(L, rows, frames, plan=None):
    """(props no effect reaches, props reached but lit under BARELY_LIT of the song, props reached but never lit)."""
    reached = set(expand(L, [r for r, e in rows.items() if any(family(name) or name for name, _, _ in e)]))
    left_out, barely, unlit = [], [], []
    for n in display_props(L, plan):
        m = L['models'][n]
        s = m['start'] - 1
        c = min(m['channels'], frames.shape[1] - s)
        if c <= 0:
            continue
        lit = float((frames[:, s:s + c].max(axis=1) > 30).mean())
        if n not in reached:
            left_out.append(n)
        elif lit == 0:
            unlit.append(n)
        elif lit < BARELY_LIT:
            barely.append(n)
    return left_out, barely, unlit


def blanked_faces(L, rows, frames, step):
    """[(prop, group, second)] where a group effect lights a singing face all over, hiding its eyes and mouth:
    the prop is lit far beyond its usual share while a group holding it has an effect of its own."""
    out = []
    for n, m in L['models'].items():
        sings = [(a, b) for name, a, b in rows.get(n, []) if name == 'Faces']
        if not sings or not m.get('start') or not m.get('nodes'):
            continue
        s, c = m['start'] - 1, m['nodes'] * m.get('channels_per_node', 3)
        px = frames[:, s:s + c]
        per = m.get('channels_per_node', 3)
        px = px[:, :px.shape[1] // per * per].reshape(len(frames), -1, per)
        if not px.shape[1]:
            continue
        lit = (px.max(axis=2) > 8).mean(axis=1)
        full = lit > max(0.6, float(np.median(lit)) + 0.25)
        for g in L['groups']:
            if g not in rows or n not in expand(L, [g]):
                continue
            for name, a, b in rows[g]:
                i, j = int(a * 1000 / step), max(int(b * 1000 / step), int(a * 1000 / step) + 1)
                if family(name) and any(x < b and y > a for x, y in sings) and full[i:j].any():
                    out.append((n, g, a))
    return out


def check(xsq, fseq, show, plan=None, sections_path=None, networks=None, bar_given=None):
    L = xlights_layout.load(show, networks=networks)
    rows = read_rows(xsq)
    per_row, mix = effect_mix(rows)
    props = pixel_models(L)
    owner_sections = json.loads(Path(sections_path).read_text()) if sections_path else None
    sections = ({k: [n for n in expand(L, v) if n in props] for k, v in owner_sections.items()}
                if owner_sections else default_sections(L, props))
    frames, step = read_fseq(fseq)
    colour, states = colour_sameness(frames, step, L, props, sections)
    bar_s, bar_from = bar_seconds(xsq, bar_given)
    holds = colour_holds(states, bar_s)
    lit_total = sum(h['lit_s'] for h in holds.values()) or 1
    held_long = round(sum(h['held_long_share'] * h['lit_s'] for h in holds.values()) / lit_total, 3)

    streets = street_groups(L, props, owner_sections)
    secs = {r: sum(max(0.0, b - a) for name, a, b in e if family(name)) for r, e in rows.items()}
    song_s = len(frames) * step / 1000
    street_used = {g: round(secs.get(g, 0) / song_s, 3) for g in streets}
    spans = sorted((a, b) for g in streets for name, a, b in rows.get(g, []) if family(name))
    covered, end = 0.0, 0.0
    for a, b in spans:
        if b > end:
            covered += b - max(a, end)
            end = b
    street_share = round(covered / song_s, 3)

    fails, notes = [], []
    one_look = [r for r in per_row if r['families'] == 1]
    leaning = [r for r in per_row if r['top_share'] > ROW_FAMILY_WARN]
    if per_row and len(one_look) / len(per_row) > ONE_LOOK_ROWS_MAX:
        fails.append(f"Same look over and over: {len(one_look)} of {len(per_row)} rows use one effect family for the "
                     f"whole song (" + ', '.join(f"{r['row']}: {r['top_family']}" for r in one_look[:6])
                     + (' ...' if len(one_look) > 6 else '') + '). Changing the effect name inside one family '
                     '(Marquee to Single Strand) is not a change of look.')
    top_f, top_s = next(iter(mix.items()), (None, 0))
    if top_s > DISPLAY_FAMILY_MAX:
        fails.append(f"One family is {top_s:.0%} of all effect time across the display ({top_f}).")
    if colour['one_colour_share'] > ONE_COLOUR_MAX:
        fails.append(f"One colour on the whole display in {colour['one_colour_share']:.0%} of lit moments "
                     f"(limit {ONE_COLOUR_MAX:.0%}). A few colours at a time means a few on the display together; "
                     f"different sections can hold different colours.")
    if held_long > HOLD_LONG_MAX:
        longest = max(holds.items(), key=lambda kv: kv[1]['longest_hold_bars'])
        fails.append(f"Colours sit still: {held_long:.0%} of the time a section is lit, it holds one colour for more "
                     f"than {HOLD_BARS} bars (limit {HOLD_LONG_MAX:.0%}; longest {longest[1]['longest_hold_bars']} bars "
                     f"on the {longest[0]}). Viewers expect a change every bar or two: move colours between sections, "
                     f"answer phrases with a new colour, and keep a long hold for a held note or a big moment.")
    if colour['moments_all_sections_lit'] and colour['sections_same_colour_share'] > SECTIONS_SAME_MAX:
        fails.append(f"Every street section shows the same colour at the same moment in "
                     f"{colour['sections_same_colour_share']:.0%} of moments ({', '.join(sections)}).")
    travel, pace = round(sum(mix.get(f, 0) for f in TRAVEL), 3), restless(L, rows, frames, step, plan)
    if travel > TRAVEL_MAX and pace > CHASE_PACE_MAX:
        fails.append(f"Fast moving lines all song: looks that slide across a prop hold {travel:.0%} of effect time (limit "
                     f"{TRAVEL_MAX:.0%} at this speed) and the busiest chases flip each light {pace:.1f} times a second "
                     f"(limit {CHASE_PACE_MAX:.0f}). Halve the speeds, and give whole sections a look that does not travel: "
                     f"breathing colour, props trading colours on the bar, props lighting one by one, sparkle, rings.")
    dyn = dynamics(bar_coverage(frames, step, L, props, bar_s))
    if dyn['bars'] >= 16 and dyn['spread'] < FLAT_SPREAD_MIN and dyn['quiet_share'] == 0:
        fails.append(f"The display is equally full all song: in most bars {dyn['lit_p10']:.0%} to {dyn['lit_p90']:.0%} "
                     f"of its pixels are lit, and no bar drops under {QUIET_BAR:.0%}. Quiet passages and drops look "
                     f"the same, so the show never builds. Let lulls thin out to one or two props and save the whole "
                     f"display for the biggest moments.")
    tick = clockwork(rows, bar_s)
    if tick > CLOCKWORK_MAX:
        fails.append(f"Effects change on the bar line like clockwork: {tick:.0%} of effects last exactly one bar "
                     f"(limit {CLOCKWORK_MAX:.0%}). Shape effects to the phrase: long looks that build, short hits on "
                     f"the accents, changes where the music changes.")
    unused = [g for g, s in street_used.items() if s == 0]
    if streets and street_share < STREET_LEAD_MIN:
        fails.append(f"The owner's street groups never carry an effect ({street_share:.0%} of the song); they never "
                     f"lead. Unused: {', '.join(unused[:12])}{' ...' if len(unused) > 12 else ''}. If these are not "
                     f"the owner's real sections, ask and pass --sections.")
    elif streets and street_share < STREET_LEAD_LOW:
        notes.append(f"Street groups carry effects for only {street_share:.0%} of the song. Check with the owner that "
                     f"their sections get to lead.")
    if not streets:
        notes.append('No street groups found in the layout. Ask the owner which groups make up each part of the '
                     'display and pass --sections.')
    if plan:
        P = json.loads(Path(plan).read_text())
        leads = P.get('leads')
        if not leads and P.get('instrumental'):
            fails.append('The plan marks the song (or a passage) as instrumental but names no "leads": say which '
                         'sound owns which part of the display (Step 2).')
        elif not leads:
            notes.append('The plan names no "leads" (which sound owns which part of the display). If the song has '
                         'an instrumental passage, set "instrumental": true and name them.')
        else:
            for ld in leads:
                g = ld.get('section') or ld.get('group')
                if g not in L['groups'] and g.split('/', 1)[0] not in L['models']:
                    fails.append(f"The plan says {ld.get('sound', '?')} leads on {g}, but the layout has no group "
                                 f"or prop by that name.")
                elif secs.get(g, 0) == 0 and not any(secs.get(m, 0) for m in expand(L, [g])):
                    fails.append(f"The plan says {ld.get('sound', '?')} leads on {g}, but {g} has no effects.")
    blanked = blanked_faces(L, rows, frames, step)
    if blanked:
        when = sorted({round(t, 1) for _, _, t in blanked})
        fails.append(f"Singing faces blanked: a group effect lights the whole of {', '.join(sorted({n for n, _, _ in blanked}))} "
                     f"{len(when)} time(s) ({', '.join(f'{t:.1f} s' for t in when[:10])}), hiding eyes and mouth. "
                     f"Group(s): {', '.join(sorted({g for _, g, _ in blanked}))}. Put the effect on the group's other props.")
    left_out, barely, unlit = left_dark(L, rows, frames, plan)
    judged = left_out + barely
    n_props = max(1, len(display_props(L, plan)))
    if left_out or barely:
        text = (f"{len(left_out) + len(barely)} of {n_props} props sit dark nearly all song (lit under "
                f"{BARELY_LIT:.0%} of it)"
                + (f"; no effect reaches {len(left_out)}: {', '.join(left_out[:10])}{' ...' if len(left_out) > 10 else ''}"
                   if left_out else '')
                + (f"; barely lit: {', '.join(barely[:10])}{' ...' if len(barely) > 10 else ''}" if barely else '')
                + ". Give every installed prop a part (a singing face can sing backing vocals), or list it as not "
                  "installed in the owner's preferences.")
        (fails if len(judged) / n_props > LEFT_DARK_MAX else notes).append(text)
    if unlit:
        notes.append(f"{len(unlit)} prop(s) have effects but never light in the render ({', '.join(unlit[:8])}): a "
                     f"channel mapping question before a sequencing one (fseq_check.py says more).")
    notes.append('Not checked here: whether it feels like the music. Watch the render in xLights with the audio at '
                 'normal speed. If you could not, say so to the owner; never say the feel was checked.')
    if leaning:
        notes.append(f"{len(leaning)} of {len(per_row)} rows spend over {ROW_FAMILY_WARN:.0%} of their time on one family ("
                     + ', '.join(f"{r['row']} {r['top_share']:.0%} {r['top_family']}" for r in leaning[:5])
                     + "). Fine if the owner's playbook says so; otherwise give them a second look.")
    if 'assumed' in bar_from:
        notes.append(f'Bar length: {bar_from}.')
    return {'bar_seconds': round(bar_s, 3), 'bar_from': bar_from, 'colour_holds': holds,
            'held_long_share': held_long,
            'rows_judged': len(per_row), 'rows_one_look': len(one_look), 'rows_leaning': len(leaning),
            'per_row': per_row,
            'display_family_mix': mix, 'colour': colour, 'sections': {k: len(v) for k, v in sections.items()},
            'street_groups': street_used, 'street_groups_share': street_share,
            'dynamics': dyn, 'one_bar_effects_share': tick, 'travel_share': travel, 'chase_pace': pace,
            'fails': fails, 'notes': notes, 'ready': not fails}


SCHEMA_VERSION = 'show_check.anon.v1'


def layout_category(L):
    """A coarse bucket for the layout. Names are never part of it."""
    models = L['models']
    n = len(models)
    roles = Counter(m['role'] for m in models.values() if m.get('active', True))
    heavy = roles.get('matrix', 0) + roles.get('mega_tree', 0)
    sub_only = any(d['models'] and all('/' in m for m in d['models']) for d in L['groups'].values())
    if n >= 24:
        return 'dense'
    if n and heavy >= 2 and heavy >= n * 0.4:
        return 'matrix_tree'
    if sub_only:
        return 'submodel_groups'
    if L.get('needs_networks') and not L.get('networks_file'):
        return 'unresolved_controllers'
    return 'starter'


def layout_profile(L):
    models, groups = L['models'], L['groups']
    roles = Counter(m['role'] for m in models.values() if m.get('active', True))
    return {
        'category': layout_category(L),
        'models': len(models),
        'active_models': sum(1 for m in models.values() if m.get('active', True)),
        'groups': len(groups),
        'nested_groups': sum(1 for d in groups.values() if any(m in groups for m in d['members'])),
        'submodel_groups': sum(1 for d in groups.values() if d['models'] and all('/' in m for m in d['models'])),
        'faces': len(L.get('faces') or []),
        'controllers': len(L.get('controllers') or {}),
        'networks_known': bool(L.get('networks_file')),
        'unresolved_starts': sum(1 for m in models.values() if not m.get('start')),
        'roles': {k: roles[k] for k in sorted(roles)},
    }


def bar_source(bar_from):
    """Where the bar length came from, without the timing track's own name."""
    text = bar_from or ''
    if text == 'given':
        return 'given'
    if 'x 4' in text:
        return 'beats_x4'
    if 'assumed' in text or text.startswith('no Bars'):
        return 'assumed'
    return 'bars_or_measures'


def fail_kinds(fails):
    kinds = []
    for f in fails:
        if f.startswith('Same look'):
            kinds.append('one_look')
        elif f.startswith('One family'):
            kinds.append('display_family')
        elif f.startswith('One colour'):
            kinds.append('one_colour')
        elif f.startswith('Colours sit still'):
            kinds.append('colour_hold')
        elif f.startswith('Every street section'):
            kinds.append('sections_same')
        elif f.startswith("The owner's street groups"):
            kinds.append('street_never')
        elif f.startswith('The plan marks'):
            kinds.append('instrumental_no_leads')
        elif f.startswith('The plan says') and 'no group' in f:
            kinds.append('lead_missing')
        elif f.startswith('The plan says') and 'no effects' in f:
            kinds.append('lead_empty')
        elif f.startswith('Fast moving lines'):
            kinds.append('fast_lines')
        elif f.startswith('The display is equally full'):
            kinds.append('flat')
        elif f.startswith('Effects change on the bar line'):
            kinds.append('clockwork')
        elif f.startswith('Singing faces blanked'):
            kinds.append('faces_blanked')
        else:
            kinds.append('other')
    return kinds


def note_kinds(notes):
    kinds = []
    for n in notes:
        if n.startswith('Street groups carry'):
            kinds.append('street_low')
        elif n.startswith('No street groups'):
            kinds.append('no_street_groups')
        elif n.startswith('The plan names no'):
            kinds.append('no_leads')
        elif 'spend over' in n:
            kinds.append('rows_leaning')
        elif n.startswith('Bar length'):
            kinds.append('bar_assumed')
        elif n.startswith('Not checked here'):
            kinds.append('feel_unchecked')
        else:
            kinds.append('other')
    return kinds


def _usage_buckets(shares):
    buckets = {'none': 0, 'under_10': 0, 'under_half': 0, 'half_or_more': 0}
    for share in shares:
        if share == 0:
            buckets['none'] += 1
        elif share < 0.10:
            buckets['under_10'] += 1
        elif share < 0.50:
            buckets['under_half'] += 1
        else:
            buckets['half_or_more'] += 1
    return buckets


def _row_buckets(per_row):
    buckets = {'under_half': 0, 'half_to_warn': 0, 'over_warn': 0, 'single_family': 0}
    for row in per_row:
        if row['families'] == 1:
            buckets['single_family'] += 1
        elif row['top_share'] > ROW_FAMILY_WARN:
            buckets['over_warn'] += 1
        elif row['top_share'] >= 0.5:
            buckets['half_to_warn'] += 1
        else:
            buckets['under_half'] += 1
    return buckets


def anonymize(report, layout):
    """Scores, counts, and flag kinds. No paths, names, or audio."""
    holds = list((report.get('colour_holds') or {}).values())
    holds.sort(key=lambda h: (-h['longest_hold_bars'], -h['lit_s'], h['median_hold_bars']))
    hold_sections = [{
        'id': f'section_{i}',
        'lit_s': h['lit_s'],
        'held_long_share': h['held_long_share'],
        'longest_hold_bars': h['longest_hold_bars'],
        'median_hold_bars': h['median_hold_bars'],
    } for i, h in enumerate(holds, 1)]
    mix = report.get('display_family_mix') or {}
    streets = report.get('street_groups') or {}
    colour = report.get('colour') or {}
    profile = layout_profile(layout)
    profile['sections'] = len(report.get('sections') or {})
    profile['street_groups'] = len(streets)
    return {
        'schema_version': SCHEMA_VERSION,
        'ready': bool(report.get('ready')),
        'layout': profile,
        'timing': {'bar_seconds': report.get('bar_seconds'), 'bar_source': bar_source(report.get('bar_from') or '')},
        'scores': {
            'held_long_share': report.get('held_long_share'),
            'one_colour_share': colour.get('one_colour_share'),
            'sections_same_colour_share': colour.get('sections_same_colour_share'),
            'moments_lit': colour.get('moments_lit'),
            'moments_all_sections_lit': colour.get('moments_all_sections_lit'),
            'street_groups_share': report.get('street_groups_share'),
            'rows_judged': report.get('rows_judged'),
            'rows_one_look': report.get('rows_one_look'),
            'rows_leaning': report.get('rows_leaning'),
            'top_family_share': next(iter(mix.values()), 0),
            'family_count': len(mix),
            'lit_spread': (report.get('dynamics') or {}).get('spread'),
            'quiet_bar_share': (report.get('dynamics') or {}).get('quiet_share'),
            'one_bar_effects_share': report.get('one_bar_effects_share'),
        },
        'holds': {
            'section_count': len(hold_sections),
            'longest_hold_bars_max': max((h['longest_hold_bars'] for h in hold_sections), default=0),
            'sections': hold_sections,
        },
        'diversity': {'families': {k: mix[k] for k in sorted(mix)}, 'row_buckets': _row_buckets(report.get('per_row') or [])},
        'coverage': {
            'street_group_count': len(streets),
            'street_groups_used': sum(1 for s in streets.values() if s),
            'street_groups_share': report.get('street_groups_share'),
            'usage_buckets': _usage_buckets(streets.values()),
        },
        'flags': {
            'fail_count': len(report.get('fails') or []),
            'note_count': len(report.get('notes') or []),
            'fails': fail_kinds(report.get('fails') or []),
            'notes': note_kinds(report.get('notes') or []),
        },
        'limits': {
            'one_look_rows_max': ONE_LOOK_ROWS_MAX,
            'row_family_warn': ROW_FAMILY_WARN,
            'display_family_max': DISPLAY_FAMILY_MAX,
            'one_colour_share': ONE_COLOUR_SHARE,
            'one_colour_max': ONE_COLOUR_MAX,
            'sections_same_max': SECTIONS_SAME_MAX,
            'hold_share': HOLD_SHARE,
            'hold_bars': HOLD_BARS,
            'hold_long_max': HOLD_LONG_MAX,
            'street_lead_min': STREET_LEAD_MIN,
            'street_lead_low': STREET_LEAD_LOW,
            'flat_spread_min': FLAT_SPREAD_MIN,
            'quiet_bar': QUIET_BAR,
            'clockwork_max': CLOCKWORK_MAX,
        },
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('xsq')
    ap.add_argument('fseq')
    ap.add_argument('--layout', required=True, help='show folder (xlights_rgbeffects.xml)')
    ap.add_argument('--networks', help='xlights_networks.xml if not in the show folder')
    ap.add_argument('--plan', help='the plan JSON; its "leads" are checked')
    ap.add_argument('--sections', help='JSON {section: [models or groups]} from the owner\'s playbook')
    ap.add_argument('--bar-seconds', type=float, help='seconds per bar, when the sequence has no Bars or Beats track')
    ap.add_argument('--json', help='write the report here too')
    ap.add_argument('--report-anon', action='store_true',
                    help='print an anonymized JSON summary (no names, paths, or audio) instead of the text report')
    a = ap.parse_args()
    r = check(a.xsq, a.fseq, a.layout, a.plan, a.sections, a.networks, a.bar_seconds)
    if a.report_anon:
        layout = xlights_layout.load(a.layout, networks=a.networks)
        text = json.dumps(anonymize(r, layout), indent=2)
        print(text)
        if a.json:
            Path(a.json).write_text(text + '\n')
        sys.exit(1 if r['fails'] else 0)

    print(f"{Path(a.xsq).name}")
    print('  effect families across the display: '
          + ', '.join(f'{f} {s:.0%}' for f, s in list(r['display_family_mix'].items())[:6]))
    print(f"  rows with one effect family all song: {r['rows_one_look']} of {r['rows_judged']}"
          f" (over {ROW_FAMILY_WARN:.0%} one family: {r['rows_leaning']})")
    c = r['colour']
    print(f"  whole display one colour: {c['one_colour_share']:.0%} of {c['moments_lit']} lit moments")
    print(f"  street sections all the same colour: {c['sections_same_colour_share']:.0%} of "
          f"{c['moments_all_sections_lit']} moments with every section lit ({', '.join(r['sections'])})")
    used = sorted(((s, g) for g, s in r['street_groups'].items() if s), reverse=True)
    print(f"  colour held over {HOLD_BARS} bars on a section: {r['held_long_share']:.0%} of lit time (bar "
          f"{r['bar_seconds']} s from {r['bar_from']}); "
          + ', '.join(f"{k}: median {h['median_hold_bars']}, longest {h['longest_hold_bars']} bars"
                      for k, h in r['colour_holds'].items()))
    print(f"  street groups: {len(used)} of {len(r['street_groups'])} used, lit by them {r['street_groups_share']:.0%} of the song"
          + (' (' + ', '.join(f'{g} {s:.0%}' for s, g in used[:6]) + ' of the song)' if used else ''))
    d = r['dynamics']
    print(f"  display lit per bar: median {d['lit_median']:.0%}, most bars {d['lit_p10']:.0%} to {d['lit_p90']:.0%} "
          f"(spread {d['spread']:.0%}, limit {FLAT_SPREAD_MIN:.0%} unless some bars go quiet); quiet bars "
          f"{d['quiet_share']:.0%}; effects exactly one bar long {r['one_bar_effects_share']:.0%} "
          f"(limit {CLOCKWORK_MAX:.0%})")
    print('\nNOT READY TO SHOW:' if r['fails'] else '\nNo sameness found at these limits.')
    for f in r['fails']:
        print('  -', f)
    for n in r['notes']:
        print('  note:', n)
    if a.json:
        Path(a.json).write_text(json.dumps(r, indent=1))
    sys.exit(1 if r['fails'] else 0)


if __name__ == '__main__':
    main()
