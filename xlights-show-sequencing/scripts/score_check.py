#!/usr/bin/env python3
"""Does the render answer the music? Compare a phrase score with what the display actually does.

The phrase score (references/phrase-score.md) is the Step 2 score written as data: for each phrase,
its times, the sound, the lead section, its energy, and the changes the music asks for (a lead
handoff, a new look, a new colour, the display filling up or dropping out, a blackout). This script
reads the rendered .fseq and the .xsq and reports each expected change as observed, missing or
unverifiable, with the numbers it measured. It never says the show feels right: a missing change
is a REVIEW note, a place to watch with the audio, not a failure.

    python3 score_check.py template analysis/sections.txt > analysis/phrase-score.json
    python3 score_check.py check analysis/phrase-score.json SHOW.xsq SHOW.fseq --layout <show folder> \
        [--sections sections.json] [--plan plan.json] [--json report.json]

Section names are the owner's (sections.json, the same file show_check.py takes), or any group or
model name in the layout.
"""
import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from fseq_check import read_fseq                       # noqa: E402
import show_check as sc                                 # noqa: E402
import xlights_layout                                   # noqa: E402

SCHEMA_VERSION = 1
KINDS = ('lead_handoff', 'look_change', 'colour_change', 'coverage_rise', 'coverage_drop', 'blackout')
SAMPLE_S = 0.05          # read every 50 ms
WINDOW_S = 1.0           # compare this long before and after a change
DEFAULT_TOL_S = 0.25     # how far from the marked time a change may land
COVERAGE_STEP = 0.10     # a rise or drop is at least this share of the section's pixels
BLACKOUT_MAX = 0.02      # dark: at most this share of pixels lit
ENERGY_ORDER = {'low': 0, 'medium': 1, 'high': 2, 'peak': 3}
ENERGY_GAP_MIN = 0.15    # the loudest level's phrases should light at least this much more of the display than low ones


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:12] if path and Path(path).exists() else None


# ---------------------------------------------------------------- template

def cmd_template(a):
    """A starting score from analyse_audio.py's sections.txt: one phrase per section, a look change at
    each section edge. The AI fills in the sound, lead section, energy and the changes the music asks for."""
    phrases = []
    for i, line in enumerate(Path(a.sections).read_text().splitlines()):
        f = line.split('\t')
        if len(f) < 2:
            continue
        s, e = float(f[0]), float(f[1])
        label = f[2].strip() if len(f) > 2 else f'section {i + 1}'
        phrases.append({'id': f'p{i + 1}', 'start_s': round(s, 3), 'end_s': round(e, 3), 'bars': '',
                        'label': label, 'sound': '', 'lead_section': None, 'support_sections': [],
                        'energy': 'medium',
                        'changes': [] if i == 0 else [{'at_s': round(s, 3), 'kind': 'look_change',
                                                       'section': None, 'tolerance_s': DEFAULT_TOL_S}]})
    print(json.dumps({'schema_version': SCHEMA_VERSION, 'timebase': 'seconds', 'sections_file': None,
                      'bar_track': None, 'phrases': phrases}, indent=1))


# ---------------------------------------------------------------- measuring

