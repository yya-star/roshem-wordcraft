"""WordCraft עם חלונית העימוד של רושם: python main.py [מסמך.docx]

הגשר מפעיל את WordCraft עם ערוץ השליטה המקומי שלו, שואל אותו מה השתנה, ושולח את זה לעימוד.
בגרסה העברית שלנו העימוד הוא חלונית בתוך החלון של WordCraft; בגרסה הרשמית – חלון Edge לידו.
"""
import base64
import json
import logging
import os
import queue
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

import fonts
import templates
import windows
from channel import Channel, CommandError, execute
from edits import Changed, Edits, step
from reader import Reader
from text import size

ROOT = Path(__file__).resolve().parent.parent
# הגרסה עם הממשק העברי, אם נבנתה. WORDCRAFT_TRY=original – הגרסה הרשמית
HEBREW = ROOT / 'app-hebrew/wordcraft.exe'
if os.environ.get('WORDCRAFT_TRY') == 'original' or not HEBREW.is_file():
    APP, PROFILE = next((ROOT / 'app').glob('*/wordcraft.exe')), ROOT / 'profile'
else:
    APP, PROFILE = HEBREW, ROOT / 'profile-hebrew'
    if not (PROFILE / 'config.toml').is_file():
        PROFILE.mkdir(exist_ok=True)
        (PROFILE / 'config.toml').write_text('schema_version = 1\nlanguage = "he"\n', encoding='utf-8')
INSIDE = APP == HEBREW  # החלונית קיימת רק בגרסה שבנינו
TYPES = {'.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
         '.gif': 'image/gif', '.webp': 'image/webp', '.bmp': 'image/bmp', '.svg': 'image/svg+xml'}
TICK = 0.12  # שניות בין שאלות
CALM = 0.25  # שינוי שאינו הקלדה בפסקה אחת נקרא אחרי שקט כזה
CHECK = 1.2  # אחרי הפסקה כזאת בכתיבה כל המסמך נקרא שוב, למקרה שמשהו לא נתפס
LONGEST = 900_000  # שורה ארוכה ממיליון תווים נדחית בערוץ
log = logging.getLogger('bridge')


