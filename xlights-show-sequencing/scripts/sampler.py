#!/usr/bin/env python3
"""See and rate effects: short samples of effects and their settings on the owner's own props, rendered
by xLights, shown on a page on this computer with rating buttons. Ratings go into preferences.json, so
every later build knows what the owner likes, what to change, and what never to use.

    python3 sampler.py make  SHOW --target "<prop or group>" [--target ...] [--effects "Spirals,Galaxy"]
                             [--variants 3] [--seconds 4] [--colors "#FF0000,#00FF00,#FFFFFF"]
                             [--name batch1] [--video]
    python3 sampler.py serve SHOW [--name batch1] [--port N]        # the rating page (this computer only)
    python3 sampler.py apply SHOW preferences.json [--name batch1]  # ratings -> the owner's preferences

make   builds a short sequence: each effect on each target, in up to --variants versions (xLights' new-effect
       settings, then the recipes in references/effect-settings.json that fit the prop), --seconds each with a
       dark gap. It renders it with xLights' no-window render, so the xLights the owner has open is not
       touched. With --video it also asks xLights for its own house-preview video of the samples (that needs
       the xLights window: if xLights is closed it is started in the background with its automation port on,
       used, and closed again; if the owner has xLights open, close it first or skip --video). Everything goes
       in SHOW/.ai-draft/samples/<name>/ (hidden; macOS xLights can only read folders the owner opened in it,
       so the samples must live inside the show folder). Rendering is cached: unchanged samples are not
       rendered again.
serve  starts a page at http://127.0.0.1:<port>/ that plays each sample (the house-preview video when there
       is one, else a pixel view of each prop drawn from the render) with buttons: love, like, too fast,
       too slow, too busy, too plain, too dark, not on this prop, never on this prop, never anywhere, and a
       box for the owner's own words. Each click is saved to ratings.json at once. Stop it with Ctrl+C.
apply  writes the ratings into preferences.json (a backup is kept first): liked looks with their settings,
       what to change ("too fast" at these settings), "avoid" and "never" per prop, and effects never wanted
       anywhere. It prints a short summary for the AI. xsq_tool.py reads all of it on every build.

Needs numpy and zstandard (fseq_check.py) for the pixel view; the video needs the xLights window.
"""
import argparse
import base64
import datetime
import hashlib
import http.server
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import xlights_layout                     # noqa: E402
import xsq_tool                           # noqa: E402

RATINGS = ['love', 'like', 'too fast', 'too slow', 'too busy', 'too plain', 'too dark',
           'not on this prop', 'never on this prop', 'never anywhere']
PIXEL_FPS = 20
ROLE_WORDS = {'mega_tree': ['mega', 'tree'], 'tree': ['tree', 'mini'], 'arch': ['arch'], 'roofline': ['roof', 'line'],
              'outline': ['outline', 'line', 'roof'], 'window_or_door': ['window', 'door', 'frame'],
              'wall_or_vertical': ['wall', 'vertical', 'column'], 'matrix': ['matrix', 'flat'],
              'star': ['star', 'topper'], 'snowflake': ['snowflake', 'star'], 'wreath': ['wreath', 'circle'],
              'spinner': ['spinner', 'circle'], 'candy_cane': ['cane', 'line'], 'other': []}


def batch_dir(show, name):
    # one plain folder name: the sampler creates and replaces files in it, so it must stay inside .ai-draft/samples
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9 _.-]{0,63}', name or '') or '..' in name:
        sys.exit(f'--name "{name}": use a short plain name (letters, numbers, spaces, - _ .), no folders')
    return Path(show).resolve() / '.ai-draft' / 'samples' / name


def xlights_binary():
    for p in ('/Applications/xLights.app/Contents/MacOS/xLights', 'C:/Program Files/xLights/xLights.exe',
              'C:/Program Files (x86)/xLights/xLights.exe'):
        if Path(p).exists():
            return p
    return shutil.which('xLights') or shutil.which('xlights')


def role_of(L, target):
    e = L['models'].get(target) or L['groups'].get(target) or {}
    return e.get('role') or 'other'


