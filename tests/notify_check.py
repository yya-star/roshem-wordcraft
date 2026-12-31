"""הגשר מול ערוץ שליטה מדומה, בלי WordCraft ובלי חלון: python notify_check.py

עם document.waitChange (התיקון שלנו) הגשר מחכה להודעה, ושואל על הסמן וההיסטוריה רק אחרי שינוי.
בלעדיו (0.22.0 הרשמית) – שואל כל TICK, כמו קודם. בשני המקרים שינוי מגיע לקריאה מלאה."""
import json
import socket
import sys
import threading
import time
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'bridge'))
try:
    import windows  # noqa: F401
except (AttributeError, OSError):
    sys.modules['windows'] = types.ModuleType('windows')  # רק ב־Windows יש חלונות להזיז
import channel
import main
from channel import Channel

READS = {'document.selection', 'edit.undoHistory', 'document.paragraph'}  # השאלות שהודעה על שינוי חוסכת
bad = []


def check(ok, text):
    print(('ok    ' if ok else 'FAIL  ') + text, flush=True)
    if not ok:
        bad.append(text)


class FakeWordCraft:
    """שורת JSON לכל בקשה, כמו הערוץ של WordCraft. notify: האם יש בו document.revision ו־document.waitChange."""

    def __init__(self, notify):
        self.notify, self.token = notify, 'k' * 64
        self.revision, self.depth, self.off = 0, 0, 0
        self.refuse = 0  # כמה בקשות לענות עליהן כמו חלון שלא צייר
        self.hold = 0  # כמה שניות לשתוק לפני התשובה הבאה
        self.idle = None  # אחרי כמה שניות בלי בקשה לנתק, כמו WordCraft (30)
        self.log = []  # (זמן, חיבור, שיטה או פקודה)
        self.cond = threading.Condition()
        self.listener = socket.create_server(('127.0.0.1', 0))
        self.port = self.listener.getsockname()[1]
        self.conns = []
        threading.Thread(target=self.accept, daemon=True).start()

    def accept(self):
        n = 0
        while True:
            try:
                s, _ = self.listener.accept()
            except OSError:
                return
            n += 1
            self.conns.append(s)
            threading.Thread(target=self.serve, args=(s, n), daemon=True).start()

    def serve(self, s, n):
        try:
            s.settimeout(self.idle)
            self.answers(s, n)
        except OSError:
            pass  # הגשר ניתק, או שהחיבור עמד בלי שימוש
        s.close()

    def answers(self, s, n):
        f = s.makefile('rb')
        for line in f:
            m = json.loads(line)
            method, p = m['method'], m.get('params') or {}
            name = p.get('command') if method == 'engine.execute' else method
            self.log.append((time.monotonic(), n, name))
            if name != 'auth' and self.hold:
                pause, self.hold = self.hold, 0
                time.sleep(pause)
            if name != 'auth' and self.refuse:
                self.refuse -= 1
                s.sendall((json.dumps({'id': m['id'], 'ok': False, 'error': 'timeout: not run'}) + '\n').encode())
                continue
            try:
                r = {'ok': True, 'result': self.answer(name, p.get('params') if method == 'engine.execute' else p)}
            except KeyError as e:
                r = {'ok': False, 'error': f'unknown command: {e.args[0]}'}
            try:
                s.sendall((json.dumps({'id': m['id']} | r) + '\n').encode())
            except OSError:
                return

    def state(self):
        return {'revision': self.revision, 'edits': self.depth, 'moves': self.off, 'document': 1}

    def answer(self, name, p):
        if name == 'auth':
            return {'authenticated': True}
        if name == 'ui.inspect':
            return {'document': 1, 'documents': [{'id': 1, 'title': 'try.docx'}]}
        if name == 'document.selection':
            pos = {'story': 'body', 'path': [0], 'off': self.off}
            return {'anchor': pos, 'focus': pos}
        if name == 'edit.undoHistory':
            return {'depth': self.depth, 'undo': ['Bold'] if self.depth else [], 'redo': []}
        if name == 'document.paragraph':
            return {'paragraph': {'text': 'x'}}
        if self.notify and name == 'document.revision':
            return self.state()
        if self.notify and name == 'document.waitChange':
            end = time.monotonic() + p['timeoutMs'] / 1000
            with self.cond:
                self.cond.wait_for(lambda: self.revision != p['since'], timeout=max(0, end - time.monotonic()))
                return self.state() | {'changed': self.revision != p['since']}
        raise KeyError(name)

    def edit(self):
        """שינוי בחלון שאינו הקלדה: שלב חדש בהיסטוריה."""
        with self.cond:
            self.depth += 1
            self.revision += 1
            self.cond.notify_all()

    def since(self, t, names=None, conn=None):
        return [x for x in self.log if x[0] >= t and (names is None or x[2] in names) and (conn is None or x[1] == conn)]

    def close(self):
        self.listener.close()
        for s in self.conns:
            try:
                s.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass


class Running:
    def __init__(self):
        self.done = False

    def poll(self):
        return 0 if self.done else None


class Reader:
    """מה שהלולאה צריכה מהקורא; הקריאה המלאה עצמה לא נבדקת כאן."""

    def __init__(self):
        self.doc = None

    def reset(self):
        self.doc = None

    def stored(self, story, path):
        return {'text': 'x'}

    @staticmethod
    def same(a, b):
        return a == b


def bridge_on(wc):
    b = main.Bridge(None)
    b.app, b.port, b.token, b.reader = Running(), wc.port, wc.token, Reader()
    b.channel = Channel(wc.port, wc.token)
    b.reads = []  # מתי נקרא כל המסמך

    def refresh(started=None):
        b.reads.append(time.monotonic())
        b.reader.doc = {}
    b.refresh, b.point = refresh, lambda anchor, focus: None
    t = threading.Thread(target=b.watch, daemon=True)
    t.start()
    return b, t


