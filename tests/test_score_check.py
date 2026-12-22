"""The phrase score check, the sequence version stamp, and the recipe harness's folder guard."""
import json
import subprocess
from contextlib import redirect_stdout
from io import StringIO
from xml.etree import ElementTree as ET
import sys
import tempfile
from pathlib import Path

import numpy as np

import score_check
import xsq_tool

import fixtures

REPO = Path(__file__).resolve().parents[1]


def _handoff_show(root):
    """Left Prop lit for 0-10 s, then dark; Right Prop dark, then lit red 10-15 s, blue 15-20 s."""
    show = fixtures.two_props(root)
    frames = np.zeros((80, 6), np.uint8)          # 250 ms frames, 20 s
    frames[:40, 0:3] = (255, 255, 255)
    frames[40:60, 3:6] = (255, 0, 0)
    frames[60:, 3:6] = (0, 0, 255)
    fseq = fixtures.write_fseq(root / 'r.fseq', frames, step_ms=250)
    xsq = fixtures.write_xsq(root / 's.xsq', {'Left Prop': [('On', 0, 10)],
                                             'Right Prop': [('On', 10, 15), ('Twinkle', 15, 20)]}, duration=20)
    return show, xsq, fseq


def _score(root, phrases):
    p = root / 'score.json'
    p.write_text(json.dumps({'schema_version': 1, 'timebase': 'seconds', 'phrases': phrases}))
    return p


