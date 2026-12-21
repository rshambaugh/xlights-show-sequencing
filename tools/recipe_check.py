#!/usr/bin/env python3
"""Prove the effect recipes in references/effect-settings.json in a real xLights render.

Makes a small made-up show (mega tree, matrix, roofline, arches, window, mini trees, candy cane,
star, icicles and their groups) with a test song (a steady beat plus chords), puts every recipe on
the prop its "prop" names, renders it with xLights' no-window render, and reads each recipe's
stretch of the .fseq: does the prop light, and does the picture change?

    python3 tools/recipe_check.py --work "<a folder xLights can read>" [--effect Bars] [--json out.json]

On a Mac, xLights only reads folders the owner has opened in it, so --work must sit inside one
(for example "<show folder>/.ai-draft/recipe-check"). Needs numpy and zstandard
(pip install -r xlights-show-sequencing/scripts/requirements.txt) and xLights 2024 or later.

Results per recipe:
  lit      the prop lit and the picture changed
  steady   the prop lit but never changed (fine for a still look; a problem for a moving one)
  dark     nothing lit on the prop: the recipe is broken, or needs something this show lacks
  skipped  needs a prop or file this made-up show does not have (a face, DMX, a picture...)
Exit code 1 when any recipe is dark.
"""
import argparse
import json
import math
import re
import struct
import subprocess
import sys
import time
import wave
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = REPO / 'xlights-show-sequencing' / 'scripts'
sys.path.insert(0, str(SCRIPTS))
import xsq_tool      # noqa: E402
import sampler       # noqa: E402  (xlights_binary)

SECONDS, GAP, BPM = 3.0, 0.5, 120
COLORS = ['#FF0000', '#00FF00', '#FFFFFF']
LIT = 24             # a channel above this counts as lit

# name, DisplayAs, attributes. Written the way xLights 2026 saves them, with the old parm names too.
MODELS = [
    ('Mega Tree', 'Tree', {'NumStrings': 16, 'NodesPerString': 50, 'StrandsPerString': 1,
                           'TreeDegrees': '360.000000', 'TreeType': 0, 'parm1': 16, 'parm2': 50, 'parm3': 1}),
    ('Matrix', 'Vert Matrix', {'parm1': 32, 'parm2': 16, 'parm3': 1,
                               'NumStrings': 32, 'NodesPerString': 16, 'StrandsPerString': 1}),
    ('Roofline', 'Single Line', {'NumStrings': 1, 'NodesPerString': 100, 'parm1': 1, 'parm2': 100}),
    ('Icicles', 'Single Line', {'NumStrings': 1, 'NodesPerString': 60, 'parm1': 1, 'parm2': 60}),
    ('Window', 'Window Frame', {'TopNodes': 10, 'SideNodes': 8, 'BottomNodes': 10,
                                'parm1': 10, 'parm2': 8, 'parm3': 10}),
    ('Candy Cane', 'Candy Canes', {'NumCanes': 1, 'NodesPerCane': 20, 'parm1': 1, 'parm2': 20}),
    ('Star', 'Star', {'NumStrings': 1, 'NodesPerString': 50, 'StarPoints': 5, 'LayerSizes': 50,
                      'parm1': 1, 'parm2': 50, 'parm3': 5}),
] + [(f'Arch {i}', 'Arches', {'NumArches': 1, 'NodesPerArch': 25, 'Arc': 180, 'parm1': 1, 'parm2': 25})
     for i in range(1, 5)] + \
    [(f'Mini Tree {i}', 'Tree', {'NumStrings': 1, 'NodesPerString': 40, 'StrandsPerString': 4,
                                 'TreeDegrees': '180.000000', 'TreeType': 0, 'parm1': 1, 'parm2': 40, 'parm3': 4})
     for i in range(1, 5)]
