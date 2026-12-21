#!/usr/bin/env python3
"""Give each pluck (or any onset label file) the note sounding with it, from Silvet's notes.txt.

    python3 scripts/pluck_notes.py analysis/plucks.txt analysis/vamp/notes.txt analysis/pluck_notes.txt

For each mark it picks the highest note starting within --window seconds (else a note already
sounding), and writes "start  start  NOTE" lines. Marks with no note are left out. Use the result with
"target_by_label" in a plan, so each pluck lights the prop tuned to its note:

    {"target_by_label": {"C": "Tree C", "C#": "Tree C#", ...}, "at": "analysis/pluck_notes.txt",
     "length": 0.35, "effect": "On", "params": {"start": 100, "end": 0}, "priority": 2}

On a full mix Silvet is muddy; a melody or bells stem gives a cleaner line.
"""
import argparse
import re
from collections import Counter

NAMES = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']


def midi(n):
    m = re.match(r'([A-G]#?)(-?\d+)', n)
    return NAMES.index(m.group(1)) + 12 * (int(m.group(2)) + 1) if m else -1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('marks')
    ap.add_argument('notes')
    ap.add_argument('out')
    ap.add_argument('--window', type=float, default=0.08)
    a = ap.parse_args()
    notes = []
    for line in open(a.notes):
        p = line.strip().split('\t')
        if len(p) >= 3:
            notes.append((float(p[0]), float(p[1]), p[2].split()[0]))
    marks = [float(line.split('\t')[0]) for line in open(a.marks) if line.strip()]
    out = []
    for t in marks:
        c = [x for x in notes if abs(x[0] - t) <= a.window] or [x for x in notes if x[0] - 0.02 <= t < x[1]]
        if c:
            out.append((t, max(c, key=lambda x: midi(x[2]))[2]))
    with open(a.out, 'w') as f:
        f.writelines(f'{t:.3f}\t{t:.3f}\t{n}\n' for t, n in out)
    print(f'{len(out)} of {len(marks)} marks got a note ->', a.out)
    print(Counter(re.sub(r'-?\d+$', '', n) for _, n in out).most_common())


if __name__ == '__main__':
    main()