class Render:
    def __init__(self, xsq, fseq, show, sections_path=None, networks=None):
        self.L = xlights_layout.load(show, networks=networks)
        self.props = sc.pixel_models(self.L)
        self.owner = {}
        if sections_path:
            try:
                self.owner = json.loads(Path(sections_path).read_text())
            except (OSError, ValueError) as e:
                raise SystemExit(f"{sections_path}: not the owner's display sections ({e.__class__.__name__}). "
                                 f"sections_file is the JSON that names which groups make up each part of the "
                                 f"display (as for show_check --sections), not the song's analysis/sections.txt. "
                                 f"Set it to null if there is none.")
        self.frames, self.step = read_fseq(fseq)
        self.rows = sc.read_rows(xsq)
        self.every = max(1, int(round(SAMPLE_S * 1000 / self.step)))
        self.sample_s = self.every * self.step / 1000      # seconds between samples, whatever the frame rate
        self.cache = {}

    def members(self, name):
        """A section, group or model name -> its placed props, or None if the name is unknown."""
        if name is None:
            return list(self.props)
        if name in self.owner:
            return [n for n in sc.expand(self.L, self.owner[name]) if n in self.props]
        if name in self.L['groups'] or name.split('/', 1)[0] in self.L['models']:
            return [n for n in sc.expand(self.L, [name]) if n in self.props]
        return None

    def series(self, name):
        """Per sample: share of the section's pixels lit, share changing, and the dominant colour."""
        if name in self.cache:
            return self.cache[name]
        props = self.members(name)
        sl = sc.slices(self.L, props or [], self.frames.shape[1])
        lit, moving, colour = [], [], []
        lag = max(1, int(round(100 / self.step)))
        for i in range(0, len(self.frames), self.every):
            px = sc.pixels(self.frames[i], sl).astype(np.int16)
            if not len(px):
                lit.append(0.0), moving.append(0.0), colour.append(None)
                continue
            on = px.max(1) > sc.LIT
            lit.append(float(on.mean()))
            j = max(0, i - lag)
            back = sc.pixels(self.frames[j], sl).astype(np.int16) if j != i else px
            moving.append(float((np.abs(px - back).max(1) > sc.LIT).mean()))
            c, share, frac = sc.dominant(px.astype(np.uint8))
            colour.append(c if c and frac >= 0.05 else None)
        out = (np.array(lit), np.array(moving), colour)
        self.cache[name] = out
        return out

    def window(self, name, a, b):
        lit, mov, col = self.series(name)
        # only samples inside the render: a window before the start or after the end is empty
        i, j = max(0, int(round(a / self.sample_s))), min(len(lit), max(0, int(round(b / self.sample_s))))
        if j <= i and 0 <= a < self.length_s:
            j = i + 1                             # a window shorter than one sample still reads one
        return lit[i:j], mov[i:j], [c for c in col[i:j] if c]

    def activity(self, name, a, b):
        lit, mov, _ = self.window(name, a, b)
        return float((lit * (0.5 + 0.5 * mov)).mean()) if len(lit) else 0.0

    def families(self, name, a, b):
        """Effect families on rows that belong to the section, active at some point in [a, b]."""
        props = set(self.members(name) or [])
        fams = set()
        for row, effs in self.rows.items():
            inside = set(sc.expand(self.L, [row])) & props if props else set()
            if not inside:
                continue
            for eff, s, e in effs:
                f = sc.family(eff)
                if f and s < b and e > a:
                    fams.add(f)
        return fams

    @property
    def length_s(self):
        return len(self.frames) * self.step / 1000


def mode(xs):
    return Counter(xs).most_common(1)[0][0] if xs else None


def judge(R, ch, song_sections):
    kind, at = ch.get('kind'), float(ch.get('at_s', -1))
    tol = float(ch.get('tolerance_s', DEFAULT_TOL_S))
    sec = ch.get('section')
    out = {'kind': kind, 'at_s': at, 'section': sec, 'window_s': [round(at - tol, 3), round(at + tol, 3)]}
    if kind not in KINDS:
        return {**out, 'result': 'unverifiable', 'why': f'unknown kind; use one of {", ".join(KINDS)}'}
    if not 0 <= at <= R.length_s:
        return {**out, 'result': 'unverifiable', 'why': f'{at} s is outside the render ({R.length_s:.1f} s)'}
    if R.members(sec) is None:
        return {**out, 'result': 'unverifiable', 'why': f'"{sec}" is not a section, group or model in this layout'}
    before = (at - tol - WINDOW_S, at - tol)
    after = (at + tol, at + tol + WINDOW_S)
    lb, mb, cb = R.window(sec, *before)
    la, ma, ca = R.window(sec, *after)
    if kind != 'blackout' and (not len(lb) or not len(la)):
        return {**out, 'result': 'unverifiable',
                'why': 'too close to the start or end of the render to compare before with after'}
    ev = {'lit_before': round(float(lb.mean()), 3) if len(lb) else 0,
          'lit_after': round(float(la.mean()), 3) if len(la) else 0}

    if kind == 'blackout':
        lw, _, _ = R.window(sec, at - tol, at + tol)
        if not len(lw):
            return {**out, 'result': 'unverifiable', 'why': 'no rendered frames in the window'}
        low = float(lw.min())
        ev['least_lit_in_window'] = round(low, 3)
        return {**out, 'evidence': ev, 'result': 'observed' if low <= BLACKOUT_MAX else 'missing'}
    if kind in ('coverage_rise', 'coverage_drop'):
        d = ev['lit_after'] - ev['lit_before']
        ev['change'] = round(d, 3)
        ok = d >= COVERAGE_STEP if kind == 'coverage_rise' else d <= -COVERAGE_STEP
        return {**out, 'evidence': ev, 'result': 'observed' if ok else 'missing'}
    if kind == 'colour_change':
        b, a = mode(cb), mode(ca)
        ev.update(colour_before=b, colour_after=a)
        if b is None and a is None:
            return {**out, 'evidence': ev, 'result': 'unverifiable', 'why': 'the section is dark on both sides'}
        return {**out, 'evidence': ev, 'result': 'observed' if b != a else 'missing'}
    if kind == 'look_change':
        fb, fa = R.families(sec, *before), R.families(sec, *after)
        b, a = mode(cb), mode(ca)
        ev.update(looks_before=sorted(fb), looks_after=sorted(fa), colour_before=b, colour_after=a,
                  coverage_change=round(ev['lit_after'] - ev['lit_before'], 3))
        changed = fb != fa or b != a or abs(ev['coverage_change']) >= COVERAGE_STEP
        if not fb and not fa and not len(lb) and not len(la):
            return {**out, 'evidence': ev, 'result': 'unverifiable', 'why': 'no effects or pixels in the section'}
        return {**out, 'evidence': ev, 'result': 'observed' if changed else 'missing'}
    # lead_handoff: the section takes over as the most active one
    frm = ch.get('from_section')
    if frm is not None and R.members(frm) is None:
        return {**out, 'result': 'unverifiable', 'why': f'"{frm}" is not a section, group or model in this layout'}
    mine = set(R.members(sec))
    others = ([s for s in song_sections if s != sec and not (set(R.members(s)) & mine)]
              if frm is None else [frm])
    act_after = {s: round(R.activity(s, *after), 3) for s in [sec] + others}
    act_before = {s: round(R.activity(s, *before), 3) for s in [sec] + others}
    ev.update(activity_before=act_before, activity_after=act_after, from_section=frm)
    leads_after = act_after[sec] >= max([act_after[s] for s in others] or [0]) and act_after[sec] > 0
    if frm is not None:
        ok = leads_after and act_before[frm] >= act_before[sec]
    else:
        ok = leads_after
    return {**out, 'evidence': ev, 'result': 'observed' if ok else 'missing'}