def pick_variants(effect, role, n):
    """xLights' own new-effect settings first, then the recipes whose prop fits this role best."""
    cat_name, entry = xsq_tool.catalog_effect(effect)
    if not entry:
        sys.exit(f'"{effect}" is not an xLights effect (python3 xsq_tool.py effects lists them)')
    out = [{'name': 'xLights defaults', 'settings': {}, 'why': 'what xLights gives a new effect'}]
    notes = xsq_tool.effect_notes().get(cat_name, {})
    words = ROLE_WORDS.get(role, [])
    scored = []
    for i, r in enumerate(notes.get('recipes', [])):
        prop = (r.get('prop') or '').lower()
        score = sum(w in prop for w in words) + (0.5 if 'any' in prop else 0)
        scored.append((-score, i, r))
    for _, _, r in sorted(scored)[:max(0, n - 1)]:
        out.append({'name': f"{r.get('moment', 'recipe')} ({r.get('prop', 'any prop')})",
                    'settings': dict(r.get('settings', {})), 'why': r.get('why', '')})
    return cat_name, out[:n]


def cmd_make(a):
    show = Path(a.show).resolve()
    L = xlights_layout.load(show)
    D = batch_dir(show, a.name)
    D.mkdir(parents=True, exist_ok=True)
    colors = [c.strip().upper() for c in a.colors.split(',') if c.strip()]
    samples, effects, labels, t = [], [], [], 1.0
    for tgt in a.target:
        if tgt not in L['models'] and tgt not in L['groups']:
            sys.exit(f'"{tgt}" is not a model or group in this layout')
        role = role_of(L, tgt)
        names = ([x.strip() for x in a.effects.split(',') if x.strip()] if a.effects else
                 __import__('preferences').TASTE_BY_ROLE.get(role, __import__('preferences').TASTE_BY_ROLE['other']))
        for eff in names:
            cat_name, variants = pick_variants(eff, role, a.variants)
            for v in variants:
                sid = f's{len(samples) + 1}'
                samples.append({'id': sid, 'target': tgt, 'role': role, 'effect': cat_name, 'variant': v['name'],
                                'why': v['why'], 'settings': v['settings'], 'start': round(t, 3),
                                'end': round(t + a.seconds, 3), 'colors': colors})
                effects.append({'target': tgt, 'effect': cat_name, 'start': round(t, 3), 'end': round(t + a.seconds, 3),
                                'colors': colors, 'params': v['settings']})
                labels.append(f'{t:.3f}\t{t + a.seconds:.3f}\t{len(samples)}. {cat_name}: {v["name"]}\n')
                t += a.seconds + a.gap
    old = D / 'samples.json'
    rated = json.loads((D / 'ratings.json').read_text()) if (D / 'ratings.json').exists() else {}
    if rated and old.exists():
        sig = lambda ss: [(x['target'], x['effect'], x['variant'], x['settings'], x['colors']) for x in ss]
        if sig(json.loads(old.read_text())['samples']) != sig(samples):
            sys.exit(f'"{a.name}" already has ratings for different samples. Apply them first, then make a new round '
                     f'with another --name (ratings belong to the samples they were given for).')
    (D / 'labels.txt').write_text(''.join(labels))
    plan = {'show_folder': str(show), 'out': 'samples.xsq', 'duration': round(t + 0.5, 3),
            'timing': [{'name': 'Samples', 'file': 'labels.txt'}], 'effects': effects,
            'comment': 'Samples to rate (sampler.py). Not a show sequence.'}
    (D / 'plan.json').write_text(json.dumps(plan, indent=1))
    (D / 'samples.json').write_text(json.dumps({'made': datetime.datetime.now().isoformat(timespec='seconds'),
                                                'show': str(show), 'samples': samples}, indent=1))
    xsq = D / 'samples.xsq'
    if xsq.exists():
        xsq.unlink()                      # the sampler's own file in its own hidden folder
    r = subprocess.run([sys.executable, str(HERE / 'xsq_tool.py'), 'build', str(D / 'plan.json')],
                       capture_output=True, text=True)
    if r.returncode or not xsq.exists():
        sys.exit('could not build the samples:\n' + (r.stdout + r.stderr)[-1500:])
    print(f'{len(samples)} samples, {t:.0f} s, in {D}')
    render(show, D)
    pixels(show, D, samples)
    if a.video:
        video(show, D)
    print(f'next: python3 {Path(__file__).name} serve "{show}" --name {a.name}   (then open the page it prints)')