class Bridge:
    def __init__(self, doc):
        self.doc, self.title, self.document = doc, '', None
        self.token, self.reader, self.lock = secrets.token_hex(32), Reader(), threading.RLock()
        self.pages = []  # התורים של חלונות העימוד הפתוחים
        self.caret = None  # מה שנשלח לאחרונה על מקום הסמן
        self.layout = None  # הגדרות העימוד של המסמך הפתוח
        self.fonts = None
        self.copy = Path(tempfile.mkdtemp(prefix='roshem-wc-')) / 'doc.json'
        self.times = []

    # ---- WordCraft
    def open(self, url=None):
        with socket.socket() as s:
            s.bind(('127.0.0.1', 0))
            port = s.getsockname()[1]
        env = dict(os.environ, WORDCRAFT_CONTROL_TOKEN=self.token, WORDCRAFT_PROFILE_DIR=str(PROFILE))
        if url:
            env.update(ROSHEM_PANE_URL=url, ROSHEM_PANE_DATA=str(ROOT / 'pane-data'))
        self.app = subprocess.Popen([str(APP), '--control', str(port), *([str(self.doc)] if self.doc else [])], env=env)
        self.port = port
        end = time.monotonic() + 40
        while True:
            try:
                self.channel = Channel(port, self.token)
                return
            except OSError:
                if time.monotonic() > end or self.app.poll() is not None:
                    raise
                time.sleep(0.1)

    def read_all(self):
        self.channel.run('file.save', path=str(self.copy), copy=True)
        return json.loads(self.copy.read_text(encoding='utf-8'))

    def watch(self):
        """שואל את WordCraft מה השתנה, עד שהוא נסגר."""
        last, spot, due, check, look = None, None, 0, 0, 0
        while self.app.poll() is None:
            time.sleep(TICK)
            now = time.monotonic()
            try:
                if now > look:
                    look = now + 1
                    ui = self.channel.many([('ui.inspect', {})])[0]
                    if ui.get('document') != self.document:
                        self.document, last, spot = ui.get('document'), None, None
                        self.title = next((d['title'] for d in ui.get('documents', []) if d['id'] == self.document), '')
                        with self.lock:
                            self.reader.reset()
                            self.layout = self.caret = None
                        due = now
                asks = [execute('document.selection'), execute('edit.undoHistory')]
                if spot:
                    asks.append(execute('document.paragraph', story=spot[0], path=spot[1]))
                started = time.monotonic()
                sel, undo, *para = self.channel.many(asks, quiet=True)
                self.times.append(time.monotonic() - started)
                if isinstance(sel, CommandError) or isinstance(undo, CommandError):
                    continue  # אין מסמך פתוח
                focus, ends = sel['focus'], (sel['anchor'], sel['focus'])
                here = [focus['story'], focus['path']]
                state = undo['depth'], undo['undo'][:1], undo['redo']
                with self.lock:
                    if self.reader.doc is None:
                        due = due or now
                    elif state != last or here != spot:
                        typing = here == spot and state[1] == ['Typing'] and not state[2]
                        if state != last and not typing:
                            due = due or now + CALM
                        elif here != spot:
                            p = self.channel.many([execute('document.paragraph', story=here[0], path=here[1])], quiet=True)[0]
                            stored = self.reader.stored(*here)
                            if isinstance(p, CommandError) or not stored or not self.reader.same(stored, p['paragraph']):
                                due = due or now + CALM
                    if para and here == spot and not due and not isinstance(para[0], CommandError):
                        stored = self.reader.stored(*spot)
                        if stored and not self.reader.same(stored, para[0]['paragraph']):
                            self.send(self.reader.one(*spot, para[0]['paragraph']), started)
                            check = now + CHECK
                    if (due and now >= due) or (check and now >= check):
                        started = time.monotonic()
                        fresh = self.reader.doc is None
                        self.refresh(started)
                        log.info('read all: %.0f ms%s', (time.monotonic() - started) * 1000, ' (check)' if not due else '')
                        due, check = 0, 0 if fresh or not due else now + CHECK
                    if not due:
                        self.point(*ends)
                last, spot = state, here
            except (CommandError, KeyError, ValueError) as e:
                if 'timeout: not run' in str(e):
                    continue  # חלון ממוזער או מכוסה לא מצייר ולא עונה. אין בו גם מה להראות
                log.exception('watch')
                self.tell({'type': 'error', 'text': f'קריאת המסמך נכשלה: {e}'})
                due = time.monotonic() + 2
            except OSError:
                break
        self.tell({'type': 'closed'})
        self.tell(None)
        time.sleep(1)  # שההודעה תגיע לחלון העימוד לפני שהגשר יוצא

    def refresh(self, started=None):
        """קורא את כל המסמך ושולח את מה שהשתנה."""
        started = started or time.monotonic()
        data = self.reader.whole(self.read_all())
        kept = self.reader.settings()
        if self.layout is None:
            self.layout = kept
            self.tell(self.look())
        elif kept != self.layout:
            # ביטול של פעולה מחזיר את כל המסמך, וגם את הגדרות העימוד שהיו אז; הבחירה האחרונה נשארת
            self.keep(self.layout, True)
        self.send(data, started)

    def look(self):
        return {'type': 'settings', 'text': self.layout or '', 'title': self.title.rsplit('.', 1)[0]}

    def keep(self, text, quiet):
        self.channel.run('ui.roshem', action='settings', text=text, quiet=quiet)

    def point(self, anchor, focus):
        """מקום הסמן והסימון, במזהים של העימוד."""
        a, b = self.reader.spot(anchor), self.reader.spot(focus)
        now = {'type': 'caret', 'id': self.reader.id_at(focus['story'], focus['path']), 'sel': {'anchor': a, 'head': b} if a and b else None}
        if now != self.caret:
            self.caret = now
            self.tell(now)

    # ---- חלון העימוד
    def send(self, data, started):
        if data:
            self.tell({'type': 'document', 'data': data, 'title': self.title, 'at': time.time() - (time.monotonic() - started)})

    def tell(self, message):
        for q in list(self.pages):
            q.put(message)

    def join(self):
        q = queue.Queue()
        if self.fonts is None:
            self.fonts = fonts.shown(ROOT / 'pane/pane/fonts.css')
        with self.lock:
            q.put({'type': 'fonts', 'list': self.fonts})
            q.put({'type': 'templates', 'list': templates.texts()})
            if self.reader.doc:
                q.put(self.look())
                q.put({'type': 'document', 'data': self.reader.everything(), 'title': self.title, 'at': time.time()})
                if self.caret:
                    q.put(self.caret)
            self.pages.append(q)
        return q

    def place(self, anchor, head=None):
        at, to = self.reader.place(anchor), self.reader.place(head or anchor)
        if at and to:
            self.channel.run('select.range', anchor=at, focus=to)

    def as_one(self, steps):
        """כמה פקודות כפעולה אחת, שביטול אחד מחזיר. רשימה ארוכה מאוד נחלקת לכמה."""
        part, long = [], 0
        for s in steps:
            n = len(json.dumps(s, ensure_ascii=False).encode())
            # פעולה מתחילה תמיד בסימון של המקום שלה
            if long + n > LONGEST and s['command'] == 'select.range':
                self.channel.run('ui.roshem', action='steps', steps=part)
                part, long = [], 0
            part.append(s)
            long += n
        if part:
            self.channel.run('ui.roshem', action='steps', steps=part)

    def edit(self, make, edits=()):
        """שינוי שהחלונית ביקשה, על המסמך כמו שהוא עכשיו. הסמן חוזר למקומו."""
        self.refresh()
        sel = self.channel.run('document.selection')
        spot = self.reader.spot(sel['focus'])
        steps = make(Edits(self.reader))
        if not steps:
            return
        self.as_one(steps)
        self.refresh()
        if spot and not (len(edits) == 1 and edits[0].get('text')):
            moved = sum(size(e['text']) - (e['to'] - e['from']) for e in edits if e['id'] == spot['id'] and e.get('text') is not None and e['to'] <= spot['unit'])
            self.place(spot | {'unit': max(0, spot['unit'] + moved)})

    def do(self, m):
        run, kind = self.channel.run, m['type']
        with self.lock:
            if kind == 'resend':
                if self.reader.doc:
                    self.tell({'type': 'document', 'data': self.reader.everything(), 'title': self.title, 'at': time.time(), 'again': True})
                return
            if kind == 'settings':
                if m['text'] != self.layout:
                    self.layout = m['text']
                    self.keep(m['text'], bool(m.get('quiet')))
                return
            if kind in ('template-save', 'template-drop'):
                templates.save(m['id'], m['name'], m['text']) if kind == 'template-save' else templates.drop(m['id'])
                return
            if kind == 'templates':
                return self.tell({'type': 'templates', 'list': templates.texts()})
            if kind == 'share':
                return self.share(m['name'], m['text'])
            if kind == 'save':
                return run('file.save')
            if kind == 'hide':
                return run('ui.roshemPane', value=False)
            if kind == 'place':
                self.place(m['anchor'], m.get('head'))
            elif kind == 'insert':
                run('text.insert', text=m['text'], raw=True)
            elif kind == 'change':
                self.edit(lambda e: e.change(m['edits']), m['edits'])
            elif kind == 'polish':
                self.edit(lambda e: e.polish(m['items']))
            elif kind == 'term-add':
                self.edit(lambda e: e.add_terms(m['places'], m['term']))
            elif kind == 'term-drop':
                self.edit(lambda e: e.drop_term(m['term']))
            else:
                raise ValueError(kind)

    def share(self, name, text):
        """קובץ תבנית לתיקיית ההורדות, בשם שעוד אין שם."""
        clean = ''.join(' ' if ch in '\\/:*?"<>|' or ch < ' ' else ch for ch in name).strip()[:80] or 'תבנית'
        for n in range(1, 1000):
            path = fonts.downloads() / f'{clean}{f" ({n})" if n > 1 else ""}.ktlayout'
            try:
                with open(path, 'x', encoding='utf-8') as f:
                    f.write(text)
                return
            except FileExistsError:
                continue


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False  # אחרת ב־Windows שתי הפעלות מקבלות אותה יציאה


