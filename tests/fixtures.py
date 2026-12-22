"""Synthetic xLights layouts and tiny renders for the test suite.

Everything here is invented: generic prop names, no house, no addresses, no vendor gear.
Layouts and .fseq files are built in a temp directory when a test asks for them.
"""
import struct
from pathlib import Path

import numpy as np


def model(name, display, start, x, p1, p2, p3=1, active=True, subs=()):
    inactive = '' if active else ' Active="0"'
    inner = ''.join(f'<subModel name="{s}"/>' for s in subs)
    return (f'    <model name="{name}" DisplayAs="{display}" StringType="RGB Nodes" '
            f'StartChannel="{start}" parm1="{p1}" parm2="{p2}" parm3="{p3}" '
            f'WorldPosX="{x}" WorldPosY="0"{inactive}>{inner}</model>')


def write_show(path, models, groups):
    """Write a show folder with xlights_rgbeffects.xml and no controllers file."""
    path = Path(path)
    path.mkdir(parents=True, exist_ok=True)
    groups_xml = '\n'.join(
        f'    <modelGroup name="{name}" models="{",".join(members)}"/>' for name, members in groups)
    xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<xrgb>
  <models>
{chr(10).join(models)}
  </models>
  <modelGroups>
{groups_xml}
  </modelGroups>
</xrgb>
'''
    (path / 'xlights_rgbeffects.xml').write_text(xml)
    return path


def _pack(specs):
    """specs: (name, display, x, p1, p2, p3, active, subs) -> model xml, sequential numeric starts."""
    out, ch = [], 1
    for name, display, x, p1, p2, p3, active, subs in specs:
        out.append(model(name, display, str(ch), x, p1, p2, p3, active, subs))
        out_nodes = int(p1) * int(p2)
        ch += out_nodes * 3
    return out


def starter(root):
    """Simple roofline, outlines and arches, plus yard groups and one whole-house group."""
    specs = [
        ('Roof L', 'Single Line', -20, 1, 10, 1, True, ()),
        ('Roof Peak', 'Single Line', 0, 1, 10, 1, True, ()),
        ('Roof R', 'Single Line', 20, 1, 10, 1, True, ()),
        ('Outline L', 'Single Line', -18, 1, 10, 1, True, ()),
        ('Outline R', 'Single Line', 18, 1, 10, 1, True, ()),
        ('Arch 1', 'Arches', -16, 1, 10, 1, True, ()),
        ('Arch 2', 'Arches', 0, 1, 10, 1, True, ()),
        ('Arch 3', 'Arches', 16, 1, 10, 1, True, ()),
    ]
    groups = [
        ('Roofline', ['Roof L', 'Roof Peak', 'Roof R']),
        ('Outlines', ['Outline L', 'Outline R']),
        ('Arches', ['Arch 1', 'Arch 2', 'Arch 3']),
        ('Yard Left', ['Roof L', 'Outline L', 'Arch 1']),
        ('Yard Right', ['Roof R', 'Outline R', 'Arch 3']),
        ('Whole House', [s[0] for s in specs]),
    ]
    return write_show(Path(root) / 'starter', _pack(specs), groups)


def matrix_tree(root):
    """One 16x50 tree and several matrices, including a horizontal 2x4 and a vertical parm3=2."""
    specs = [
        ('Mega Tree', 'Tree 360', 0, 16, 50, 1, True, ()),
        ('Screen Left', 'Horiz Matrix', -10, 2, 4, 1, True, ()),
        ('Screen Right', 'Matrix', 10, 8, 16, 1, True, ()),
        ('Ribbon', 'Vert Matrix', 20, 2, 4, 2, True, ()),
        ('Eave', 'Single Line', -30, 1, 20, 1, True, ()),
        ('Border', 'Single Line', 30, 1, 20, 1, True, ()),
    ]
    groups = [
        ('Trees', ['Mega Tree']),
        ('Matrices', ['Screen Left', 'Screen Right', 'Ribbon']),
        ('All Pixels', [s[0] for s in specs]),
    ]
    return write_show(Path(root) / 'matrix-tree', _pack(specs), groups)


def submodel_groups(root):
    """Groups whose members are submodels, including a group of those groups."""
    specs = [
        ('Roof A', 'Single Line', -10, 1, 10, 1, True, ('East', 'West')),
        ('Wall B', 'Single Line', 10, 1, 10, 1, True, ('Top',)),
        ('Arch D', 'Arches', -2, 1, 8, 1, True, ()),
        ('Outline E', 'Single Line', 4, 1, 8, 1, True, ()),
        ('Roof F', 'Single Line', 20, 1, 8, 1, True, ()),
        ('Tree C', 'Single Line', 30, 1, 8, 1, False, ('Branch',)),
    ]
    groups = [
        ('East Side', ['Roof A/East']),
        ('Wall Top', ['Wall B/Top']),
        ('Span', ['Roof A/East', 'Wall B/Top']),
        ('Nested Span', ['Span']),
        ('Dead Subs', ['Tree C/Branch']),
    ]
    return write_show(Path(root) / 'submodels', _pack(specs), groups)


def controller_starts(root):
    """Numeric, chained, controller and universe starts. No xlights_networks.xml is written."""
    models = [
        model('Plain', 'Single Line', '1', 0, 1, 10),
        model('Chained', 'Single Line', '>Plain:1', 15, 1, 10),
        model('Box Prop', 'Single Line', '!Yard Box:100', 5, 1, 10),
        model('Uni Prop', 'Arches', '#7:200', 10, 1, 8),
    ]
    groups = [('Lines', ['Plain', 'Chained'])]
    return write_show(Path(root) / 'controllers', models, groups)


def networks_xml(path):
    """A controllers file that places Yard Box and universe 7 at absolute channel 1."""
    Path(path).write_text('''<?xml version="1.0" encoding="UTF-8"?>
