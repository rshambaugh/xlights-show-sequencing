"""Snapping Whisper's rough word times onto the vocal itself."""
import vocal_check


def test_words_move_onto_the_vocal_onset_and_close_in_gaps():
    step = 0.01
    voiced = [True] * 400
    for i in range(180, 230):           # the singer breathes from 1.80 s to 2.30 s
        voiced[i] = False
    marks = [(0.50, 1.20, 'i'),         # Whisper runs "i" long, over the next word's onset at 1.00
             (1.15, 2.60, 'want'),      # starts late; the voice stops at 1.80 inside it
             (2.50, 3.00, 'you')]
    onsets = [0.52, 1.00, 2.31]
    got = vocal_check.snap_words(marks, onsets, voiced, step)
    assert got[0] == (0.52, 1.0, 'i'), got          # cut back to the next word's onset
    assert got[1][0] == 1.0 and abs(got[1][1] - 1.8) < 0.02, got     # ends where the voice goes silent
    assert got[2][0] == 2.31, got
    assert all(a[1] <= b[0] for a, b in zip(got, got[1:]))


def test_a_word_with_no_onset_nearby_keeps_its_start():
    voiced = [True] * 160 + [False] * 140      # the voice stops at 1.60
    got = vocal_check.snap_words([(1.0, 1.5, 'oh')], [3.0], voiced, 0.01)
    assert got[0][0] == 1.0 and abs(got[0][1] - 1.6) < 0.02, got


def test_a_held_note_keeps_the_mouth_open_until_the_voice_stops():
    step = 0.01
    voiced = [True] * 300
    for i in range(150, 160):           # a 0.1 s dip inside the held note is not its end
        voiced[i] = False
    for i in range(220, 260):           # the note ends at 2.20, then a breath
        voiced[i] = False
    marks = [(0.50, 1.00, 'snow'),      # Whisper ends the held "snow" at 1.00
             (2.60, 2.90, 'the')]
    got = vocal_check.snap_words(marks, [0.50, 2.60], voiced, step)
    assert abs(got[0][1] - 2.2) < 0.02, got     # held through the dip, closed when the voice stops
    assert got[1][0] == 2.6, got
