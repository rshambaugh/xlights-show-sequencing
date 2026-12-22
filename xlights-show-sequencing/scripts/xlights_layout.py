#!/usr/bin/env python3
"""Read any xLights layout (the show folder's xlights_rgbeffects.xml and xlights_networks.xml) and
describe it: every model with its type, pixel count, start channel and channel count, every group
with its members, the singing faces, and where each prop sits left to right.

    python3 xlights_layout.py SHOW_FOLDER                         # print a summary
    python3 xlights_layout.py SHOW_FOLDER --json layout.json      # full description for planning
    python3 xlights_layout.py SHOW_FOLDER --csv models.csv        # name,start,channels,channels_per_node for fseq_check.py
    python3 xlights_layout.py SHOW_FOLDER --export "Export Models.csv"   # trust xLights' own export over the estimates

Nothing here is specific to one house. Section and role names are HINTS from model and group names
and positions; confirm them with the show owner and write the real ones into SHOW_PLAYBOOK.md.

Channel numbers: xLights stores each model's start channel as a number, "!Controller:N",
">Model:N" / "@Model:N" (chained after / at another model) or "#Universe:N". This resolves all of
those. Pixel counts come from the model's own attributes (old parm1/parm2/parm3 or the newer named
attributes) and, for Custom models, from the grid itself. For exotic models (DMX moving heads,
images, meshes) the count is estimated from the gap to the next model and marked "estimated". When
in doubt, export the model list from xLights (Layout tab -> right-click the model list -> Export
Models, or Controllers -> Export) and pass it with --export: its numbers win.
No dependencies beyond the Python 3 standard library.
"""
import argparse
import csv
import json
import re
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

# ---------------------------------------------------------------- pixel counts

def _int(m, *names, default=None):
    for n in names:
        v = m.get(n)
        if v not in (None, ''):
            try:
                return int(float(v))
            except ValueError:
                pass
    return default


def channels_per_node(string_type):
    s = (string_type or 'RGB Nodes').lower()
    if 'rgbw' in s or '4 channel' in s:
        return 4
    if 'single color' in s or 'strobe' in s or s.startswith('node single') or 'single colour' in s:
        return 1
    return 3


def custom_nodes(m):
    """Distinct node numbers in a Custom model grid (old CustomModel or new CustomModelCompressed)."""
    comp = m.get('CustomModelCompressed')
    if comp:
        nodes = {p.split(',')[0] for p in comp.split(';') if p.strip()}
        return len({n for n in nodes if n.strip().isdigit() and int(n) > 0})
    grid = m.get('CustomModel')
    if grid:
        nums = {int(x) for x in re.findall(r'\d+', grid) if int(x) > 0}
        return len(nums)
    return None


def node_count(m):
    """Pixels (nodes) in one model, or None when the type needs an estimate."""
    t = (m.get('DisplayAs') or '').strip()
    p1, p2, p3 = _int(m, 'parm1'), _int(m, 'parm2'), _int(m, 'parm3')
    strings = _int(m, 'NumStrings', 'parm1')
    per = _int(m, 'NodesPerString', 'parm2')
    if t == 'Custom':
        return custom_nodes(m)
    if t.startswith('Tree') or t in ('Matrix', 'Horiz Matrix', 'Vert Matrix', 'Star', 'Circle', 'Wreath',
                                     'Sphere', 'Icicles', 'Single Line', 'Spinner'):
        if t == 'Spinner':
            arms = _int(m, 'ArmsPerString', 'parm3', default=1)
            return (strings or 1) * (per or 0) * arms if per else None
        if t == 'Icicles':
            per = _int(m, 'LightsPerString', 'NodesPerString', 'parm2')
        if strings and per:
            return strings * per
        return None
    if t == 'Arches':
        a, n = _int(m, 'NumArches', 'parm1'), _int(m, 'NodesPerArch', 'parm2')
        return a * n if a and n else None
    if t == 'Candy Canes':
        c, n = _int(m, 'NumCanes', 'parm1'), _int(m, 'NodesPerCane', 'parm2')
        return c * n if c and n else None
    if t == 'Poly Line':
        # old files: parm2 is the total light count; newer files: NodesPerString per PolyStrings
        if m.get('NodesPerString') is not None:
            return _int(m, 'NodesPerString') * max(1, _int(m, 'PolyStrings', default=1))
        return p2
    if t == 'Window Frame':
        top, side, bottom = _int(m, 'TopNodes', 'parm1'), _int(m, 'SideNodes', 'parm2'), _int(m, 'BottomNodes', 'parm3')
        return top + 2 * side + bottom if None not in (top, side, bottom) else None
    if t == 'Cube':
        w, h, d = _int(m, 'parm1'), _int(m, 'parm2'), _int(m, 'parm3')
        return w * h * d if w and h and d else None
    if t == 'Channel Block':
        return p1
    return None


