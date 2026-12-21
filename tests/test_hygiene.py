"""Repo hygiene: no addresses, no vendor or house leaks, and one playbook text."""
import re
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

IPV4 = re.compile(
    r'\b(?:(?:25[0-5]|2[0-4]\d|[01]?\d\d?)\.){3}(?:25[0-5]|2[0-4]\d|[01]?\d\d?)\b')
EMAIL = re.compile(r'[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}')
ADDRESS = re.compile(
    r'\b\d{1,5}\s+[A-Z][a-z]+\s+'
    r'(?:Street|St|Avenue|Ave|Road|Rd|Drive|Dr|Lane|Ln|Court|Ct|Boulevard|Blvd)\b')
HOME = '/' + 'Users' + '/'

# Stored backwards so this file does not itself contain the names it forbids.
_VENDOR_REVERSED = (
    'oyocsob',
    'oroc yadiloh',
    'orocyadiloh',
    'gnireenigne treblig',
    'amar-o-thgil',
    'amarothgil',
    'noelnim',
    'secivednas',
    'secived nas',
    'xipsknih',
    'nocxip',
    'pluk',
)
VENDORS = [s[::-1] for s in _VENDOR_REVERSED]
SKIP_DIRS = {'.git', '__pycache__', '.venv', 'dist'}
TEXT_SUFFIXES = {'.py', '.md', '.json', '.yml', '.yaml', '.txt', '.xml'}


def _iter_text(root):
    root = Path(root)
    for path in root.rglob('*'):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.suffix.lower() in TEXT_SUFFIXES or path.suffix == '':
            yield path


def scan(root):
    """[(path, line_no, kind, text)] for private or public IPv4, vendor names, or street addresses."""
    problems = []
    vendor_rx = re.compile('|'.join(re.escape(v) for v in VENDORS), re.I)
    for path in _iter_text(root):
        try:
            text = path.read_text(encoding='utf-8')
        except UnicodeDecodeError:
            problems.append((str(path), 0, 'encoding', 'not utf-8'))
            continue
        for i, line in enumerate(text.splitlines(), 1):
            for ip in IPV4.findall(line):
                if not ip.startswith('127.'):
                    problems.append((str(path), i, 'ip', ip))
            for match in EMAIL.findall(line):
                problems.append((str(path), i, 'email', match))
            if ADDRESS.search(line):
                problems.append((str(path), i, 'address', ADDRESS.search(line).group(0)))
            if HOME in line:
                problems.append((str(path), i, 'home', HOME))
            found = vendor_rx.search(line)
            if found:
                problems.append((str(path), i, 'vendor', found.group(0)))
    return problems


def test_repo_has_no_addresses_vendors_or_house_paths():
    problems = scan(REPO)
    assert not problems, problems[:8]


def test_scanner_flags_a_planted_address_and_vendor():
    ip = '.'.join(['203', '0', '113', '9'])
    vendor = 'bosco' + 'yo'
    with tempfile.TemporaryDirectory() as d:
        note = Path(d) / 'note.md'
        note.write_text(f'controller {ip}\nprops from {vendor}\n12 Oak Street\n')
        kinds = {kind for _p, _n, kind, _t in scan(d)}
        assert kinds == {'ip', 'vendor', 'address'}


def test_playbook_copies_are_identical():
    copies = sorted(p for p in REPO.rglob('XLIGHTS_AI_PLAYBOOK.md')
                    if not SKIP_DIRS.intersection(p.relative_to(REPO).parts))
    assert [p.relative_to(REPO).as_posix() for p in copies] == [
        'XLIGHTS_AI_PLAYBOOK.md',
        'xlights-show-sequencing/XLIGHTS_AI_PLAYBOOK.md',
    ]
    assert copies[0].read_bytes() == copies[1].read_bytes()