def wait_for(test, limit):
    end = time.monotonic() + limit
    while time.monotonic() < end:
        if test():
            return True
        time.sleep(0.01)
    return test()


def stop(wc, b, t):
    b.app.done = True
    wc.edit()  # מעיר המתנה פתוחה
    t.join(5)
    check(not t.is_alive(), 'the bridge stops when WordCraft closes')
    wc.close()


def slow_window():
    """מחשב עמוס: החלון לא עונה בזמן. הגשר מחכה וממשיך, ולא נופל ולא מודיע שהתוכנה נסגרה."""
    check(channel.REPLY > 60, 'the bridge waits longer than WordCraft does before it answers "not run"')
    wc = FakeWordCraft(True)
    wc.refuse = 2
    b, t = bridge_on(wc)
    check(wait_for(lambda: b.reads, 5), 'a window that is not drawn at first is read once it answers')
    stop(wc, b, t)
    for when in ('at the start', 'later'):
        kept, channel.REPLY = channel.REPLY, 0.4
        wc = FakeWordCraft(True)
        if when == 'at the start':
            wc.hold = 1
        b, t = bridge_on(wc)
        if when == 'later':
            wait_for(lambda: b.reads, 5)
            wc.hold = 1
        reads = len(b.reads)
        time.sleep(1.5)
        wc.edit()
        check(t.is_alive() and wait_for(lambda: len(b.reads) > reads, 5), f'silence {when}: a new connection, and a change is still read')
        channel.REPLY = kept
        stop(wc, b, t)


def quiet_window():
    """מסמך שקוראים בו ולא משנים: WordCraft מנתק חיבור שעמד 30 שניות, והלחיצה הבאה בחלונית צריכה לעבוד."""
    check(getattr(channel, 'IDLE', 99) < 30, 'the bridge renews a connection before WordCraft drops it')
    kept, channel.IDLE = getattr(channel, 'IDLE', 99), 0.4
    wc = FakeWordCraft(True)
    wc.idle = 0.8
    c = Channel(wc.port, wc.token)
    for n in range(2):
        time.sleep(1.3)
        try:
            check(isinstance(c.run('document.selection'), dict), f'after a quiet time the first request works ({n + 1})')
        except OSError as e:
            check(False, f'after a quiet time the first request works ({n + 1}): {e}')
    channel.IDLE = 99
    wc.idle = None  # מחשב עמוס יכול לעצור לרגע בין הבקשות
    d = Channel(wc.port, wc.token)
    before = len(wc.conns)
    for _ in range(5):
        d.run('document.selection')
    check(len(wc.conns) == before, 'requests in a row share one connection')
    d.close()
    wc.idle = 0.8
    c.close()
    c = Channel(wc.port, wc.token)
    time.sleep(1.3)
    try:
        c.run('document.selection')
        lost = False
    except OSError:
        lost = True
    check(lost, 'a request on a connection that was cut is reported, not sent twice')
    try:
        check(isinstance(c.run('document.selection'), dict), 'and the next one works again')
    except OSError as e:
        check(False, f'and the next one works again: {e}')
    channel.IDLE = kept
    wc.close()


def run(notify):
    kind = 'with waitChange' if notify else 'old channel'
    wc = FakeWordCraft(notify)
    b, t = bridge_on(wc)
    check(wait_for(lambda: len(b.reads) == 1, 3), f'{kind}: the document is read once at the start')

    # שקט: שום דבר לא משתנה בחלון
    time.sleep(0.3)
    quiet = time.monotonic()
    time.sleep(1.5)
    asked = wc.since(quiet, READS)
    waits = wc.since(quiet - main.WAIT, {'document.waitChange'})  # המתנה שנשלחה קצת לפני השקט עוד פתוחה בו
    if notify:
        check(not asked, f'{kind}: no reads while nothing changes (got {len(asked)})')
        check(1 <= len(waits) <= 3, f'{kind}: a held wait covers the quiet time (got {len(waits)} in {main.WAIT + 1.5:.1f} s)')
        check(all(w[1] != 1 for w in waits), f'{kind}: the wait has its own connection, so the pane\'s requests are not held behind it')
    else:
        check(len(asked) >= 2 * 8, f'{kind}: falls back to asking every TICK (got {len(asked)} reads in 1.5 s)')
        check(not waits, f'{kind}: never asks for waitChange')
    check(len(b.reads) == 1, f'{kind}: no full read while nothing changes')

    # שינוי: הגשר רואה אותו, ואחרי CALM קורא את כל המסמך
    changed = time.monotonic()
    wc.edit()
    check(wait_for(lambda: wc.since(changed, {'edit.undoHistory'}), 1), f'{kind}: asks what changed after a change')
    first = wc.since(changed, {'edit.undoHistory'})
    seen = (first[0][0] - changed) * 1000 if first else float('nan')
    check(wait_for(lambda: len(b.reads) == 2, 2), f'{kind}: reads the document after the change')
    print(f'      {kind}: change seen after {seen:.0f} ms; requests in 1.5 quiet s: {len(wc.since(quiet)) - len(wc.since(changed))}', flush=True)
    if notify:
        check(seen < 50, f'{kind}: the change is seen at once, not at the next TICK ({seen:.0f} ms)')
    stop(wc, b, t)


slow_window()
quiet_window()
run(True)
run(False)
print('all good' if not bad else f'{len(bad)} failed')
sys.exit(1 if bad else 0)
