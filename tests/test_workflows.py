"""CI runs the suite; a version tag releases with tools/package.sh."""
import contextlib
import io
import os
import re
import tempfile
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WF = ROOT / '.github' / 'workflows'


def _workflow(name):
    return (WF / name).read_text(encoding='utf-8')


def _release_notes_namespace():
    """Run the release workflow's CHANGELOG extractor, not a copy of it."""
    text = _workflow('release.yml')
    marker = "python3 - <<'PY'\n"
    start = text.index(marker) + len(marker)
    close = re.search(r'\n[ ]*PY\n', text[start:])
    assert close, 'release notes script has no closing PY'
    code = textwrap.dedent(text[start:start + close.start()])
    ns = {'__name__': 'release_notes'}
    exec(compile(code, 'release.yml', 'exec'), ns)
    return ns


def test_ci_runs_the_suite_on_push_and_pull_request():
    text = _workflow('ci.yml')
    assert '\n  push:\n' in text
    assert '\n  pull_request:\n' in text
    assert 'python3 tests/run.py' in text
    assert 'numpy' in text
    assert 'package_skill' not in text
    assert 'tools/package.sh' not in text


def test_release_tests_then_packages_with_tools_package_sh():
    text = _workflow('release.yml')
    assert "'v*'" in text
    assert 'python3 tests/run.py' in text
    assert 'bash tools/package.sh' in text
    assert text.index('python3 tests/run.py') < text.index('bash tools/package.sh')
    assert text.index('bash tools/package.sh') < text.index('dist/RELEASE_NOTES.md')
    assert 'dist/xlights-show-sequencing.zip' in text
    assert 'dist/SHA256SUMS.txt' in text
    assert 'dist/XLIGHTS_AI_PLAYBOOK.md' in text
    assert '--notes-file' in text
    assert 'dist/RELEASE_NOTES.md' in text
    assert '--generate-notes' not in text
    assert 'package_skill' not in text
    script = (ROOT / 'tools' / 'package.sh').read_text(encoding='utf-8')
    assert '"$REPO/dist/XLIGHTS_AI_PLAYBOOK.md"' in script


def test_changelog_section_matches_the_real_file():
    release_notes = _release_notes_namespace()['release_notes']
    text = (ROOT / 'CHANGELOG.md').read_text(encoding='utf-8')

    current = release_notes(text, 'v0.7.2')
    assert current.startswith('## 0.7.2 (2026-12-21)\n')
    assert "The sampler's `--video` option works." in current
    assert '## 0.7.1' not in current

    titled = release_notes(text, '0.7.0')
    assert titled.startswith('## 0.7.0 (2026-12-21): see and rate effects\n')
    assert 'sampler.py' in titled
    assert '## 0.6.1' not in titled

    first = release_notes(text, 'v0.1.0')
    assert first.startswith('## 0.1.0 (2026-12-21): first share\n')
    assert 'First version shared with testers.' in first
    assert '## 0.2.0' not in first

    planted = '## 0.7.20 (2026-12-21)\n\n- twenty\n\n' + text
    assert 'twenty' not in release_notes(planted, '0.7.2')


def test_missing_or_empty_changelog_section_fails():
    ns = _release_notes_namespace()
    release_notes = ns['release_notes']
    text = (ROOT / 'CHANGELOG.md').read_text(encoding='utf-8')
    for version in ('v9.9.9', '0.7', 'nope'):
        try:
            release_notes(text, version)
        except LookupError:
            pass
        else:
            raise AssertionError(version)

    empty = '# Changes\n\n## 1.2.3 (2026-12-21)\n\n## 1.2.2 (2026-12-21)\n\n- kept\n'
    try:
        release_notes(empty, '1.2.3')
    except LookupError as exc:
        assert 'empty' in str(exc)
    else:
        raise AssertionError('empty section')

    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        (root / 'CHANGELOG.md').write_text(empty, encoding='utf-8')
        cwd = os.getcwd()
        old = os.environ.get('TAG')
        try:
            os.chdir(root)
            os.environ['TAG'] = 'v1.2.2'
            assert ns['main']() == 0
            written = (root / 'dist' / 'RELEASE_NOTES.md').read_text(encoding='utf-8')
            assert written.startswith('## 1.2.2 (2026-12-21)\n')
            assert '- kept' in written
            assert '## 1.2.3' not in written
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                os.environ['TAG'] = 'v1.2.3'
                assert ns['main']() == 1
                os.environ['TAG'] = 'v9.9.9'
                assert ns['main']() == 1
            messages = err.getvalue()
            assert 'empty' in messages
            assert 'no section' in messages
        finally:
            os.chdir(cwd)
            if old is None:
                os.environ.pop('TAG', None)
            else:
                os.environ['TAG'] = old
