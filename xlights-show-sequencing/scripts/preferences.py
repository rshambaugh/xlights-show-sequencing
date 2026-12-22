#!/usr/bin/env python3
"""The owner's preferences, built in a conversation, kept in one file, and used on every build.

    python3 preferences.py sheet SHOW_FOLDER --out preferences.json        # starter file from the owner's own layout
    python3 preferences.py sheet SHOW_FOLDER --out preferences.json --merge   # add props new to the layout, keep answers
    python3 preferences.py walk  preferences.json                          # the interview order, with what is still blank
    python3 preferences.py taste SHOW_FOLDER --target "<prop or group>" [--target ...] [--effects "Bars,Marquee"]
                                 [--seconds 6] [--colors "#FF0000,#00FF00"] --out taste/          # a short sequence to watch and pick from
    python3 preferences.py show  preferences.json [--target "<prop or group>"]   # what applies to one prop, groups included

sheet  reads xlights_rgbeffects.xml and writes preferences.json with one entry per group and per prop,
       left to right, each with its role hint and empty "like", "avoid", "never" and "words" lists.
       The AI fills it in during the interview (references/owner-interview.md), the owner's own words
       going in "words". With --merge, props added to the layout since are added and nothing the
       owner said is touched.
walk   prints the interview order (global taste, palette, sections, then each group and prop left to
       right) and what is still unanswered, so a long interview can stop and resume.
taste  writes an xsq_tool plan (and, with --build, the sequence) that plays each candidate effect on
       each target for a few seconds, one after another, with a timing track naming each one. The
       owner watches it in xLights and says which they like; record the answer in preferences.json.
show   prints everything that applies to one target: its own entry plus every group it sits in and
       every prop inside it, so a "never" on a group is not missed on its members.

xsq_tool.py reads the file when a plan names it ("preferences": "preferences.json"): it takes the
palette as allowed colours and reports any effect the owner avoids or never wants on that prop.
Standard library only (Python 3.8+).
"""
import argparse
import datetime
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import xlights_layout  # noqa: E402

# candidate effects to show for each role in a taste test (owner's own taste replaces these)
TASTE_BY_ROLE = {
    'window_or_door': ['Single Strand', 'Marquee', 'Bars', 'Fill', 'Color Wash'],
    'roofline': ['Single Strand', 'Marquee', 'Wave', 'Bars', 'Twinkle'],
    'wall_or_vertical': ['Single Strand', 'Bars', 'Fill', 'Marquee'],
    'outline': ['Single Strand', 'Marquee', 'Wave', 'Bars'],
    'mega_tree': ['Spirals', 'Pinwheel', 'Bars', 'Galaxy', 'Ripple', 'Shockwave'],
    'tree': ['Spirals', 'Bars', 'Twinkle', 'Shimmer', 'Fill'],
    'arch': ['Single Strand', 'Marquee', 'Wave', 'Fill', 'Bars'],
    'candy_cane': ['Single Strand', 'Bars', 'Twinkle', 'Fill'],
    'star': ['Shockwave', 'Pinwheel', 'Fan', 'Shimmer', 'Ripple'],
    'snowflake': ['Shockwave', 'Pinwheel', 'Ripple', 'Shimmer'],
    'wreath': ['Pinwheel', 'Single Strand', 'Shimmer', 'Fan'],
    'spinner': ['Pinwheel', 'Fan', 'Spirals', 'Single Strand'],
    'matrix': ['Ripple', 'Shockwave', 'Plasma', 'Spirals', 'Galaxy', 'Fire'],
    'other': ['Single Strand', 'Marquee', 'Bars', 'Twinkle', 'Color Wash'],
}
# a sensible variant per effect so each reads in a few seconds
TASTE_PARAMS = {
    'Fill': {'direction': 'Left'},
    'Bars': {'direction': 'left'},
    'Single Strand': {'chases': 2, 'rotations': 3},
    'Marquee': {'band': 3, 'skip': 3, 'speed': 6},
    'Spirals': {'count': 3, 'rotation': 15},
}

