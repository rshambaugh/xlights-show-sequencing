# The phrase score

Step 2's score, written as data so the render can be compared with it. One file per song,
`analysis/phrase-score.json`. Start it from the audio analysis, then fill it in by listening:

```
python3 scripts/score_check.py template analysis/sections.txt > analysis/phrase-score.json
```

```json
{
 "schema_version": 1,
 "timebase": "seconds",
 "sections_file": "sections.json",
 "bar_track": "Bars",
 "phrases": [
  {"id": "chorus1", "start_s": 43.55, "end_s": 58.80, "bars": "17-24",
   "sound": "bells over wubs", "lead_section": "Garage", "support_sections": ["Left House"],
   "energy": "high",
   "changes": [
    {"at_s": 43.55, "kind": "lead_handoff", "section": "Garage", "from_section": "Mini Pines",
     "tolerance_s": 0.25},
    {"at_s": 43.55, "kind": "coverage_rise", "section": null, "tolerance_s": 0.25},
    {"at_s": 51.20, "kind": "colour_change", "section": "Left House", "tolerance_s": 0.25}
   ]}
 ]
}
```

- **Times are seconds**, even when the tempo changes. `bars` is a label for people.
- **`sections_file`** is the owner's display sections JSON (the one `show_check.py --sections` takes:
  which groups make up each part of the display), not the song's `analysis/sections.txt`. Use `null`
  when there is none.
- **Section names** are the owner's (`sections.json`, the same file `show_check.py --sections` takes),
  or any group or model name in their layout. `null` means the whole display.
- **`lead_section`** must match the plan's `"leads"` (Step 2) and the owner's own sections.
- **`energy`**: low, medium, high or peak. The check compares how much of the display is lit in each
  level's phrases: the loudest level should light at least 15 points more than the low phrases, or
  the show can't build however well each change lands. Three AI-built versions of one song failed
  this with every phrase about half lit (low 51%, peak 50%).
- **`changes`**: what the music asks the display to do at that moment. Only these kinds, because
  they can be measured:

| kind | observed when |
|---|---|
| `lead_handoff` | the section is the most active part of the display after the moment (and `from_section` was ahead of it before) |
| `look_change` | the section's effect families, main colour or lit share change across the moment |
| `colour_change` | the section's main colour differs before and after |
| `coverage_rise` / `coverage_drop` | the section's lit share rises or falls by at least 10% of its pixels |
| `blackout` | the section (or display) goes dark within the tolerance |

Write the feel in prose (`sound`, your plan notes). The score names only what can be seen.

## Checking a render against it

```
python3 scripts/score_check.py check analysis/phrase-score.json SEQ.xsq SEQ.fseq --layout <show folder> \
    --sections sections.json --plan plan.json --json analysis/score-report.json
```

It compares one second before and after each marked moment (outside its tolerance) and reports
each change as observed, missing or unverifiable, with the numbers it measured and short hashes
of the score, sequence and render. It also checks each phrase's lead is the most active part of
the display among the sections that don't share props with it, and that the score's leads match
the plan's.

**A missing change is a REVIEW note, never a failure**: it marks a place to watch with the audio.
The measures are new and were tried on one show; treat them as prompts until they have been
checked on other owners' layouts and on shows owners approved. Passing this check does not mean
the show feels like the song: only watching it with the audio can tell you that.
