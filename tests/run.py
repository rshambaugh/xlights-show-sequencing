#!/usr/bin/env python3
"""Run every test in this folder. Python standard library and numpy only.

    python3 tests/run.py

Exit 0 when every test passes, 1 otherwise. One line per test.
"""
import importlib.util
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'xlights-show-sequencing' / 'scripts'
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(Path(__file__).resolve().parent))


def load_modules():
    mods = []
    for path in sorted(Path(__file__).parent.glob('test_*.py')):
        spec = importlib.util.spec_from_file_location(path.stem, path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        mods.append(mod)
    return mods


def main():
    passed, failed = 0, 0
    for mod in load_modules():
        names = sorted(n for n in dir(mod) if n.startswith('test_'))
        for name in names:
            fn = getattr(mod, name)
            if not callable(fn):
                continue
            label = f'{mod.__name__}.{name}'
            try:
                fn()
            except Exception as exc:
                failed += 1
                print(f'FAIL  {label}: {exc}')
                traceback.print_exc()
            else:
                passed += 1
                print(f'PASS  {label}')
    total = passed + failed
    print(f'\n{passed} passed, {failed} failed, {total} total')
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