GROUPS = {'Arches': [f'Arch {i}' for i in range(1, 5)],
          'Mini Trees': [f'Mini Tree {i}' for i in range(1, 5)],
          'Windows': ['Window'],
          'Whole House': [m[0] for m in MODELS]}

# what a recipe's "prop" words mean in this show; first match in the text wins
PROP_WORDS = [
    ('fixture', None, "an owner's own DMX fixture"), ('dmx', None, 'a DMX fixture'),
    ('moving head', None, 'a moving head'), ('servo', None, 'a servo'),
    ('singing-face', None, 'a singing face'), ('named states', None, 'a prop with named states'),
    ('digit', None, 'a digit prop'),
    ('whole house', 'Whole House', ''), ('whole-house', 'Whole House', ''), ('every prop', 'Whole House', ''),
    ('house group', 'Whole House', ''), ('house outline', 'Roofline', ''),
    ('matrix', 'Matrix', ''), ('flat tree', 'Matrix', ''), ('mega tree', 'Mega Tree', ''),
    ('tall pole', 'Mega Tree', ''), ('roofline', 'Roofline', ''), ('window', 'Window', ''),
    ('arch', 'Arches', ''), ('mini tree', 'Mini Trees', ''), ('small props', 'Mini Trees', ''),
    ('icicle', 'Icicles', ''), ('spinner', 'Star', ''), ('star', 'Star', ''),
    ('candy cane', 'Candy Cane', ''), ('single string', 'Roofline', ''), ('candle', 'Window', ''),
]
NEEDS_FILE = {'Pictures': 'a picture file', 'Video': 'a video file', 'Shader': 'a shader file',
              'Glediator': 'a Glediator file', 'Sketch': "a sketch drawn in xLights' sketch editor"}
# effects that change the layers below them: the check puts a moving look underneath, with Canvas on
MODIFIERS = {'Adjust', 'Warp', 'Kaleidoscope'}
UNDERLAY = {'effect': 'Bars', 'params': {'E_CHOICE_Bars_Direction': 'Left', 'E_TEXTCTRL_Bars_Cycles': 2,
                                         'E_SLIDER_Bars_BarCount': 2}}
EXPECTED_DARK = {'Off'}
# the made-up show's timing tracks, for recipes that name "<the owner's ... track>"
MELODY = ['C4', 'E4', 'G4', 'A4']          # inside every Piano recipe's key range
BASS = ['C2', 'A1', 'F1', 'G1']            # a bar each, under fret 12 on a bass


def fill_placeholders(effect, settings, copy_from):
    """Recipe values like "<name of the beat timing track>" -> this show's own track or prop, or a reason."""
    out = {}
    for k, v in settings.items():
        m = re.search(r'<[^<>]+>', v) if isinstance(v, str) else None
        if m:
            low = m.group().lower()
            if 'lyric' in low or 'word' in low:
                # Text reads only a real lyric track (phrase and word layers); plans write one-layer tracks
                return None, "needs a lyric track made by xLights' lyric import"
            elif 'bass' in low:
                v = v.replace(m.group(), 'Bass Notes')
            elif 'note' in low or 'chord' in low or 'melody' in low:
                v = v.replace(m.group(), 'Notes')
            elif 'beat' in low or 'timing' in low:
                v = v.replace(m.group(), 'Beats')
            elif ('prop' in low or 'model' in low) and copy_from:
                v = v.replace(m.group(), copy_from)
            else:
                return None, f'needs {m.group()}'
        out[k] = v
    return out, ''


def target_for(effect, recipe):
    if effect in NEEDS_FILE:
        return None, f'needs {NEEDS_FILE[effect]}'
    text = (recipe.get('prop') or '').lower()
    hits = [(text.find(w), t, why) for w, t, why in PROP_WORDS if w in text]
    if not hits:
        return 'Matrix', ''
    _, t, why = min(hits)
    return (t, '') if t else (None, f'needs {why}')