GLOBAL_TOPICS = [
    ('taste', 'What makes a show good to you? A favourite moment from a show you love?'),
    ('energy', 'Pace and flashing: how much strobe or fast flashing is too much? How dark is too dark?'),
    ('motion', 'Moving looks or solid looks: which do you want most of the time?'),
    ('variety', 'How much should the looks change through a song?'),
    ('big_moments', 'What should the biggest moment of a song look like? The ending?'),
    ('never', 'Anything you never want to see?'),
    ('faces', 'Singing faces: who are the characters, and how should they act between lines?'),
    ('release', 'How do sequences reach your show (FPP, other player)? What may I touch, and what never?'),
]


def blank_entry(kind, role, members=None):
    e = {'kind': kind, 'role': role, 'like': [], 'avoid': [], 'never': [], 'words': [], 'notes': ''}
    if members:
        e['members'] = members
    return e


def make_sheet(show):
    L = xlights_layout.load(show)
    ms, gs = L['models'], L['groups']
    props = {}
    for g in sorted(gs, key=lambda n: min((ms[m]['x'] for m in gs[n]['models'] if m in ms), default=0)):
        props[g] = blank_entry('group', gs[g].get('role') or 'other', gs[g]['left_to_right'])
    for n in sorted(ms, key=lambda n: ms[n]['x']):
        props[n] = blank_entry('model', ms[n]['role'])
    return {
        'made': datetime.date.today().isoformat(),
        'show_folder': str(Path(show).resolve()),
        'palette': [], 'never_colors': [],
        'min_moving_pixels': None,   # smallest moving chase or band the owner accepts (e.g. 5); checked on every plan
        'global': {k: {'question': q, 'words': [], 'summary': ''} for k, q in GLOBAL_TOPICS},
        'sections': {},          # "left": ["<group>", "<edge prop>"], named the way the owner says them
        'counts_as': {},         # e.g. {"window_or_door": ["<garage door prop>"]}: props the owner groups by feel
        'not_installed': [],     # props in the layout that are not up this year: never sequence them
        # "colours": the face's own colours in Faces palette order (mouth, eyes, outline, outline 2); a face
        # given the song's colours is repainted. "face_definition": the version of the face they sing
        # with; "outline_state": the state lit as its outline. Fill from xsq_tool.py face-colours or ask.
        'faces': {n: {'character': '', 'voice': '', 'at_rest': '', 'colours': [], 'face_definition': '',
                      'outline_state': '', 'words': []} for n in L['faces']},
        'props': props,
    }


def cmd_sheet(a):
    out = Path(a.out)
    fresh = make_sheet(a.show)
    if out.exists() and not a.merge:
        sys.exit(f'{out} exists: use --merge to add new props and keep every answer, or pick another name')
    if out.exists():
        cur = json.loads(out.read_text())
        added = [n for n in fresh['props'] if n not in cur.get('props', {})]
        gone = [n for n in cur.get('props', {}) if n not in fresh['props']]
        for n in added:
            cur.setdefault('props', {})[n] = fresh['props'][n]
        for n in fresh['faces']:
            cur.setdefault('faces', {}).setdefault(n, fresh['faces'][n])
        for k, v in fresh['global'].items():
            cur.setdefault('global', {}).setdefault(k, v)
        bak = out.with_name(out.name + '.bak-' + __import__('time').strftime('%Y%m%d-%H%M%S'))
        bak.write_text(out.read_text())         # the owner's answers: keep a copy before every rewrite
        out.write_text(json.dumps(cur, indent=1))
        print(f'merged: {len(added)} new props added' + (f' ({", ".join(added[:8])})' if added else ''))
        if gone:
            print(f'in the file but no longer in the layout (left as is; ask the owner): {", ".join(gone[:10])}')
        return
    out.write_text(json.dumps(fresh, indent=1))
    p = fresh['props']
    print(f'wrote {out}: {sum(e["kind"] == "group" for e in p.values())} groups, '
          f'{sum(e["kind"] == "model" for e in p.values())} props, {len(fresh["faces"])} faces')
    print(f'next: python3 {Path(__file__).name} walk {out}')


def answered(e):
    return bool(e.get('like') or e.get('avoid') or e.get('never') or e.get('words') or e.get('notes'))