def cache_key(show, xsq):
    h = hashlib.sha256(xsq.read_bytes())
    for f in ('xlights_rgbeffects.xml', 'xlights_networks.xml'):
        p = show / f
        if p.exists():
            h.update(p.read_bytes())
    return h.hexdigest()


def render(show, D):
    xsq, fseq, keyf = D / 'samples.xsq', D / 'samples.fseq', D / 'samples.fseq.key'
    key = cache_key(show, xsq)
    if fseq.exists() and keyf.exists() and keyf.read_text() == key:
        print('render: unchanged since last time, using the cached render')
        return
    exe = xlights_binary()
    if not exe:
        sys.exit('xLights is not installed where I can find it: render samples.xsq in xLights yourself, then serve')
    t0 = time.time()
    r = subprocess.run([exe, '--headless', '-q', '-s', str(show), '--outputdir', str(D), str(xsq)],
                       capture_output=True, text=True, timeout=600)
    if r.returncode or not fseq.exists() or fseq.stat().st_mtime < t0 - 1:
        sys.exit(f'xLights\' no-window render failed (exit {r.returncode}). On a Mac, xLights can only read folders '
                 f'the owner has opened in it: open this show folder in xLights once, then try again. '
                 f'{(r.stdout + r.stderr)[-500:]}')
    keyf.write_text(key)
    print(f'render: {fseq.name} in {time.time() - t0:.1f} s (xLights, no window)')


# ---- pixel view: each target prop's pixels as a grid, from the render -------------------------------------

def model_attrs(show):
    root = ET.parse(Path(show) / 'xlights_rgbeffects.xml').getroot()
    return {m.get('name'): m.attrib for m in root.iter('model')}


