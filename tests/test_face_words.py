"""Casting whole lines, fitting known words, and the gate on the finished faces."""
import numpy as np

import face_words as fw


def line(t, words, lead, back, sheet='lead', score=0.5):
    r = {'sheet': sheet, 'timed': True, 'win': fw.WIN, 'refs': [t + 0.3 * k for k in range(len(words))], 'words': words}
    for k, db in (('lead', lead), ('backing', back)):
        r[k] = {'db': db, 'score': score, 'shift': 0.0, 'fit': None}
    return r


def test_lyric_brackets_and_line_times_are_read():
    lines = fw.parse_lrc('[00:02.50] Hello there (hey hey)\n[00:06.00]\n[00:07.10] Again')
    assert [x['start'] for x in lines] == [2.5, 7.1] and lines[0]['end'] == 6.0, lines
    runs = fw.make_runs({'lines': lines})
    assert [(r['sheet'], r['words']) for r in runs][:2] == [('lead', ['hello', 'there']), ('backing', ['hey', 'hey'])], runs
    assert not runs[0]['timed'] and 2.5 <= runs[0]['refs'][1] < 6, runs


def test_a_track_running_behind_the_song_is_measured():
    mix = np.random.default_rng(1).normal(0, 0.1, 16000 * 4).astype(np.float32)
    late = np.r_[np.zeros(400, np.float32), mix]
    assert abs(fw.behind(late, mix) - 0.025) < 1e-4
    assert abs(fw.behind(mix, late) + 0.025) < 1e-4


def test_whole_lines_go_to_the_track_that_carries_them():
    verse = line(1, ['its', 'the', 'most'], -20, -40)
    hook = line(5, ['under', 'the', 'tree'], -32, -18)
    adlib = line(5.2, ['yeah'], -24, -40, sheet='backing')
    silent = line(9, ['gone', 'now'], -60, -60)
    got = [r['who'] for r in fw.cast_lines([verse, hook, adlib, silent])]
    assert got == ['lead', 'backing', 'lead', None], got


def test_a_repeated_line_keeps_its_singer():
    hooks = [line(t, ['shine', 'on', 'me'], a, -20) for t, a in ((5, -30), (25, -31), (45, -21))]
    assert [r['who'] for r in fw.cast_lines(hooks)] == ['backing'] * 3


def test_one_copy_of_a_repeated_line_with_a_misplaced_word_takes_the_others_rhythm():
    runs = [line(t, ['shine', 'on', 'me'], -20, -40) for t in (5, 25, 45)]
    runs[1]['refs'][2] += 0.9
    assert fw.repair_repeats(runs) == 1 and abs(runs[1]['refs'][2] - 25.6) < 0.01, runs[1]


def test_two_leads_are_told_apart_by_pitch_and_one_singer_is_not_split():
    runs = [line(4 * k, ['a', 'b', 'c', 'd'], -20, -40) for k in range(8)]
    for r in runs:
        r['who'] = 'lead'
    pitch = np.full(2000, np.nan)
    for k, r in enumerate(runs):
        i = int(r['refs'][0] / fw.HOP)
        pitch[i:i + 60] = 330 if k % 2 else 165
    assert abs(fw.two_voices(runs, pitch) - 12) < 0.1
    assert [r['voice'] for r in runs] == ['low', 'high'] * 4, runs
    assert fw.two_voices(runs, np.where(np.isnan(pitch), np.nan, 220.0)) is None


def test_a_leak_of_the_lead_is_not_a_harmony():
    r = line(1, ['a', 'b', 'c'], -20, -24)
    fl = np.full(200, 220.0)
    assert fw.harmony(r, fl, fl * 1.0) is None                 # same notes
    assert fw.harmony(r, fl, fl * 2 ** (4 / 12)) == 'high'     # a third above
    assert fw.harmony(r, fl, fl * 2 ** (-5 / 12)) == 'low'


def test_words_are_fitted_inside_their_window():
    ft = np.arange(200) * 0.02
    p = np.full((200, 4), 0.01)                                # 0 blank, 1 word gap, 2 and 3 letters
    p[:, 0] = 0.97
    for t, c in ((1.0, 2), (2.0, 3), (3.0, 2)):                # the first letter is heard again at 3.0
        p[int(t / 0.02), :] = 0.01
        p[int(t / 0.02), c] = 0.97
    r = fw.bounded(np.log(p), ft, [[2], [3]], [1.1, 1.9], 0.2, sep=1)
    assert abs(r[0][0] - 1.0) < 0.03 and abs(r[1][0] - 2.0) < 0.03, r
    assert r[0][2] > 0.9 and not r[0][3], r


