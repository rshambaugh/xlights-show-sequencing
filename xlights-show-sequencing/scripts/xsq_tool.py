#!/usr/bin/env python3
"""Read and write xLights sequences (.xsq) for ANY layout, so effects go straight into the file
instead of being clicked in by hand or hand-written as XML.

    python3 xsq_tool.py dump  SEQ.xsq [--start 30 --end 60] [--element "Windows"] [--grid analysis/beats.txt] [--csv out.csv]
    python3 xsq_tool.py check PLAN.json            # validate a plan against the layout, list the xLights traps it hits
    python3 xsq_tool.py build PLAN.json            # write the .xsq: a working draft ("... draft.xsq") is rebuilt in place
    python3 xsq_tool.py keep DRAFT.xsq "Song - AI v3.xsq"   # save the draft as a numbered version the owner sees
    python3 xsq_tool.py face-colours OWN1.xsq [OWN2.xsq ...] [--into preferences.json]   # each face's colours, version, outline

dump   lists every effect (element, layer, start, end, effect, colours, settings) and a per-prop
       summary. Use it to study the owner's own hand-built sequences (SKILL.md Step 0b) and to copy
       their exact settings into a plan ("settings": "<the string dump printed>").
build  reads a plan (JSON, format in references/effect-writing.md), checks every target against the
       layout in the show folder (xlights_rgbeffects.xml), and writes a sequence xLights opens as
       normal. With "base" it adds to the owner's latest save and leaves every existing effect,
       layer, timing track and setting untouched. Render it in xLights (or headless) afterwards.

What it handles for you:
  - groups expanded to their member props where a group canvas would light only its outer edge
    (Marquee, Single Strand, Fill, Curtain, Meteors on an outline), optionally staggered left to
    right so a move travels across the display
  - hits repeated on every mark of a timing file (kicks, beats, words), optionally cycling
    through a list of targets (left, middle, right, all) and colours
  - light-up words: one target per word, matched from a word timing file
  - brightness that follows the music (value curve from analyse_audio.py's envelope.csv)
  - layers: higher "priority" draws on top; effects never overlap inside a layer
  - row order: group rows are written before model rows, so a per-prop hit is not covered by a
    whole-house group row underneath it
  - traps reported before you render (references/xlights-traps.md)
  - singing faces keep their own look: a Faces effect with no colours of its own gets the face's
    colours from preferences.json ("faces" -> "colours", filled by face-colours or the owner), and a
    plan that would repaint a face is reported. A plan that names no face version gets the owner's
    ("face_definition") and outline state ("outline_state"); a version or state the prop lacks is an
    error, and falling back to a plain version (xLights' "Default" is the first one) while the prop
    has versions with their own colours is reported
Standard library only (Python 3.8+).
"""
import argparse
import bisect
import csv
import difflib
import json
import re
import shutil
import statistics
import subprocess
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent))
import xlights_layout  # noqa: E402

# ---------------------------------------------------------------- effect presets
# Friendly parameter -> (xLights setting key, default). Keys come from sequences saved by xLights
# 2024-2026. Any key that starts with E_, T_ or B_ can also be given directly in "params".
PRESETS = {
    'On': {'start': ('E_TEXTCTRL_Eff_On_Start', 100), 'end': ('E_TEXTCTRL_Eff_On_End', 100),
           'shimmer': ('E_CHECKBOX_On_Shimmer', 0), 'cycles': ('E_TEXTCTRL_On_Cycles', 1.0)},
    'Bars': {'direction': ('E_CHOICE_Bars_Direction', 'up'), 'bars': ('E_SLIDER_Bars_BarCount', 2),
             'cycles': ('E_TEXTCTRL_Bars_Cycles', 1.0), 'gradient': ('E_CHECKBOX_Bars_Gradient', 0),
             'highlight': ('E_CHECKBOX_Bars_Highlight', 0), '3d': ('E_CHECKBOX_Bars_3D', 0)},
    'Marquee': {'band': ('E_SLIDER_Marquee_Band_Size', 3), 'skip': ('E_SLIDER_Marquee_Skip_Size', 2),
                'speed': ('E_SLIDER_Marquee_Speed', 6), 'thickness': ('E_SLIDER_Marquee_Thickness', 50),
                'reverse': ('E_CHECKBOX_Marquee_Reverse', 0), 'stagger': ('E_SLIDER_Marquee_Stagger', 0)},
    # chase size and count are E_SLIDER_Color_Mix1 / E_SLIDER_Number_Chases (no "Chase_" in the name):
    # xLights silently ignores the "Chase_"-prefixed spellings and renders a 10% chase
    'Single Strand': {'chase': ('E_CHOICE_Chase_Type1', 'Left-Right'), 'chases': ('E_SLIDER_Number_Chases', 1),
                      'rotations': ('E_TEXTCTRL_Chase_Rotations', 1.0), 'size': ('E_SLIDER_Color_Mix1', 10),
                      'color_mix': ('E_SLIDER_Color_Mix1', 10),
                      'group_all': ('E_CHECKBOX_Chase_Group_All', 0),
                      # fade: None, From Head, From Tail, Head and Tail, Middle (the old 3D Fade checkbox
                      # was retired in xLights 2024.15; 'fade_3d': 1 still works and means From Head)
                      'fade': ('E_CHOICE_Fade_Type', 'None'), 'fade_3d': ('E_CHOICE_Fade_Type', 'None'),
                      # the tab: Chase, Skips or FX. xLights reads E_NOTEBOOK_SSEFFECT_TYPE; any other
                      # spelling is ignored and the effect renders as a chase
                      '_tab': ('E_NOTEBOOK_SSEFFECT_TYPE', 'Chase')},
    'Curtain': {'edge': ('E_CHOICE_Curtain_Edge', 'left'), 'effect': ('E_CHOICE_Curtain_Effect', 'open'),
                'speed': ('E_TEXTCTRL_Curtain_Speed', 1.0), 'swag': ('E_SLIDER_Curtain_Swag', 0),
                'repeat': ('E_CHECKBOX_Curtain_Repeat', 0)},
    'Wave': {'direction': ('E_CHOICE_Wave_Direction', 'Left to Right'), 'type': ('E_CHOICE_Wave_Type', 'Sine'),
             # waves: how many waves across the prop, 0.2 to 4. xLights saves it as a slider where
             # 900 = one wave; settings_text() converts (a bare "2" in the text box renders 2/900 of a wave)
             'speed': ('E_TEXTCTRL_Wave_Speed', 10), 'waves': ('E_SLIDER_Number_Waves', 2),
             'thickness': ('E_SLIDER_Thickness_Percentage', 40), 'height': ('E_SLIDER_Wave_Height', 60),
             'mirror': ('E_CHECKBOX_Mirror_Wave', 0), '_colors': ('E_CHOICE_Fill_Colors', 'Palette')},
    'Pinwheel': {'arms': ('E_SLIDER_Pinwheel_Arms', 3), 'speed': ('E_SLIDER_Pinwheel_Speed', 10),
                 'twist': ('E_SLIDER_Pinwheel_Twist', 0), 'clockwise': ('E_CHECKBOX_Pinwheel_Rotation', 1),
                 'thickness': ('E_SLIDER_Pinwheel_Thickness', 30), 'arm_size': ('E_SLIDER_Pinwheel_ArmSize', 300),
                 'x': ('E_SLIDER_PinwheelXC', 0), 'y': ('E_SLIDER_PinwheelYC', 0),
                 '_style': ('E_CHOICE_Pinwheel_Style', 'New Render Method'), '_3d': ('E_CHOICE_Pinwheel_3D', 'None')},
    'Fan': {'revolutions': ('E_SLIDER_Fan_Revolutions', 720), 'blades': ('E_SLIDER_Fan_Num_Blades', 3),
            'reverse': ('E_CHECKBOX_Fan_Reverse', 0), 'blade_width': ('E_SLIDER_Fan_Blade_Width', 50),
            'blade_angle': ('E_SLIDER_Fan_Blade_Angle', 90), 'x': ('E_SLIDER_Fan_CenterX', 50),
            'y': ('E_SLIDER_Fan_CenterY', 50), 'start_radius': ('E_SLIDER_Fan_Start_Radius', 1),
            'end_radius': ('E_SLIDER_Fan_End_Radius', 300), 'blend': ('E_CHECKBOX_Fan_Blend_Edges', 0)},
    'Spirals': {'count': ('E_SLIDER_Spirals_Count', 2), 'rotation': ('E_SLIDER_Spirals_Rotation', 12),
                'thickness': ('E_SLIDER_Spirals_Thickness', 50), 'movement': ('E_TEXTCTRL_Spirals_Movement', 2),
                'blend': ('E_CHECKBOX_Spirals_Blend', 0), '3d': ('E_CHECKBOX_Spirals_3D', 0),
                'grow': ('E_CHECKBOX_Spirals_Grow', 0), 'shrink': ('E_CHECKBOX_Spirals_Shrink', 0)},
    'Shockwave': {'x': ('E_SLIDER_Shockwave_CenterX', 50), 'y': ('E_SLIDER_Shockwave_CenterY', 50),
                  'start_radius': ('E_SLIDER_Shockwave_Start_Radius', 1), 'end_radius': ('E_SLIDER_Shockwave_End_Radius', 140),
                  'start_width': ('E_SLIDER_Shockwave_Start_Width', 20), 'end_width': ('E_SLIDER_Shockwave_End_Width', 60),
                  'cycles': ('E_SLIDER_Shockwave_Cycles', 1), 'blend': ('E_CHECKBOX_Shockwave_Blend_Edges', 0)},
    'Ripple': {'object': ('E_CHOICE_Ripple_Object_To_Draw', 'Circle'), 'movement': ('E_CHOICE_Ripple_Movement', 'Explode'),
               # style: Old, or two words such as "Solid Outward" / "Lines Both Ripple"; a single word
               # like "Solid" is read by xLights as Old (RippleEffect.cpp splits it into two words)
               'style': ('E_CHOICE_Ripple_Draw_Style', 'Old'), 'thickness': ('E_SLIDER_Ripple_Thickness', 10),
               'cycles': ('E_TEXTCTRL_Ripple_Cycles', 1.0), 'scale': ('E_SLIDER_Ripple_Scale', 100),
               'x': ('E_SLIDER_Ripple_XC', 0), 'y': ('E_SLIDER_Ripple_YC', 0), '3d': ('E_CHECKBOX_Ripple3D', 0)},
    'Butterfly': {'style': ('E_SLIDER_Butterfly_Style', 1), 'chunks': ('E_SLIDER_Butterfly_Chunks', 1),
                  'skip': ('E_SLIDER_Butterfly_Skip', 2), 'speed': ('E_SLIDER_Butterfly_Speed', 10),
                  'direction': ('E_CHOICE_Butterfly_Direction', 'Normal'), '_colors': ('E_CHOICE_Butterfly_Colors', 'Palette')},
    'Twinkle': {'count': ('E_SLIDER_Twinkle_Count', 30), 'steps': ('E_SLIDER_Twinkle_Steps', 30),
                'strobe': ('E_CHECKBOX_Twinkle_Strobe', 0), 'rerandom': ('E_CHECKBOX_Twinkle_ReRandom', 0),
                '_style': ('E_CHOICE_Twinkle_Style', 'New Render Method')},
    'Color Wash': {'cycles': ('E_TEXTCTRL_ColorWash_Cycles', 1.0), 'vfade': ('E_CHECKBOX_ColorWash_VFade', 0),
                   'hfade': ('E_CHECKBOX_ColorWash_HFade', 0), 'reverse_fades': ('E_CHECKBOX_ColorWash_ReverseFades', 0),
                   'shimmer': ('E_CHECKBOX_ColorWash_Shimmer', 0), 'circular': ('E_CHECKBOX_ColorWash_CircularPalette', 0)},
    'Fill': {'direction': ('E_CHOICE_Fill_Direction', 'Up'), 'band': ('E_SLIDER_Fill_Band_Size', 0),
             'skip': ('E_SLIDER_Fill_Skip_Size', 0), 'offset': ('E_SLIDER_Fill_Offset', 0),
             # (E_CHOICE_Fill_Colors is a Wave setting; Fill has no such control, so it isn't written)
             'wrap': ('E_CHECKBOX_Fill_Wrap', 0), '_px': ('E_CHECKBOX_Fill_Offset_In_Pixels', 0)},
    'Meteors': {'direction': ('E_CHOICE_Meteors_Effect', 'Down'), 'count': ('E_SLIDER_Meteors_Count', 10),
                'length': ('E_SLIDER_Meteors_Length', 25), 'speed': ('E_SLIDER_Meteors_Speed', 10),
                '_type': ('E_CHOICE_Meteors_Type', 'Palette')},
    'Galaxy': {'revolutions': ('E_SLIDER_Galaxy_Revolutions', 1440), 'x': ('E_SLIDER_Galaxy_CenterX', 50),
               'y': ('E_SLIDER_Galaxy_CenterY', 50), 'start_radius': ('E_SLIDER_Galaxy_Start_Radius', 1),
               'end_radius': ('E_SLIDER_Galaxy_End_Radius', 10), 'start_width': ('E_SLIDER_Galaxy_Start_Width', 5),
               'end_width': ('E_SLIDER_Galaxy_End_Width', 5), 'reverse': ('E_CHECKBOX_Galaxy_Reverse', 0),
               'inward': ('E_CHECKBOX_Galaxy_Inward', 0), 'blend': ('E_CHECKBOX_Galaxy_Blend_Edges', 1)},
    'Shimmer': {'duty': ('E_SLIDER_Shimmer_Duty_Factor', 50), 'cycles': ('E_TEXTCTRL_Shimmer_Cycles', 4.0),
                'all_colors': ('E_CHECKBOX_Shimmer_Use_All_Colors', 0)},
    'Garlands': {'type': ('E_SLIDER_Garlands_Type', 0), 'spacing': ('E_SLIDER_Garlands_Spacing', 10),
                 'cycles': ('E_TEXTCTRL_Garlands_Cycles', 1.0), 'direction': ('E_CHOICE_Garlands_Direction', 'Up')},
    'Plasma': {'style': ('E_SLIDER_Plasma_Style', 1), 'density': ('E_SLIDER_Plasma_Line_Density', 1),
               'speed': ('E_SLIDER_Plasma_Speed', 10), '_colors': ('E_CHOICE_Plasma_Color', 'Normal')},
    'Fire': {'height': ('E_SLIDER_Fire_Height', 50), 'hue_shift': ('E_SLIDER_Fire_HueShift', 0),
             'location': ('E_CHOICE_Fire_Location', 'Bottom'), 'grow': ('E_CHECKBOX_Fire_GrowWithMusic', 0)},
    'Snowflakes': {'count': ('E_SLIDER_Snowflakes_Count', 5), 'type': ('E_SLIDER_Snowflakes_Type', 1),
                   'speed': ('E_SLIDER_Snowflakes_Speed', 10), 'falling': ('E_CHOICE_Falling', 'Driving')},
    'Fireworks': {'explosions': ('E_SLIDER_Fireworks_Explosions', 16), 'count': ('E_SLIDER_Fireworks_Count', 50),
                  'velocity': ('E_SLIDER_Fireworks_Velocity', 2), 'fade': ('E_SLIDER_Fireworks_Fade', 50),
                  'gravity': ('E_CHECKBOX_Fireworks_Gravity', 1), 'hold_colour': ('E_CHECKBOX_Fireworks_HoldColour', 1)},
    'Strobe': {'count': ('E_SLIDER_Number_Strobes', 3), 'duration': ('E_SLIDER_Strobe_Duration', 10),
               'type': ('E_SLIDER_Strobe_Type', 1)},
    'Lines': {'objects': ('E_SLIDER_Lines_Objects', 2), 'segments': ('E_SLIDER_Lines_Segments', 3),
              'thickness': ('E_SLIDER_Lines_Thickness', 1), 'speed': ('E_SLIDER_Lines_Speed', 10),
              'trails': ('E_SLIDER_Lines_Trails', 0), 'fade_trails': ('E_CHECKBOX_Lines_FadeTrails', 1)},
    'Off': {},
}
MOVING = {'Bars', 'Marquee', 'Single Strand', 'Curtain', 'Wave', 'Pinwheel', 'Fan', 'Spirals', 'Shockwave', 'Ripple',
          'Butterfly', 'Twinkle', 'Color Wash', 'Fill', 'Meteors', 'Galaxy', 'Shimmer', 'Garlands', 'Plasma', 'Fire',
          'Snowflakes', 'Fireworks', 'Lines'}