<Networks>
  <Controller Name="Yard Box" Type="Ethernet">
    <network NetworkType="E131" BaudRate="7" MaxChannels="512" NumUniverses="1"/>
  </Controller>
</Networks>
''')
    return Path(path)


def dense(root):
    """Many models and nested street groups, with one inactive prop inside a street group."""
    streets = [('A', -30), ('B', 0), ('C', 30)]
    kinds = [
        ('Roof', 'Single Line'),
        ('Wall', 'Single Line'),
        ('Window', 'Single Line'),
        ('Door', 'Single Line'),
        ('Arch', 'Arches'),
        ('Outline', 'Single Line'),
        ('Star', 'Single Line'),
        ('Cane', 'Single Line'),
    ]
    specs = []
    for street, x in streets:
        for i, (kind, display) in enumerate(kinds):
            specs.append((f'{street} {kind}', display, x + i * 0.1, 1, 4, 1, True, ()))
    specs.append(('A Spare', 'Single Line', -30, 1, 4, 1, False, ()))
    groups = []
    for street, _x in streets:
        members = [f'{street} {kind}' for kind, _d in kinds]
        if street == 'A':
            members.append('A Spare')
        groups.append((f'{street} House', members))
    groups.append(('A Windows', ['A Window', 'A Door']))
    groups.append(('North Block', ['A House', 'B House']))
    groups.append(('All Display', ['A House', 'B House', 'C House']))
    groups.append(('Stored', ['A Spare']))
    return write_show(Path(root) / 'dense', _pack(specs), groups)


def two_props(root, left='Left Prop', right='Right Prop', group=None):
    """Two one-pixel props on the left and right, for colour-hold renders."""
    models = [
        model(left, 'Single Line', '1', -10, 1, 1),
        model(right, 'Single Line', '4', 10, 1, 1),
    ]
    groups = [(group, [left, right])] if group else []
    return write_show(Path(root) / 'two', models, groups)


def line_show(root, name='Line A', face=False):
    """face: True for one plain face definition, or the raw faceInfo / stateInfo XML for the prop."""
    inner = face if isinstance(face, str) else ('<faceInfo Name="Default"/>' if face else '')
    xml_model = (f'    <model name="{name}" DisplayAs="Matrix" StringType="RGB Nodes" '
                 f'StartChannel="1" parm1="1" parm2="10" parm3="1" WorldPosX="0" WorldPosY="0">'
                 f'{inner}</model>')
    return write_show(Path(root) / 'line', [xml_model], [])


def write_fseq(path, frames, step_ms=250):
    """Uncompressed FSEQ v1. frames is uint8 [n_frames, n_channels]."""
    frames = np.asarray(frames, dtype=np.uint8)
    n, ch = frames.shape
    header = bytearray(28)
    header[0:4] = b'PSEQ'
    struct.pack_into('<H', header, 4, len(header))
    header[6] = 0
    header[7] = 1
    struct.pack_into('<I', header, 10, ch)
    struct.pack_into('<I', header, 14, n)
    struct.pack_into('<H', header, 18, step_ms)
    Path(path).write_bytes(bytes(header) + frames.tobytes())
    return Path(path)


def write_xsq(path, rows, duration=20.0, media=None, comment=None, timing=None):
    """A minimal sequence. rows: {element: [(effect, start_s, end_s)]}. timing: (name, n_bars, bar_s)."""
    effects = []
    for name, evs in rows.items():
        body = []
        for effect, start, end in evs:
            body.append(
                f'        <Effect name="{effect}" startTime="{int(start * 1000)}" endTime="{int(end * 1000)}"/>')
        effects.append(
            f'      <Element type="model" name="{name}">\n        <EffectLayer>\n'
            + '\n'.join(body) + '\n        </EffectLayer>\n      </Element>')
    timing_xml = ''
    if timing:
        tname, n_bars, bar_s = timing
        marks = []
        for i in range(n_bars):
            a, b = int(i * bar_s * 1000), int((i + 1) * bar_s * 1000)
            marks.append(f'          <Effect label="{i + 1}" startTime="{a}" endTime="{b}"/>')
        timing_xml = (
            f'      <Element type="timing" name="{tname}">\n        <EffectLayer>\n'
            + '\n'.join(marks) + '\n        </EffectLayer>\n      </Element>\n')
    media_xml = f'<mediaFile>{media}</mediaFile>' if media else '<mediaFile/>'
    comment_xml = f'<comment>{comment}</comment>' if comment else '<comment/>'
    xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<xsequence>
  <head>
    <version>2024.01</version>
    <sequenceTiming>25 ms</sequenceTiming>
    <sequenceType>Media</sequenceType>
    {media_xml}
    <sequenceDuration>{duration}</sequenceDuration>
    {comment_xml}
  </head>
  <ColorPalettes/>
  <EffectDB/>
  <ElementEffects>
{timing_xml}{chr(10).join(effects)}
  </ElementEffects>
</xsequence>
'''
    Path(path).write_text(xml)
    return Path(path)