def model_channels(m):
    t = (m.get('DisplayAs') or '')
    if t.startswith('Dmx') or t.startswith('DMX'):
        n = _int(m, 'DmxChannelCount', 'parm1')
        return (n, 1) if n else (None, 1)
    cpn = channels_per_node(m.get('StringType'))
    if t == 'Channel Block':
        cpn = 1
    n = node_count(m)
    return (n * cpn if n else None), cpn


# ---------------------------------------------------------------- start channels

def controller_starts(networks_path):
    """{controller name: first absolute channel (1-based)}, and universe starts keyed three ways:
    universe alone (the FIRST controller that has it, as xLights does), (IP, universe) and
    (controller name, universe). Shows often reuse universe numbers across controllers, so a
    "#IP:universe:channel" start must match the controller too."""
    starts, universes = {}, {}
    if not networks_path or not Path(networks_path).exists():
        return starts, universes
    root = ET.parse(networks_path).getroot()
    nxt = 1
    for c in root.iter('Controller'):
        starts[c.get('Name')] = nxt
        ip, cname = (c.get('IP') or '').strip(), (c.get('Name') or '').strip()
        for net in c.findall('network'):
            size = _int(net, 'MaxChannels', default=0) * max(1, _int(net, 'NumUniverses', default=1))
            u = _int(net, 'BaudRate') if net.get('NetworkType') in ('E131', 'ArtNet', 'KiNet') else None
            if u is not None:
                per = _int(net, 'MaxChannels', default=512)
                for k in range(max(1, _int(net, 'NumUniverses', default=1))):
                    start = nxt + k * per
                    universes.setdefault(u + k, start)
                    if ip:
                        universes.setdefault((ip.lower(), u + k), start)
                    if cname:
                        universes.setdefault((cname.lower(), u + k), start)
            nxt += size
    return starts, universes


def resolve_starts(models, ctrl, universes):
    """Fill models[name]['start'] (1-based absolute) from the raw StartChannel strings."""
    def solve(name, seen):
        m = models[name]
        if m.get('start') is not None or name in seen:
            return m.get('start')
        seen = seen | {name}
        raw = (m['start_raw'] or '').strip()
        val = None
        try:
            if re.fullmatch(r'\d+', raw):
                val = int(raw)
            elif raw[:1] in '>@':
                other, _, n = raw[1:].rpartition(':')
                n = int(n or 1)
                if other in models:
                    s = solve(other, seen)
                    if s is not None:
                        val = s + n - 1 if raw[0] == '@' else (
                            s + models[other]['channels'] + n - 1 if models[other]['channels'] else None)
            elif raw[:1] == '!':
                cname, _, n = raw[1:].rpartition(':')
                if cname in ctrl:
                    val = ctrl[cname] + int(n) - 1
            elif raw[:1] == '#':
                # "#universe:channel" (first controller with that universe) or
                # "#IP:universe:channel" (that controller's universe; IP or controller name)
                parts = raw[1:].split(':')
                u, n = int(parts[-2]), int(parts[-1])
                if len(parts) >= 3:
                    who = ':'.join(parts[:-2]).strip().lower()
                    if (who, u) in universes:
                        val = universes[(who, u)] + n - 1
                elif u in universes:
                    val = universes[u] + n - 1
        except (ValueError, IndexError):
            val = None
        m['start'] = val
        return val
    for name in models:
        solve(name, frozenset())


# ---------------------------------------------------------------- the layout

ROLE_HINTS = [   # (role, regex on the model or group name); hints only, the owner confirms
    ('window_or_door', r'window|door|garage ?door|frame'),
    ('roofline', r'roof|eave|gutter|peak|gable|ridge|fascia'),
    ('wall_or_vertical', r'wall|post|column|pillar|vertical|corner|pole'),
    ('mega_tree', r'mega ?tree|megatree'),
    ('tree', r'tree|pine|spruce'),
    ('arch', r'arch'),
    ('candy_cane', r'cane'),
    ('star', r'star|topper'),
    ('matrix', r'matrix|p5|p10|panel|screen'),
    ('face', r'face|singing|sing'),
    ('snowflake', r'snow ?flake|flake'),
    ('wreath', r'wreath'),
    ('outline', r'outline|line'),
    ('spinner', r'spinner|spiral|wheel'),
]