EDGE_ONLY_ON_GROUPS = {'Marquee', 'Single Strand', 'Fill', 'Curtain', 'Meteors'}   # see xlights-traps.md
BLENDING = {'Color Wash', 'Butterfly', 'Wave', 'Shockwave', 'Fan', 'Curtain', 'Galaxy', 'Plasma', 'Ripple'}

# ---------------------------------------------------------------- small helpers


# ---------------------------------------------------------------- the full effect catalog
# references/effect-catalog.json lists every setting xLights saves for every effect, read from the
# xLights source (name, label, range, choices). Presets above are shortcuts; the catalog is what
# lets a plan use ANY effect and catches setting names xLights would silently ignore.
CATALOG_PATH = Path(__file__).resolve().parent.parent / 'references' / 'effect-catalog.json'
_CATALOG = None


def catalog():
    global _CATALOG
    if _CATALOG is None:
        try:
            data = json.loads(CATALOG_PATH.read_text())['effects']
        except (OSError, ValueError, KeyError):
            data = {}
        _CATALOG = {}
        for name, e in data.items():
            for n in [name] + e.get('also_called', []):
                _CATALOG[n.lower()] = (name, e)
    return _CATALOG


def catalog_effect(kind):
    return catalog().get(str(kind).lower(), (None, None))


def saved_name(kind):
    """The name xLights itself saves for an effect. A few differ from the name its menus show
    (Single Strand is saved as SingleStrand, Snow Flakes as Snowflakes, Snow Storm as Snowstorm), and
    writing the shown name makes every one of those effects look changed after the first save."""
    name, entry = catalog_effect(kind)
    if not entry:
        return kind
    return entry.get('saved_as', name)


def short_name(key):
    """E_SLIDER_Galaxy_Revolutions -> Galaxy_Revolutions (what a plan can call it)."""
    return key.split('_', 2)[2] if key.count('_') >= 2 else key


def plan_name(key, keys):
    """The name a plan uses for a setting: the short name, or, where two of the effect's settings share it
    (Faces' TransparentBlack checkbox and level), the name with its control kind: CHECKBOX_Faces_TransparentBlack."""
    s = short_name(key)
    return key[2:] if sum(short_name(k) == s for k in keys) > 1 else s


def catalog_key(entry, name):
    """A plan's short name for a setting -> its saved key, by name or by its label in xLights."""
    want = re.sub(r'[\s_]+', '_', str(name).strip().lower())
    exact = [k for k in entry['settings'] if k[2:].lower() == want]     # CHECKBOX_Faces_TransparentBlack
    if exact:
        return exact[0]
    hits = [k for k in entry['settings'] if short_name(k).lower() == want
            or short_name(k).lower().endswith('_' + want)
            or re.sub(r'[\s_]+', '_', entry['settings'][k].get('label', '').strip(' :').lower()) == want]
    return hits[0] if len(hits) == 1 else None


def check_setting(entry, effect, key, value):
    """Why xLights would ignore or misread this value, or None."""
    if not entry or not key.startswith('E_'):
        return None                     # buffer, colour and timing keys live outside the effect panel
    s = entry['settings'].get(key)
    if s is None:
        near = difflib.get_close_matches(key, entry['settings'], n=3, cutoff=0.6)
        return (f'{effect} has no setting {key}; xLights would ignore it'
                + (f' (did you mean {", ".join(near)}?)' if near else ''))
    v = str(value)
    if re.search(r'<[^<>]+>', v):
        return (f'{key}="{v}" is a recipe blank: put in the owner\'s own name for it (their timing track or '
                f'prop, as it appears in xLights)')
    if v.startswith('Active='):
        return None                     # a value curve
    if s.get('choices') and v not in s['choices']:
        return f'{key}="{v}" is not one of xLights\' choices: {", ".join(s["choices"])}'
    if s.get('min') is not None and s.get('max') is not None:
        try:
            f = float(v)
        except ValueError:
            return f'{key}="{v}" should be a number from {s["min"]} to {s["max"]}'
        if not s['min'] <= f <= s['max']:
            return f'{key}={v} is outside xLights\' range {s["min"]} to {s["max"]}'
    return None


def ramp_setting(entry, effect, key, a, b):
    """A plan value "ramp A B": the setting moves from A to B across the effect (an xLights Ramp value
    curve, stored in real values). Only whole-number settings that xLights lets follow a curve."""
    s = entry['settings'].get(key)
    if not s:
        return f'{effect} has no setting {key}', {}
    if not s.get('value_curve'):
        return f'{key} cannot follow a value curve in xLights, so it cannot ramp', {}
    lo, hi = s.get('min'), s.get('max')
    if lo is None or hi is None or isinstance(lo, float) or isinstance(hi, float):
        return f'{key} is a decimal setting; ramp only whole-number settings (sliders)', {}
    if not (lo <= a <= hi and lo <= b <= hi):
        return f'{key} ramp {a:g} to {b:g} is outside xLights\' range {lo} to {hi}', {}
    name = short_name(key)
    return None, {key: fmt(int(a)), f'E_VALUECURVE_{name}': f'Active=TRUE|Id=ID_VALUECURVE_{name}|Type=Ramp|'
                  f'Min={lo:.2f}|Max={hi:.2f}|P1={a:.2f}|P2={b:.2f}|RV=TRUE|'}


def show_effects(name=None):
    cat = {n: e for n, e in sorted({v[0]: v[1] for v in catalog().values()}.items())}
    if not cat:
        die(f'no effect catalog at {CATALOG_PATH}')
    if not name:
        print(f'{len(cat)} xLights effects (references/effect-guide.md says what each looks like and '
              f'where it works):')
        for n, e in cat.items():
            tag = ' (preset)' if n in PRESETS else ''
            print(f'  {n}{tag}: {len(e["settings"])} settings')
        print('Details of one: xsq_tool.py effects "Galaxy"')
        return
    n, e = catalog_effect(name)
    if not e:
        die(f'no effect "{name}"; close: {", ".join(difflib.get_close_matches(name, cat, n=4, cutoff=0.4))}')
    print(f'{n}: settings xLights saves (a plan may use the short name, the panel label, or the key)')
    if n in PRESETS:
        print(f'  preset shortcuts: {", ".join(k for k in PRESETS[n] if not k.startswith("_"))}')
    for k, s in sorted(e['settings'].items(), key=lambda kv: short_name(kv[0])):
        bits = [s['kind']]
        if s.get('choices'):
            bits.append('one of: ' + ' | '.join(s['choices']))
        if s.get('min') is not None:
            bits.append(f'{s["min"]} to {s["max"]}')
        if 'default' in s:
            bits.append(f'default {s["default"]}')
        if s.get('value_curve'):
            bits.append('can follow a value curve')
        label = f' "{s["label"].strip()}"' if s.get('label') else ''
        print(f'  {plan_name(k, e["settings"])}{label}  [{k}]  ' + '; '.join(bits))
    if e.get('note'):
        print('  note:', e['note'])
    m = effect_notes().get(n)
    if m:
        print(f'\nWhat it looks like: {m["looks"]}')
        print('What each setting does:')
        for k, note in sorted(m['settings'].items(), key=lambda kv: short_name(kv[0])):
            print(f'  {plan_name(k, m["settings"])}: {note}')
        for r in m['recipes']:
            print(f'  recipe, {r.get("moment")} on {r.get("prop")}: '
                  + ', '.join(f'{plan_name(k, m["settings"])}={v}' for k, v in r['settings'].items())
                  + f'. {r.get("why", "")}')
        for t in m['traps']:
            print(f'  trap: {t}')


# Keys never filled from the panel default, because their mere presence changes what xLights does:
# a Faces mouth shape (even the default "AI") makes xLights hold that one shape and ignore the lyric
# timing track (FacesEffect.cpp: the track is read only when the phoneme is empty).
NO_DEFAULT = {'E_CHOICE_Faces_Phoneme'}

