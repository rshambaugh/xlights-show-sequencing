"""Plan building, the Faces phoneme default, and the working-draft guard."""
import json
import tempfile
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from xml.etree import ElementTree as ET

import xsq_tool

import fixtures


def _plan(show, out, effects, **extra):
    body = {'show_folder': str(show), 'duration': 4, 'frame_ms': 25, 'out': str(out), 'effects': effects}
    body.update(extra)
    return body


def _write_plan(path, body):
    Path(path).write_text(json.dumps(body))
    return Path(path)


def _quiet_build(path, **kw):
    buf = StringIO()
    with redirect_stdout(buf):
        xsq_tool.build(path, **kw)
    return buf.getvalue()


def test_plan_builds_a_sequence_and_check_writes_nothing():
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        show = fixtures.line_show(root)
        out = root / 'Song - AI v1.xsq'
        plan = _write_plan(root / 'plan.json', _plan(show, out, [
            {'target': 'Line A', 'start': 0, 'end': 2, 'effect': 'On', 'colors': ['#FF0000']},
        ]))
        _quiet_build(plan, check_only=True)
        assert not out.exists()
        _quiet_build(plan)
        root_el = ET.parse(out).getroot()
        effects = [e for e in root_el.find('ElementEffects').iter('Effect') if e.get('name')]
        assert len(effects) == 1
        assert effects[0].get('name') == 'On'
        assert root_el.find('head').findtext('sequenceDuration') == '4'


def test_unknown_target_is_rejected():
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        show = fixtures.line_show(root)
        plan = _write_plan(root / 'plan.json', _plan(show, root / 'out.xsq', [
            {'target': 'Not A Prop', 'start': 0, 'end': 1, 'effect': 'On'},
        ]))
        try:
            _quiet_build(plan, check_only=True)
        except SystemExit as exc:
            assert exc.code == 1
        else:
            raise AssertionError('expected the plan check to fail')
        assert not (root / 'out.xsq').exists()


def test_submodel_group_plan_lands_on_parent_submodel_rows():
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        show = fixtures.submodel_groups(root)
        out = show / '.ai-draft' / 'Song - AI draft.xsq'
        plan = _write_plan(root / 'plan.json', _plan(show, out, [
            {'target': 'Nested Span', 'each': True, 'start': 0, 'end': 1,
             'effect': 'On', 'colors': ['#00FF00']},
        ]))
        _quiet_build(plan)
        layers = {(el.get('name'), sub.get('name'))
                  for el in ET.parse(out).getroot().iter('Element')
                  for sub in el.findall('SubModelEffectLayer')}
        assert ('Roof A', 'East') in layers
        assert ('Wall B', 'Top') in layers


def test_faces_phoneme_is_not_filled_from_the_default():
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        show = fixtures.line_show(root, name='Carol Face', face=True)
        plan = _write_plan(root / 'plan.json', _plan(show, root / 'unused.xsq', []))
        built = xsq_tool.Plan(plan)
        plain = built.settings_text({'effect': 'Faces'}, 'where')
        assert 'E_CHOICE_Faces_Phoneme' not in plain
        assert 'E_CHOICE_Faces_Eyes=Auto' in plain
        chosen = built.settings_text({'effect': 'Faces', 'params': {'Phoneme': 'O'}}, 'where')
        assert 'E_CHOICE_Faces_Phoneme=O' in chosen
        dropped = built.settings_text({
            'effect': 'Faces',
            'settings': 'E_CHOICE_Faces_Phoneme=AI,E_CHOICE_Faces_TimingTrack=Words',
            'params': {'TimingTrack': 'Words'},
        }, 'where')
        assert 'E_CHOICE_Faces_Phoneme' not in dropped
        assert 'E_CHOICE_Faces_TimingTrack=Words' in dropped

        out = show / '.ai-draft' / 'Song - AI draft.xsq'
        _write_plan(root / 'build.json', _plan(show, out, [
            {'target': 'Carol Face', 'start': 0, 'end': 1, 'effect': 'Faces', 'colors': ['#FFFFFF']},
        ]))
        _quiet_build(root / 'build.json')
        db = ''.join(el.text or '' for el in ET.parse(out).getroot().find('EffectDB'))
        assert 'E_CHOICE_Faces_Phoneme' not in db
        assert 'E_CHOICE_Faces_Eyes=Auto' in db


