"""פותח את WordCraft על מסמך, ודרך ערוץ השליטה המקומי: קריאה, הקלדה באמצע, וקריאה חוזרת – עם זמנים.
channel.py <docx> <png לצילום החלון>"""
import json
import os
import secrets
import socket
import subprocess
import sys
import time
from pathlib import Path

here = Path(__file__).resolve().parent
app = here.parent / 'app/wordcraft-0.22.0-windows-x64-portable/wordcraft.exe'
doc, shot = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
port, token = 47991, secrets.token_hex(32)
env = dict(os.environ, WORDCRAFT_PROFILE_DIR=str(here.parent / 'profile'), WORDCRAFT_CONTROL_TOKEN=token)
t0 = time.perf_counter()
proc = subprocess.Popen([str(app), '--control', str(port), str(doc)], env=env)


class Channel:
    def __init__(self):
        self.s = socket.create_connection(('127.0.0.1', port), timeout=60)
        self.f = self.s.makefile('rb')
        self.n = 0
        self.call('auth', token=token)

    def call(self, method, **params):
        self.n += 1
        self.s.sendall((json.dumps({'id': self.n, 'method': method, 'params': params}) + '\n').encode())
        t = time.perf_counter()
        line = self.f.readline()
        r = json.loads(line)
        self.ms, self.size = (time.perf_counter() - t) * 1000, len(line)
        if not r.get('ok'):
            raise RuntimeError(f'{method}: {r}')
        return r['result']


try:
    while True:
        try:
            c = Channel()
            break
        except OSError:
            if time.perf_counter() - t0 > 60 or proc.poll() is not None:
                raise
            time.sleep(0.1)
    print(f'channel ready after {time.perf_counter() - t0:.1f}s')
    while True:
        d = c.call('document.inspect', text=True)
        if len(d.get('blocks', [])) > 5 or time.perf_counter() - t0 > 60:
            break
        time.sleep(0.2)
    print(f'document open after {time.perf_counter() - t0:.1f}s; inspect {c.ms:.0f} ms, {c.size / 1e6:.2f} MB')
    print('keys:', {k: (len(v) if isinstance(v, (list, dict, str)) else v) for k, v in d.items()})
    blocks = d['blocks']
    print('block sample:', json.dumps(blocks[1], ensure_ascii=False)[:900])
    print('parts sample:', json.dumps(d.get('parts'), ensure_ascii=False)[:900])
    raw = json.dumps(d, ensure_ascii=False)
    print('note text in the reply:', '#1 ' in raw, '| count of "#":', raw.count('#'))
    for where in (2, len(blocks) // 2, len(blocks) - 2):
        pos = {'story': 'body', 'path': [where], 'off': 0}
        c.call('engine.execute', command='select.range', params={'anchor': pos, 'focus': pos})
        times = []
        for ch in 'אבגדהוזחטי':
            c.call('engine.execute', command='text.insert', params={'text': ch})
            times.append(c.ms)
        c.call('document.inspect', text=True)
        print(f'block {where}: key ms max {max(times):.0f} median {sorted(times)[5]:.0f}; inspect again {c.ms:.0f} ms')
    ui = c.call('ui.inspect')
    print('perf:', json.dumps(ui.get('perf'), ensure_ascii=False)[:700], '| documents:', json.dumps(ui.get('documents'), ensure_ascii=False)[:300])
    try:
        c.call('ui.screenshot', path=str(shot))
    except RuntimeError as e:
        print('screenshot:', str(e)[:160])
    c.call('app.quit', force=True)
except Exception as e:
    print('ERROR', type(e).__name__, str(e)[:900])
finally:
    try:
        proc.wait(8)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(5)
    print('exit code', proc.poll())