NOTES_PATH = CATALOG_PATH.parent / 'effect-settings.json'
_NOTES = None


def effect_notes():
    """What each setting does on screen, recipes and traps (references/effect-settings.json)."""
    global _NOTES
    if _NOTES is None:
        try:
            _NOTES = json.loads(NOTES_PATH.read_text())['effects']
        except (OSError, ValueError, KeyError):
            _NOTES = {}
    return _NOTES


def show_recipes(words):
    """Recipes whose moment, prop or reason mention every word given (e.g. "build" "mega tree")."""
    want = [w.lower() for w in words]
    hits = 0
    for n, m in sorted(effect_notes().items()):
        for r in m['recipes']:
            text = f'{n} {r.get("moment", "")} {r.get("prop", "")} {r.get("why", "")}'.lower()
            if all(w in text for w in want):
                hits += 1
                print(f'{n}, {r.get("moment")} on {r.get("prop")}: '
                      + ', '.join(f'{plan_name(k, m["settings"])}={v}' for k, v in r['settings'].items())
                      + f'. {r.get("why", "")}')
    if not hits:
        print('no recipe mentions all of: ' + ', '.join(words) + '. Try fewer words, or list one '
              'effect\'s recipes with: xsq_tool.py effects "Name"')


def usage(paths):
    """The owner's own effect vocabulary: which effects their sequences use, how often, on what."""
    by_effect, props, total, seqs = Counter(), defaultdict(Counter), 0, defaultdict(set)
    for p in paths:
        try:
            root = ET.parse(p).getroot()
        except (ET.ParseError, OSError) as err:
            print(f'skipped {p}: {err}')
            continue
        for eff in root.iter('Effect'):
            if eff.get('name'):
                seqs[eff.get('name')].add(p)
        for el in root.iter('Element'):
            if el.get('type') not in ('model', None):
                continue
            for eff in el.iter('Effect'):
                name = eff.get('name')
                if not name:
                    continue
                by_effect[name] += 1
                props[name][el.get('name')] += 1
                total += 1
    if not total:
        die('no effects found')
    known = {v[0] for v in catalog().values()}
    print(f'{total} effects in {len(paths)} sequence(s). The owner\'s vocabulary, most used first:')
    for name, n in by_effect.most_common():
        top = ', '.join(f'{p} ({c})' for p, c in props[name].most_common(4))
        print(f'  {name}: in {len(seqs[name])} of {len(paths)} sequences, {n} times; most on {top}')
    unused = sorted(known - {catalog_effect(n)[0] for n in by_effect})
    print(f'Never used ({len(unused)}): {", ".join(unused)}')
    print('Ask before bringing in an effect they never use; offer it in one short passage first.')


# A Faces effect paints a face from its palette unless the face definition sets its own colours
# (FacesEffect.cpp): colour 1 the mouth, 2 the eyes, 3 the outline, 4 the second outline.
FACE_PARTS = ['mouth', 'eyes', 'outline', 'outline 2', 'eyes (3rd)', 'eyes (closed 3rd)']


def face_usage(paths):
    """{face model: {'colours': Counter(palette tuple), 'definition': Counter(face version),
    'outline_state': Counter(state or '')}} from the Faces effects in the owner's own sequences.
    A missing face version is xLights' "Default" (the model's first face definition)."""
    found = defaultdict(lambda: {'colours': Counter(), 'definition': Counter(), 'outline': Counter(),
                                 'outline_state': Counter()})
    for p in paths:
        try:
            root = ET.parse(p).getroot()
        except (ET.ParseError, OSError) as err:
            print(f'skipped {p}: {err}')
            continue
        pal_el, db_el = root.find('ColorPalettes'), root.find('EffectDB')
        pals = [e.text or '' for e in (pal_el if pal_el is not None else [])]
        db = [e.text or '' for e in (db_el if db_el is not None else [])]
        effects = root.find('ElementEffects')
        for el in (effects if effects is not None else []):
            if el.get('type') != 'model':
                continue
            for eff in el.iter('Effect'):
                if eff.get('name') != 'Faces':
                    continue
                use = found[el.get('name')]
                pi = eff.get('palette')
                if pi and pi.isdigit() and int(pi) < len(pals):
                    cols = tuple(c.upper() for c in palette_colors(pals[int(pi)]))
                    if cols:
                        use['colours'][cols] += 1
                ref = eff.get('ref')
                s = settings_map(db[int(ref)]) if ref and ref.isdigit() and int(ref) < len(db) else {}
                use['definition'][s.get('E_CHOICE_Faces_FaceDefinition') or 'Default'] += 1
                outline = s.get('E_CHECKBOX_Faces_Outline') == '1'
                use['outline'][outline] += 1
                use['outline_state'][(s.get('E_CHOICE_Faces_UseState') or '') if outline else ''] += 1
    return found


# what face-colours learns per face, saved under these names in preferences "faces"
FACE_LOOK = [('colours', 'colours'), ('definition', 'face_definition'), ('outline', 'outline'),
             ('outline_state', 'outline_state')]


def face_colours(paths, into=None):
    """Each face's own look, read from the Faces effects in the owner's hand-built sequences: its colours,
    the face version (face definition) and the outline state it sings with. A new sequence then keeps Santa
    white and the blue bulb blue, instead of painting them in the song's colours or picking another version."""
    drafts = [p for p in paths if is_draft(p)]
    paths = [p for p in paths if not is_draft(p)]
    if drafts:
        print(f'left out {len(drafts)} AI draft(s): only the owner\'s own work says what a face looks like')
    found = face_usage(paths)
    if not found:
        die('no Faces effects in these sequences')
    best = {}
    print('Each face in the owner\'s sequences (colour 1 mouth, 2 eyes, 3 outline, 4 outline 2):')
    for face, use in sorted(found.items()):
        best[face] = {}
        lines = []
        for what, key in FACE_LOOK:
            counts = use[what]
            if not counts:
                continue
            val, n = counts.most_common(1)[0]
            best[face][key] = list(val) if what == 'colours' else val
            shown = ' '.join(val) if what == 'colours' else ('on' if val is True else 'off' if val is False
                                                             else val or '(none)')
            others = sum(counts.values()) - n
            lines.append(f'{key.replace("_", " ")} {shown} ({n} of {sum(counts.values())}'
                         + (f'; {len(counts) - 1} other choice(s) in {others}' if others else '') + ')')
        print(f'  {face}: ' + '; '.join(lines))
    if not into:
        print('Add --into preferences.json to save them as each face\'s own look.')
        return best
    into = Path(into)
    P = json.loads(into.read_text())
    faces = P.setdefault('faces', {})
    saved, kept = defaultdict(list), defaultdict(list)
    for face, look in best.items():
        entry = faces.setdefault(face, {'character': '', 'voice': '', 'at_rest': '', 'words': []})
        for key, val in look.items():
            if entry.get(key) or (key != 'colours' and key in entry and entry.get(key + '_from')):
                kept[key].append(face)   # the owner's answer, or an earlier reading: never overwritten
                continue
            entry[key] = val
            entry[key + '_from'] = sorted(Path(p).name for p in paths)
            saved[key].append(face)
    if saved:
        bak = into.with_name(into.name + '.bak-' + time.strftime('%Y%m%d-%H%M%S'))
        bak.write_text(into.read_text())
        into.write_text(json.dumps(P, indent=1))
    for _, key in FACE_LOOK:
        if saved.get(key):
            print(f'saved {key.replace("_", " ")} for {len(saved[key])} face(s) in {into}: {", ".join(saved[key])}')
        if kept.get(key):
            print(f'{key.replace("_", " ")} already set, left as is: {", ".join(kept[key])}')
    if not saved:
        print(f'nothing new saved in {into}')
    return best


def is_draft(path):
    """The AI's working draft: rebuilt in place (one .previous copy kept), never shown as a numbered version."""
    return path is not None and 'draft' in Path(path).stem.lower()


def xlights_running():
    """True if xLights is running on this computer, False if not, None if it can't tell."""
    try:
        if sys.platform.startswith('win'):
            r = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq xLights.exe', '/NH'], capture_output=True, text=True)
            return 'xlights.exe' in r.stdout.lower()
        r = subprocess.run(['pgrep', '-x', 'xLights'], capture_output=True, text=True)
        return r.returncode == 0
    except (OSError, ValueError):
        return None


def to_xlights(key, v):
    """A friendly plan value -> the value xLights stores under that key."""
    if key == 'E_SLIDER_Number_Waves':          # waves across the prop -> slider units, 900 per wave
        return max(180, min(3600, round(float(v) * 900)))
    if key == 'E_CHOICE_Fade_Type' and str(v).strip().lower() in ('0', '1', 'true', 'false'):
        return 'From Head' if str(v).strip().lower() in ('1', 'true') else 'None'
    return v


def die(msg):
    sys.exit(f'error: {msg}')


def fmt(v):
    if isinstance(v, bool):
        return '1' if v else '0'
    if isinstance(v, float):
        return f'{v:.2f}'.rstrip('0').rstrip('.') if v != int(v) else f'{v:.1f}'
    return str(v)


def read_marks(path):
    """Audacity labels (start<TAB>end<TAB>label) or one time per line -> [(start, end, label)]."""
    out = []
    for line in Path(path).read_text().splitlines():
        if not line.strip() or line.startswith('#'):
            continue
        parts = line.strip().split('\t', 2) if '\t' in line else line.strip().split(',', 2)
        try:
            s = float(parts[0])
        except ValueError:
            continue           # header
        if len(parts) >= 3:                     # Audacity: start, end, label
            e = float(parts[1]) if re.fullmatch(r'-?[\d.]+', parts[1].strip()) else s
            lab = parts[2].split('\t')[0].strip()      # a fourth column holds syllable times
        else:                                   # "time" or "time<TAB>label"
            e, lab = s, (parts[1].strip() if len(parts) > 1 else '')
        out.append((s, max(s, e), lab))
    return sorted(out)


def read_envelope(path):
    rows = [r for r in csv.reader(open(path)) if r and re.fullmatch(r'-?[\d.]+', r[0])]
    return [float(r[0]) for r in rows], [float(r[1]) for r in rows]


def media_duration(path):
    try:
        out = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(path)],
                             capture_output=True, text=True, timeout=30).stdout.strip()
        return float(out)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None


# ---------------------------------------------------------------- dump


def settings_map(text):
    out = {}
    for kv in re.split(r',(?=[A-Z]_[A-Z]+_|[A-Za-z_]+=)', text or ''):
        if '=' in kv:
            k, v = kv.split('=', 1)
            out[k] = v
    return out


def palette_colors(text):
    m = settings_map(text)
    return [m[f'C_BUTTON_Palette{i}'] for i in range(1, 9)
            if m.get(f'C_CHECKBOX_Palette{i}') == '1' and f'C_BUTTON_Palette{i}' in m]


