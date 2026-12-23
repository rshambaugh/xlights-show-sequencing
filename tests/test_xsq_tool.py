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


def test_effects_are_saved_under_the_name_xlights_saves():
    # xLights saves Single Strand as SingleStrand (SingleStrandEffect.cpp); writing the menu name made
    # every one of them show as changed after the owner's first save (tester report, 2026-12-21).
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        show = fixtures.line_show(root)
        out = root / 'Song - AI v1.xsq'
        plan = _write_plan(root / 'plan.json', _plan(show, out, [
            {'target': 'Line A', 'start': 0, 'end': 0.5, 'effect': 'Single Strand', 'colors': ['#FF0000']},
            {'target': 'Line A', 'start': 0.5, 'end': 1, 'effect': 'SingleStrand', 'colors': ['#00FF00']},
            {'target': 'Line A', 'start': 1, 'end': 2, 'effect': 'Snow Flakes', 'colors': ['#FFFFFF']},
            {'target': 'Line A', 'start': 2, 'end': 3, 'effect': 'snowstorm', 'colors': ['#FFFFFF']},
        ]))
        _quiet_build(plan)
        root_el = ET.parse(out).getroot()
        names = [e.get('name') for e in root_el.find('ElementEffects').iter('Effect') if e.get('name')]
        assert names == ['SingleStrand', 'SingleStrand', 'Snowflakes', 'Snowstorm'], names
    assert xsq_tool.saved_name('Color Wash') == 'Color Wash'
    assert xsq_tool.saved_name('Not An Effect') == 'Not An Effect'


def _palettes(xsq):
    return [xsq_tool.palette_colors(p.text or '') for p in ET.parse(xsq).getroot().find('ColorPalettes')]


def test_faces_keep_their_own_colours():
    # A tester's side-by-side: the song palette on a Faces effect turned a white Santa orange and a blue
    # bulb red. Colours are read from the owner's own sequence and used when a plan gives none.
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        show = fixtures.line_show(root, name='Santa', face=True)
        own = ['#FF0000', '#FFFFFF', '#FFFFFF', '#FF0000']          # mouth, eyes, outline, outline 2
        theirs = root / 'Owner Song.xsq'
        _quiet_build(_write_plan(root / 'own.json', _plan(show, theirs, [
            {'target': 'Santa', 'start': 0, 'end': 2, 'effect': 'Faces', 'colors': own}])))
        prefs = root / 'preferences.json'
        prefs.write_text(json.dumps({'faces': {'Santa': {'character': 'Santa', 'colours': [], 'words': []}}}))
        with redirect_stdout(StringIO()):
            xsq_tool.face_colours([str(theirs)], into=str(prefs))
        saved = json.loads(prefs.read_text())['faces']['Santa']
        assert saved['colours'] == own and saved['colours_from'] == ['Owner Song.xsq']

        # no colours in the plan: the face is painted in its own colours
        out = root / 'New - AI v1.xsq'
        _quiet_build(_write_plan(root / 'plan.json', _plan(show, out, [
            {'target': 'Santa', 'start': 0, 'end': 2, 'effect': 'Faces'}], preferences=str(prefs))))
        assert own in _palettes(out)

        # the song's colours on the face: built as asked, but reported
        out2 = root / 'New - AI v2.xsq'
        said = _quiet_build(_write_plan(root / 'plan2.json', _plan(show, out2, [
            {'target': 'Santa', 'start': 0, 'end': 2, 'effect': 'Faces', 'colors': ['#FF8000', '#FFC000']}],
            preferences=str(prefs))))
        assert 'not its own colours' in said, said

        # a second reading never overwrites what is on record
        prefs_now = prefs.read_text()
        with redirect_stdout(StringIO()):
            xsq_tool.face_colours([str(out2)], into=str(prefs))
        assert prefs.read_text() == prefs_now


def test_face_with_no_colours_on_record_is_reported():
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        show = fixtures.line_show(root, name='Bulb', face=True)
        said = _quiet_build(_write_plan(root / 'plan.json', _plan(show, root / 'Song - AI v1.xsq', [
            {'target': 'Bulb', 'start': 0, 'end': 2, 'effect': 'Faces', 'colors': ['#FF0000']}])))
        assert 'no colours on record' in said, said


# A tester's bulb: the first version is plain (painted by the effect), the others bring their own colours.
BULB_VERSIONS = ('<faceInfo Name="Upright Bulb" Type="NodeRange"/>'
                 '<faceInfo Name="Blue" Type="NodeRange" CustomColors="1"/>'
                 '<faceInfo Name="Blue Warm" Type="NodeRange" CustomColors="1"/>'
                 '<stateInfo Name="Solid Outline" Type="NodeRange" CustomColors="1"/>')


def _face_settings(xsq):
    root = ET.parse(xsq).getroot()
    db = [e.text or '' for e in root.find('EffectDB')]
    return [xsq_tool.settings_map(db[int(e.get('ref'))]) for e in root.find('ElementEffects').iter('Effect')
            if e.get('name') == 'Faces']