def cmd_walk(a):
    P = json.loads(Path(a.prefs).read_text())
    todo = []
    print('Interview order (one topic at a time; quote the owner in "words"):\n')
    print('1. Overall taste')
    for k, v in P['global'].items():
        mark = 'x' if (v.get('words') or v.get('summary')) else ' '
        print(f'   [{mark}] {k}: {v["question"]}')
        if mark == ' ':
            todo.append(k)
    print(f'2. Palette: {", ".join(P["palette"]) or "(not set)"}; never: {", ".join(P["never_colors"]) or "(none)"}')
    if not P['palette']:
        todo.append('palette')
    print(f'3. Sections as seen from the street: {", ".join(P["sections"]) or "(not set)"}')
    if not P['sections']:
        todo.append('sections')
    if P.get('not_installed'):
        print(f'   not installed: {", ".join(P["not_installed"])}')
    print('4. Groups, then props, left to right (likes, avoid, never, in their words):')
    by_role = {}
    for n, e in P['props'].items():
        if n in P.get('not_installed', []):
            continue
        by_role.setdefault((e['kind'], e['role']), []).append(n)
    for (kind, role), names in sorted(by_role.items(), key=lambda kv: (kv[0][0] != 'group', kv[0][1])):
        done = [n for n in names if answered(P['props'][n])]
        print(f'   {kind:5} {role:16} {len(done)}/{len(names)} answered  '
              + ', '.join(names[:6]) + (' ...' if len(names) > 6 else ''))
        todo += [n for n in names if n not in done and kind == 'group']
    if P.get('faces'):
        print('5. Faces: ' + ', '.join(f'{n} ({"set" if f.get("character") else "blank"})' for n, f in P['faces'].items()))
        no_colours = [n for n, f in P['faces'].items() if not f.get('colours')]
        if no_colours:
            print('   own colours not on record (mouth, eyes, outline, outline 2), so a build would paint them in the '
                  'song\'s colours: ' + ', '.join(no_colours))
            print('   read them from the owner\'s sequences: xsq_tool.py face-colours <their .xsq> --into <this file>; '
                  'or ask (a face whose definition sets its own colours needs nothing)')
        no_version = [n for n, f in P['faces'].items() if not f.get('face_definition')]
        if no_version:
            print('   face version not on record, so a build uses the first one in the layout: '
                  + ', '.join(no_version) + ' (the same face-colours command reads it; a prop with one version '
                  'needs nothing)')
    print(f'\nStill open: {", ".join(todo[:15]) or "nothing"}{" ..." if len(todo) > 15 else ""}')
    print('Props usually follow their group: ask about a single prop only when the owner says it is different.')


def applies(P, target, layout=None):
    """Entries that bear on one target: itself, every group containing it, every member inside it."""
    props = P.get('props', {})
    out = []
    if target in props:
        out.append((target, props[target]))
    for n, e in props.items():
        if e.get('kind') == 'group' and target in e.get('members', []) and n != target:
            out.append((n, e))
    for m in props.get(target, {}).get('members', []):
        if m in props:
            out.append((m, props[m]))
    return out


def cmd_show(a):
    P = json.loads(Path(a.prefs).read_text())
    if not a.target:
        print(f'palette: {", ".join(P.get("palette", [])) or "(not set)"}   never colours: {", ".join(P.get("never_colors", [])) or "-"}')
        for k, v in P.get('global', {}).items():
            if v.get('words') or v.get('summary'):
                print(f'{k}: {v.get("summary", "")}  ' + ' '.join(f'"{w}"' for w in v.get('words', [])))
        for s, members in P.get('sections', {}).items():
            print(f'section {s}: {", ".join(members)}')
        for n, e in P.get('props', {}).items():
            if answered(e):
                print(f'{n}: like {e["like"]} avoid {e["avoid"]} never {e["never"]} {e.get("notes", "")}'
                      + (f' ({len(e["ratings"])} sampler ratings)' if e.get('ratings') else ''))
        if P.get('never_effects'):
            print(f'never anywhere: {", ".join(P["never_effects"])}')
        return
    hits = [(n, e) for n, e in applies(P, a.target) if n == a.target or answered(e)]
    if a.target in P.get('not_installed', []):
        print(f'{a.target} is marked NOT INSTALLED: do not sequence it')
    for n, e in hits:
        tag = 'itself' if n == a.target else ('group it is in' if a.target in e.get('members', []) else 'member')
        print(f'{n} ({tag}): like {e["like"]}  avoid {e["avoid"]}  never {e["never"]}'
              + (f'  notes: {e["notes"]}' if e.get('notes') else '')
              + ''.join(f'\n    "{w}"' for w in e.get('words', [])))
        for r in e.get('ratings', []):
            sets = ', '.join(f'{k.split("_", 2)[-1]}={v}' for k, v in r.get('settings', {}).items()) or 'xLights defaults'
            print(f'    rated {r.get("effect")} ({sets}): {", ".join(r.get("rating", [])) or "-"}'
                  + (f' - "{r["words"]}"' if r.get('words') else ''))
    if P.get('never_effects'):
        print(f'never anywhere: {", ".join(P["never_effects"])}')


