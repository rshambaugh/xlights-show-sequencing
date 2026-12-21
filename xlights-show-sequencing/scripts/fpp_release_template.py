#!/usr/bin/env python3
"""Template: put one new or updated song on a live FPP show safely. Copy this file into a
new release folder next to the reviewed .fseq and audio, fill in the settings below, then:

    python3 publish.py prepare    # snapshot FPP, hash the files, write the planned playlist
    python3 publish.py check      # re-check: files unchanged, FPP unchanged since the snapshot
    python3 publish.py apply      # upload under new names, read back SHA-256, change ONE playlist entry
    python3 publish.py rollback   # put the playlist back exactly as it was (uploaded files stay)

Rules this script keeps:
- New, versioned filenames only. It refuses to overwrite a file already on FPP.
- Only the one playlist entry changes. The schedule and channel outputs must be byte-for-byte
  what they were at `prepare`, before and after the change, or it stops.
- Every upload is downloaded again and its SHA-256 compared with the local file.
- It checks the saved playlist AND reports what FPP is playing right now. A playlist saved while
  it is running usually keeps playing the old copy until the show loops back to its first entry
  (or the next scheduled start). Watch /api/fppd/status at that point to confirm the new file plays.
- It never starts, stops or restarts the show. Stopping and restarting by hand can black out the
  display and turn a scheduled run into a manual one that the schedule no longer ends.

Get the show owner's explicit OK before `apply`. Tested against FPP 8-10 style REST endpoints;
check them on your version (FPP's own API help page is at http://<fpp>/apihelp.php).
"""
import hashlib
import json
import sys
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

# ---------------------------------------------------------------- settings: fill these in
HOST = 'http://fpp.local'                    # or http://<FPP IP address>
PLAYLIST = 'My Show Playlist'                # the playlist to change
SEQ = 'My Song - v2 20261220.fseq'           # new, versioned name; the file sits beside this script
AUDIO = 'My Song - 20261220.mp3'             # new name, or None if the song's audio is already on FPP and unchanged
REPLACE = 'My Song - v1'                     # replace the entry whose sequence name starts with this; None to append
WATCHED = ['/api/schedule',                  # must not change. Add your output config, e.g.
           # '/api/channel/output/co-pixelStrings',   (most pixel controllers / capes)
           # '/api/channel/output/co-bbbStrings',     (BeagleBone-based boards)
           # '/api/channel/output/universeOutputs',   (E1.31 / DDP outputs)
           ]
# ----------------------------------------------------------------

ROOT = Path(__file__).resolve().parent
PL = '/api/playlist/' + quote(PLAYLIST, safe='')
FILES = {SEQ: '/api/file/Sequences/' + quote(SEQ, safe='')}
if AUDIO:
    FILES[AUDIO] = '/api/file/Music/' + quote(AUDIO, safe='')


def request(path, document=None, binary=None, method=None):
    if document is not None:
        data, kind = json.dumps(document).encode(), 'application/json'
    else:
        data, kind = binary, 'application/octet-stream'
    req = Request(HOST + path, data=data, headers={'Content-Type': kind} if data is not None else {}, method=method)
    with urlopen(req, timeout=300) as r:
        return r.read()


def remote(path):
    try:
        return request(path)
    except HTTPError as exc:
        if exc.code == 404:
            return None
        raise


def sha(b):
    return hashlib.sha256(b).hexdigest()


def watched():
    return {p: json.loads(request(p)) for p in WATCHED}


def planned(current):
    new = json.loads(json.dumps(current))
    entries = new['mainPlaylist']
    if REPLACE:
        hits = [i for i, e in enumerate(entries) if e.get('sequenceName', '').startswith(REPLACE)]
        assert len(hits) == 1, f'expected exactly one entry starting with {REPLACE!r}, found {len(hits)}'
        e = entries[hits[0]]
        e['sequenceName'] = SEQ
        if AUDIO:
            e['mediaName'] = AUDIO
    else:
        entries.append({'type': 'both' if AUDIO else 'sequence', 'enabled': 1, 'playOnce': 0,
                        'sequenceName': SEQ, **({'mediaName': AUDIO} if AUDIO else {})})
    return new