def write_bars_xsq(path):
    """One row of Bars effects whose directions are static, chasing, or expanding."""
    directions = ['up', 'Custom Horz', 'Custom Vert', 'expand', 'H-compress', 'Left', 'Alternate Up']
    db = '\n'.join(f'    <Effect>E_CHOICE_Bars_Direction={d}</Effect>' for d in directions)
    effects = '\n'.join(
        f'        <Effect ref="{i}" name="Bars" startTime="{i * 1000}" endTime="{(i + 1) * 1000}"/>'
        for i in range(len(directions)))
    xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<xsequence>
  <head><sequenceTiming>25 ms</sequenceTiming><sequenceDuration>7</sequenceDuration></head>
  <ColorPalettes/>
  <EffectDB>
{db}
  </EffectDB>
  <ElementEffects>
    <Element type="model" name="Prop">
      <EffectLayer>
{effects}
      </EffectLayer>
    </Element>
  </ElementEffects>
</xsequence>
'''
    Path(path).write_text(xml)
    return Path(path)


RED = (255, 0, 0)
BLUE = (0, 0, 255)
GREEN = (0, 255, 0)


def colour_frames(pattern):
    """pattern: 'alternate' or 'blip'. 80 frames, 6 channels (two RGB pixels)."""
    n = 80
    frames = np.zeros((n, 6), np.uint8)
    for i in range(n):
        if pattern == 'alternate':
            left = RED if i % 2 == 0 else BLUE
            right = GREEN if i % 2 == 0 else RED
        else:
            left = BLUE if i == 40 else RED
            right = BLUE if i == 40 else GREEN
        frames[i, 0:3] = left
        frames[i, 3:6] = right
    return frames