def cmd_taste(a):
    L = xlights_layout.load(a.show)
    ms, gs = L['models'], L['groups']
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    colors = [c.strip().upper() for c in a.colors.split(',')]
    t, effects, labels = 1.0, [], []
    for tgt in a.target:
        if tgt not in ms and tgt not in gs:
            sys.exit(f'"{tgt}" is not a model or group in this layout')
        role = (ms.get(tgt) or gs.get(tgt))['role'] if (ms.get(tgt) or gs.get(tgt)).get('role') else 'other'
        cands = [x.strip() for x in a.effects.split(',')] if a.effects else TASTE_BY_ROLE.get(role, TASTE_BY_ROLE['other'])
        for eff in cands:
            name, _, rest = eff.partition(':')
            params = dict(TASTE_PARAMS.get(name, {}))
            for kv in filter(None, rest.split(';')):
                k, _, v = kv.partition('=')
                params[k.strip()] = v.strip()
            e = {'target': tgt, 'start': round(t, 3), 'end': round(t + a.seconds, 3), 'effect': name,
                 'colors': colors, 'params': params}
            effects.append(e)
            labels.append((t, t + a.seconds, f'{len(labels) + 1}. {tgt}: {eff}'))
            t += a.seconds + a.gap
    stem = a.name or ('Taste test - ' + ', '.join(a.target))[:80]
    (out / 'taste-labels.txt').write_text(''.join(f'{s:.3f}\t{e:.3f}\t{lab}\n' for s, e, lab in labels))
    plan = {'show_folder': str(Path(a.show).resolve()), 'out': f'{stem}.xsq', 'duration': round(t + 1, 3),
            'timing': [{'name': 'Taste test', 'file': 'taste-labels.txt'}], 'effects': effects,
            'comment': 'Taste test: watch each numbered look and tell your AI which you like, avoid or never want.'}
    (out / 'taste-plan.json').write_text(json.dumps(plan, indent=1))
    print(f'wrote {out / "taste-plan.json"}: {len(labels)} looks, {t + 1:.0f} s')
    for s, e, lab in labels:
        print(f'  {s:6.1f}  {lab}')
    if a.build:
        r = subprocess.run([sys.executable, str(Path(__file__).with_name('xsq_tool.py')), 'build',
                            str(out / 'taste-plan.json')], text=True)
        sys.exit(r.returncode)
    print(f'build it: python3 {Path(__file__).with_name("xsq_tool.py")} build "{out / "taste-plan.json"}"')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    s = sub.add_parser('sheet')
    s.add_argument('show')
    s.add_argument('--out', default='preferences.json')
    s.add_argument('--merge', action='store_true')
    w = sub.add_parser('walk')
    w.add_argument('prefs')
    sh = sub.add_parser('show')
    sh.add_argument('prefs')
    sh.add_argument('--target')
    t = sub.add_parser('taste')
    t.add_argument('show')
    t.add_argument('--target', action='append', required=True)
    t.add_argument('--effects', help='comma list; params after a colon, e.g. "Bars:direction=right;bars=3"')
    t.add_argument('--seconds', type=float, default=6.0)
    t.add_argument('--gap', type=float, default=1.0, help='dark seconds between looks')
    t.add_argument('--colors', default='#FF0000,#00FF00,#FFFFFF')
    t.add_argument('--name', help='sequence name (default "Taste test - <targets>")')
    t.add_argument('--out', required=True, help='folder for the plan, labels and sequence')
    t.add_argument('--build', action='store_true', help='also write the sequence with xsq_tool.py')
    a = ap.parse_args()
    {'sheet': cmd_sheet, 'walk': cmd_walk, 'show': cmd_show, 'taste': cmd_taste}[a.cmd](a)


if __name__ == '__main__':
    main()
