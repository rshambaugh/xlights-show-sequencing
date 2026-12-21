#!/usr/bin/env python3
"""Build docs/effect-settings.md, the human-readable copy of references/effect-settings.json.

The skill itself reads the JSON through `scripts/xsq_tool.py effects "Name"` and `recipes`, so the
194 KB markdown is not in the skill or its zip; it lives in docs/ for people browsing the repo.

    python3 tools/build_docs.py          # rewrite docs/effect-settings.md
    python3 tools/build_docs.py --check  # exit 1 if it is out of date (for tests and CI)
"""
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SKILL = REPO / 'xlights-show-sequencing'
sys.path.insert(0, str(SKILL / 'scripts'))
import xsq_tool  # noqa: E402  (plan_name: the name a plan uses for a setting)

OUT = REPO / 'docs' / 'effect-settings.md'

HEAD = """# What every xLights effect setting does

Read from the xLights render code. Use it to pick settings for a moment and a prop, then check
the render. `scripts/xsq_tool.py effects "Name"` prints the same for one effect, with ranges;
`scripts/xsq_tool.py recipes "build" "mega tree"` finds recipes by moment and prop. The owner's
playbook always wins. Notes marked (unverified) were not settled by the source.

This file is generated from `xlights-show-sequencing/references/effect-settings.json` by
`tools/build_docs.py`. Edit the JSON, then run the script.
"""


def build():
    notes = json.loads((SKILL / 'references' / 'effect-settings.json').read_text())['effects']
    cat = json.loads((SKILL / 'references' / 'effect-catalog.json').read_text())['effects']
    out = [HEAD]
    for name in sorted(notes):
        m = notes[name]
        keys = cat.get(name, {}).get('settings', {})
        out.append(f'## {name}\n\n{m["looks"]}\n')
        lines = []
        for k, note in sorted(m['settings'].items(), key=lambda kv: xsq_tool.short_name(kv[0])):
            s = keys.get(k, {})
            extra = ''
            if s.get('choices'):
                extra = ' (' + ' | '.join(s['choices']) + ')'
            elif s.get('min') is not None and s.get('max') is not None:
                extra = f' ({s["min"]} to {s["max"]})'
            lines.append(f'- **{xsq_tool.plan_name(k, keys or m["settings"])}**{extra}: {note}')
        out.append('\n'.join(lines) + '\n')
        if m.get('recipes'):
            rs = []
            for r in m['recipes']:
                sets = ', '.join(f'{xsq_tool.plan_name(k, keys or m["settings"])}={v}'
                                 for k, v in r['settings'].items())
                rs.append(f'- {r.get("moment")} on {r.get("prop")}: {sets}. {r.get("why", "")}'.rstrip())
            out.append('Recipes:\n' + '\n'.join(rs) + '\n')
        if m.get('traps'):
            out.append('Traps:\n' + '\n'.join(f'- {t}' for t in m['traps']) + '\n')
    return '\n'.join(out)


def main():
    text = build()
    if '--check' in sys.argv:
        if not OUT.exists() or OUT.read_text() != text:
            print(f'{OUT.relative_to(REPO)} is out of date: run python3 tools/build_docs.py')
            sys.exit(1)
        print(f'{OUT.relative_to(REPO)} is current')
        return
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(text)
    print(f'wrote {OUT.relative_to(REPO)} ({len(text) // 1024} KB, {text.count(chr(10) + "## ")} effects)')


if __name__ == '__main__':
    main()