def _check(score, xsq, fseq, show, *extra):
    out = score.parent / 'report.json'
    proc = subprocess.run([sys.executable, str(Path(score_check.__file__)), 'check', str(score), str(xsq),
                           str(fseq), '--layout', str(show), '--json', str(out), *extra],
                          capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    return json.loads(out.read_text()), proc.stdout


def test_observed_changes_and_lead():
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        show, xsq, fseq = _handoff_show(root)
        score = _score(root, [
            {'id': 'a', 'start_s': 0, 'end_s': 10, 'lead_section': 'Left Prop', 'support_sections': ['Right Prop'],
             'changes': []},
            {'id': 'b', 'start_s': 10, 'end_s': 20, 'lead_section': 'Right Prop', 'support_sections': ['Left Prop'],
             'changes': [
                 {'at_s': 10, 'kind': 'lead_handoff', 'section': 'Right Prop', 'from_section': 'Left Prop'},
                 {'at_s': 10, 'kind': 'coverage_drop', 'section': 'Left Prop'},
                 {'at_s': 10, 'kind': 'coverage_rise', 'section': 'Right Prop'},
                 {'at_s': 15, 'kind': 'colour_change', 'section': 'Right Prop'},
                 {'at_s': 15, 'kind': 'look_change', 'section': 'Right Prop'},
                 {'at_s': 12, 'kind': 'blackout', 'section': 'Left Prop'}]}])
        r, _ = _check(score, xsq, fseq, show)
        assert r['counts'] == {'observed': 8}, r['counts']
        assert r['hashes']['fseq'] and r['hashes']['score']


def test_missing_and_unverifiable_are_reported_not_failed():
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        show, xsq, fseq = _handoff_show(root)
        score = _score(root, [
            {'id': 'a', 'start_s': 0, 'end_s': 10, 'lead_section': 'Right Prop', 'support_sections': ['Left Prop'],
             'changes': [{'at_s': 5, 'kind': 'colour_change', 'section': 'Left Prop'},
                         {'at_s': 5, 'kind': 'blackout', 'section': None},
                         {'at_s': 5, 'kind': 'look_change', 'section': 'No Such Prop'},
                         {'at_s': 99, 'kind': 'coverage_rise', 'section': None},
                         {'at_s': 5, 'kind': 'sparkle_more', 'section': None}]}])
        r, out = _check(score, xsq, fseq, show)
        assert r['counts'] == {'missing': 3, 'unverifiable': 3}, r['counts']
        assert any('No Such Prop' in p for p in r['problems'])
        assert 'REVIEW a' in out
        assert 'not failures' in out


def test_changes_at_the_edges_are_unverifiable():
    """A steady red render: nothing comes after its end or before its start, so nothing is observed there."""
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        show = fixtures.two_props(root)
        frames = np.zeros((80, 6), np.uint8)
        frames[:, 0:3] = (255, 0, 0)
        fseq = fixtures.write_fseq(root / 'r.fseq', frames, step_ms=250)
        xsq = fixtures.write_xsq(root / 's.xsq', {'Left Prop': [('On', 0, 20)]}, duration=20)
        score = _score(root, [{'id': 'a', 'start_s': 0, 'end_s': 20, 'changes': [
            {'at_s': 20, 'kind': 'colour_change', 'section': 'Left Prop'},
            {'at_s': 20, 'kind': 'coverage_drop', 'section': 'Left Prop'},
            {'at_s': 0, 'kind': 'coverage_rise', 'section': 'Left Prop'},
            {'at_s': 0, 'kind': 'look_change', 'section': 'Left Prop'}]}])
        r, _ = _check(score, xsq, fseq, show)
        assert r['counts'] == {'unverifiable': 4}, r['counts']


def test_plan_leads_are_compared():
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        show, xsq, fseq = _handoff_show(root)
        score = _score(root, [{'id': 'a', 'start_s': 0, 'end_s': 10, 'lead_section': 'Left Prop', 'changes': []}])
        plan = root / 'plan.json'
        plan.write_text(json.dumps({'leads': [{'section': 'Right Prop'}]}))
        r, _ = _check(score, xsq, fseq, show, '--plan', str(plan))
        notes = ' '.join(r['plan_notes'])
        assert '"Right Prop"' in notes and '"Left Prop"' in notes


def test_template_from_sections():
    with tempfile.TemporaryDirectory() as d:
        sec = Path(d) / 'sections.txt'
        sec.write_text('0.000\t4.000\tS1 energy 0.1\n4.000\t9.500\tS2 energy 0.6\n')
        proc = subprocess.run([sys.executable, str(Path(score_check.__file__)), 'template', str(sec)],
                              capture_output=True, text=True)
        s = json.loads(proc.stdout)
        assert s['schema_version'] == 1 and s['timebase'] == 'seconds'
        assert [(p['start_s'], p['end_s']) for p in s['phrases']] == [(0.0, 4.0), (4.0, 9.5)]
        assert s['phrases'][0]['changes'] == []
        assert s['phrases'][1]['changes'][0]['kind'] == 'look_change'


def _layout(show, version=None):
    v = f' SourceVersion="{version}"' if version else ''
    (show / 'xlights_rgbeffects.xml').write_text(f'<xrgb><models><model name="A"{v}/></models></xrgb>')


def test_sequence_version_never_newer_than_installed_xlights():
    with tempfile.TemporaryDirectory() as d:
        show = Path(d)
        original = xsq_tool.installed_version
        try:
            xsq_tool.installed_version = lambda: '2025.10'
            _layout(show, '2099.01')
            v, note, err = xsq_tool.new_sequence_version(show)
            assert v == '2025.10' and note and '2099.01' in note and err is None
            _layout(show, '2025.04')
            assert xsq_tool.new_sequence_version(show) == ('2025.04', None, None)
            _layout(show)
            assert xsq_tool.new_sequence_version(show) == (xsq_tool.SKELETON_VERSION, None, None)
            # the plan's own version is checked: a real version, not newer than the install
            assert xsq_tool.new_sequence_version(show, '2025.04') == ('2025.04', None, None)
            assert xsq_tool.new_sequence_version(show, '2026.02')[2]
            assert xsq_tool.new_sequence_version(show, 'latest')[2]
        finally:
            xsq_tool.installed_version = original


def test_unknown_install_never_makes_a_future_sequence():
    """Where the installed xLights can't be read, a layout from a newer xLights stops the build until the
    plan names the owner's version; nothing is written."""
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        show = fixtures.line_show(root)
        layout = show / 'xlights_rgbeffects.xml'
        layout.write_text(layout.read_text().replace('<model name="Line A"', '<model name="Line A" SourceVersion="2099.01"'))
        out = show / '.ai-draft' / 'Song - AI draft.xsq'
        body = {'show_folder': str(show), 'duration': 4, 'frame_ms': 25, 'out': str(out),
                'effects': [{'target': 'Line A', 'start': 0, 'end': 1, 'effect': 'On', 'colors': ['#FF0000']}]}
        plan = root / 'plan.json'
        original = xsq_tool.installed_version
        try:
            xsq_tool.installed_version = lambda: None
            v, note, err = xsq_tool.new_sequence_version(show)
            assert v is None and err and 'xlights_version' in err
            plan.write_text(json.dumps(body))
            try:
                with redirect_stdout(StringIO()):
                    xsq_tool.build(plan)
            except SystemExit as exc:
                assert exc.code == 1
            else:
                raise AssertionError('the build must stop')
            assert not out.exists()
            plan.write_text(json.dumps({**body, 'xlights_version': 'newest'}))
            try:
                with redirect_stdout(StringIO()):
                    xsq_tool.build(plan)
            except SystemExit:
                pass
            else:
                raise AssertionError('a malformed version must stop the build')
            assert not out.exists()
            plan.write_text(json.dumps({**body, 'xlights_version': '2025.13'}))
            with redirect_stdout(StringIO()):
                xsq_tool.build(plan)
            assert ET.parse(out).getroot().findtext('head/version') == '2025.13'
        finally:
            xsq_tool.installed_version = original


def test_recipe_check_refuses_a_folder_with_files():
    with tempfile.TemporaryDirectory() as d:
        show = Path(d) / 'show'
        show.mkdir()
        layout = show / 'xlights_rgbeffects.xml'
        layout.write_text('<xrgb/>')
        proc = subprocess.run([sys.executable, str(REPO / 'tools' / 'recipe_check.py'), '--work', str(show)],
                              capture_output=True, text=True)
        assert proc.returncode != 0
        assert 'not made by recipe_check.py' in proc.stderr + proc.stdout
        assert layout.read_text() == '<xrgb/>'
        assert sorted(p.name for p in show.iterdir()) == ['xlights_rgbeffects.xml']


def _energy_show(root, loud_both):
    """Left Prop lit all 20 s; Right Prop joins for the last 10 s when loud_both."""
    show = fixtures.two_props(root)
    frames = np.zeros((80, 6), np.uint8)
    frames[:, 0:3] = (255, 0, 0)
    if loud_both:
        frames[40:, 3:6] = (0, 0, 255)
    fseq = fixtures.write_fseq(root / 'r.fseq', frames, step_ms=250)
    xsq = fixtures.write_xsq(root / 's.xsq', {'Left Prop': [('On', 0, 20)], 'Right Prop': [('On', 10, 20)]},
                             duration=20)
    return show, xsq, fseq


def test_loud_phrases_must_light_more_of_the_display():
    phrases = [{'id': 'quiet', 'start_s': 0, 'end_s': 10, 'energy': 'low', 'changes': []},
               {'id': 'loud', 'start_s': 10, 'end_s': 20, 'energy': 'peak', 'changes': []}]
    for loud_both, want in [(True, 'observed'), (False, 'missing')]:
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            show, xsq, fseq = _energy_show(root, loud_both)
            report, out = _check(_score(root, phrases), xsq, fseq, show)
            assert report['energy']['result'] == want, report['energy']
            assert ('quiet phrases are nearly as full' in out) == (want == 'missing')
            assert report['phrases'][0]['display_lit'] == 0.5


def test_sections_file_that_is_not_json_says_what_it_is_for():
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        show, xsq, fseq = _handoff_show(root)
        song = root / 'sections.txt'
        song.write_text('0.000\t10.000\tS1 energy 0.2\n')
        p = root / 'score.json'
        p.write_text(json.dumps({'schema_version': 1, 'timebase': 'seconds', 'sections_file': str(song),
                                 'phrases': []}))
        proc = subprocess.run([sys.executable, str(Path(score_check.__file__)), 'check', str(p), str(xsq),
                               str(fseq), '--layout', str(show)], capture_output=True, text=True)
        assert proc.returncode != 0 and 'not the song' in proc.stderr and 'Traceback' not in proc.stderr