def test_draft_guard_rebuilds_a_draft_and_refuses_a_numbered_file():
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        show = fixtures.line_show(root)
        draft = show / '.ai-draft' / 'Song - AI draft.xsq'
        plan_path = root / 'plan.json'
        _write_plan(plan_path, _plan(show, draft, [
            {'target': 'Line A', 'start': 0, 'end': 1, 'effect': 'On', 'colors': ['#FFFFFF']},
        ]))
        _quiet_build(plan_path)
        _quiet_build(plan_path)
        assert draft.exists()
        assert (show / '.ai-draft' / 'Song - AI draft.previous.xsq').exists()

        numbered = root / 'Song - AI v1.xsq'
        _write_plan(plan_path, _plan(show, numbered, [
            {'target': 'Line A', 'start': 0, 'end': 1, 'effect': 'On', 'colors': ['#FFFFFF']},
        ]))
        _quiet_build(plan_path)
        try:
            _quiet_build(plan_path)
        except SystemExit as exc:
            assert 'draft' in str(exc.code).lower()
        else:
            raise AssertionError('a numbered sequence must not be overwritten')

        # A draft may be rebuilt, so the "out is the base" guard is the one that fires here.
        same = _plan(show, draft, [
            {'target': 'Line A', 'start': 0, 'end': 1, 'effect': 'On'},
        ], base=str(draft))
        _write_plan(plan_path, same)
        try:
            _quiet_build(plan_path)
        except SystemExit as exc:
            assert 'base' in str(exc.code).lower()
        else:
            raise AssertionError('out must differ from base')


def test_open_xlights_blocks_a_draft_outside_the_hidden_folder(monkeypatch=None):
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        show = fixtures.line_show(root)
        outside = root / 'Song - AI draft.xsq'
        plan_path = root / 'plan.json'
        _write_plan(plan_path, _plan(show, outside, [
            {'target': 'Line A', 'start': 0, 'end': 1, 'effect': 'On', 'colors': ['#FFFFFF']},
        ]))
        _quiet_build(plan_path)
        original = xsq_tool.xlights_running
        xsq_tool.xlights_running = lambda: True
        try:
            try:
                _quiet_build(plan_path)
            except SystemExit as exc:
                assert '.ai-draft' in str(exc.code)
            else:
                raise AssertionError('a draft outside .ai-draft must stop when xLights is open')
            hidden = show / '.ai-draft' / 'Song - AI draft.xsq'
            _write_plan(plan_path, _plan(show, hidden, [
                {'target': 'Line A', 'start': 0, 'end': 1, 'effect': 'On', 'colors': ['#FFFFFF']},
            ]))
            _quiet_build(plan_path)
            _quiet_build(plan_path)
            assert hidden.exists()
        finally:
            xsq_tool.xlights_running = original


def test_keep_copies_a_draft_and_refuses_a_draft_destination():
    import subprocess
    import sys
    tool = Path(xsq_tool.__file__)
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        src = root / 'Song - AI draft.xsq'
        src.write_text('<xsequence/>')
        dst = root / 'Song - AI v2.xsq'
        ok = subprocess.run([sys.executable, str(tool), 'keep', str(src), str(dst)],
                            capture_output=True, text=True)
        assert ok.returncode == 0, ok.stderr
        assert dst.read_text() == '<xsequence/>'
        again = subprocess.run([sys.executable, str(tool), 'keep', str(src), str(dst)],
                               capture_output=True, text=True)
        assert again.returncode != 0
        bad = subprocess.run([sys.executable, str(tool), 'keep', str(src), str(root / 'next draft.xsq')],
                             capture_output=True, text=True)
        assert bad.returncode != 0
        assert 'draft' in (bad.stdout + bad.stderr).lower()