def test_words_move_only_where_transcriptions_agree_and_the_voice_sounds():
    y = (0.1 * np.sin(2 * np.pi * 220 * np.arange(16000 * 12) / 16000)).astype(np.float32)
    names = ['alpha', 'bravo', 'charlie', 'delta', 'echo', 'foxtrot', 'golf', 'hotel', 'india', 'juliet']
    ws = [(1 + k, 1.9 + k, w) for k, w in enumerate(names)]
    a = [(s + 0.10 + (0.3 if w == 'echo' else 0) + (0.3 if w == 'golf' else 0), e, w) for s, e, w in ws]
    b = [(s - 0.05 + (0.3 if w == 'echo' else 0), e, w) for s, e, w in ws]
    got, _ = fw.settle(ws, [a, b], y)
    at = {w: s for s, _, w in got}
    assert abs(at['echo'] - 5.3) < 0.03, at                    # both hear it 0.3 s later
    assert at['golf'] == 7, at                                 # only one does
    y[int(5.2 * 16000):int(5.8 * 16000)] = 0
    assert {w: s for s, _, w in fw.settle(ws, [a, b], y)[0]}['echo'] == 5, 'moved into silence'


def test_line_timed_words_are_seeded_from_what_was_heard():
    runs = fw.make_runs({'lines': fw.parse_lrc('[00:10.00] silver bells are ringing\n[00:16.00]')})
    fw.seed_words(runs, [[(10.5, 11, 'silver'), (11.5, 12, 'bells'), (13.5, 14, 'ringing')]])
    r = runs[0]['refs']
    assert abs(r[0] - 10.5) < 0.01 and abs(r[1] - 11.5) < 0.01 and abs(r[3] - 13.5) < 0.01 and r[1] < r[2] < r[3], r


def test_the_gate_fails_a_shut_mouth_late_words_and_mouths_on_silence():
    n = 1000                                                   # 20 s; the lead sings from 0 to 10 s
    E = {'lead': np.where(np.arange(n) < 500, -20.0, -60.0), 'backing': np.full(n, -60.0)}
    words = [(k * 0.5, k * 0.5 + 0.5, 'la') for k in range(20)]
    near = [(s, 0.03) for s, _, _ in words]
    sec = [('a', 0, 10), ('b', 10, 20)]
    ok = fw.gate_sections({'lead': words, 'backing': []}, E, near, sec)
    assert not ok[0][1] and not ok[1][1], ok
    hole = fw.gate_sections({'lead': words[:12], 'backing': []}, E, near[:12], sec)
    assert any('shut mouth' in w for w in hole[0][1]), hole
    late = fw.gate_sections({'lead': words, 'backing': []}, E, [(s, 0.3) for s, _ in near], sec)
    assert any('timing' in w for w in late[0][1]), late
    ghost = fw.gate_sections({'lead': words + [(12, 12.5, 'x'), (13, 13.5, 'y')], 'backing': []}, E, near, sec)
    assert any('silent track' in w for w in ghost[1][1]), ghost
    stuck = fw.gate_sections({'lead': words, 'backing': [(1, 9, 'christmas')]}, E, near, sec)
    assert any('held open' in w for w in stuck[0][1]), stuck


def _notes(spans, n=600):
    """A backing track of plain tones (dark) or tones with bright partials (sung words), and its loudness."""
    t = np.arange(int(n * fw.HOP * 16000)) / 16000
    y = np.zeros(len(t))
    for a, b, f, bright in spans:
        m = (t >= a) & (t < b)
        y[m] += 0.1 * np.sin(2 * np.pi * f * t[m])
        if bright:
            y[m] += 0.07 * np.sin(2 * np.pi * 2000 * t[m])
    e = fw.rms_db(y)
    return y, {'lead': np.full(len(e), -22.0), 'backing': e}


def test_an_ooh_stays_open_when_only_the_pitch_steps():
    y, E = _notes([(1, 2.5, 220, 0), (2.5, 4, 262, 0)])
    got, ooh, _ = fw.group_words(fw.backing_notes(E, y), [], [(1.1, 1.4, 'we'), (1.5, 2, 'sing'), (2.1, 3, 'along')])
    assert [w for *_, w in got] == ['ooh'] and ooh == 1, got
    assert abs(got[0][0] - 1) < 0.06 and abs(got[0][1] - 4) < 0.06, got