def dump(a):
    root = ET.parse(a.xsq).getroot()
    db = [e.text or '' for e in root.find('EffectDB')]
    pal = [e.text or '' for e in root.find('ColorPalettes')]
    grid = [s for s, _, _ in read_marks(a.grid)] if a.grid else None
    rows, timing = [], []
    for el in root.find('ElementEffects'):
        name, kind = el.get('name'), el.get('type')
        if kind == 'timing':
            n = sum(len(L) for L in el.findall('EffectLayer'))
            timing.append((name, len(el.findall('EffectLayer')), n))
            continue
        if a.element and not re.search(a.element, name, re.I):
            continue
        for li, layer in enumerate(el.findall('EffectLayer')):
            for e in layer.findall('Effect'):
                s, t = int(e.get('startTime')) / 1000, int(e.get('endTime')) / 1000
                if (a.start is not None and t <= a.start) or (a.end is not None and s >= a.end):
                    continue
                ref, pi = e.get('ref'), e.get('palette')
                rows.append({'element': name, 'layer': li, 'start': s, 'end': t, 'effect': e.get('name'),
                             'colors': ' '.join(palette_colors(pal[int(pi)])) if pi and int(pi) < len(pal) else '',
                             'settings': db[int(ref)] if ref and int(ref) < len(db) else '',
                             'palette': pal[int(pi)] if pi and int(pi) < len(pal) else ''})
    head = root.find('head')
    print(f"{Path(a.xsq).name}: {head.findtext('sequenceDuration')} s at {head.findtext('sequenceTiming')}, "
          f"media {Path(head.findtext('mediaFile') or '').name}")
    print(f"timing tracks: {', '.join(f'{n} ({c} marks)' for n, _, c in timing) or 'none'}")
    print(f'{len(rows)} effects in the window\n')
    by_el = defaultdict(list)
    for r in rows:
        by_el[r['element']].append(r)
    print('per prop: effects, most used, median length, colours')
    for name, rs in by_el.items():
        kinds = Counter(r['effect'] for r in rs).most_common(4)
        cols = Counter(c for r in rs for c in r['colors'].split()).most_common(4)
        med = statistics.median(r['end'] - r['start'] for r in rs)
        print(f"  {name[:32]:32} {len(rs):5}  {', '.join(f'{k} {v}' for k, v in kinds):48} {med:5.2f}s  "
              f"{' '.join(c for c, _ in cols)}")
    if grid:
        offs = []
        for r in rows:
            i = bisect.bisect_left(grid, r['start'])
            near = min((abs(r['start'] - grid[j]), r['start'] - grid[j]) for j in (i - 1, i) if 0 <= j < len(grid))
            offs.append(near[1])
        if offs:
            ab = sorted(abs(o) for o in offs)
            print(f'\nstart offset from the nearest grid mark: median {statistics.median(ab) * 1000:.0f} ms, '
                  f'90% within {ab[int(.9 * (len(ab) - 1))] * 1000:.0f} ms (hand-placed hits: keep the pattern, snap to the grid)')
    if a.list:
        print('\nstart    end      layer element                          effect          colours')
        for r in sorted(rows, key=lambda r: (r['start'], r['element'])):
            print(f"{r['start']:8.3f} {r['end']:8.3f} {r['layer']:3}   {r['element'][:32]:32} {r['effect'][:15]:15} {r['colors']}")
            if a.settings:
                print(f"          {r['settings']}")
    if a.csv:
        with open(a.csv, 'w', newline='') as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]) if rows else ['element'])
            w.writeheader()
            w.writerows(rows)
        print(f'\nwrote {a.csv}')


# ---------------------------------------------------------------- plan -> effects