def role_of(name, display_as, is_face):
    if is_face:
        return 'face'
    low = name.lower()
    for role, rx in ROLE_HINTS:
        if re.search(rx, low):
            return role
    t = (display_as or '').lower()
    for role, key in (('arch', 'arches'), ('tree', 'tree'), ('matrix', 'matrix'), ('star', 'star'),
                      ('candy_cane', 'candy'), ('outline', 'line'), ('spinner', 'spinner'), ('wreath', 'wreath')):
        if key in t:
            return role
    return 'other'


def buffer_rows(m):
    """1 when the model's own render buffer is a single row (strands, outlines, plain arches), else None."""
    t = m['type']
    if t in ('Poly Line', 'Window Frame', 'Candy Canes'):
        return 1
    if t in ('Single Line', 'Arches') and not m['raw'].get('LayerSizes'):
        return 1
    return None


def load(show, export_csv=None, networks=None):
    show = Path(show)
    rgb = show / 'xlights_rgbeffects.xml' if show.is_dir() else show
    nets = Path(networks) if networks else (show if show.is_dir() else show.parent) / 'xlights_networks.xml'
    root = ET.parse(rgb).getroot()
    models = {}
    for m in root.find('models') if root.find('models') is not None else []:
        name = m.get('name')
        if not name:
            continue
        ch, cpn = model_channels(m)
        faces = [f.get('Name') for f in m.findall('faceInfo') if f.get('Name')]
        states = [s.get('Name') for s in m.findall('stateInfo') if s.get('Name')]
        subs = [s.get('name') for s in m.findall('subModel') if s.get('name')]
        # layout quirks that change what a general rule does: a prop already turned or flipped in the
        # layout (mirroring it again in the sequence undoes the mirror), a face that brings its own colours
        quirks = []
        for axis in ('X', 'Y', 'Z'):
            r = float(m.get('Rotate' + axis) or 0) % 360
            if 10 < r < 350:
                quirks.append(f'turned {round(r)} degrees ({axis}) in the layout')
        for axis in ('X', 'Y'):
            if float(m.get('Scale' + axis) or 1) < 0:
                quirks.append(f'flipped ({axis}) in the layout')
        custom = [f.get('Name') for f in m.findall('faceInfo') if f.get('CustomColors') == '1']
        if custom:
            quirks.append(f'face definition {", ".join(custom)} sets its own colours (the effect palette does not '
                          f'colour those parts)')
        models[name] = {
            'quirks': quirks,
            'name': name, 'type': m.get('DisplayAs'), 'string_type': m.get('StringType'),
            # DMX fixtures (moving heads, floods, servos): channels are pan/tilt/colour/dimmer, not pixels
            'dmx': (m.get('DisplayAs') or '').lower().startswith('dmx'),
            'start_raw': m.get('StartChannel'), 'start': None,
            'channels': ch, 'channels_per_node': cpn, 'nodes': (ch // cpn) if ch else None,
            'estimated': ch is None, 'controller': m.get('Controller') or None,
            'x': float(m.get('WorldPosX') or 0), 'y': float(m.get('WorldPosY') or 0),
            'faces': faces, 'face_own_colours': custom, 'states': states, 'submodels': subs,
            'active': (m.get('Active') or '1') not in ('0', 'false'),
            'raw': {k: v for k, v in m.attrib.items() if k in ('LayerSizes', 'StrandDir', 'StartSide', 'Dir')},
        }
    ctrl, universes = controller_starts(nets)
    for _ in range(3):           # a chain can need a channel count that is only known after an estimate
        for mm in models.values():
            mm['start'] = None
        resolve_starts(models, ctrl, universes)
        order = sorted((mm['start'], n) for n, mm in models.items() if mm['start'] is not None)
        for i, (s, n) in enumerate(order):
            if models[n]['channels'] is None:
                nxt = next((s2 for s2, _ in order[i + 1:] if s2 > s), None)
                if nxt:
                    models[n]['channels'] = nxt - s
                    models[n]['nodes'] = (nxt - s) // models[n]['channels_per_node']
    if export_csv:
        apply_export(models, export_csv)

    groups = {}
    mg = root.find('modelGroups')
    for g in (mg if mg is not None else []):
        groups[g.get('name')] = [x.strip() for x in (g.get('models') or '').split(',') if x.strip()]

    def leaves(name, seen=()):
        out = []
        for x in groups.get(name, []):
            if x in groups and x not in seen:
                out += leaves(x, seen + (name,))
            elif x in models or '/' in x:
                out.append(x)
        return list(dict.fromkeys(out))

    for mm in models.values():
        mm['role'] = 'dmx' if mm['dmx'] else role_of(mm['name'], mm['type'], bool(mm['faces']))
        mm['one_row'] = buffer_rows(mm) == 1

    def parent(x):                # "Wing Left/Tip" -> "Wing Left"; whole models are their own parent
        return x if x in models else x.split('/', 1)[0]

    gdesc = {}
    for g in groups:
        mem = leaves(g)
        # whole models and submodels whose parent model exists; a submodel sits where its parent sits
        placed = [x for x in mem if parent(x) in models]
        xs = [models[parent(x)]['x'] for x in placed]
        gdesc[g] = {'members': groups[g], 'models': mem,
                    'submodels': [x for x in placed if x not in models],
                    'left_to_right': sorted(placed, key=lambda n: models[parent(n)]['x']),
                    'role': role_of(g, '', False), 'x_min': min(xs) if xs else None, 'x_max': max(xs) if xs else None}
    hash_starts = [n for n, mm in models.items() if (mm['start_raw'] or '').startswith(('#', '!'))]
    return {'show_folder': str(show), 'models': models, 'groups': gdesc,
            'faces': sorted(n for n, mm in models.items() if mm['faces']),
            'controllers': ctrl,
            'networks_file': str(nets) if nets.exists() else None,
            # models whose start needs the controllers file ("#universe:ch" or "!Controller:ch")
            'needs_networks': hash_starts}


def apply_export(models, path):
    """Use xLights' own Export Models CSV ("Model Name", "Start Channel No", "Channel Count", ...)."""
    with open(path, newline='', encoding='utf-8-sig') as f:
        rows = list(csv.reader(f))
    head = next((i for i, r in enumerate(rows) if any(c.strip() == 'Model Name' for c in r)), None)
    if head is None:
        sys.exit(f'{path}: no "Model Name" header; is this the xLights model export?')
    cols = {c.strip(): i for i, c in enumerate(rows[head])}
    for r in rows[head + 1:]:
        if not r or len(r) <= cols['Model Name']:
            continue
        n = r[cols['Model Name']].strip()
        if n not in models:
            continue
        def num(col):
            try:
                return int(float(r[cols[col]]))
            except (KeyError, ValueError, IndexError):
                return None
        s, c, cpn = num('Start Channel No'), num('Channel Count') or num('Channels'), num('Channels Per Node')
        if s:
            models[n]['start'] = s
        if c:
            models[n]['channels'], models[n]['estimated'] = c, False
        if cpn:
            models[n]['channels_per_node'] = cpn
        if models[n]['channels'] and models[n]['channels_per_node']:
            models[n]['nodes'] = models[n]['channels'] // models[n]['channels_per_node']


def overlaps(layout):
    """Models whose channel ranges overlap: usually a counting mistake here, sometimes intended (shadow models)."""
    rows = sorted((m['start'], m['start'] + m['channels'] - 1, n) for n, m in layout['models'].items()
                  if m['start'] and m['channels'])
    out = []
    for (s1, e1, n1), (s2, e2, n2) in zip(rows, rows[1:]):
        if s2 <= e1:
            out.append((n1, n2, e1 - s2 + 1))
    return out


def write_csv(layout, path):
    """Write the channel map; returns the models left out (no start or no channel count)."""
    left_out = []
    with open(path, 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['name', 'start_channel', 'channel_count', 'channels_per_node', 'dmx'])
        for n, m in sorted(layout['models'].items(), key=lambda kv: kv[1]['start'] or 0):
            if m['start'] and m['channels']:
                w.writerow([n, m['start'], m['channels'], m['channels_per_node'], 1 if m.get('dmx') else 0])
            else:
                left_out.append(n)
    return left_out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('show', help='show folder (or the xlights_rgbeffects.xml itself)')
    ap.add_argument('--json', help='write the full description here')
    ap.add_argument('--csv', help='write name,start_channel,channel_count,channels_per_node for fseq_check.py')
    ap.add_argument('--export', help="xLights' own Export Models CSV; its numbers win")
    ap.add_argument('--networks', help='xlights_networks.xml, if it is not in the show folder')
    a = ap.parse_args()
    L = load(a.show, a.export, a.networks)
    ms = L['models']
    est = [n for n, m in ms.items() if m['estimated']]
    unresolved = [n for n, m in ms.items() if m['start'] is None]
    print(f"{len(ms)} models, {len(L['groups'])} groups, {len(L['faces'])} with face definitions")
    if L['needs_networks'] and not L['networks_file'] and not a.export:
        print(f"\nWARNING: xlights_networks.xml (the controllers file) was not found next to xlights_rgbeffects.xml.\n"
              f"  {len(L['needs_networks'])} of {len(ms)} models start on a controller or universe "
              f"(e.g. {', '.join(L['needs_networks'][:3])}), so their channels can't be worked out and they\n"
              f"  will be missing from models.csv and from fseq_check.py. Copy the controllers file into the show\n"
              f"  folder, pass it with --networks, or use xLights' Export Models with --export.")
    quirky = {n: m['quirks'] for n, m in ms.items() if m.get('quirks')}
    if quirky:
        print('\nLayout quirks (check these before applying a general rule such as "mirror the right side"):')
        for n, q in sorted(quirky.items()):
            print(f'  {n}: {"; ".join(q)}')
    dmx = [n for n, m in ms.items() if m.get('dmx')]
    in_groups = {g: [x for x in d['models'] if x in dmx] for g, d in L['groups'].items()}
    in_groups = {g: x for g, x in in_groups.items() if x}
    if in_groups:
        print(f"\nWARNING: DMX fixtures sit in pixel groups: "
              + '; '.join(f'{g} has {", ".join(x)}' for g, x in sorted(in_groups.items())[:6])
              + ". A pixel effect on such a group drives their pan, tilt and colour channels. Suggest the owner "
                "takes them out of those groups in xLights (the builder leaves them out when it draws per prop).")
    if dmx:
        print(f"\nDMX fixtures (moving heads, floods): {', '.join(dmx[:8])}{' ...' if len(dmx) > 8 else ''}. "
              f"Their channels are pan, tilt, colour and dimmer, not pixels: fseq_check.py skips its pixel checks "
              f"on them, and this skill does not sequence them yet (leave them to the owner).")
    by_role = {}
    for n, m in ms.items():
        by_role.setdefault(m['role'], []).append(n)
    print('\nModels by role hint (from names; confirm with the owner):')
    for role, names in sorted(by_role.items()):
        names = sorted(names, key=lambda n: ms[n]['x'])
        print(f'  {role:17} {len(names):3}  ' + ', '.join(names[:8]) + (' ...' if len(names) > 8 else ''))
    print('\nGroups, left to right:')
    for g, d in sorted(L['groups'].items()):
        subs = f", {len(d['submodels'])} of them submodels" if d['submodels'] else ''
        print(f"  {g[:34]:34} {len(d['left_to_right']):3} members{subs}  "
              f"({', '.join(d['left_to_right'][:4])}{' ...' if len(d['left_to_right']) > 4 else ''})")
    if L['faces']:
        print('\nSinging faces: ' + ', '.join(f"{n} ({', '.join(ms[n]['faces'])})" for n in L['faces']))
    if est:
        print(f"\nChannel counts estimated from gaps (check with xLights' Export Models): {', '.join(est[:10])}")
    if unresolved:
        print(f"Start channel not resolved: {', '.join(unresolved[:10])}")
    ov = overlaps(L)
    if ov:
        print(f'Overlapping channel ranges (shadow models, or a count to check): {len(ov)}, e.g. {ov[:3]}')
    if a.json:
        Path(a.json).write_text(json.dumps(L, indent=1))
        print(f'\nwrote {a.json}')
    if a.csv:
        left_out = write_csv(L, a.csv)
        print(f'wrote {a.csv}: {len(ms) - len(left_out)} of {len(ms)} models')
        if left_out:
            print(f"WARNING: {len(left_out)} models are NOT in {a.csv} because their channels couldn't be worked out "
                  f"({', '.join(left_out[:6])}{' ...' if len(left_out) > 6 else ''}). fseq_check.py can't check them. "
                  f"Fix with --networks or --export before trusting the render checks.")


if __name__ == '__main__':
    main()