def test_short_bright_backing_notes_take_the_leads_words():
    y, E = _notes([(1, 1.5, 220, 1), (1.7, 2.2, 220, 1), (2.4, 2.9, 220, 1)])
    lead = [(0.4, 0.9, 'a'), (1.05, 1.6, 'love'), (1.75, 2.3, 'like'), (2.45, 3.0, 'this')]
    got, _, shared = fw.group_words(fw.backing_notes(E, y), [], lead)
    assert [w for *_, w in got] == ['love', 'like', 'this'] and shared == 3, got
    assert all(abs(g[0] - s) < 0.06 for g, s in zip(got, (1, 1.7, 2.4))), got


def test_an_answer_found_by_ear_takes_the_rhythm_of_its_other_copies():
    notes = [(t, t + 0.3, 0) for t in (9.0, 10.0, 10.4, 11.1)]
    got = fw.place_repeat(['thank', 'you', 'all'], 11.0, [[1.0, 1.4, 2.1], [5.0, 5.4, 6.1]], notes)
    assert [round(s, 2) for s, _, _ in got] == [10.0, 10.4, 11.1], got


def test_words_are_cut_into_sung_syllables():
    for w, n in {'christmas': 2, 'baby': 2, 'time': 1, 'saved': 1, 'hallelujah': 4, 'storm': 1}.items():
        assert len(fw.pieces(w)) == n and ''.join(fw.pieces(w)) == w, (w, fw.pieces(w))


def test_a_mouth_that_shuts_in_a_held_note_is_a_fault_but_not_at_a_dip():
    db = np.full(300, -20.0)
    words = [(1.0, 3.0, 'baby')]
    even = [(1.0, 1.5, 'MBP'), (1.5, 2.0, 'AI'), (2.0, 2.5, 'MBP'), (2.5, 3.0, 'E')]
    assert len(fw.shape_faults(words, even, db)[0]) == 1
    db[103:108] = -30
    sung = [(1.0, 1.07, 'MBP'), (1.07, 2.08, 'AI'), (2.08, 2.15, 'MBP'), (2.15, 3.0, 'E')]
    assert not fw.shape_faults(words, sung, db)[0]
    closed, off, missed = fw.shape_faults(words, sung, db, notes=[(1.6, 2.0, 0), (4.0, 4.5, 0)])
    assert off == [(1.0, 'baby')] and missed == [(4.0, 4.5)]


def test_a_chorus_with_two_voices_does_not_swap_faces_line_by_line():
    runs = [line(3 * k, ['a', 'b', 'c', 'd'], -20, -40) for k in range(9)]
    for r, v in zip(runs, ['low'] * 5 + ['high', 'low', 'low', 'high']):
        r['who'], r['voice'], r['sure'] = 'lead', v, True
    left = np.full(2000, 0.07)
    for k in (5, 8):
        left[int(runs[k]['refs'][0] / fw.HOP):int((runs[k]['refs'][-1] + 0.5) / fw.HOP)] = 0.25
    fw.sing_together(runs, left)
    assert [r['voice'] for r in runs] == ['low'] * 5 + ['both'] * 4, runs


def test_a_held_word_lets_go_when_another_singer_takes_over():
    new, raw = [(10, 28, 'christmas')], [(10, 10.6, 'christmas')]
    assert fw.close_holds(new, raw, [8, 11.8, 15]) == [(10, 11.8, 'christmas')]
    assert fw.close_holds(new, raw, [8, 40]) == [(10, 12.6, 'christmas')]
    assert fw.close_holds(new, raw, [8, 40], follow=[(10.05, 10.9, 'christmas')]) == [(10, 10.9, 'christmas')]
    assert fw.close_holds([(10, 13, 'long')], [(10, 13, 'long')], [8, 11]) == [(10, 13, 'long')]


def test_oohs_left_with_the_instruments_are_found_from_one_the_sheet_lists():
    t = np.arange(16000 * 12) / 16000
    y = 0.01 * np.random.default_rng(1).standard_normal(len(t))
    def chord(at, notes, n=0.4):
        on = (t >= at) & (t < at + n)
        y[on] += 0.1 * sum(np.sin(2 * np.pi * f * t[on]) for f in notes)
    for at in (2, 5, 9):
        chord(at, (330, 392, 494))
    chord(7, (260, 450, 700))                            # another instrument
    E = {k: np.full(601, -90.0) for k in ('lead', 'backing')}
    got = fw.hidden_oohs(y, E, [5.1])
    assert [round(s) for s, _, _ in got] == [2, 5, 9], got
    assert all(abs(s - round(s)) < 0.08 and 0.28 < e - s < 0.62 for s, e, _ in got), got
    E['lead'][420:480] = -20                             # someone is singing at 9 s: leave it to the voice tracks
    assert [round(s) for s, _, _ in fw.hidden_oohs(y, E, [5.1])] == [2, 5]
    assert fw.hidden_oohs(y, E, []) == []
