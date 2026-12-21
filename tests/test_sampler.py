"""Sampler pixel grids and HTTP Range responses for the preview video."""
import http.server
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import sampler

import fixtures


def test_grid_of_horiz_vert_and_tree():
    horiz = {'DisplayAs': 'Horiz Matrix', 'parm1': '2', 'parm2': '4', 'parm3': '1'}
    cols, rows, pos = sampler.grid_of(horiz, 8)
    assert (cols, rows) == (4, 2)
    assert pos[0] == (0, 0)
    assert pos[3] == (3, 0)
    assert pos[4] == (0, 1)

    vert_plain = {'DisplayAs': 'Vert Matrix', 'parm1': '2', 'parm2': '4', 'parm3': '1'}
    cols, rows, _pos = sampler.grid_of(vert_plain, 8)
    assert (cols, rows) == (2, 4)

    vert = {'DisplayAs': 'Vert Matrix', 'parm1': '2', 'parm2': '4', 'parm3': '2'}
    cols, rows, pos = sampler.grid_of(vert, 8)
    assert (cols, rows) == (4, 2)
    assert pos == [(0, 1), (0, 0), (1, 0), (1, 1), (2, 1), (2, 0), (3, 0), (3, 1)]

    tree = {'DisplayAs': 'Tree 360', 'parm1': '16', 'parm2': '50', 'parm3': '1'}
    cols, rows, pos = sampler.grid_of(tree, 16 * 50)
    assert (cols, rows) == (16, 50)
    assert len(pos) == 800
    assert pos[0] == (0, 49)
    assert pos[49] == (0, 0)
    assert pos[50] == (1, 49)


def test_fixture_models_use_those_grids():
    with tempfile.TemporaryDirectory() as d:
        show = fixtures.matrix_tree(Path(d))
        attrs = sampler.model_attrs(show)
        assert sampler.grid_of(attrs['Screen Left'], 8)[:2] == (4, 2)
        assert sampler.grid_of(attrs['Ribbon'], 8)[:2] == (4, 2)
        assert sampler.grid_of(attrs['Mega Tree'], 800)[:2] == (16, 50)


def _fetch(url, range_header=None):
    req = urllib.request.Request(url)
    if range_header:
        req.add_header('Range', range_header)
    last = None
    for _ in range(30):
        try:
            with urllib.request.urlopen(req, timeout=2) as resp:
                return resp.status, dict(resp.headers), resp.read()
        except urllib.error.HTTPError as exc:
            return exc.code, dict(exc.headers), exc.read()
        except urllib.error.URLError as exc:
            last = exc
            time.sleep(0.05)
    raise AssertionError(last)


def test_preview_video_range_requests():
    payload = bytes(range(64))
    with tempfile.TemporaryDirectory() as d:
        batch = Path(d)
        (batch / 'preview.mp4').write_bytes(payload)
        sampler.Handler.batch = batch
        srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), sampler.Handler)
        thread = threading.Thread(target=srv.serve_forever, daemon=True)
        thread.start()
        try:
            url = f'http://127.0.0.1:{srv.server_address[1]}/preview.mp4'
            status, headers, body = _fetch(url)
            assert status == 200
            assert body == payload

            status, headers, body = _fetch(url, 'bytes=0-3')
            assert status == 206
            assert body == payload[:4]
            assert headers['Content-Range'] == 'bytes 0-3/64'

            status, headers, body = _fetch(url, 'bytes=60-')
            assert status == 206
            assert body == payload[60:]
            assert headers['Content-Range'] == 'bytes 60-63/64'

            status, headers, body = _fetch(url, 'bytes=-4')
            assert status == 206
            assert body == payload[-4:]
            assert headers['Content-Range'] == 'bytes 60-63/64'

            status, headers, body = _fetch(url, 'bytes=10-999')
            assert status == 206
            assert body == payload[10:]
            assert headers['Content-Range'] == 'bytes 10-63/64'

            status, headers, body = _fetch(url, 'bytes=80-90')
            assert status == 416
            assert headers['Content-Range'] == 'bytes */64'
            assert body == b''

            status, _headers, _body = _fetch(url, 'bytes=abc')
            assert status == 416
        finally:
            srv.shutdown()
            srv.server_close()