def cmd_check(a):
    score = json.loads(Path(a.score).read_text())
    problems = []
    if score.get('schema_version') != SCHEMA_VERSION:
        problems.append(f'schema_version is {score.get("schema_version")!r}; this script reads {SCHEMA_VERSION}')
    if score.get('timebase', 'seconds') != 'seconds':
        problems.append('timebase must be "seconds" (bar labels are for people)')
    R = Render(a.xsq, a.fseq, a.layout, a.sections or score.get('sections_file'), a.networks)
    phrases = score.get('phrases', [])
    named = sorted({p.get('lead_section') for p in phrases if p.get('lead_section')} |
                   {s for p in phrases for s in p.get('support_sections', [])} |
                   {c.get('section') for p in phrases for c in p.get('changes', []) if c.get('section')} |
                   set(R.owner))
    known = [s for s in named if R.members(s) is not None]
    for s in named:
        if R.members(s) is None:
            problems.append(f'"{s}" is not a section in {a.sections or "sections.json"} or a group or model in the layout')

    results = []
    for p in phrases:
        pid = p.get('id', '?')
        s, e = float(p.get('start_s', 0)), float(p.get('end_s', 0))
        entry = {'phrase': pid, 'start_s': s, 'end_s': e, 'sound': p.get('sound'), 'energy': p.get('energy'),
                 'lead_section': p.get('lead_section'), 'expected': []}
        lead = p.get('lead_section')
        if lead and R.members(lead) is not None and e > s:
            mine = set(R.members(lead))
            # compare the lead only with parts of the display it doesn't share props with
            # (Garage against Left House, not against Whole House, which contains it)
            pool = [x for x in dict.fromkeys(list(p.get('support_sections', [])) + known)
                    if x != lead and R.members(x) is not None and not (set(R.members(x)) & mine)]
            if not pool:
                entry['lead'] = {'result': 'unverifiable',
                                 'why': f'no other section in the score that is separate from "{lead}"'}
            else:
                act = {x: round(R.activity(x, s, e), 3) for x in [lead] + pool}
                top = max(act, key=act.get)
                entry['lead'] = {'result': 'observed' if top == lead else 'missing', 'activity': act,
                                 'most_active': top}
        elif lead:
            entry['lead'] = {'result': 'unverifiable', 'why': f'"{lead}" is not a known section'}
        for ch in p.get('changes', []):
            entry['expected'].append(judge(R, ch, known))
        lit_w = R.window(None, s, e)[0]
        entry['display_lit'] = round(float(np.mean(lit_w)), 3) if len(lit_w) else None
        results.append(entry)

    # Song level: louder phrases should light more of the display. Each look can change on time and
    # the show still never build, if the quiet phrases are as full as the loud ones.
    by_level = {}
    for r in results:
        lv = str(r.get('energy') or '').lower()
        if lv in ENERGY_ORDER and r.get('display_lit') is not None:
            by_level.setdefault(lv, []).append(r['display_lit'])
    ladder = {lv: round(float(np.mean(v)), 3) for lv, v in sorted(by_level.items(), key=lambda kv: ENERGY_ORDER[kv[0]])}
    lows = [ladder[lv] for lv in ladder if ENERGY_ORDER[lv] == 0]
    loud = [ladder[lv] for lv in ladder if ENERGY_ORDER[lv] >= 2]
    if lows and loud:
        gap = round(max(loud) - lows[0], 3)
        energy = {'lit_by_energy': ladder, 'loud_minus_quiet': gap,
                  'result': 'observed' if gap >= ENERGY_GAP_MIN else 'missing'}
    else:
        energy = {'lit_by_energy': ladder, 'result': 'unverifiable',
                  'why': 'the score needs both low and high (or peak) phrases'}

    plan_notes = []
    if a.plan:
        plan = json.loads(Path(a.plan).read_text())
        plan_leads = {x.get('section') for x in plan.get('leads', [])}
        score_leads = {p.get('lead_section') for p in phrases if p.get('lead_section')}
        if not plan_leads:
            plan_notes.append('the plan has no "leads"; write the score\'s lead sections into it (Step 2)')
            score_leads = set()
        for s in sorted(plan_leads - score_leads):
            plan_notes.append(f'the plan names "{s}" as a lead, but no phrase in the score gives it the lead')
        for s in sorted(score_leads - plan_leads):
            plan_notes.append(f'the score gives "{s}" the lead, but the plan\'s "leads" does not name it')

    counts = Counter()
    for r in results:
        if 'lead' in r:
            counts[r['lead']['result']] += 1
        for x in r['expected']:
            counts[x['result']] += 1
    report = {'schema_version': SCHEMA_VERSION, 'hashes': {'score': sha(a.score), 'xsq': sha(a.xsq),
                                                           'fseq': sha(a.fseq)},
              'counts': dict(counts), 'problems': problems, 'plan_notes': plan_notes, 'energy': energy,
              'phrases': results}
    print(f'score check: {counts["observed"]} observed, {counts["missing"]} missing, '
          f'{counts["unverifiable"]} unverifiable (score {report["hashes"]["score"]}, '
          f'render {report["hashes"]["fseq"]})')
    lad = ', '.join(f'{lv} {v:.0%}' for lv, v in energy['lit_by_energy'].items())
    if energy['result'] == 'missing':
        print(f'  REVIEW the whole song: quiet phrases are nearly as full as loud ones (display lit by energy: {lad}; '
              f'loud should be at least {ENERGY_GAP_MIN:.0%} above quiet). The show can\'t build: thin the quiet '
              f'phrases to the lead and one support, and save the whole display for the loudest.')
    elif lad:
        print(f'  display lit by energy: {lad}')
    for x in problems + plan_notes:
        print('  problem:', x)
    for r in results:
        bits = []
        if r.get('lead') and r['lead']['result'] != 'observed':
            ld = r['lead']
            bits.append(f'lead "{r["lead_section"]}" {ld["result"]}'
                        + (f' (most active: {ld.get("most_active")})' if ld.get('most_active') else
                           f' ({ld.get("why")})'))
        for x in r['expected']:
            if x['result'] != 'observed':
                bits.append(f'{x["kind"]} at {x["at_s"]:.2f} s on {x["section"] or "the display"}: {x["result"]}'
                            + (f' ({x["why"]})' if x.get('why') else ''))
        if bits:
            print(f'  REVIEW {r["phrase"]} ({r["start_s"]:.1f}-{r["end_s"]:.1f} s, {r.get("sound") or "no sound named"}):')
            for b in bits:
                print('    ' + b)
    print('Missing changes are places to watch with the audio, not failures. This compares the render with the '
          'score; it does not judge how the show feels.')
    if a.json:
        Path(a.json).write_text(json.dumps(report, indent=1))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    t = sub.add_parser('template', help='a starting score from analyse_audio.py sections.txt')
    t.add_argument('sections')
    c = sub.add_parser('check', help='compare a score with a render')
    c.add_argument('score')
    c.add_argument('xsq')
    c.add_argument('fseq')
    c.add_argument('--layout', required=True, help='the show folder')
    c.add_argument('--sections', help="the owner's sections.json (else the score's sections_file)")
    c.add_argument('--plan', help='the plan, to compare its leads with the score')
    c.add_argument('--networks')
    c.add_argument('--json')
    a = ap.parse_args()
    cmd_template(a) if a.cmd == 'template' else cmd_check(a)


if __name__ == '__main__':
    main()