def xlights_version():
    """The installed xLights' version, so the made-up layout looks saved by it (as an owner's would be)."""
    exe = sampler.xlights_binary()
    plist = Path(exe).parent.parent / 'Info.plist' if exe else None
    if plist and plist.exists():
        m = re.search(r'CFBundleShortVersionString</key>\s*<string>([^<]+)<', plist.read_text(errors='ignore'))
        if m:
            return m.group(1)
    return '2025.04'


def write_show(work):
    work.mkdir(parents=True, exist_ok=True)
    rows, start = [], 1
    for name, kind, attrs in MODELS:
        L = {'DisplayAs': kind, 'StringType': 'RGB Nodes', 'StartChannel': start, 'LayoutGroup': 'Default',
             'Dir': 'L', 'StartSide': 'B', 'Antialias': 1, 'PixelSize': 2, 'Transparency': 0,
             'SourceVersion': xlights_version(),
             'WorldPosX': 0, 'WorldPosY': 0, 'WorldPosZ': 0, 'ScaleX': 1, 'ScaleY': 1, 'ScaleZ': 1, **attrs}
        rows.append('    <model name="%s" %s/>' % (name, ' '.join(f'{k}="{v}"' for k, v in L.items())))
        start += 3 * pixels_of(kind, attrs)
    groups = ['    <modelGroup name="%s" DisplayAs="ModelGroup" layout="minimalGrid" GridSize="400" '
              'LayoutGroup="Default" models="%s"/>' % (g, ','.join(ms)) for g, ms in GROUPS.items()]
    (work / 'xlights_rgbeffects.xml').write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<xrgb>\n  <models>\n' + '\n'.join(rows) +
        '\n  </models>\n  <modelGroups>\n' + '\n'.join(groups) + '\n  </modelGroups>\n</xrgb>\n')
    (work / 'xlights_networks.xml').write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<Networks>\n'
        '  <Controller Id="1" Name="Recipe check - No Output" Type="Null" ActiveState="Active" AutoSize="0">\n'
        f'    <network Id="64001" NetworkType="NULL" MaxChannels="{start + 512}" Enabled="Yes"/>\n'
        '  </Controller>\n</Networks>\n')


def pixels_of(kind, a):
    if kind == 'Window Frame':
        return a['TopNodes'] + 2 * a['SideNodes'] + a['BottomNodes']
    if kind == 'Candy Canes':
        return a['NumCanes'] * a['NodesPerCane']
    if kind == 'Arches':
        return a['NumArches'] * a['NodesPerArch']
    return a.get('NumStrings', a['parm1']) * a.get('NodesPerString', a['parm2'])


