"""--report-anon is valid JSON and carries no names, paths, audio, or addresses."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

import show_check
import xlights_layout

import fixtures


def test_layout_categories_match_the_five_fixtures():
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        cases = [
            (fixtures.starter, 'starter'),
            (fixtures.matrix_tree, 'matrix_tree'),
            (fixtures.submodel_groups, 'submodel_groups'),
            (fixtures.controller_starts, 'unresolved_controllers'),
            (fixtures.dense, 'dense'),
        ]
        for make, category in cases:
            show = make(root)
            assert show_check.layout_category(xlights_layout.load(show)) == category, category


def test_bar_source_drops_the_track_name():
    assert show_check.bar_source('given') == 'given'
    assert show_check.bar_source('timing track "secret-carol bars"') == 'bars_or_measures'
    assert show_check.bar_source('timing track "secret-carol beats" x 4') == 'beats_x4'
    assert show_check.bar_source('no Bars or Beats timing track, so 2 s is assumed; pass --bar-seconds') == 'assumed'
    assert 'secret-carol' not in show_check.bar_source('timing track "secret-carol bars"')


def _secret_show(root):
    ip = '.'.join(['198', '51', '100', '23'])
    song = 'secret-carol'
    models = [
        fixtures.model('Porch West', 'Single Line', '1', -10, 1, 1),
        fixtures.model('Post Mid', 'Single Line', '4', 0, 1, 1),
        fixtures.model('Gable North', 'Single Line', '7', 10, 1, 1),
    ]
    show = fixtures.write_show(root / 'house-secret-path', models, [
        ('Whole Yard', ['Porch West', 'Gable North']),
    ])
    n = 240
    frames = np.zeros((n, 9), np.uint8)
    red, blue, green = (255, 0, 0), (0, 0, 255), (0, 255, 0)
    for i in range(n):
        if (i // 8) % 5 == 0:                     # every fifth 2-second bar is dark, so the show isn't flat
            continue
        frames[i, 0:3] = red if i % 2 == 0 else blue
        frames[i, 3:6] = blue if i % 2 == 0 else red
        frames[i, 6:9] = green if i % 2 == 0 else red
    fseq = fixtures.write_fseq(root / 'secret-render.fseq', frames, step_ms=250)
    xsq = fixtures.write_xsq(
        root / 'secret-sequence.xsq',
        {
            'Porch West': [('On', 0, 15), ('Twinkle', 15, 30), ('Shockwave', 30, 45), ('Plasma', 45, 60)],
            'Whole Yard': [('On', 0, 2)],
        },
        duration=60,
        media=f'Media/{ip}/{song}.wav',
        comment=f'controller {ip}',
        timing=(f'{song} bars', 9, 2.0),
    )
    forbidden = [
        'house-secret-path', 'secret-sequence', 'secret-render', 'secret-carol',
        'Porch West', 'Gable North', 'Post Mid', 'Whole Yard', ip, '.wav', '.xsq', '.fseq', 'Media/',
    ]
    return show, xsq, fseq, forbidden


def test_report_anon_is_json_without_names_paths_or_addresses():
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        show, xsq, fseq, forbidden = _secret_show(root)
        full = show_check.check(xsq, fseq, show)
        full_text = json.dumps(full)
        assert 'Porch West' in full_text
        assert 'Whole Yard' in full_text
        assert 'secret-carol' in full_text

        out = root / 'anon.json'
        proc = subprocess.run(
            [sys.executable, str(Path(show_check.__file__)), str(xsq), str(fseq),
             '--layout', str(show), '--report-anon', '--json', str(out)],
            capture_output=True, text=True)
        assert proc.returncode == 0, proc.stderr
        data = json.loads(proc.stdout)
        assert json.loads(out.read_text()) == data
        blob = proc.stdout + proc.stderr + out.read_text()
        for secret in forbidden:
            assert secret not in blob, secret
        assert data['schema_version'] == 'show_check.anon.v1'
        assert data['ready'] is True
        assert data['scores']['held_long_share'] == 0.0
        assert data['timing']['bar_source'] == 'bars_or_measures'
        assert data['timing']['bar_seconds'] == 2.0
        assert data['layout']['category'] == 'starter'
        assert data['layout']['models'] == 3
        assert data['scores']['rows_judged'] == 1
        assert data['coverage']['street_groups_used'] == 1
        assert 'street_low' in data['flags']['notes']
        assert 'feel_unchecked' in data['flags']['notes']
        assert data['flags']['fails'] == []
        assert data['diversity']['families']
        assert data['limits']['hold_bars'] == 2
        assert all(s['id'].startswith('section_') for s in data['holds']['sections'])


def test_report_anon_flags_a_single_blip_hold():
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        show = fixtures.two_props(root)
        frames = fixtures.colour_frames('blip')
        fseq = fixtures.write_fseq(root / 'render.fseq', frames, step_ms=250)
        xsq = fixtures.write_xsq(root / 'seq.xsq', {
            'Left Prop': [('On', 0, 5), ('Twinkle', 5, 10), ('Shockwave', 10, 15), ('Plasma', 15, 20)],
        }, duration=20)
        proc = subprocess.run(
            [sys.executable, str(Path(show_check.__file__)), str(xsq), str(fseq),
             '--layout', str(show), '--bar-seconds', '2', '--report-anon'],
            capture_output=True, text=True)
        assert proc.returncode == 1
        data = json.loads(proc.stdout)
        assert data['scores']['held_long_share'] == 1.0
        assert data['flags']['fails'] == ['colour_hold']
        assert 'Left Prop' not in proc.stdout
        assert 'Right Prop' not in proc.stdout