def test_faces_use_the_version_and_outline_the_owner_uses():
    # The tester's bulbs sang in the song's colours and Santa came out amber: the skill left the face
    # version at "Default" (the plain first one) or picked "Warm". The owner's own choice is learned and kept.
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        show = fixtures.line_show(root, name='Bulb', face=BULB_VERSIONS)
        theirs = root / 'Owner Song.xsq'
        _quiet_build(_write_plan(root / 'own.json', _plan(show, theirs, [
            {'target': 'Bulb', 'start': 0, 'end': 2, 'effect': 'Faces',
             'settings': 'E_CHOICE_Faces_FaceDefinition=Blue,E_CHECKBOX_Faces_Outline=1,'
                         'E_CHOICE_Faces_UseState=Solid Outline'}])))
        prefs = root / 'preferences.json'
        prefs.write_text(json.dumps({'faces': {'Bulb': {'character': '', 'colours': [], 'words': []}}}))
        with redirect_stdout(StringIO()):
            xsq_tool.face_colours([str(theirs)], into=str(prefs))
        saved = json.loads(prefs.read_text())['faces']['Bulb']
        assert saved['face_definition'] == 'Blue' and saved['outline_state'] == 'Solid Outline', saved
        assert saved['face_definition_from'] == ['Owner Song.xsq']

        # a plan that names no version gets the owner's version and outline state
        out = root / 'New - AI v1.xsq'
        said = _quiet_build(_write_plan(root / 'plan.json', _plan(show, out, [
            {'target': 'Bulb', 'start': 0, 'end': 2, 'effect': 'Faces'}], preferences=str(prefs))))
        s = _face_settings(out)[0]
        assert s['E_CHOICE_Faces_FaceDefinition'] == 'Blue' and s['E_CHOICE_Faces_UseState'] == 'Solid Outline', s
        assert s['E_CHECKBOX_Faces_Outline'] == '1', s      # the state lights only with Show outline on
        assert 'uses its "Blue" version' in said, said

        # another version is built as asked, but reported
        said = _quiet_build(_write_plan(root / 'plan2.json', _plan(show, root / 'New - AI v2.xsq', [
            {'target': 'Bulb', 'start': 0, 'end': 2, 'effect': 'Faces', 'params': {'FaceDefinition': 'Blue Warm'}}],
            preferences=str(prefs))))
        assert 'the owner sings it with "Blue"' in said, said


def test_plain_default_face_version_is_reported():
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        show = fixtures.line_show(root, name='Bulb', face=BULB_VERSIONS)
        said = _quiet_build(_write_plan(root / 'plan.json', _plan(show, root / 'Song - AI v1.xsq', [
            {'target': 'Bulb', 'start': 0, 'end': 2, 'effect': 'Faces'}])))
        assert 'uses "Upright Bulb", which paints in the effect\'s colours' in said, said
        assert 'Blue, Blue Warm with colours of their own' in said, said


def test_face_version_the_prop_does_not_have_is_an_error():
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        show = fixtures.line_show(root, name='Bulb', face=BULB_VERSIONS)
        plan = _write_plan(root / 'plan.json', _plan(show, root / 'Song - AI v1.xsq', [
            {'target': 'Bulb', 'start': 0, 'end': 2, 'effect': 'Faces', 'params': {'FaceDefinition': 'Green'}}]))
        try:
            _quiet_build(plan)
        except SystemExit:
            pass
        assert not (root / 'Song - AI v1.xsq').exists()


def test_faces_outline_is_on_unless_the_owner_keeps_it_off():
    # xLights' panel default is off, and a tester's bulbs then sang as floating eyes and a mouth.
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        show = fixtures.line_show(root, name='Bulb', face=BULB_VERSIONS)
        out = root / 'Song - AI v1.xsq'
        _quiet_build(_write_plan(root / 'plan.json', _plan(show, out, [
            {'target': 'Bulb', 'start': 0, 'end': 2, 'effect': 'Faces', 'params': {'FaceDefinition': 'Blue'}}])))
        assert _face_settings(out)[0]['E_CHECKBOX_Faces_Outline'] == '1'
        prefs = root / 'preferences.json'
        prefs.write_text(json.dumps({'faces': {'Bulb': {'outline': False}}}))
        out2 = root / 'Song - AI v2.xsq'
        _quiet_build(_write_plan(root / 'plan2.json', _plan(show, out2, [
            {'target': 'Bulb', 'start': 0, 'end': 2, 'effect': 'Faces', 'params': {'FaceDefinition': 'Blue'}}],
            preferences=str(prefs))))
        assert _face_settings(out2)[0].get('E_CHECKBOX_Faces_Outline') != '1'