def only_entry_changed(before, after):
    a, b = before['mainPlaylist'], after['mainPlaylist']
    changed = [i for i in range(max(len(a), len(b))) if (a[i] if i < len(a) else None) != (b[i] if i < len(b) else None)]
    return len(changed) <= 1


def main(action):
    snap = ROOT / 'fpp-before.json'
    if action == 'prepare':
        assert not snap.exists(), 'fpp-before.json exists: keep the first snapshot (delete it only if nothing was applied)'
        for n, p in FILES.items():
            assert (ROOT / n).exists(), f'{n} is not in this folder'
            assert remote(p) is None, f'{n} is already on FPP: use a new versioned name'
        before = {'playlist': json.loads(request(PL)), 'watched': watched(), 'status': json.loads(request('/api/fppd/status'))}
        snap.write_text(json.dumps(before, indent=1))
        plan = planned(before['playlist'])
        assert only_entry_changed(before['playlist'], plan)
        (ROOT / 'playlist-planned.json').write_text(json.dumps(plan, indent=1))
        (ROOT / 'manifest.json').write_text(json.dumps({n: sha((ROOT / n).read_bytes()) for n in FILES}, indent=1))
        print('prepared: snapshot, planned playlist and hashes written. Review playlist-planned.json.')
        return

    before = json.loads(snap.read_text())
    manifest = json.loads((ROOT / 'manifest.json').read_text())
    plan = json.loads((ROOT / 'playlist-planned.json').read_text())
    for n in FILES:
        assert sha((ROOT / n).read_bytes()) == manifest[n], f'{n} changed since prepare'
    assert watched() == before['watched'], 'schedule or outputs changed on FPP since prepare: stop and look'

    if action == 'check':
        live = json.loads(request(PL))
        print('check passed;', 'playlist unchanged since prepare' if live == before['playlist'] else 'playlist differs from the snapshot (expected after apply; otherwise someone changed it)')
    elif action == 'apply':
        assert json.loads(request(PL)) == before['playlist'], 'the playlist changed since prepare: re-run prepare in a new folder'
        for n, p in FILES.items():
            assert remote(p) is None, f'{n} appeared on FPP since prepare'
            request(p, binary=(ROOT / n).read_bytes())
            assert sha(remote(p)) == manifest[n], f'{n}: read-back SHA-256 does not match'
            print('uploaded, read back, SHA-256 matches:', n)
        request(PL, document=plan)
        saved = json.loads(request(PL))
        assert [(e.get('sequenceName'), e.get('mediaName')) for e in saved['mainPlaylist']] == \
               [(e.get('sequenceName'), e.get('mediaName')) for e in plan['mainPlaylist']], 'saved playlist differs from the plan'
        assert watched() == before['watched'], 'schedule or outputs changed during apply: run rollback'
        status = json.loads(request('/api/fppd/status'))
        (ROOT / 'verified.json').write_text(json.dumps({'saved_playlist': saved, 'status': status}, indent=1))
        print('saved playlist verified; schedule and outputs unchanged.')
        print('FPP is playing now:', status.get('current_playlist', {}).get('playlist'), '/', status.get('current_sequence'))
        print('The running show may keep its old copy until it loops back to the first entry; confirm the new file plays then.')
    elif action == 'rollback':
        request(PL, document=before['playlist'])
        assert json.loads(request(PL))['mainPlaylist'] == before['playlist']['mainPlaylist'], 'rollback did not stick'
        assert watched() == before['watched']
        print('playlist restored to the snapshot. Uploaded files are left on FPP (delete them in the File Manager if wanted).')


if __name__ == '__main__':
    assert sys.argv[1:] and sys.argv[1] in ('prepare', 'check', 'apply', 'rollback'), __doc__
    main(sys.argv[1])