def handler(bridge, key):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def mine(self):
            """הכתובת כוללת מפתח של ההפעלה הזאת, ורק מהמחשב הזה. העימוד עצמו נטען מ־localhost, כדי שירוץ בתהליך נפרד, ומשם רק קוראים."""
            port = self.server.server_port
            hosts = [f'127.0.0.1:{port}'] + ([f'localhost:{port}'] if self.command == 'GET' else [])
            if self.headers.get('Host') in hosts and self.path.startswith(f'/{key}/') and self.headers.get('Origin') in (None, *(f'http://{h}' for h in hosts)):
                return self.path[len(key) + 2:].split('?')[0]
            self.send_error(404)

        def do_GET(self):
            name = self.mine()
            if name is None:
                return
            if name == 'events':
                return self.events()
            if name.startswith('media/'):
                return self.picture(unquote(name[6:]))
            f = (ROOT / 'pane' / name).resolve()
            if not f.is_relative_to(ROOT / 'pane') or not f.is_file():
                return self.send_error(404)
            self.give(f.read_bytes(), TYPES.get(f.suffix, 'application/octet-stream') + '; charset=utf-8')

        def picture(self, name):
            """תמונה מתוך המסמך."""
            with bridge.lock:
                data = ((bridge.reader.doc or {}).get('media') or {}).get(name)
            if data is None:
                return self.send_error(404)
            self.give(base64.b64decode(data), TYPES.get(Path(name).suffix.lower(), 'application/octet-stream'))

        def give(self, body, kind):
            self.send_response(200)
            self.send_header('Content-Type', kind)
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-cache')
            self.end_headers()
            self.wfile.write(body)

        def events(self):
            self.send_response(200)
            self.send_header('Content-Type', 'text/event-stream')
            self.end_headers()
            q = bridge.join()
            try:
                while True:
                    try:
                        m = q.get(timeout=10)
                    except queue.Empty:
                        self.wfile.write(b': \n\n')
                        continue
                    if m is None:
                        break
                    self.wfile.write(b'data: ' + json.dumps(m, ensure_ascii=False).encode() + b'\n\n')
            except OSError:
                pass
            finally:
                bridge.pages.remove(q)

        def do_POST(self):
            if self.mine() != 'do':
                return
            why = ''
            try:
                bridge.do(json.loads(self.rfile.read(int(self.headers['Content-Length']))))
            except Changed:
                why = 'המסמך השתנה בינתיים. נסו שוב'
            except (CommandError, KeyError, ValueError, TypeError, StopIteration, OSError) as e:
                log.exception('do')
                why = str(e)
            body = why.encode()
            self.send_response(409 if why else 200)
            self.send_header('Content-Type', 'text/plain; charset=utf-8')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    return Handler