def grid_of(attrs, nodes):
    """(cols, rows, [(col, row)] per node) for drawing. Exact for Custom models; trees and matrices by
    strings x nodes per string; everything else as one line. Approximate: the house video is exact."""
    t = (attrs.get('DisplayAs') or '').lower()
    comp, grid = attrs.get('CustomModelCompressed'), attrs.get('CustomModel')
    if comp or grid:
        pos = {}
        if comp:
            for p in comp.split(';'):
                f = [x for x in p.split(',') if x.strip()]
                if len(f) >= 3 and f[0].strip().isdigit():
                    pos.setdefault(int(f[0]) - 1, (int(f[2]), int(f[1])))
        else:
            for r_, row in enumerate(grid.split(';')):
                for c, cell in enumerate(row.split(',')):
                    if cell.strip().isdigit() and int(cell) > 0:
                        pos.setdefault(int(cell) - 1, (c, r_))
        if pos:
            cols = max(c for c, _ in pos.values()) + 1
            rows = max(r_ for _, r_ in pos.values()) + 1
            return cols, rows, [pos.get(i, (0, 0)) for i in range(nodes)]
    # xLights 2026 writes NumStrings / NodesPerString / StrandsPerString; older files parm1 / parm2 / parm3
    p1 = int(attrs.get('NumStrings') or attrs.get('parm1') or 1)
    p2 = int(attrs.get('NodesPerString') or attrs.get('parm2') or 1)
    p3 = max(1, min(int(attrs.get('StrandsPerString') or attrs.get('parm3') or 1), p2))
    if 'matrix' in t and 'horiz' not in t and 'vert' not in t and (attrs.get('StrandDir') or '').lower() == 'horizontal':
        t += ' horiz'                    # a 2026 "Matrix" laid on its side
    if ('tree' in t or 'matrix' in t) and p1 * p2 >= nodes * 0.9 and p1 * p3 > 1:
        # as MatrixModel.cpp: strands = strings x strands per string, each strand parm2/parm3 pixels, nodes in
        # strand order, folding back and forth within a string. A Horiz Matrix is the same grid on its side.
        strands, per = p1 * p3, max(1, p2 // p3)
        pos = []
        for i in range(nodes):
            x, y = divmod(i, per)
            x = min(x, strands - 1)
            up = y if (x % p3) % 2 == 0 else per - 1 - y        # height from the bottom
            pos.append((up, x) if 'horiz' in t else (x, per - 1 - up))
        return (per, strands, pos) if 'horiz' in t else (strands, per, pos)
    return nodes, 1, [(i, 0) for i in range(nodes)]


def pixels(show, D, samples):
    try:
        from fseq_check import read_fseq
    except ImportError:
        print('pixel view: needs numpy and zstandard (pip install -r scripts/requirements.txt); skipped')
        return
    frames, step = read_fseq(D / 'samples.fseq')
    L = xlights_layout.load(show)
    attrs = model_attrs(show)
    views = {}
    for s in samples:
        tgt = s['target']
        if tgt in views:
            continue
        members = [tgt] if tgt in L['models'] else [m for m in xsq_tool_members(L, tgt)]
        props = []
        for m in members[:12]:
            mm = L['models'].get(m)
            if not mm or not mm.get('start') or not mm.get('channels') or mm.get('dmx'):
                continue
            n = mm['channels'] // max(1, mm['channels_per_node'])
            cols, rows, pos = grid_of(attrs.get(m, {}), n)
            props.append({'name': m, 'start': mm['start'] - 1, 'nodes': n, 'cpn': mm['channels_per_node'],
                          'order': (mm.get('string_type') or 'RGB')[:3].upper(), 'cols': cols, 'rows': rows,
                          'pos': pos})
        views[tgt] = props
    every = max(1, round(1000 / PIXEL_FPS / step))
    out = {}
    for s in samples:
        a, b = int(s['start'] * 1000 / step), int(s['end'] * 1000 / step)
        clip = []
        for p in views[s['target']]:
            ch = frames[a:b:every, p['start']:p['start'] + p['nodes'] * p['cpn']]
            if p['cpn'] >= 3:
                ch = ch.reshape(ch.shape[0], p['nodes'], p['cpn'])[:, :, :3]
                idx = ['RGB'.index(c) if c in 'RGB' else i for i, c in enumerate(p['order'][:3])]
                if sorted(idx) == [0, 1, 2] and idx != [0, 1, 2]:
                    ch = ch[:, :, [p['order'].index(c) for c in 'RGB']]
            else:
                ch = ch.reshape(ch.shape[0], p['nodes'], 1).repeat(3, axis=2)
            clip.append({'name': p['name'], 'cols': p['cols'], 'rows': p['rows'], 'pos': p['pos'],
                         'rgb': base64.b64encode(ch.astype('uint8').tobytes()).decode(), 'frames': int(ch.shape[0])})
        out[s['id']] = clip
    (D / 'pixels.json').write_text(json.dumps({'fps': PIXEL_FPS, 'clips': out}))
    print(f'pixel view: {sum(len(v) for v in views.values())} props drawn from the render')


def xsq_tool_members(L, group, seen=()):
    out = []
    for m in L['groups'].get(group, {}).get('models', []):
        if m in L['groups'] and m not in seen:
            out += xsq_tool_members(L, m, seen + (group,))
        elif m in L['models']:
            out.append(m)
    return list(dict.fromkeys(out))


# ---- the house-preview video, from xLights itself -----------------------------------------------------------

def automation(port, cmd, **params):
    # JSON to /xlDoAutomation: query strings would need %20 (xLights doesn't read "+" as a space)
    req = urllib.request.Request(f'http://127.0.0.1:{port}/xlDoAutomation', method='POST',
                                 data=json.dumps({'cmd': cmd, **params}).encode(),
                                 headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=900) as r:
            return r.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:      # xLights says why in the body: pass it on
        raise OSError(f'{cmd}: {e.code} {e.read().decode("utf-8", "replace")[:300]}') from None


def find_port():
    for port in (49913, 49914):
        try:
            automation(port, 'getVersion')
            return port
        except OSError:
            continue
    return None


def video(show, D):
    mp4, keyf = D / 'preview.mp4', D / 'preview.mp4.key'
    key = cache_key(show, D / 'samples.xsq')
    if mp4.exists() and keyf.exists() and keyf.read_text() == key:
        print('video: unchanged, using the cached preview video')
        return
    port, started = None, False
    if xsq_tool.xlights_running():
        # Only an xLights the sampler starts itself is driven: never the owner's open window.
        print('video: skipped, because xLights is open and I never drive the owner\'s window. For the house video, '
              'ask the owner to save and close xLights, then run make again with --video. The page uses the pixel '
              'view meanwhile.')
        return
    exe = xlights_binary()
    if not exe:
        print('video: xLights is not installed where I can find it; skipped')
        return
    if sys.platform == 'darwin':     # -g: start behind the owner's other windows
        subprocess.run(['open', '-g', '-a', 'xLights', '--args', '-a', '-q', '-s', str(show)], check=False)
    else:
        subprocess.Popen([exe, '-a', '-q', '-s', str(show)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    started = True
    for _ in range(90):
        time.sleep(2)
        port = find_port()
        if port:
            break
    if not port:
        print('video: xLights did not answer on its automation port within 3 minutes (a dialog may be waiting in '
              'its window: close it, or close xLights); skipped')
        return
    try:
        # force=true: xLights refuses if any sequence is already open, so nothing of the owner's is replaced
        automation(port, 'openSequence', seq=str(D / 'samples.xsq'), force='true', promptIssues='false')
        automation(port, 'renderAll')
        r = automation(port, 'exportVideoPreview', filename=str(mp4))
        ok = mp4.exists() and mp4.stat().st_size > 1000
        print('video: ' + (f'{mp4.name} from xLights\' house preview' if ok else f'export failed: {r[:200]}'))
        if ok:
            keyf.write_text(key)
        automation(port, 'closeSequence', force='true', quiet='true')
    except OSError as e:
        print(f'video: xLights automation failed ({e}); the page will use the pixel view')
    finally:
        if started and port:
            try:
                automation(port, 'closexLights', force='true')
            except OSError:
                pass


# ---- the rating page --------------------------------------------------------------------------------------

PAGE = r"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Rate these looks</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
:root{color-scheme:dark;--bg:#111;--card:#1c1c1c;--line:#333;--text:#eee;--dim:#999;--pick:#3d7eff}
body{margin:0;background:var(--bg);color:var(--text);font:15px/1.4 -apple-system,system-ui,sans-serif}
header{padding:16px 20px;border-bottom:1px solid var(--line)}h1{font-size:20px;margin:0 0 4px}
p.dim,.dim{color:var(--dim)}main{display:grid;gap:16px;padding:16px 20px;max-width:1100px}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px}
.card h2{font-size:16px;margin:0 0 2px}.view{margin:10px 0;background:#000;border-radius:6px;overflow:hidden;display:flex;gap:12px;align-items:center;justify-content:center}
.house video{height:360px;width:auto;max-width:40vw}.px{flex:1;min-width:0}
video{width:100%;display:block}canvas{display:block;margin:0 auto;image-rendering:pixelated}
.btns{display:flex;flex-wrap:wrap;gap:6px;margin:8px 0}
button{background:#2a2a2a;color:var(--text);border:1px solid var(--line);border-radius:16px;padding:5px 12px;font:inherit;cursor:pointer}
button.on{background:var(--pick);border-color:var(--pick)}button.play{border-radius:6px}
textarea{width:100%;box-sizing:border-box;background:#151515;color:var(--text);border:1px solid var(--line);border-radius:6px;padding:6px;font:inherit}
.saved{color:#7c7;font-size:13px;min-height:1em}
</style></head><body><header><h1>Rate these looks</h1>
<p class="dim" id="how"></p></header><main id="list"></main>
<script>
const RATINGS = __RATINGS__;
let S, P = null, R = {}, V = null;
const $ = (t, a = {}, ...k) => { const e = document.createElement(t); Object.assign(e, a); e.append(...k); return e; };
async function boot() {
  S = await (await fetch('samples.json')).json();
  R = await (await fetch('ratings.json')).json();
  const hasVideo = (await fetch('preview.mp4', {method: 'HEAD'})).ok;
  try { P = await (await fetch('pixels.json')).json(); } catch (e) {}
  document.getElementById('how').textContent = hasVideo
    ? 'Each look plays in your house preview (made by xLights) beside a close-up of the prop\'s pixels. Pick as many words as fit, add your own, and they are saved as you go.'
    : 'Each look shows the prop\'s pixels from the xLights render (a flat view, not the house preview). Pick as many words as fit, add your own, and they are saved as you go.';
  if (hasVideo) { V = $('video', {src: 'preview.mp4', preload: 'auto', playsInline: true, muted: true}); }
  const list = document.getElementById('list');
  S.samples.forEach((s, i) => list.append(card(s, i, hasVideo)));
}
function card(s, i, hasVideo) {
  const view = $('div', {className: 'view'});
  const play = $('button', {className: 'play', textContent: '▶ Play'});
  play.onclick = () => {
    const px = $('div', {className: 'px'});
    if (hasVideo) { const hv = $('div', {className: 'house'}); view.replaceChildren(hv, px); playVideo(hv, s); }
    else view.replaceChildren(px);
    playPixels(px, s);
  };
  const saved = $('div', {className: 'saved'});
  const r = R[s.id] || {rating: [], words: ''};
  const btns = $('div', {className: 'btns'});
  RATINGS.forEach(w => { const b = $('button', {textContent: w, className: r.rating.includes(w) ? 'on' : ''});
    b.onclick = () => { b.classList.toggle('on'); r.rating = [...btns.querySelectorAll('.on')].map(x => x.textContent); save(s, r, saved); };
    btns.append(b); });
  const words = $('textarea', {rows: 2, placeholder: 'Your words (what would make it better?)', value: r.words || ''});
  words.onchange = () => { r.words = words.value; save(s, r, saved); };
  const sets = Object.entries(s.settings).map(([k, v]) => k.replace(/^E_[A-Z]+_/, '').replace('SSEFFECT_TYPE', 'Type')
    .replace(/_/g, ' ') + ' ' + v).join(', ');
  return $('section', {className: 'card'}, $('h2', {textContent: `${i + 1}. ${s.effect} on ${s.target}`}),
    $('div', {className: 'dim', textContent: `${s.variant}${s.why ? ': ' + s.why : ''}`}),
    $('div', {className: 'dim', textContent: sets ? 'Settings: ' + sets : 'Settings: xLights defaults'}),
    play, view, btns, words, saved);
}
async function save(s, r, saved) {
  R[s.id] = r;
  const res = await fetch('rate', {method: 'POST', body: JSON.stringify({id: s.id, rating: r.rating, words: r.words})});
  saved.textContent = res.ok ? 'Saved' : 'Not saved: is the sampler still running?';
}
function playVideo(view, s) {
  view.replaceChildren(V); V.currentTime = s.start;
  V.play().catch(() => V.addEventListener('canplay', () => V.play().catch(() => {}), {once: true}));
  V.ontimeupdate = () => { if (V.currentTime >= s.end) { V.pause(); V.currentTime = s.start; } };
}
function playPixels(view, s) {
  const clip = (P && P.clips[s.id]) || [];
  if (!clip.length) { view.textContent = 'No pixel view for this sample (open samples.xsq in xLights to watch it).'; return; }
  const maxW = Math.min(1000, view.clientWidth || 600);
  const lines = clip.every(p => p.rows === 1);      // strands, arches, outlines: one per row, stacked
  const totalCols = lines ? Math.max(...clip.map(p => p.cols)) : clip.reduce((a, p) => a + p.cols + 2, 0);
  const maxRows = lines ? clip.length * 3 : Math.max(...clip.map(p => p.rows));
  const cell = Math.max(1, Math.min(14, Math.floor(maxW / totalCols), Math.floor(360 / maxRows)));
  const cv = $('canvas', {width: totalCols * cell, height: maxRows * cell});
  view.replaceChildren(cv); const g = cv.getContext('2d');
  const data = clip.map(p => Uint8Array.from(atob(p.rgb), c => c.charCodeAt(0)));
  let f = 0; const n = clip[0].frames;
  const tick = () => {
    g.fillStyle = '#000'; g.fillRect(0, 0, cv.width, cv.height); let x0 = 0;
    clip.forEach((p, k) => { const d = data[k], base = f * p.pos.length * 3;
      p.pos.forEach(([c, r], i) => { const o = base + i * 3;
        const x = lines ? c : x0 + c, y = lines ? k * 3 + 1 : maxRows - p.rows + r;
        g.fillStyle = `rgb(${d[o]},${d[o + 1]},${d[o + 2]})`; g.fillRect(x * cell, y * cell, cell - (cell > 3), cell - (cell > 3)); });
      x0 += p.cols + 2; });
    if (++f < n) setTimeout(tick, 1000 / P.fps);
  };
  tick();
}
boot();
</script></body></html>"""


class Handler(http.server.SimpleHTTPRequestHandler):
    batch = None

    def translate_path(self, path):
        name = urllib.parse.unquote(urllib.parse.urlparse(path).path).lstrip('/') or 'index.html'
        if name not in ('index.html', 'samples.json', 'ratings.json', 'pixels.json', 'preview.mp4'):
            return str(self.batch / '__nothing__')
        return str(self.batch / name)

    def log_message(self, *args):
        pass

    def send_head(self):
        # Range requests, so the video can jump to each sample
        path = Path(self.translate_path(self.path))
        rng = self.headers.get('Range')
        if not rng or not path.exists() or path.suffix != '.mp4':
            return super().send_head()
        size = path.stat().st_size
        m = re.fullmatch(r'bytes=(\d*)-(\d*)', rng.strip())
        if m and m.group(1):                                   # bytes=a- or bytes=a-b
            a = int(m.group(1))
            b = min(int(m.group(2)), size - 1) if m.group(2) else size - 1
        elif m and m.group(2):                                 # bytes=-n: the last n bytes
            a, b = max(0, size - int(m.group(2))), size - 1
        else:
            a, b = 1, 0
        if a > b or a >= size:
            self.send_response(416)
            self.send_header('Content-Range', f'bytes */{size}')
            self.send_header('Content-Length', '0')
            self.end_headers()
            return None
        f = open(path, 'rb')
        f.seek(a)
        self.send_response(206)
        self.send_header('Content-Type', 'video/mp4')
        self.send_header('Accept-Ranges', 'bytes')
        self.send_header('Content-Range', f'bytes {a}-{b}/{size}')
        self.send_header('Content-Length', str(b - a + 1))
        self.end_headers()
        self._range_left = b - a + 1
        return f

    def copyfile(self, source, outputfile):
        left = getattr(self, '_range_left', None)
        if left is None:
            return super().copyfile(source, outputfile)
        while left > 0:
            buf = source.read(min(65536, left))
            if not buf:
                break
            outputfile.write(buf)
            left -= len(buf)

    def do_POST(self):
        if urllib.parse.urlparse(self.path).path != '/rate':
            self.send_error(404)
            return
        body = json.loads(self.rfile.read(int(self.headers.get('Content-Length') or 0)) or b'{}')
        rf = self.batch / 'ratings.json'
        cur = json.loads(rf.read_text()) if rf.exists() else {}
        cur[str(body.get('id'))] = {'rating': [r for r in body.get('rating', []) if r in RATINGS],
                                    'words': str(body.get('words', ''))[:2000],
                                    'at': datetime.datetime.now().isoformat(timespec='seconds')}
        tmp = rf.with_suffix('.tmp')
        tmp.write_text(json.dumps(cur, indent=1))
        tmp.replace(rf)
        self.send_response(204)
        self.end_headers()


def cmd_serve(a):
    D = batch_dir(a.show, a.name)
    if not (D / 'samples.json').exists():
        sys.exit(f'no samples in {D}: run make first')
    (D / 'index.html').write_text(PAGE.replace('__RATINGS__', json.dumps(RATINGS)))
    if not (D / 'ratings.json').exists():
        (D / 'ratings.json').write_text('{}')
    Handler.batch = D
    srv = None
    for port in ([a.port] if a.port else []) + [0]:      # 0: any free port (the asked one may be taken)
        try:
            srv = http.server.ThreadingHTTPServer(('127.0.0.1', port), Handler)
            break
        except OSError:
            continue
    with srv:
        print(f'Rating page: http://127.0.0.1:{srv.server_address[1]}/  (this computer only; Ctrl+C to stop)')
        print(f'Ratings are saved to {D / "ratings.json"} as the owner clicks. Then: python3 {Path(__file__).name} '
              f'apply "{a.show}" preferences.json --name {a.name}')
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            pass


# ---- ratings -> preferences ---------------------------------------------------------------------------------

def cmd_apply(a):
    D = batch_dir(a.show, a.name)
    S = json.loads((D / 'samples.json').read_text())['samples']
    R = json.loads((D / 'ratings.json').read_text()) if (D / 'ratings.json').exists() else {}
    pf = Path(a.prefs)
    if not pf.exists():
        sys.exit(f'{pf} not found: make it first with preferences.py sheet')
    P = json.loads(pf.read_text())
    bak = pf.with_name(pf.name + '.bak-' + time.strftime('%Y%m%d-%H%M%S'))
    bak.write_text(pf.read_text())          # the owner's answers: keep a copy before every rewrite
    props = P.setdefault('props', {})
    never_any = P.setdefault('never_effects', [])
    today = datetime.date.today().isoformat()
    summary = []
    for s in S:
        r = R.get(s['id'])
        if not r or not (r.get('rating') or r.get('words')):
            continue
        e = props.setdefault(s['target'], {'kind': 'group', 'role': s['role'], 'like': [], 'avoid': [], 'never': [],
                                           'words': [], 'notes': ''})
        rating, eff = r.get('rating', []), s['effect']
        rec = {'effect': eff, 'variant': s['variant'], 'settings': s['settings'], 'colors': s['colors'],
               'rating': rating, 'words': r.get('words', ''), 'date': today, 'batch': a.name}
        e.setdefault('ratings', [])
        e['ratings'] = [x for x in e['ratings'] if not (x.get('batch') == a.name and x.get('effect') == eff
                                                         and x.get('variant') == s['variant'])] + [rec]
        for lst, cond in (('like', {'love', 'like'} & set(rating)), ('avoid', 'not on this prop' in rating),
                          ('never', 'never on this prop' in rating or 'never anywhere' in rating)):
            if cond and eff not in e.setdefault(lst, []):
                e[lst].append(eff)
        if 'never anywhere' in rating and eff not in never_any:
            never_any.append(eff)
        if r.get('words'):
            w = f'{today} ({eff}, {s["variant"]}): {r["words"]}'
            if w not in e.setdefault('words', []):
                e['words'].append(w)
        summary.append(f'{s["target"]} - {eff}, {s["variant"]}: {", ".join(rating) or "no buttons"}'
                       + (f' - "{r["words"]}"' if r.get('words') else ''))
    pf.write_text(json.dumps(P, indent=1))
    print(f'{len(summary)} ratings written to {pf} (backup {bak.name}):')
    for line in summary:
        print('  ' + line)
    if never_any:
        print(f'never anywhere: {", ".join(never_any)}')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    m = sub.add_parser('make')
    m.add_argument('show')
    m.add_argument('--target', action='append', required=True)
    m.add_argument('--effects', help='comma list; default: a few that suit each prop')
    m.add_argument('--variants', type=int, default=3, help='versions of each effect (defaults, then recipes)')
    m.add_argument('--seconds', type=float, default=4.0)
    m.add_argument('--gap', type=float, default=1.0)
    m.add_argument('--colors', default='#FF0000,#00FF00,#FFFFFF')
    m.add_argument('--name', default='samples')
    m.add_argument('--video', action='store_true', help="also make xLights' own house-preview video")
    s = sub.add_parser('serve')
    s.add_argument('show')
    s.add_argument('--name', default='samples')
    s.add_argument('--port', type=int, default=0, help='default: any free port')
    p = sub.add_parser('apply')
    p.add_argument('show')
    p.add_argument('prefs')
    p.add_argument('--name', default='samples')
    a = ap.parse_args()
    {'make': cmd_make, 'serve': cmd_serve, 'apply': cmd_apply}[a.cmd](a)


if __name__ == '__main__':
    main()