class Plan:
    def __init__(self, path):
        self.path = Path(path)
        self.base_dir = self.path.parent
        self.p = json.loads(self.path.read_text())
        p = self.p
        self.show = self.rel(p.get('show_folder') or '.')
        self.layout = xlights_layout.load(self.show)
        self.models, self.groups = self.layout['models'], self.layout['groups']
        self.notes, self.errors = [], []
        self.base = self.rel(p['base']) if p.get('base') else None
        self.out = self.rel(p['out']) if p.get('out') else None
        self.frame_ms = int(p.get('frame_ms', 25))
        self.duration = p.get('duration')
        if self.base:
            head = ET.parse(self.base).getroot().find('head')
            self.frame_ms = int(re.match(r'\d+', head.findtext('sequenceTiming') or '25').group())
            self.duration = self.duration or float(head.findtext('sequenceDuration') or 0)
        if not self.duration and p.get('media'):
            self.duration = media_duration(self.rel(p['media']))
        if not self.duration:
            die('set "duration" (seconds) in the plan, or "media" with ffprobe installed, or a "base" sequence')
        self.palettes = {k: v for k, v in (p.get('palettes') or {}).items()}
        self.allowed = {c.upper() for c in p.get('allowed_colors', [])}
        # the owner's preferences (preferences.py, references/owner-interview.md)
        self.prefs = json.loads(self.rel(p['preferences']).read_text()) if p.get('preferences') else {}
        if not self.allowed and self.prefs.get('palette'):
            self.allowed = {c.upper() for c in self.prefs['palette']}
        self.never_colors = {c.upper() for c in self.prefs.get('never_colors', [])}
        self.not_installed = set(self.prefs.get('not_installed', []))
        self.env = read_envelope(self.rel(p['envelope'])) if p.get('envelope') else None
        self.placed = []        # (element, start_ms, end_ms, effect, settings, palette, priority, origin)

    def rel(self, x):
        q = Path(x).expanduser()
        return q if q.is_absolute() else (self.base_dir / q)

    def ms(self, t):
        f = round(float(t) * 1000 / self.frame_ms)
        return max(0, min(round(self.duration * 1000 / self.frame_ms), f)) * self.frame_ms

    # targets ------------------------------------------------------------
    def known(self, name, where):
        if name in self.models or name in self.groups or (('/' in name) and name.split('/')[0] in self.models):
            return True
        close = difflib.get_close_matches(name, list(self.models) + list(self.groups), n=3)
        self.errors.append(f'{where}: "{name}" is not a model or group in this layout'
                           + (f' (did you mean {", ".join(close)}?)' if close else ''))
        return False

    def is_sub(self, name):
        """A "Model/Submodel" target (submodels live inside their parent model's row)."""
        return name not in self.models and name not in self.groups and '/' in name \
            and name.split('/', 1)[0] in self.models

    def x_of(self, name):
        return self.models[name.split('/', 1)[0] if self.is_sub(name) else name]['x']

    def members(self, group, order):
        g = self.groups[group]
        # whole models and submodels ("Wing Left/Tip"); a submodel sits where its parent model sits
        names = [n for n in g['models'] if n in self.models or self.is_sub(n)]
        if order == 'right_to_left':
            return sorted(names, key=lambda n: -self.x_of(n))
        if order == 'left_to_right':
            return sorted(names, key=self.x_of)
        if order == 'outside_in' or order == 'inside_out':
            xs = sorted(names, key=self.x_of)
            mid = (len(xs) - 1) / 2
            r = sorted(xs, key=lambda n: abs(xs.index(n) - mid), reverse=(order == 'outside_in'))
            return r
        return names

    # colours ------------------------------------------------------------
    def colors(self, c, where):
        if c is None:
            c = ['#FFFFFF']
        if isinstance(c, str):
            c = self.palettes.get(c, [c])
        c = [x.upper() for x in c]
        for x in c:
            if not re.fullmatch(r'#[0-9A-F]{6}', x):
                self.errors.append(f'{where}: colour "{x}" is not #RRGGBB')
        if self.never_colors and set(c) & self.never_colors:
            self.notes.append(f'OWNER {where}: colours {sorted(set(c) & self.never_colors)} are on the owner\'s never list')
        if self.allowed:
            bad = [x for x in c if x not in self.allowed]
            if bad:
                self.notes.append(f'{where}: colours {bad} are outside the plan\'s allowed_colors')
        return c[:8]

    def env_for(self, spec):
        """The envelope an effect follows: its own "envelope" (e.g. analysis/bass.csv) or the plan's."""
        path = spec.get('envelope')
        if not path:
            return self.env
        cache = self.__dict__.setdefault('_envs', {})
        if path not in cache:
            cache[path] = read_envelope(self.rel(path))
        return cache[path]

    def palette_text(self, colors, bright, drive, a_ms, b_ms, env=None):
        parts = [f'C_BUTTON_Palette{i}={c},C_CHECKBOX_Palette{i}=1' for i, c in enumerate(colors, 1)]
        env = env or self.env
        if drive and not env:
            self.notes.append('"follow_music" needs "envelope" (analysis/envelope.csv) in the plan; brightness left flat')
        if drive and env:
            ts, lv = env
            floor = float(drive) if not isinstance(drive, bool) else 0.45
            steps = max(2, min(200, (b_ms - a_ms) // self.frame_ms))
            pts = []
            for k in range(steps + 1):
                t = (a_ms + (b_ms - a_ms) * k / steps) / 1000
                i = min(len(ts) - 1, bisect.bisect_left(ts, t))
                v = floor + (1 - floor) * lv[i]
                pts.append(f'{k / steps:.3f}:{bright * v / 400:.4f}')
            parts.append('C_SLIDER_Brightness=100,C_VALUECURVE_Brightness=Active=TRUE|Id=ID_VALUECURVE_Brightness|'
                         f'Type=Custom|Min=0|Max=400|RV=TRUE|Values={";".join(pts)}|')
        elif bright != 100:
            parts.append(f'C_SLIDER_Brightness={int(bright)}')
        return ','.join(parts)

    # settings -----------------------------------------------------------
    def settings_text(self, spec, where):
        kind = spec['effect']
        cat_name, entry = catalog_effect(kind)
        if spec.get('settings'):
            base = settings_map(spec['settings'])
            if entry:
                for k in base:
                    if k.startswith('E_') and k not in entry['settings']:
                        self.notes.append(f'{where}: copied setting {k} is not in xLights\' {cat_name} panel '
                                          f'(an older xLights name?); xLights may ignore it')
        elif kind in PRESETS or entry:
            # Start from the panel's defaults: xLights' render code has its OWN fallback for a missing key,
            # and it often differs (a Shockwave with no radius keys never grows; a Wave with no count is a flat
            # line; a Twinkle with no style uses the old render method). Then the preset, then the plan.
            base = {k: fmt(s['default']) for k, s in (entry or {}).get('settings', {}).items()
                    if 'default' in s and s.get('kind') != 'notebook' and s['default'] not in (None, '')
                    and k not in NO_DEFAULT}
            if kind in PRESETS:
                base.update({k: fmt(to_xlights(k, d)) for k, d in PRESETS[kind].values()})
        else:
            self.errors.append(f'{where}: "{kind}" is not an xLights effect (see "xsq_tool.py effects"); '
                               f'or copy its settings from a sequence with "xsq_tool.py dump --list --settings"')
            return ''
        for k, v in (spec.get('params') or {}).items():
            if kind in PRESETS and k in PRESETS[kind]:
                key, v = PRESETS[kind][k][0], to_xlights(PRESETS[kind][k][0], v)
            elif re.match(r'[ETBC]_', k):
                key = k                              # a raw xLights key: written exactly as given
            elif entry and catalog_key(entry, k):
                key = catalog_key(entry, k)
            else:
                known = [x for x in PRESETS.get(kind, {}) if not x.startswith('_')]
                if entry:
                    known += sorted({short_name(x) for x in entry['settings']} - set(known))
                self.errors.append(f'{where}: unknown parameter "{k}" for {kind} (known: {", ".join(known)}; '
                                   f'"xsq_tool.py effects \\"{cat_name or kind}\\"" shows each with its range)')
                continue
            ramp = re.fullmatch(r'\s*ramp\s+(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)\s*', str(v), re.I)
            if ramp and entry:
                problem, extra = ramp_setting(entry, cat_name, key, float(ramp.group(1)), float(ramp.group(2)))
                if problem:
                    self.errors.append(f'{where}: {problem}')
                else:
                    base.update(extra)
                continue
            problem = check_setting(entry, cat_name, key, v)
            if problem:
                self.errors.append(f'{where}: {problem}')
                continue
            base[key] = fmt(v)
        # A Faces mouth shape (often carried in copied settings) makes xLights ignore the lyric timing track.
        # When the plan points the face at a track and did not itself ask for a fixed shape, drop the shape.
        params = spec.get('params') or {}
        if (base.get('E_CHOICE_Faces_TimingTrack') and 'E_CHOICE_Faces_Phoneme' in base
                and not any(catalog_key(entry, k) == 'E_CHOICE_Faces_Phoneme' if entry and not re.match(r'[ETBC]_', k)
                            else k == 'E_CHOICE_Faces_Phoneme' for k in params)):
            del base['E_CHOICE_Faces_Phoneme']
            self.notes.append(f'{where}: dropped the copied Faces mouth shape so the face follows its timing track')
        if spec.get('fade_in'):
            base['T_TEXTCTRL_Fadein'] = f"{float(spec['fade_in']):.2f}"
        if spec.get('fade_out'):
            base['T_TEXTCTRL_Fadeout'] = f"{float(spec['fade_out']):.2f}"
        if spec.get('buffer'):
            base['B_CHOICE_BufferStyle'] = spec['buffer']
        return ','.join(f'{k}={v}' for k, v in base.items())

    # one plan entry -> placed effects ----------------------------------
    def expand(self, i, spec):
        where = f'effect {i + 1} ({spec.get("effect", "?")})'
        kind = spec.get('effect')
        if not kind:
            self.errors.append(f'{where}: no "effect"')
            return
        cat_name, _entry = catalog_effect(kind)
        if cat_name and cat_name != kind:      # SingleStrand, snowstorm -> the one name the checks below use
            kind = cat_name
            spec = dict(spec, effect=cat_name)
        tgt = spec.get('target') or spec.get('targets')
        cycle = spec.get('cycle_targets')
        if spec.get('target_by_label'):
            tgt = tgt or [x for v in spec['target_by_label'].values() for x in ([v] if isinstance(v, str) else v)]
        if not tgt and not cycle:
            self.errors.append(f'{where}: no "target"')
            return
        tgts = [tgt] if isinstance(tgt, str) else list(tgt or [])
        for t in tgts + [x for c in (cycle or []) for x in ([c] if isinstance(c, str) else c)]:
            self.known(t, where)
        # times: one span, or one hit per mark
        spans = []
        if 'at' in spec:
            marks = read_marks(self.rel(spec['at'])) if isinstance(spec['at'], str) else \
                [(float(x), float(x), '') for x in spec['at']]
            if spec.get('match'):
                rx = re.compile(spec['match'], re.I)
                marks = [m for m in marks if rx.search(m[2])]
            lo, hi = float(spec.get('from', 0)), float(spec.get('to', self.duration))
            marks = [m for m in marks if lo <= m[0] < hi][::int(spec.get('every', 1))]
            ln = spec.get('length', 0.25)
            for k, (s, e, lab) in enumerate(marks):
                if ln == 'label':
                    end = e if e > s else s + 0.25
                elif ln == 'next':
                    end = marks[k + 1][0] if k + 1 < len(marks) else min(hi, s + 1)
                else:
                    end = s + float(ln)
                spans.append((s + float(spec.get('offset', 0)), end, k, lab))
            if not spans:
                self.notes.append(f'{where}: no marks matched')
        else:
            if 'start' not in spec or 'end' not in spec:
                self.errors.append(f'{where}: needs "start" and "end", or "at"')
                return
            spans.append((float(spec['start']), float(spec['end']), 0, ''))
        by_label = spec.get('target_by_label')      # e.g. notes.txt "A4" -> the prop tuned to A
        for s, e, k, lab in spans:
            if by_label:
                key = re.sub(r'-?\d+$', '', (lab or '').split()[0] if lab else '')
                if key not in by_label:
                    continue
                here = by_label[key]
                here = [here] if isinstance(here, str) else list(here)
                colors = spec.get('cycle_colors')
                self.place(where, kind, spec, here, s, e, colors[k % len(colors)] if colors else spec.get('colors'))
                continue
            here = cycle[k % len(cycle)] if cycle else tgts
            here = [here] if isinstance(here, str) else list(here)
            colors = spec.get('cycle_colors')
            colors = colors[k % len(colors)] if colors else spec.get('colors')
            sized = spec
            if spec.get('size_from_label'):
                # e.g. wubs.txt labels "wub 0.83": scale params by that number, so bigger swells grow bigger
                num = re.findall(r'[-+]?\d*\.?\d+', lab or '')
                z = max(0.0, min(1.0, float(num[-1]))) if num else 1.0
                sized = dict(spec, params=dict(spec.get('params') or {}))
                for key, (lo, hi) in spec['size_from_label'].items():
                    v = lo + (hi - lo) * z
                    if key == 'brightness':
                        sized['brightness'] = v
                    else:
                        sized['params'][key] = round(v) if isinstance(lo, int) and isinstance(hi, int) else round(v, 2)
            self.place(where, kind, sized, here, s, e, colors)

    def place(self, where, kind, spec, targets, s, e, colors):
        given = colors is not None
        colors = self.colors(colors, where)
        each = spec.get('each', 'auto')
        order = spec.get('order', 'left_to_right')
        stagger = float(spec.get('stagger', 0))
        flat = []
        for t in targets:
            if t not in self.models and t not in self.groups and '/' not in t:
                continue
            if t in self.groups:
                expand = each is True or (each == 'auto' and (kind in EDGE_ONLY_ON_GROUPS or stagger)
                                          and not spec.get('buffer'))
                if each == 'auto' and expand:
                    self.notes.append(f'{where}: {kind} on group "{t}" drawn per prop (a group canvas would light '
                                      f'only its outer edge); set "each": false to keep it on the group')
                if each is False and kind in EDGE_ONLY_ON_GROUPS and not spec.get('buffer'):
                    self.notes.append(f'TRAP {where}: {kind} on group "{t}" lights only the edge of the group canvas; '
                                      f'use "each": true or "buffer": "Per Model Default"')
                dmx = [m for m in self.groups[t]['models'] if self.models.get(m, {}).get('dmx')]
                if dmx and expand:
                    self.notes.append(f'{where}: left out DMX fixture(s) {", ".join(dmx)} of group "{t}" (pixel '
                                      f'effects would drive their pan, tilt and colour channels)')
                elif dmx:
                    self.notes.append(f'TRAP {where}: group "{t}" includes DMX fixture(s) {", ".join(dmx)}: a pixel '
                                      f'effect on the group drives their pan, tilt and colour channels. Ask the owner to '
                                      f'take them out of the group in xLights, or use "each": true')
                flat += [m for m in self.members(t, order) if m not in dmx] if expand else [t]
            else:
                if self.models.get(t, {}).get('dmx'):
                    self.notes.append(f'TRAP {where}: "{t}" is a DMX fixture; this skill does not sequence DMX yet '
                                      f'(its channels are pan, tilt, colour and dimmer). Only place what the owner gave you')
                flat.append(t)
        flat = list(dict.fromkeys(flat))
        self.pref_checks(where, kind, targets, flat)
        flat = [n for n in flat if n not in self.not_installed or n in targets]   # group members not up this year
        if not flat:
            return
        settings = self.settings_text(spec, where)
        prio = int(spec.get('priority', 0))
        for j, name in enumerate(flat):
            a = s + stagger * j
            b = e + (stagger * j if spec.get('stagger_end', False) else 0)   # by default all end on the bar line
            a_ms, b_ms = self.ms(a), self.ms(b)
            if b_ms <= a_ms:
                continue
            here_settings, cols = settings, colors
            if kind == 'Faces':
                here_settings, version = self.face_look(where, name, settings, spec)
                cols = self.face_colours(where, name, colors, given, version)
            pal = self.palette_text(cols, float(spec.get('brightness', 100)), spec.get('follow_music', False), a_ms, b_ms,
                                    env=self.env_for(spec))
            self.placed.append((name, a_ms, b_ms, kind, here_settings, pal, prio, where))
            self.trap_checks(where, kind, name, spec, cols, a_ms, b_ms)

    def face_look(self, where, name, settings, spec):
        """The face version (face definition) and outline state a Faces effect uses on this prop.

        A singing prop can carry several versions (Santa, Santa Warm, Santa No Brows; a bulb in Blue, Red or
        plain), and "Default" is simply the first one in the layout. A tester's bulbs sang in the song's
        colours because the first version was the plain one, and his Santa came out amber from the Warm one.
        So: the version and outline state the owner uses for this face (preferences "faces", read from
        their sequences by face-colours) unless the plan names one; a name the prop does not have is an
        error; and picking a version that paints in the song's colours while the prop has ones with their
        own colours is reported. Returns (settings, the version name as on the prop, or None)."""
        model = name.split('/', 1)[0]
        m = self.models.get(model) or {}
        faces = m.get('faces') or []
        if not faces:
            return settings, None
        rec = (self.prefs.get('faces') or {}).get(model) or {}
        said = self.__dict__.setdefault('_face_look_said', set())
        smap = settings_map(settings)
        add = []
        version = smap.get('E_CHOICE_Faces_FaceDefinition')
        mine = rec.get('face_definition')
        if mine and mine not in faces and mine not in ('Default', 'Rendered'):
            if (model, 'gone') not in said:
                self.notes.append(f'OWNER {where}: "{model}" has no face version "{mine}" any more (preferences '
                                  f'"faces"); its versions are {", ".join(faces)}. Ask the owner which one to use')
                said.add((model, 'gone'))
            mine = None
        if version is None and mine:
            version = mine
            add.append(f'E_CHOICE_Faces_FaceDefinition={mine}')
            if (model, 'version') not in said:
                self.notes.append(f'{where}: Faces on "{model}" uses its "{mine}" version (preferences "faces")')
                said.add((model, 'version'))
        elif version is not None and mine and version != mine and (model, 'other') not in said:
            self.notes.append(f'OWNER {where}: Faces on "{model}" uses the "{version}" version; the owner sings it '
                              f'with "{mine}". Leave the face version out to keep theirs, unless they asked')
            said.add((model, 'other'))
        if version is not None and version not in faces and version not in ('Default', 'Rendered'):
            self.errors.append(f'{where}: "{model}" has no face version "{version}" (its versions: '
                               f'{", ".join(faces)})')
            return settings, None
        actual = faces[0] if version in (None, 'Default') else version
        own = m.get('face_own_colours') or []
        if (version != 'Rendered' and actual not in own and own and not rec.get('colours')
                and (model, 'plain') not in said):
            how = f'"{version}" picks' if version else 'with no face version named, xLights uses'
            self.notes.append(f'OWNER {where}: on "{model}", {how} "{actual}", which paints in the effect\'s '
                              f'colours; this prop also has {", ".join(own)} with colours of their own. Ask the owner '
                              f'which version they sing it with, or read it from their sequences (xsq_tool.py '
                              f'face-colours <their .xsq> --into preferences.json)')
            said.add((model, 'plain'))
            self.__dict__.setdefault('_face_said', set()).add(model)   # covers the "no colours on record" note
        elif version is None and len(faces) > 1 and not mine and (model, 'which') not in said:
            self.notes.append(f'OWNER {where}: "{model}" has {len(faces)} face versions ({", ".join(faces)}) and none '
                              f'is on record; xLights uses the first, "{faces[0]}". Ask the owner which one they use')
            said.add((model, 'which'))
        state = smap.get('E_CHOICE_Faces_UseState')
        states = m.get('states') or []
        outline_asked = self.plan_sets(spec, 'E_CHECKBOX_Faces_Outline')
        if (state is None and rec.get('outline_state')
                and (not outline_asked or smap.get('E_CHECKBOX_Faces_Outline') == '1')):
            if rec['outline_state'] in states:
                # the state lights only with Show outline on, and the panel default is off
                smap.pop('E_CHECKBOX_Faces_Outline', None)
                add.append('E_CHECKBOX_Faces_Outline=1')
                add.append(f'E_CHOICE_Faces_UseState={rec["outline_state"]}')
                if (model, 'state') not in said:
                    self.notes.append(f'{where}: Faces on "{model}" lights its outline from the '
                                      f'"{rec["outline_state"]}" state (preferences "faces")')
                    said.add((model, 'state'))
            elif (model, 'state gone') not in said:
                self.notes.append(f'OWNER {where}: "{model}" has no state "{rec["outline_state"]}" any more '
                                  f'(preferences "faces"); the outline uses the face version\'s own outline')
                said.add((model, 'state gone'))
        elif state and state not in states:
            self.errors.append(f'{where}: "{model}" has no state "{state}" for the face outline (its states: '
                               f'{", ".join(states) or "none"})')
        # Show outline: the panel default is off, which leaves a singing bulb as floating eyes and a mouth
        # (a tester's bulbs lost their red, green and blue bodies). On unless the plan or the owner says off.
        if (not outline_asked and 'E_CHECKBOX_Faces_Outline=1' not in add and rec.get('outline') is not False
                and smap.get('E_CHECKBOX_Faces_Outline') != '1'):
            smap.pop('E_CHECKBOX_Faces_Outline', None)
            add.append('E_CHECKBOX_Faces_Outline=1')
        if not add:
            return settings, actual
        return ','.join([f'{k}={v}' for k, v in smap.items()] + add), actual

    @staticmethod
    def plan_sets(spec, key):
        """True if the plan itself (its params or copied settings) sets this xLights key."""
        if key in settings_map(spec.get('settings', '')):
            return True
        _, entry = catalog_effect(spec.get('effect', ''))
        for k in (spec.get('params') or {}):
            if k == key or (entry and not re.match(r'[ETBC]_', k) and catalog_key(entry, k) == key):
                return True
        return False

    def face_colours(self, where, name, colors, given, version=None):
        """The colours a Faces effect paints with. xLights colours a face from the effect's palette (1 mouth,
        2 eyes, 3 outline, 4 outline 2) unless its face definition sets its own colours, so giving a face
        the song's colours repaints it: a white Santa turns orange, a blue bulb sings in red."""
        model = name.split('/', 1)[0]
        m = self.models.get(model) or {}
        if not m.get('faces'):
            return colors
        if version and version in (m.get('face_own_colours') or []):
            return colors                     # this face version brings its own colours
        if not version and m.get('face_own_colours') and set(m['face_own_colours']) >= set(m['faces']):
            return colors                     # every face definition brings its own colours
        own = [c.upper() for c in ((self.prefs.get('faces') or {}).get(model) or {}).get('colours') or []]
        said = self.__dict__.setdefault('_face_said', set())
        if own and not given:
            if model not in said:
                self.notes.append(f'{where}: Faces on "{model}" painted in its own colours {" ".join(own)} '
                                  f'(preferences "faces")')
                said.add(model)
            return own[:8]
        if own and colors[:len(own)] != own[:len(colors)]:
            self.notes.append(f'OWNER {where}: Faces on "{model}" would paint it {" ".join(colors)}, not its own '
                              f'colours {" ".join(own)} ({", ".join(FACE_PARTS[:len(own)])}). Leave "colors" out '
                              f'to keep its own, unless the owner asked for this')
        elif not own and model not in said:
            self.notes.append(f'{where}: "{model}" has no colours on record and its face definition does not set '
                              f'its own, so this Faces effect paints it {" ".join(colors)} (1 mouth, 2 eyes, 3 outline, '
                              f'4 outline 2). Read them from the owner\'s sequences (xsq_tool.py face-colours '
                              f'<their .xsq> --into preferences.json) or ask the owner what colour each part is')
            said.add(model)
        return colors

    def pref_checks(self, where, kind, targets, flat):
        props = self.prefs.get('props', {})
        names = list(dict.fromkeys(list(targets) + flat))
        for n in names:
            if n in self.not_installed and n in targets:
                self.notes.append(f'OWNER {where}: "{n}" is marked not installed; do not sequence it')
            elif n in self.not_installed:
                self.notes.append(f'{where}: "{n}" is marked not installed; left out of the group')
        never_any = [x.lower() for x in self.prefs.get('never_effects', [])]
        if kind.lower() in never_any:
            self.notes.append(f'OWNER {where}: the owner never wants {kind} anywhere (rated in the sampler)')
        if not props:
            return
        seen = set()
        for n in names:
            # what the owner said about this effect on this prop in the sampler: settings to move away from
            for src in [n] + [g for g, e in props.items() if e.get('kind') == 'group' and n in e.get('members', [])]:
                for r in (props.get(src) or {}).get('ratings', []):
                    tune = [x for x in r.get('rating', []) if x.startswith('too ')]
                    if r.get('effect', '').lower() == kind.lower() and (tune or r.get('words')) \
                            and (src, r.get('variant'), 'rated') not in seen:
                        seen.add((src, r.get('variant'), 'rated'))
                        sets = ', '.join(f'{short_name(k)}={v}' for k, v in r.get('settings', {}).items()) or 'xLights defaults'
                        self.notes.append(f'owner rated {kind} on "{src}" ({sets}): {", ".join(r.get("rating", []))}'
                                          + (f' - "{r["words"]}"' if r.get('words') else '') + f' ({where})')
        for n in names:
            chain = [n] + [g for g, e in props.items() if e.get('kind') == 'group' and n in e.get('members', [])]
            for src in chain:
                e = props.get(src) or {}
                if kind.lower() in [x.lower() for x in e.get('never', [])] and (src, 'never') not in seen:
                    seen.add((src, 'never'))
                    self.notes.append(f'OWNER {where}: the owner never wants {kind} on "{src}"'
                                      + (f' (applies to "{n}")' if src != n else ''))
                if kind.lower() in [x.lower() for x in e.get('avoid', [])] and (src, 'avoid') not in seen:
                    seen.add((src, 'avoid'))
                    self.notes.append(f'owner prefers to avoid {kind} on "{src}" ({where}); use it only with a reason')

    def trap_checks(self, where, kind, name, spec, colors, a_ms, b_ms):
        m = self.models.get(name)
        params = spec.get('params') or {}

        def direction(effect, default):
            # the preset name, the short name or the raw key, whichever the plan used
            for k in ('direction', f'{effect}_Direction', f'E_CHOICE_{effect}_Direction'):
                if k in params:
                    return str(params[k])
            return default
        if m and m.get('one_row') and kind == 'Fill' and direction('Fill', 'Up').lower() in ('up', 'down'):
            self.notes.append(f'TRAP {where}: Fill {direction("Fill", "Up")} on one-row prop "{name}" renders '
                              f'nothing; use Left/Right, or a Single Strand')
        if kind == 'Bars' and m and m.get('one_row') and direction('Bars', 'up').lower() in ('up', 'down'):
            self.notes.append(f'TRAP {where}: Bars {direction("Bars", "up")} on one-row prop "{name}" '
                              f'shows as one blink; use left/right')
        floor = self.prefs.get('min_moving_pixels')
        if floor and m and m.get('nodes'):
            px = None
            if kind == 'Single Strand':
                pct = float(params.get('size', params.get('color_mix', settings_map(spec.get('settings', '')).get('E_SLIDER_Color_Mix1', 10))))
                px = m['nodes'] * pct / 100 / max(1, int(params.get('chases', 1)))
            elif kind == 'Marquee':
                px = float(params.get('band', settings_map(spec.get('settings', '')).get('E_SLIDER_Marquee_Band_Size', 3)))
            if px is not None and px < float(floor):
                self.notes.append(f'OWNER {where}: {kind} on "{name}" moves about {px:.0f} pixels; the owner wants '
                                  f'no movement smaller than {floor} pixels (raise the chase size or band)')
        if m and m['role'] == 'window_or_door' and kind in ('Meteors', 'Curtain'):
            self.notes.append(f'TRAP {where}: {kind} inside window/door outline "{name}" reads thin or almost '
                              f'nothing on an outline; Single Strand, Marquee or Bars move inside the frame better')
        if kind in BLENDING and '#FFFFFF' in colors and any(c[1:3] > 'C0' and c[3:5] < '40' and c[5:7] < '60'
                                                            for c in colors if c != '#FFFFFF'):
            self.notes.append(f'{where}: {kind} blends white into red on "{name}" -> pink on the house; '
                              f'pick colours that do not blend off-palette')
        if kind in MOVING and (b_ms - a_ms) < 500 and not spec.get('hit') and 'at' not in spec:
            self.notes.append(f'{where}: moving {kind} on "{name}" lasts {(b_ms - a_ms) / 1000:.2f} s; moving looks '
                              f'need about a bar to read')

    def spare_faces(self):
        """A group effect draws over the Faces effect of every prop in the group: a 0.2 s white hit on a third
        of the house blanked an owner's singing quartets eight times. An On effect looks the same drawn per
        prop, so it moves to the group's other props; anything else is reported."""
        sing = {}
        for name, a, b, kind, *_ in self.placed:
            if kind == 'Faces':
                for m in (self.members(name, None) if name in self.groups else [name]):
                    sing.setdefault(m.split('/', 1)[0], []).append((a, b))
        out, spared, over = [], {}, {}
        for x in self.placed:
            name, a, b, kind, *_ = x
            faces = [] if kind == 'Faces' or name not in self.groups else sorted(
                {m.split('/', 1)[0] for m in self.members(name, None)
                 if any(s < b and e > a for s, e in sing.get(m.split('/', 1)[0], []))})
            if faces and kind == 'On':
                rest = [m for m in dict.fromkeys(self.members(name, None)) if m.split('/', 1)[0] not in faces
                        and not self.models.get(m, {}).get('dmx') and m not in self.not_installed]
                out += [(m, *x[1:]) for m in rest]
                spared.setdefault((name, tuple(faces)), []).append(a)
                continue
            if faces:
                over.setdefault((x[7], kind, name, tuple(faces)), []).append(a)
            out.append(x)
        self.placed = out
        for (name, faces), at in spared.items():
            self.notes.append(f'{len(at)} On effect(s) on group "{name}" drawn on its other props, so they do not '
                              f'blank the singing face(s) {", ".join(faces)}')
        for (where, kind, name, faces), at in over.items():
            self.notes.append(f'TRAP {where}: {kind} on group "{name}" covers the singing face(s) {", ".join(faces)} '
                              f'(first at {at[0] / 1000:.1f} s). Target the group\'s other props instead')

    def run(self):
        for i, spec in enumerate(self.p.get('effects', [])):
            self.expand(i, spec)
        self.spare_faces()
        self.lyric_els = {}
        for tr in self.p.get('timing', []):
            if not self.rel(tr['file']).exists():
                self.errors.append(f'timing track "{tr.get("name")}": {tr["file"]} not found')
            elif tr.get('lyrics'):
                # broken down now, so a check reports a missing dictionary and the build prints the summary
                el = ET.Element('Element', type='timing', name=tr['name'])
                lyric_layers(self, el, read_marks(self.rel(tr['file'])), tr)
                self.lyric_els[tr['name']] = el


# ---------------------------------------------------------------- write


SKELETON_VERSION = '2024.01'   # only when the layout names no version; normally the layout's own is used
SKELETON = '''<?xml version="1.0" encoding="UTF-8"?>
<xsequence BaseChannel="0" ChanCtrlBasic="0" ChanCtrlColor="0" FixedPointTiming="1" ModelBlending="true">
  <head><version>2024.01</version><author/><author-email/><author-website/><song/><artist/><album/><MusicURL/>
  <comment/><sequenceTiming>25 ms</sequenceTiming><sequenceType>Media</sequenceType><mediaFile/>
  <sequenceDuration>0</sequenceDuration><imageDir/></head>
  <ColorPalettes/><EffectDB/><DataLayers/><DisplayElements/><ElementEffects/><TimingTags/>
</xsequence>'''


def version_key(v):
    return tuple(int(x) for x in re.findall(r'\d+', str(v))[:3]) or (0,)


def layout_version(show):
    """The xLights version that last saved the owner's layout (its models' SourceVersion), or None.
    A new sequence is stamped with it: xLights rewrites settings of effects in a sequence that claims an
    older version (Fan, Galaxy and Shockwave lose Scale to Buffer before 2025.04), so stamping an old
    version makes recipes render differently from what they say."""
    try:
        root = ET.parse(Path(show) / 'xlights_rgbeffects.xml').getroot()
    except (ET.ParseError, OSError):
        return None
    vs = [m.get('SourceVersion') for m in root.iter('model') if m.get('SourceVersion')]
    vs += [root.get('version')] if root.get('version') else []
    return max(vs, key=version_key) if vs else None


def installed_version():
    """The version of the xLights on this computer, where it can be read (macOS app bundle), else None."""
    plist = Path('/Applications/xLights.app/Contents/Info.plist')
    try:
        m = re.search(r'CFBundleShortVersionString</key>\s*<string>([^<]+)<', plist.read_text(errors='ignore'))
        if m:
            return m.group(1).strip()
    except OSError:
        pass
    if sys.platform.startswith('win'):
        for exe in ('C:/Program Files/xLights/xLights.exe', 'C:/Program Files (x86)/xLights/xLights.exe'):
            if not Path(exe).exists():
                continue
            try:
                r = subprocess.run(['powershell', '-NoProfile', '-Command',
                                    f"(Get-Item '{exe}').VersionInfo.ProductVersion"],
                                   capture_output=True, text=True, timeout=20)
                m = re.match(r'\s*(\d{4}\.\d+(?:\.\d+)?)', r.stdout)
                if m:
                    return m.group(1)
            except (OSError, subprocess.SubprocessError):
                pass
    return None


VERSION_FORMAT = re.compile(r'^\d{4}\.\d{1,2}(\.\d{1,3})?$')


def new_sequence_version(show, given=None):
    """(version to stamp, note or None, error or None). Never newer than the xLights that will open it: a
    sequence claiming a future version skips the setting upgrades the older xLights would apply.
    given is the plan's "xlights_version", the owner's own xLights (Help > About)."""
    lay, inst = layout_version(show), installed_version()
    if given is not None:
        g = str(given).strip()
        if not VERSION_FORMAT.match(g):
            return None, None, (f'"xlights_version": "{g}" is not an xLights version; use the one in xLights\' '
                                f'Help > About, like "2025.13"')
        if inst and version_key(g) > version_key(inst):
            return None, None, (f'"xlights_version": "{g}" is newer than the xLights {inst} on this computer; '
                                f'use the owner\'s version from Help > About')
        return g, None, None
    v = max(lay or '', SKELETON_VERSION, key=version_key)
    if inst and version_key(v) > version_key(inst):
        return inst, (f'the layout was saved by xLights {lay}, newer than the xLights {inst} on this computer; '
                      f'the sequence is marked {inst}. Open it with the xLights that saves this layout'), None
    if not inst and version_key(v) > version_key(SKELETON_VERSION):
        return None, None, (f"can't read which xLights is installed here, and the layout was saved by xLights {lay}. "
                            f'Ask the owner for their version (xLights Help > About) and put it in the plan as '
                            f'"xlights_version", so the sequence is never marked newer than their xLights')
    return v, None, None


# effects whose settings xLights rewrites when the sequence's version is older (from the xLights source)
VERSION_RULES = {'Fan': ('2025.04', 'Scale to Buffer is turned off'),
                 'Galaxy': ('2025.04', 'Scale to Buffer is turned off'),
                 'Shockwave': ('2025.04', 'Scale to Buffer is turned off')}


LETTER_MOUTHS = {'a': 'AI', 'i': 'AI', 'y': 'E', 'e': 'E', 'o': 'O', 'u': 'U', 'w': 'WQ', 'm': 'MBP', 'b': 'MBP',
                 'p': 'MBP', 'f': 'FV', 'v': 'FV', 'l': 'L'}


def word_mouths(word, words):
    """The mouth shapes for one sung word, from xLights' own dictionary; a word it lacks ("i'ma", a
    made-up ad-lib) gets shapes guessed from its letters, so it still moves."""
    w = re.sub(r"[^a-z']", '', word.lower()).strip("'")
    if w in words:
        return [m for m in words[w] if m != '?'] or ['etc']
    out = []
    for ch in w.replace("'", ''):
        m = LETTER_MOUTHS.get(ch, 'etc')
        if not out or out[-1] != m:
            out.append(m)
    while len(out) > 1 and out[-1] == 'etc':
        out.pop()
    return out[:5] or ['etc']


VOWEL_SHAPES = {'AI', 'E', 'O', 'U'}


def mouth_spans(mouths, a, b, cuts=(), frame=25):
    """[(shape, start, end)] ms for one sung word: consonants are quick and the vowel holds, the way people sing.
    cuts: the starts of the word's later syllables. Without them the early syllables are short and the last holds."""
    syl = [[]]
    for m in mouths:                                     # a syllable starts on the consonant before its vowel
        if m in VOWEL_SHAPES and any(x in VOWEL_SHAPES for x in syl[-1]) and syl[-1][-1] not in VOWEL_SHAPES:
            syl.append([syl[-1].pop()])
        syl[-1].append(m)
    cuts = [c for c in cuts if a < c < b]
    if len(cuts) != len(syl) - 1:
        step = min(220, (b - a) / len(syl))
        cuts = [a + step * k for k in range(1, len(syl))]
    edge, out = [a, *cuts, b], []
    for ms, s, e in zip(syl, edge, edge[1:]):
        room = max(1, int((e - s) // frame))
        while len(ms) > room:                            # too short for every shape: the vowel stays
            i = next((i for i in range(len(ms) - 1, -1, -1) if ms[i] not in VOWEL_SHAPES), len(ms) - 1)
            ms = ms[:i] + ms[i + 1:]
        hold = [i for i, m in enumerate(ms) if m in VOWEL_SHAPES] or [0]
        quick = min(75, 0.5 * (e - s) / max(1, len(ms) - 1))
        lens = [quick] * len(ms)
        lens[hold[-1]] = (e - s) - quick * (len(ms) - 1)
        t = s
        for m, n in zip(ms, lens):
            out.append([m, t, t + n])
            t += n
    snap = lambda x: int(round(x / frame)) * frame
    out = [[m, snap(x), snap(y)] for m, x, y in out]
    out[0][1], out[-1][2] = a, b
    return [(m, x, y) for m, x, y in out if y > x]


def read_syllables(path):
    """{start: [starts of the word's later syllables]} in seconds, from a word file's fourth column."""
    out = {}
    for line in Path(path).read_text().splitlines():
        c = line.split('\t')
        if len(c) > 3 and re.fullmatch(r'[\d. ]+', c[3].strip()):
            out[float(c[0])] = [float(x) for x in c[3].split()]
    return out


def lyric_layers(P, el, marks, tr):
    """A singing-face timing track the way xLights' Breakdown Phrases and Breakdown Words make it:
    phrases, words, and the phoneme row a Faces effect reads: each word's mouth shapes from xLights' own
    dictionary, on its syllables where the word file gives them, with the vowel held. Without the phoneme row the mouth stays at rest."""
    from vocal_check import find_dict, load_dict
    d = find_dict(P.rel(tr['dict']) if tr.get('dict') else None)
    if not d:
        P.errors.append(f'timing track "{tr["name"]}": xLights\' phoneme dictionary not found; give "dict" (the '
                        f'folder with standard_dictionary and phoneme_mapping from the xLights install)')
        return
    words = load_dict(d)
    gap = float(tr.get('phrase_gap', 0.75))
    spans, cursor, later = [], 0, read_syllables(P.rel(tr['file']))
    cuts = {}
    for s, e, lab in marks:
        a = max(cursor, P.ms(s))
        b = max(P.ms(e) if e > s else a + 250, a + P.frame_ms)
        spans.append((a, b, (lab or '').strip()))
        cuts[a] = [x * 1000 for x in later.get(s, [])]
        cursor = b
    phrases, cur = [], []
    for sp in spans:
        if cur and sp[0] - cur[-1][1] > gap * 1000:
            phrases.append(cur)
            cur = []
        cur.append(sp)
    if cur:
        phrases.append(cur)
    lp, lw, lph = (ET.SubElement(el, 'EffectLayer') for _ in range(3))
    guessed = Counter()
    for ph in phrases:
        ET.SubElement(lp, 'Effect', label=' '.join(w for _, _, w in ph), startTime=str(ph[0][0]),
                      endTime=str(ph[-1][1]))
        for a, b, w in ph:
            ET.SubElement(lw, 'Effect', label=w, startTime=str(a), endTime=str(b))
            if re.sub(r"[^a-z']", '', w.lower()).strip("'") not in words:
                guessed[w.lower()] += 1
            for m, x, y in mouth_spans(word_mouths(w, words), a, b, cuts[a], P.frame_ms):
                ET.SubElement(lph, 'Effect', label=m, startTime=str(x), endTime=str(y))
    P.notes.append(f'timing track "{tr["name"]}": {len(phrases)} phrases, {len(spans)} words, broken into mouth '
                   f'shapes from xLights\' dictionary' + (f'; shapes guessed from the letters for: '
                                                          f'{", ".join(sorted(guessed))}' if guessed else ''))


def layer_assign(new, existing_layers):
    """new: [(a, b, prio, payload)]. Returns {layer offset: [...]} for new layers: higher priority on top,
    never overlapping inside a layer. Existing layers are never touched."""
    bands = defaultdict(list)
    for item in new:
        bands[item[2]].append(item)
    out = []
    for prio in sorted(bands, reverse=True):
        lanes = []
        for item in sorted(bands[prio], key=lambda x: (x[0], x[1])):
            for lane in lanes:
                if lane[-1][1] <= item[0]:
                    lane.append(item)
                    break
            else:
                lanes.append([item])
        out += [(prio, lane) for lane in lanes]
    return out


def build(plan_path, check_only=False, force=False):
    P = Plan(plan_path)
    P.run()
    if P.base:
        P.seq_version = ET.parse(P.base).getroot().findtext('head/version') or ''
    else:
        v, note, err = new_sequence_version(P.show, P.p.get('xlights_version'))
        P.seq_version = v or SKELETON_VERSION
        if note:
            P.notes.append(note)
        if err:
            P.errors.append(err)
    for kind, (since, what) in VERSION_RULES.items():
        if version_key(P.seq_version) < version_key(since) and any(
                str(e.get('effect', '')).lower() == kind.lower() for e in P.p.get('effects', [])):
            P.notes.append(f'{kind}: the sequence is marked as made by xLights {P.seq_version}, so xLights opens '
                           f'it with {what} on every {kind} effect (it does that below {since}); radius and size '
                           f'settings then count pixels, not percent of the prop. Re-save the base in a newer xLights '
                           f'first, or size them in pixels')
    P.notes, P.errors = list(dict.fromkeys(P.notes)), list(dict.fromkeys(P.errors))
    for n in P.notes:
        print('note:', n)
    if P.errors:
        for e in P.errors:
            print('ERROR:', e)
        sys.exit(1)
    print(f'{len(P.placed)} effects on {len({x[0] for x in P.placed})} rows; '
          f'{sum(n.startswith("TRAP") for n in P.notes)} traps flagged'
          + (f'; {sum(n.startswith("OWNER") for n in P.notes)} against the owner\'s preferences' if P.prefs else ''))
    if check_only:
        return
    if not P.out:
        die('set "out" in the plan')
    draft = is_draft(P.out)
    if P.out.exists() and not (force or draft):
        die(f'{P.out} exists. Build into your working draft (a name with "draft" in it, e.g. "Song - AI draft.xsq"), '
            f'or pick a new numbered name; never overwrite a numbered or approved sequence')
    if P.base and P.base.resolve() == P.out.resolve():
        die('"out" must differ from "base": the base is the owner\'s save')
    if draft and P.out.exists():
        auto = P.out.with_suffix('.xbkp')
        if auto.exists() and auto.stat().st_mtime > P.out.stat().st_mtime:
            die(f'The owner has edited the draft in xLights ({auto.name} is newer). Ask them to save it, then use their '
                f'save as "base" and build into the draft again.')
        if xlights_running() and '.ai-draft' not in P.out.resolve().parent.parts:
            die(f'xLights is open, and nothing proves it doesn\'t have {P.out.name} open. Keep the working draft in the '
                f'show folder\'s hidden ".ai-draft" folder (xLights\' Open dialog doesn\'t show it, and the owner only ever '
                f'opens numbered versions), or close xLights first.')
    elif P.out.exists() and xlights_running():
        die(f'xLights is open, and {P.out.name} already exists. xLights rewrites the whole sequence when it saves, so '
            f'overwriting a file it may have open loses work. Write a new numbered name, or close xLights first.')
    if P.base:
        auto = P.base.with_suffix('.xbkp')
        if auto.exists() and auto.stat().st_mtime > P.base.stat().st_mtime:
            die(f'{auto.name} (xLights\' autosave) is newer than {P.base.name}: the owner has unsaved changes in '
                f'xLights. Ask them to save (File > Save), then build again from the saved file.')

    tree = ET.parse(P.base) if P.base else ET.ElementTree(ET.fromstring(SKELETON))
    root = tree.getroot()
    head = root.find('head')
    if not P.base and version_key(P.seq_version) > version_key(head.findtext('version')):
        head.find('version').text = P.seq_version
    for key, val in (('sequenceTiming', f'{P.frame_ms} ms'), ('sequenceDuration', f'{P.duration:.3f}'.rstrip('0').rstrip('.')),
                     ('mediaFile', str(P.rel(P.p['media']).resolve()) if P.p.get('media') else None),
                     ('sequenceType', 'Animation' if not P.base and not P.p.get('media') else None),
                     ('song', P.p.get('song')), ('artist', P.p.get('artist')), ('comment', P.p.get('comment'))):
        if val is None or (P.base and key in ('sequenceTiming',)):
            continue
        node = head.find(key)
        if node is None:
            node = ET.SubElement(head, key)
        node.text = val
    db, pals = root.find('EffectDB'), root.find('ColorPalettes')
    display, effects = root.find('DisplayElements'), root.find('ElementEffects')
    db_index = {e.text: i for i, e in enumerate(db)}
    pal_index = {e.text: i for i, e in enumerate(pals)}

    def ref(text):
        if text not in db_index:
            ET.SubElement(db, 'Effect').text = text
            db_index[text] = len(db) - 1
        return str(db_index[text])

    def pref(text):
        if text not in pal_index:
            ET.SubElement(pals, 'ColorPalette').text = text
            pal_index[text] = len(pals) - 1
        return str(pal_index[text])

    rows = {el.get('name'): el for el in effects if el.get('type') == 'model'}
    shown = {el.get('name') for el in display}

    # timing tracks first (top of the grid)
    for tr in P.p.get('timing', []):
        name = tr['name']
        if any(el.get('name') == name and el.get('type') == 'timing' for el in effects):
            P.notes.append(f'timing track "{name}" already in the base; left as is')
            continue
        marks = read_marks(P.rel(tr['file']))
        el = ET.Element('Element', type='timing', name=name)
        if tr.get('lyrics'):
            el = P.lyric_els[name]
        else:
            layer = ET.SubElement(el, 'EffectLayer')
            cursor = 0
            for k, (s, e, lab) in enumerate(marks):
                a = max(cursor, P.ms(s))
                b = P.ms(e) if e > s else (P.ms(marks[k + 1][0]) if k + 1 < len(marks) else a + P.frame_ms)
                b = max(b, a + P.frame_ms)
                ET.SubElement(layer, 'Effect', label=lab or str(k + 1), startTime=str(a), endTime=str(b))
                cursor = b
        effects.insert(0, el)
        display.insert(0, ET.Element('Element', collapsed='false', type='timing', name=name, visible='true',
                                     views='Master View', active='false'))

    # model and group rows: groups before models, so per-prop effects draw over group looks
    by_row = defaultdict(list)
    for name, a, b, kind, st, pal, prio, origin in P.placed:
        by_row[name].append((a, b, prio, (kind, st, pal)))
    order = sorted(by_row, key=lambda n: (0 if n in P.groups else 1, P.x_of(n) if n not in P.groups else 0))
    first_model_row = next((i for i, el in enumerate(effects) if el.get('type') == 'model' and el.get('name') in P.models),
                           len(effects))
    first_model_disp = next((i for i, el in enumerate(display) if el.get('type') == 'model' and el.get('name') in P.models),
                            len(display))
    eid = 1 + max([int(e.get('id', 0)) for e in root.iter('Effect') if (e.get('id') or '').isdigit()] or [0])
    for name in order:
        is_group = name in P.groups
        # a submodel's effects live inside its parent model's row, in a SubModelEffectLayer named after it
        row_name, sub = (name.split('/', 1) if P.is_sub(name) else (name, None))
        if row_name not in rows:
            el = ET.Element('Element', type='model', name=row_name)
            if is_group:
                effects.insert(first_model_row, el)
                first_model_row += 1
            else:
                effects.append(el)
            rows[row_name] = el
        if row_name not in shown:
            d = ET.Element('Element', collapsed='false', type='model', name=row_name, visible='true')
            if is_group:
                display.insert(first_model_disp, d)
                first_model_disp += 1
            else:
                display.append(d)
            shown.add(row_name)
        el = rows[row_name]
        if sub is not None:
            if not el.findall('EffectLayer'):
                ET.SubElement(el, 'EffectLayer')      # xLights expects the parent's own (here empty) layer
            existing = [x for x in el.findall('SubModelEffectLayer') if x.get('name') == sub]
            lanes = layer_assign(by_row[name], existing)
            top = [lane for prio, lane in lanes if prio > 0]
            rest = [lane for prio, lane in lanes if prio <= 0]
            for x in existing:                        # high-priority lanes go above the owner's layers
                x.set('layer', str(int(x.get('layer', 0)) + len(top)))
            nxt = 1 + max([int(x.get('layer', 0)) for x in existing] or [len(top) - 1])
            numbered = [(k, lane) for k, lane in enumerate(top)] + \
                       [(nxt + k, lane) for k, lane in enumerate(rest)]
            for layer_no, lane in numbered:
                L = ET.SubElement(el, 'SubModelEffectLayer', layer=str(layer_no), name=sub)
                for a, b, _p, (kind, st, pal) in lane:
                    ET.SubElement(L, 'Effect', ref=ref(st), name=saved_name(kind), id=str(eid), startTime=str(a),
                                  endTime=str(b), palette=pref(pal))
                    eid += 1
            continue
        existing = el.findall('EffectLayer')
        lanes = layer_assign(by_row[name], existing)
        top = [lane for prio, lane in lanes if prio > 0]
        rest = [lane for prio, lane in lanes if prio <= 0]
        # new high-priority lanes go above everything already there; the rest below the owner's layers
        insert_at = list(el).index(existing[0]) if existing else 0
        for lane in top:
            L = ET.Element('EffectLayer')
            el.insert(insert_at, L)
            insert_at += 1
            for a, b, _p, (kind, st, pal) in lane:
                ET.SubElement(L, 'Effect', ref=ref(st), name=saved_name(kind), id=str(eid), startTime=str(a),
                              endTime=str(b), palette=pref(pal))
                eid += 1
        for lane in rest:
            L = ET.SubElement(el, 'EffectLayer')
            for a, b, _p, (kind, st, pal) in lane:
                ET.SubElement(L, 'Effect', ref=ref(st), name=saved_name(kind), id=str(eid), startTime=str(a),
                              endTime=str(b), palette=pref(pal))
                eid += 1
    if hasattr(ET, 'indent'):
        ET.indent(tree, space='  ')
    P.out.parent.mkdir(parents=True, exist_ok=True)
    tmp = P.out.with_name(P.out.stem + '.unverified.xsq')
    tree.write(tmp, encoding='UTF-8', xml_declaration=True)
    verify(tmp, P.base)          # exits, leaving only the .unverified file, if anything is wrong
    if P.out.exists():
        if draft:                # one step back is enough for a working draft: no pile of copies
            bak = P.out.with_name(P.out.stem + '.previous.xsq')
        else:                    # --force on a scratch file
            bak = P.out.with_name(P.out.name + '.bak-' + __import__('time').strftime('%Y%m%d-%H%M%S'))
        shutil.copy2(P.out, bak)
        print(f'kept the previous version as {bak.name}')
    shutil.move(str(tmp), str(P.out))
    print(f'wrote {P.out}')
    if draft:
        print('This is the working draft: build into it as often as you like, but never open it in xLights. When you '
              'show the owner a pass, or they approve one, save it as the next numbered version in the show folder: '
              'xsq_tool.py keep "<draft>" "<Song - AI v3.xsq>", and they open that.')
    elif xlights_running():
        print('xLights is open: open this NEW file there (File > Open). Do not let anyone edit a file xLights has '
              'open from outside xLights: it rewrites the whole sequence when it saves.')
    print('Next: open it in xLights and render (or headless: xLights --headless --show <folder> --media <dir> '
          '--outputdir <folder> <seq.xsq>), then run fseq_check.py on the .fseq and watch it with the audio.')


def verify(out, base):
    """Re-read the written file: refs valid, no overlaps inside a layer, base effects untouched."""
    root = ET.parse(out).getroot()
    problems = [p for p in layer_problems(root) if not base or p not in set(layer_problems(ET.parse(base).getroot()))]
    if base:
        def sig(r):
            db = [e.text for e in r.find('EffectDB')]
            pal = [e.text for e in r.find('ColorPalettes')]
            out = Counter()
            for el in r.find('ElementEffects'):
                for e in el.iter('Effect'):
                    out[(el.get('name'), e.get('name'), e.get('label'), e.get('startTime'), e.get('endTime'),
                         db[int(e.get('ref'))] if e.get('ref') else None,
                         pal[int(e.get('palette'))] if e.get('palette') else None)] += 1
            return out
        before, after = sig(ET.parse(base).getroot()), sig(root)
        lost = before - after
        if lost:
            problems.append(f'{sum(lost.values())} of the base sequence\'s effects changed or went missing')
    if problems:
        print('VERIFY FAILED:')
        for p in problems[:20]:
            print('  -', p)
        sys.exit(2)
    print(f'verified: settings and palettes resolve, no overlaps inside a layer'
          + (', every effect of the base is unchanged' if base else ''))


def layer_problems(root):
    ndb, npal = len(root.find('EffectDB')), len(root.find('ColorPalettes'))
    problems = []
    for el in root.find('ElementEffects'):
        for li, L in enumerate(el.findall('EffectLayer') + el.findall('SubModelEffectLayer')):
            last = -1
            for e in sorted(L.findall('Effect'), key=lambda e: int(e.get('startTime'))):
                s, t = int(e.get('startTime')), int(e.get('endTime'))
                # messages leave out the layer number, so a problem already in the base is recognised
                # even after new layers are inserted above it
                if t <= s:
                    problems.append(f'{el.get("name")}: empty effect at {s} ms')
                if s < last and el.get('type') != 'timing':
                    problems.append(f'{el.get("name")}: effects overlap inside one layer at {s} ms')
                last = max(last, t)
                if el.get('type') == 'model' and e.get('ref') is not None and int(e.get('ref')) >= ndb:
                    problems.append(f'{el.get("name")}: settings ref {e.get("ref")} out of range')
                if el.get('type') == 'model' and e.get('palette') is not None and int(e.get('palette')) >= npal:
                    problems.append(f'{el.get("name")}: palette {e.get("palette")} out of range')
    return problems


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    d = sub.add_parser('dump', help='list the effects of a sequence')
    d.add_argument('xsq')
    d.add_argument('--start', type=float)
    d.add_argument('--end', type=float)
    d.add_argument('--element', help='regex on the row name')
    d.add_argument('--grid', help='beats/bars label file: report how far starts sit from the grid')
    d.add_argument('--list', action='store_true', help='print every effect')
    d.add_argument('--settings', action='store_true', help='with --list, print each settings string too')
    d.add_argument('--csv')
    c = sub.add_parser('check', help='validate a plan without writing')
    c.add_argument('plan')
    b = sub.add_parser('build', help='write the sequence a plan describes')
    b.add_argument('plan')
    b.add_argument('--force', action='store_true', help='overwrite "out" (scratch files only)')
    e = sub.add_parser('effects', help='list every xLights effect, or the settings of one')
    e.add_argument('name', nargs='?')
    u = sub.add_parser('usage', help="which effects the owner's own sequences use, and on which props")
    u.add_argument('xsq', nargs='+')
    fc = sub.add_parser('face-colours', aliases=['face-colors'],
                        help="each singing face's own colours, face version and outline state, read from the "
                             "owner's own sequences")
    fc.add_argument('xsq', nargs='+')
    fc.add_argument('--into', help='preferences.json: save them as each face\'s "colours", "face_definition" and '
                                   '"outline_state" (never overwrites)')
    rc = sub.add_parser('recipes', help='settings recipes by moment and prop, e.g. recipes build "mega tree"')
    rc.add_argument('words', nargs='+')
    k = sub.add_parser('keep', help='save the working draft as a numbered version (when the owner sees or approves it)')
    k.add_argument('draft')
    k.add_argument('version')
    a = ap.parse_args()
    if a.cmd == 'keep':
        src, dst = Path(a.draft), Path(a.version)
        if not src.exists():
            die(f'{src} does not exist')
        if dst.exists():
            die(f'{dst} exists: numbered versions are never overwritten; pick the next number')
        if is_draft(dst):
            die('a numbered version must not have "draft" in its name')
        shutil.copy2(src, dst)
        print(f'kept {src.name} as {dst.name}; keep building into the draft')
    elif a.cmd == 'dump':
        dump(a)
    elif a.cmd == 'effects':
        show_effects(a.name)
    elif a.cmd == 'recipes':
        show_recipes(a.words)
    elif a.cmd == 'usage':
        usage(a.xsq)
    elif a.cmd in ('face-colours', 'face-colors'):
        face_colours(a.xsq, a.into)
    else:
        build(a.plan, check_only=(a.cmd == 'check'), force=getattr(a, 'force', False))


if __name__ == '__main__':
    main()
