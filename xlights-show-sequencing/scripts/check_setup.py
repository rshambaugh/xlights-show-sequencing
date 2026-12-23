#!/usr/bin/env python3
"""Check what this machine has for the skill, and recommend what to install. Run it at the start of
every new show (and tell the owner what is missing in plain words; installing is their call).

    python3 check_setup.py [--show "<show folder>"]
"""
import argparse
import importlib.util
import os
import platform
import shutil
import sys
from pathlib import Path


def has_mod(name):
    return importlib.util.find_spec(name) is not None


def vamp_dirs():
    home = Path.home()
    sysname = platform.system()
    if sysname == 'Darwin':
        c = [home / 'Library/Audio/Plug-Ins/Vamp', Path('/Library/Audio/Plug-Ins/Vamp')]
    elif sysname == 'Windows':
        c = [Path(os.environ.get('ProgramFiles', 'C:/Program Files')) / 'Vamp Plugins']
    else:
        c = [home / 'vamp', home / '.vamp', Path('/usr/local/lib/vamp'), Path('/usr/lib/vamp')]
    extra = os.environ.get('VAMP_PATH')
    if extra:
        c += [Path(p) for p in extra.split(os.pathsep)]
    return [d for d in c if d.is_dir()]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--show')
    a = ap.parse_args()
    rows = []

    def row(ok, what, why, how):
        rows.append((ok, what, why, how))

    row(sys.version_info >= (3, 8), f'Python {platform.python_version()}', 'runs every script', 'python.org, 3.9 or newer')
    for mod, why in (('numpy', 'audio maths'), ('librosa', 'beats, onsets, wubs, plucks (analyse_audio.py)'),
                     ('soundfile', 'reading audio'), ('zstandard', 'reading .fseq renders (fseq_check.py)')):
        row(has_mod(mod), mod, why, 'pip install -r scripts/requirements.txt')
    dirs = vamp_dirs()
    libs = {p.stem for d in dirs for p in d.iterdir() if p.suffix in ('.dylib', '.dll', '.so')}
    row('qm-vamp-plugins' in libs, 'Vamp: Queen Mary plugins',
        'the beat, bar, onset and section finders xLights uses; a second opinion on the beat grid',
        'xLights: Tools menu > Vamp plugins download, or the pack at vamp-plugins.org/pack.html')
    row('silvet' in libs, 'Vamp: Silvet', 'names the notes played (for props tuned to notes, melody lines)',
        'same Vamp plugin pack')
    row('pyin' in libs, 'Vamp: pYIN', 'follows a sung or played melody line', 'same Vamp plugin pack')
    row(has_mod('vamp'), 'Python Vamp host', 'lets vamp_analyse.py run those plugins without the xLights window',
        'pip install numpy && pip install --no-build-isolation vamp')
    row(has_mod('demucs') or bool(shutil.which('demucs')), 'Demucs (optional, large)',
        'splits vocals, drums, bass and other: cleaner kicks, plucks, notes and face sync', 'pip install demucs')
    row(has_mod('whisper'), 'Whisper (optional, large)', 'hears every sung word (vocal_check.py words)',
        'pip install openai-whisper')
    row(has_mod('torchaudio') and has_mod('yaml'), 'torchaudio and pyyaml (optional, large)',
        'fits the real lyrics onto the voices for singing faces (face_words.py parts)', 'pip install torch torchaudio pyyaml')
    row(has_mod('audio_separator') or bool(shutil.which('audio-separator')), 'audio-separator (optional, large)',
        'splits the lead singer from the backing singers, so each face gets its own part', 'pip install "audio-separator[cpu]"')
    row(bool(shutil.which('ffmpeg')), 'ffmpeg', 'audio decoding and preview videos', 'ffmpeg.org or a package manager')
    xl = shutil.which('xLights') or any(Path(p).exists() for p in (
        '/Applications/xLights.app', 'C:/Program Files/xLights/xLights.exe', '/usr/bin/xLights'))
    row(bool(xl), 'xLights', 'renders sequences (also headless: --headless)', 'xlights.org')
    if a.show:
        s = Path(a.show)
        row((s / 'xlights_rgbeffects.xml').exists(), 'Show folder layout', 'every plan reads the owner\'s own props',
            'point --show at the folder that holds xlights_rgbeffects.xml')
    w = max(len(r[1]) for r in rows)
    for ok, what, why, how in rows:
        print(f'{"ok " if ok else "-- "} {what:<{w}}  {why}' + ('' if ok else f'\n     install: {how}'))
    missing = [r[1] for r in rows if not r[0]]
    print('\nAll set.' if not missing else f'\nMissing: {", ".join(missing)}. Recommend these to the owner; '
          'the skill still works without the optional ones, with less detail.')


if __name__ == '__main__':
    main()