def pane_window(url, area):
    """חלון Edge בלי סרגלים ובפרופיל נפרד."""
    edge = next(p for p in (Path(os.environ[v]) / 'Microsoft/Edge/Application/msedge.exe' for v in ('ProgramFiles(x86)', 'ProgramFiles')) if p.exists())
    k = windows.scale()
    left, top, right, bottom = (round(v / k) for v in area)
    return subprocess.Popen([str(edge), f'--app={url}', f'--user-data-dir={ROOT / "pane-profile"}', '--no-first-run', '--no-default-browser-check',
                             f'--window-position={left},{top}', f'--window-size={right - left},{bottom - top}'])


def beside(bridge, url):
    left, top, right, bottom = windows.work_area()
    middle = left + (right - left) * 2 // 5
    for _ in range(100):
        hwnd = windows.main_window(bridge.app.pid)
        if hwnd:
            windows.place(hwnd, middle, top, right, bottom)
            break
        time.sleep(0.1)
    pane_window(url, (left, top, middle, bottom))


def main():
    logging.basicConfig(filename=ROOT / 'bridge.log', level=logging.INFO, encoding='utf-8', format='%(asctime)s %(message)s')
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    doc = Path(args[0]).resolve() if args else None
    if doc:
        kept = ROOT / 'backups'
        kept.mkdir(exist_ok=True)
        shutil.copy2(doc, kept / f'{doc.stem} {time.strftime("%Y-%m-%d %H-%M-%S")}{doc.suffix}')
    bridge = Bridge(doc)
    key = secrets.token_urlsafe(24)
    for port in range(47700, 47720):
        try:
            server = Server(('127.0.0.1', port), handler(bridge, key))
            break
        except OSError:
            continue
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f'http://127.0.0.1:{port}/{key}/shell.html'
    no_pane = '--no-pane' in sys.argv
    bridge.open(url if INSIDE and not no_pane else None)
    if no_pane or '--info' in sys.argv:
        print(json.dumps({'url': url, 'port': bridge.port, 'token': bridge.token}), flush=True)  # לבדיקות
    if not INSIDE and not no_pane:
        beside(bridge, url)
    try:
        bridge.watch()
    finally:
        shutil.rmtree(bridge.copy.parent, ignore_errors=True)
        if bridge.times:
            t = sorted(bridge.times)
            log.info('ask: median %.0f ms, 95%% %.0f ms', t[len(t) // 2] * 1000, t[len(t) * 95 // 100] * 1000)


if __name__ == '__main__':
    main()