def _choir_show(root):
    face = fixtures.model('Singer', 'Matrix', '1', 0, 1, 10).replace('></model>', '><faceInfo Name="Default"/></model>')
    return fixtures.write_show(root / 'choir', [face, fixtures.model('Eave', 'Single Line', '31', 10, 1, 10)],
                               [('Left Third', ['Singer', 'Eave'])])


def test_a_group_hit_never_blanks_a_singing_face():
    # The owner, watching: "the hook faces light up the entire object white every once in a while". White hits on a
    # third of the house also covered the quartets singing in it.
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        show, out = _choir_show(root), root / 'Song - AI v1.xsq'
        said = _quiet_build(_write_plan(root / 'plan.json', _plan(show, out, [
            {'target': 'Singer', 'start': 0, 'end': 2, 'effect': 'Faces'},
            {'target': 'Left Third', 'at': [1.0, 3.0], 'length': 0.2, 'effect': 'On', 'colors': ['#FFFFFF']},
            {'target': 'Left Third', 'start': 1.5, 'end': 1.8, 'effect': 'Twinkle', 'colors': ['#FFFFFF']}])))
        rows = {e.get('name'): [(x.get('name'), int(x.get('startTime'))) for x in e.iter('Effect')]
                for e in ET.parse(out).getroot().find('ElementEffects') if e.get('type') == 'model'}
        assert rows['Eave'] == [('On', 1000)], rows                       # the hit moved to the other prop
        assert ('On', 3000) in rows['Left Third'] and ('On', 1000) not in rows['Left Third'], rows
        assert rows['Singer'] == [('Faces', 0)], rows
        assert 'Twinkle on group "Left Third" covers the singing face(s) Singer' in said, said


def test_lyric_timing_track_gets_phrases_words_and_mouth_shapes():
    # A one-row word track leaves a Faces effect at rest: xLights reads mouths from the third row.
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        show = fixtures.line_show(root, name='Santa', face=True)
        dic = root / 'dict'
        dic.mkdir()
        (dic / 'phoneme_mapping').write_text('AY AI\nIY E\nOW O\nM MBP\nL L\nS etc\nT etc\nK etc\n')
        (dic / 'standard_dictionary').write_text('MISTLETOE  M IY S L OW\nKISS  K IY S\n')
        (root / 'words.txt').write_text('1.0\t1.6\tkiss\n1.6\t2.4\tmistletoe\n3.5\t4.0\tzzyx\n')
        out = root / 'Song - AI v1.xsq'
        said = _quiet_build(_write_plan(root / 'plan.json', _plan(show, out, [
            {'target': 'Santa', 'start': 0, 'end': 4, 'effect': 'Faces', 'params': {'TimingTrack': 'Lead'}}],
            timing=[{'name': 'Lead', 'file': 'words.txt', 'lyrics': True, 'dict': 'dict'}])))
        el = [e for e in ET.parse(out).getroot().find('ElementEffects') if e.get('name') == 'Lead'][0]
        phrases, words, mouths = ([(x.get('label'), int(x.get('startTime')), int(x.get('endTime')))
                                   for x in L.findall('Effect')] for L in el.findall('EffectLayer'))
        assert [p[0] for p in phrases] == ['kiss mistletoe', 'zzyx'], phrases
        assert [w[0] for w in words] == ['kiss', 'mistletoe', 'zzyx']
        mistletoe = [m[0] for m in mouths if 1600 <= m[1] < 2400]
        assert mistletoe == ['MBP', 'E', 'etc', 'L', 'O'], mistletoe
        assert mouths[0][1] == 1000 and all(a[2] <= b[1] for a, b in zip(mouths, mouths[1:]))
        assert 'guessed from the letters for: zzyx' in said, said


def test_syllable_times_do_not_leak_into_the_word():
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / 'w.txt'
        f.write_text('1.0\t2.0\tbaby\t1.400\n2.0\t2.5\tgo\n')
        assert xsq_tool.read_marks(f) == [(1.0, 2.0, 'baby'), (2.0, 2.5, 'go')]
        assert xsq_tool.read_syllables(f) == {1.0: [1.4]}


def test_a_held_word_keeps_its_vowel_and_changes_shape_on_the_syllable():
    m = xsq_tool.mouth_spans(['MBP', 'AI', 'MBP', 'E'], 1000, 3000, [1400])
    assert [x[0] for x in m] == ['MBP', 'AI', 'MBP', 'E'] and m[2][1] == 1400, m
    assert m[0][2] - m[0][1] <= 100 and m[3][2] - m[3][1] >= 1400, m
    late = xsq_tool.mouth_spans(['MBP', 'AI', 'MBP', 'E'], 1000, 3000)          # no syllable time: the last vowel holds
    assert late[2][1] <= 1250 and late[-1][2] == 3000, late
    short = xsq_tool.mouth_spans(['etc', 'E', 'etc'], 0, 50)
    assert 'E' in [x[0] for x in short] and all(b > a for _, a, b in short), short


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