def write_song(path, seconds):
    """A steady kick on every beat and a chord change every bar: enough for VU Meter, Music and Piano."""
    rate, n = 22050, int(seconds * 22050)
    beat = 60 / BPM
    chords = [(261.6, 329.6, 392.0), (220.0, 261.6, 329.6), (174.6, 220.0, 261.6), (196.0, 246.9, 293.7)]
    out = bytearray()
    for i in range(n):
        t = i / rate
        tb = t % beat
        kick = math.sin(2 * math.pi * 60 * tb) * math.exp(-tb * 18) * 0.6
        c = chords[int(t / (beat * 4)) % len(chords)]
        pad = sum(math.sin(2 * math.pi * f * t) for f in c) * 0.08
        out += struct.pack('<h', int(max(-1, min(1, kick + pad)) * 32000))
    with wave.open(str(path), 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(bytes(out))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--work', required=True, help='a folder xLights can read; the made-up show is written here')
    ap.add_argument('--effect', action='append', help='only these effects (repeatable)')
    ap.add_argument('--json', help='write the results here')
    a = ap.parse_args()
    work = Path(a.work).resolve()
    marker = work / '.recipe-check'
    # never write over a real show: only a new or empty folder, or one this script made before
    if work.exists() and any(work.iterdir()) and not marker.exists():
        sys.exit(f'{work} already has files and was not made by recipe_check.py. Give a new or empty folder '
                 f'(it writes its own made-up layout and controllers there).')
    work.mkdir(parents=True, exist_ok=True)
    marker.write_text('made by tools/recipe_check.py; safe to delete\n')
    write_show(work)

    notes = xsq_tool.effect_notes()
    cases, effects, labels, t = [], [], [], 1.0
    for eff in sorted(notes):
        if a.effect and eff not in a.effect:
            continue
        for i, r in enumerate(notes[eff]['recipes']):
            tgt, why = target_for(eff, r)
            case = {'effect': eff, 'recipe': i + 1, 'moment': r.get('moment'), 'prop': r.get('prop'),
                    'target': tgt}
            if not tgt:
                case.update(result='skipped', why=why)
                cases.append(case)
                continue
            if eff == 'Duplicate':                    # copies another prop: give it one to copy
                tgt, src = 'Arch 2', 'Arch 1'          # two props of the same size
                case['target'] = tgt
            else:
                src = None
            params, why = fill_placeholders(eff, r['settings'], src)
            if params is None:
                case.update(result='skipped', why=why)
                cases.append(case)
                continue
            case.update(start=round(t, 3), end=round(t + SECONDS, 3))
            if eff in MODIFIERS:
                effects.append({'target': tgt, 'effect': UNDERLAY['effect'], 'start': case['start'],
                                'end': case['end'], 'colors': COLORS, 'params': UNDERLAY['params'], 'priority': 0})
                params = {**params, 'T_CHECKBOX_Canvas': 1}
            if src:
                effects.append({'target': src, 'effect': UNDERLAY['effect'], 'start': case['start'],
                                'end': case['end'], 'colors': COLORS, 'params': UNDERLAY['params']})
            effects.append({'target': tgt, 'effect': eff, 'start': case['start'], 'end': case['end'],
                            'colors': COLORS, 'params': params, **({'priority': 1} if eff in MODIFIERS else {})})
            labels.append(f'{t:.3f}\t{t + SECONDS:.3f}\t{eff} {i + 1}\n')
            cases.append(case)
            t += SECONDS + GAP
    duration = round(t + 0.5, 3)
    write_song(work / 'recipe-song.wav', duration)
    (work / 'labels.txt').write_text(''.join(labels))
    beat = 60 / BPM
    nb = int(duration / beat)
    (work / 'beats.txt').write_text(''.join(f'{i * beat:.3f}\t{(i + 1) * beat:.3f}\t{i % 4 + 1}\n' for i in range(nb)))
    (work / 'notes.txt').write_text(''.join(f'{i * beat:.3f}\t{(i + 1) * beat:.3f}\t{MELODY[i % 4]}\n'
                                            for i in range(nb)))
    (work / 'bass.txt').write_text(''.join(f'{i * beat:.3f}\t{(i + 1) * beat:.3f}\t{BASS[(i // 4) % 4]}\n'
                                           for i in range(nb)))
    plan = {'show_folder': str(work), 'out': 'recipes.xsq', 'duration': duration, 'media': 'recipe-song.wav',
            'timing': [{'name': 'Recipes', 'file': 'labels.txt'}, {'name': 'Beats', 'file': 'beats.txt'},
                       {'name': 'Notes', 'file': 'notes.txt'}, {'name': 'Bass Notes', 'file': 'bass.txt'}],
            'effects': effects,
            'comment': 'Recipe check (tools/recipe_check.py). Not a show sequence.'}
    (work / 'plan.json').write_text(json.dumps(plan, indent=1))
    xsq, fseq = work / 'recipes.xsq', work / 'recipes.fseq'
    for f in (xsq, fseq):
        if f.exists():
            f.unlink()
    r = subprocess.run([sys.executable, str(SCRIPTS / 'xsq_tool.py'), 'build', str(work / 'plan.json')],
                       capture_output=True, text=True)
    if r.returncode or not xsq.exists():
        sys.exit('could not build the recipe sequence:\n' + (r.stdout + r.stderr)[-3000:])
    warnings = [ln for ln in (r.stdout + r.stderr).splitlines() if 'warn' in ln.lower() or 'trap' in ln.lower()]
    exe = sampler.xlights_binary()
    if not exe:
        sys.exit('xLights is not installed where I can find it')
    t0 = time.time()
    rr = subprocess.run([exe, '--headless', '-q', '-s', str(work), '--outputdir', str(work), str(xsq)],
                        capture_output=True, text=True, timeout=1800)
    if rr.returncode or not fseq.exists():
        sys.exit(f'xLights render failed (exit {rr.returncode}); on a Mac --work must be inside a folder '
                 f'opened in xLights. {(rr.stdout + rr.stderr)[-800:]}')
    render_s = time.time() - t0

    import numpy as np
    from fseq_check import read_fseq
    import xlights_layout
    frames, step = read_fseq(fseq)
    L = xlights_layout.load(work)

    def channels(tgt):
        names = [tgt] if tgt in L['models'] else GROUPS[tgt]
        idx = []
        for m in names:
            mm = L['models'][m]
            idx.extend(range(mm['start'] - 1, mm['start'] - 1 + mm['channels']))
        return np.array(idx)

    for c in cases:
        if c.get('result') == 'skipped':
            continue
        a0, b0 = int(c['start'] * 1000 / step), int(c['end'] * 1000 / step)
        win = frames[a0:b0][:, channels(c['target'])].astype(np.int16)
        lit = (win > LIT).mean(axis=1)                       # share of channels lit, per frame
        # a change counts when a channel moves by more than LIT within a tenth of a second, so slow drifts
        # (a colour wash, a candle) count as well as fast motion
        lag = max(1, round(100 / step))
        moving = (np.abs(win[lag:] - win[:-lag]) > LIT).any(axis=1).mean() if len(win) > lag else 0
        drift = float(((win.max(axis=0) - win.min(axis=0)) > LIT).mean()) if len(win) else 0
        c['lit_share'] = round(float(lit.mean()), 3)
        c['lit_frames'] = round(float((lit > 0).mean()), 3)
        c['changing_frames'] = round(float(moving), 3)
        c['channels_changing'] = round(drift, 3)
        c['result'] = 'dark' if c['lit_frames'] == 0 else ('steady' if drift == 0 else 'lit')
        if c['effect'] in EXPECTED_DARK:
            c['result'] = 'lit' if c['result'] == 'dark' else 'dark'      # Off must be dark
            c['why'] = 'dark, as it should be' if c['result'] == 'lit' else 'Off lit something'

    counts = {k: sum(c['result'] == k for c in cases) for k in ('lit', 'steady', 'dark', 'skipped')}
    print(f'{len(cases)} recipes, rendered in {render_s:.1f} s: ' + ', '.join(f'{v} {k}' for k, v in counts.items()))
    for c in cases:
        if c['result'] in ('dark', 'steady', 'skipped'):
            extra = c.get('why') or (f"lit {c['lit_frames']:.0%} of frames, {c['lit_share']:.0%} of its channels"
                                     if c['result'] == 'steady' else 'nothing lit')
            print(f"  {c['result']:7} {c['effect']} {c['recipe']} ({c['moment']} on {c['prop']}) -> "
                  f"{c['target'] or '-'}: {extra}")
    if warnings:
        print(f'builder warnings ({len(warnings)}):')
        for w in warnings[:40]:
            print('  ' + w)
    if a.json:
        Path(a.json).write_text(json.dumps({'render_seconds': round(render_s, 1), 'counts': counts,
                                            'cases': cases, 'builder_warnings': warnings}, indent=1))
    sys.exit(1 if counts['dark'] else 0)


if __name__ == '__main__':
    main()
