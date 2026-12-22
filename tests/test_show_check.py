"""Colour holds, street groups, and Bars looks."""
import tempfile
from pathlib import Path

import numpy as np

import show_check

import fixtures


def test_rapid_alternation_hold_score_is_zero():
    # One sample of red, one of blue, and so on. A blip is folded only when the SAME colour
    # sits on both sides for at least half a second, so this is many short holds, not one long one.
    seq = ['red', 'blue'] * 40
    holds = show_check.colour_holds({'section': seq}, bar_s=2.0)
    assert holds['section']['held_long_share'] == 0.0


def test_single_blip_inside_a_hold_scores_one():
    # Twenty seconds of red with one quarter-second blue blip in the middle stays one hold.
    seq = ['red'] * 40 + ['blue'] + ['red'] * 40
    holds = show_check.colour_holds({'section': seq}, bar_s=2.0)
    assert holds['section']['held_long_share'] == 1.0
    assert holds['section']['longest_hold_bars'] > show_check.HOLD_BARS


def _run_colour(pattern):
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        show = fixtures.two_props(root)
        frames = fixtures.colour_frames(pattern)
        fseq = fixtures.write_fseq(root / 'render.fseq', frames, step_ms=250)
        left = 'Left Prop'
        xsq = fixtures.write_xsq(root / 'seq.xsq', {
            left: [('On', 0, 5), ('Twinkle', 5, 10), ('Shockwave', 10, 15), ('Plasma', 15, 20)],
        }, duration=20)
        return show_check.check(xsq, fseq, show, bar_given=2.0)


def test_rendered_alternation_is_not_a_long_hold():
    report = _run_colour('alternate')
    assert report['held_long_share'] == 0.0
    assert not any(f.startswith('Colours sit still') for f in report['fails'])


def test_rendered_single_blip_is_a_long_hold():
    report = _run_colour('blip')
    assert report['held_long_share'] == 1.0
    assert any(f.startswith('Colours sit still') for f in report['fails'])


def _run_dynamics(pattern):
    """40 two-second bars on two one-pixel props. 'flat': both lit all song, every effect one bar long.
    'shaped': quiet bars and effects of many lengths."""
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        show = fixtures.two_props(root)
        n = 320                                   # 250 ms frames, 80 s, 40 bars of 2 s
        frames = np.zeros((n, 6), np.uint8)
        if pattern == 'flat':
            frames[:, 0:3] = fixtures.RED
            frames[:, 3:6] = fixtures.BLUE
            effs = [(['On', 'Twinkle', 'Plasma', 'Shockwave'][i % 4], 2 * i, 2 * i + 2) for i in range(40)]
        else:
            for i in range(n):
                bar = i // 8
                if bar % 5 != 0:                  # every fifth bar is dark
                    frames[i, 0:3] = fixtures.RED if bar % 2 else fixtures.GREEN
                if bar % 3 == 0:
                    frames[i, 3:6] = fixtures.BLUE
            effs, t, k = [], 0.0, 0
            for length in [7, 0.5, 0.5, 3, 11, 1.5, 6, 0.5, 13, 5, 9, 4, 0.5, 18.5]:
                effs.append((['On', 'Twinkle', 'Plasma', 'Shockwave'][k % 4], t, t + length))
                t, k = t + length, k + 1
        fseq = fixtures.write_fseq(root / 'r.fseq', frames, step_ms=250)
        xsq = fixtures.write_xsq(root / 's.xsq', {'Left Prop': effs}, duration=80, timing=('Bars', 40, 2.0))
        return show_check.check(xsq, fseq, show)


def test_flat_and_clockwork_sequences_fail():
    r = _run_dynamics('flat')
    assert r['dynamics']['spread'] == 0.0 and r['dynamics']['quiet_share'] == 0.0
    assert r['one_bar_effects_share'] == 1.0
    assert any(f.startswith('The display is equally full') for f in r['fails'])
    assert any(f.startswith('Effects change on the bar line') for f in r['fails'])


def test_shaped_sequence_passes_dynamics():
    r = _run_dynamics('shaped')
    assert r['dynamics']['quiet_share'] > 0
    assert r['one_bar_effects_share'] < show_check.CLOCKWORK_MAX
    assert not any(f.startswith('The display is equally full') for f in r['fails'])
    assert not any(f.startswith('Effects change on the bar line') for f in r['fails'])


def test_starter_street_groups_skip_the_whole_house():
    with tempfile.TemporaryDirectory() as d:
        show = fixtures.starter(Path(d))
        L = __import__('xlights_layout').load(show)
        props = show_check.pixel_models(L)
        got = show_check.street_groups(L, props, None)
        assert got == ['Yard Left', 'Yard Right']
        assert 'Whole House' not in got
        assert 'Roofline' not in got


def test_nested_active_child_street_groups():
    with tempfile.TemporaryDirectory() as d:
        show = fixtures.dense(Path(d))
        L = __import__('xlights_layout').load(show)
        props = show_check.pixel_models(L)
        assert 'A Spare' not in props
        got = show_check.street_groups(L, props, None)
        # All Display covers the yard, so it is not a section. North Block is two streets that
        # together cover it, so it is not a section either. A House still counts: its inactive
        # spare is ignored and the active members are a real part of the street.
        assert got == ['A House', 'A Windows', 'B House', 'C House']
        assert 'All Display' not in got
        assert 'North Block' not in got
        assert 'Stored' not in got


def test_submodel_group_counts_active_parent_props():
    with tempfile.TemporaryDirectory() as d:
        show = fixtures.submodel_groups(Path(d))
        L = __import__('xlights_layout').load(show)
        assert show_check.expand(L, ['Nested Span']) == ['Roof A', 'Wall B']
        assert show_check.expand(L, ['Dead Subs']) == ['Tree C']
        props = show_check.pixel_models(L)
        assert 'Tree C' not in props
        got = show_check.street_groups(L, props, None)
        assert 'Span' in got
        assert 'Nested Span' in got
        assert 'Dead Subs' not in got
        assert 'East Side' not in got


def test_bars_static_is_not_a_chase():
    with tempfile.TemporaryDirectory() as d:
        path = fixtures.write_bars_xsq(Path(d) / 'bars.xsq')
        rows = show_check.read_rows(path)['Prop']
        looks = [name for name, _a, _b in rows]
        families = [show_check.family(name) for name in looks]
        assert looks == [
            'Bars', 'Bars static', 'Bars static', 'Bars expanding', 'Bars expanding', 'Bars', 'Bars']
        assert families == [
            'chase along a line', 'texture', 'texture', 'burst', 'burst',
            'chase along a line', 'chase along a line']
        assert families[1] != 'chase along a line'
        assert families[2] != 'chase along a line'
        assert 'chase along a line' not in families[1:5]
