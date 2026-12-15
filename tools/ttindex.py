"""Time-travel crates.io index: a local sparse registry that serves the crates.io index as it
stood at a date. Versions published after the date are removed and later yanks are undone (the
author of a binary built back then could use them). Downloads still go to static.crates.io.

  start(port) -> serves  http://127.0.0.1:<port>/<YYYY-MM-DD>/<index path>
  cargo_args(cutoff, port) -> --config arguments that replace crates.io with that view

Index files are cached in work/ttindex-cache."""
import http.server, json, os, threading, urllib.error, urllib.request

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
CACHE = os.path.join(ROOT, 'work', 'ttindex-cache')
UPSTREAM = 'https://index.crates.io/'
_lock = threading.Lock()


def _upstream(path):
    p = os.path.join(CACHE, path.replace('/', os.sep))
    if os.path.exists(p):
        data = open(p, 'rb').read()
        return None if data == b'\0missing' else data
    try:
        data = urllib.request.urlopen(UPSTREAM + path, timeout=60).read()
    except urllib.error.HTTPError as e:
        if e.code in (404, 410, 451):
            data = None
        else:
            raise
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with _lock:
        open(p, 'wb').write(data if data is not None else b'\0missing')
    return data


def _filter(data, cutoff):
    out = []
    for line in data.decode('utf-8').splitlines():
        if not line.strip():
            continue
        v = json.loads(line)
        pt = v.get('pubtime')
        if pt and pt[:10] > cutoff:
            continue
        v['yanked'] = False
        out.append(json.dumps(v, separators=(',', ':')))
    return ('\n'.join(out) + '\n').encode() if out else None


class _H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        parts = self.path.lstrip('/').split('/', 1)
        if len(parts) != 2:
            self.send_error(404); return
        cutoff, path = parts
        if path == 'config.json':
            body = json.dumps({'dl': 'https://static.crates.io/crates', 'api': 'https://crates.io'}).encode()
        else:
            try:
                data = _upstream(path)
            except Exception:
                self.send_error(502); return
            body = _filter(data, cutoff) if data is not None else None
            if body is None:
                self.send_error(404); return
        self.send_response(200)
        self.send_header('Content-Type', 'application/json' if path == 'config.json' else 'text/plain')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class _Server(http.server.ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        pass   # cargo closes connections early; nothing to report


_server = None


def start(port=8765):
    global _server
    if _server is None:
        _server = _Server(('127.0.0.1', port), _H)
        threading.Thread(target=_server.serve_forever, daemon=True).start()
    return _server.server_address[1]


def cargo_args(cutoff, port):
    return ['--config', "source.crates-io.replace-with='timetravel'",
            '--config', f"source.timetravel.registry='sparse+http://127.0.0.1:{port}/{cutoff}/'"]
