"""גרסאות קודמות (bridge/versions.py) והשמירה על קובצי ‎.ktav, בלי חלון: python versions_check.py [--engine]

בלי ארגומנט – הגשר מול ערוץ שליטה מדומה, שיש בו מסמך עם היסטוריית ביטול ועם הגדרות עימוד:
- כל פתיחה שומרת עותק, גם שתיים באותה שנייה, ופתיחה בלי שינוי לא מוסיפה עוד אחד. שום עותק לא נמחק.
- הרשימה היא של המסמך הזה בלבד, ומסמך באותו שם מתיקייה אחרת לא נכנס אליה.
- צפייה לא נוגעת במסמך, ומראה את הגרסה ולא מה שהוקלד בצפייה קודמת. קובץ עם סיסמה: WordCraft מבקש אותה. שחזור יוצא רק אחרי שיש עותק שלם של המצב הנוכחי, גם של מה שלא נשמר, והקובץ לא משתנה.
- גם קובץ שתוכנה אחרת שינתה נשמר לפני שחזור, ומסמך rtf או odt פתוח נשמר כ־docx. חלון שלא ענה בזמן לא מוצג כבעיה בדיסק.
- הגדרות העימוד הן של הגרסה אחרי שחזור, ושל המסמך הקודם אחרי ביטול שלו.
- קובץ ‎.ktav לא מגיע ל־WordCraft, נשאר כמו שהוא, והמשתמש מקבל הודעה.
עם ‎--engine – הפקודה האמיתית file.restoreVersion, דרך wordcraft-cli."""
import base64
import http.client
import io
import json
import os
import queue
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import types
import zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
tmp = Path(tempfile.mkdtemp(prefix='versions-check-'))
os.environ['ROSHEM_DATA'] = str(tmp / 'data')
os.environ['ROSHEM_TEMPLATES'] = str(tmp / 'templates')
sys.path.insert(0, str(ROOT / 'bridge'))
bad = []


def check(ok, text):
    print(('ok    ' if ok else 'FAIL  ') + text, flush=True)
    if not ok:
        bad.append(text)


def real_windows():
    """המודול windows האמיתי, מעל user32 מדומה – כדי לראות שההודעה באמת מבקשת חלון."""
    import ctypes
    user = mock.MagicMock()
    with mock.patch.object(ctypes, 'WinDLL', lambda *a, **k: user, create=True):
        import windows
    return windows, user


user32 = None
if os.name != 'nt':
    _, user32 = real_windows()
import main
from channel import Channel
from reader import Reader

SECTION = {'start': 'nextPage', 'pageW': 595, 'pageH': 842, 'marginTop': 72, 'marginBottom': 72, 'marginLeft': 72, 'marginRight': 72, 'columns': {'count': 1}, 'headers': {}, 'footers': {}}


def document(text, layout=None):
    """מסמך של פסקה אחת כמו ש־WordCraft כותב ל־JSON, עם הגדרות העימוד שבתוכו."""
    xml = f'<layout xmlns="urn:roshem:layout">{layout}</layout>'
    return {'body': [{'kind': 'para', 'text': text, 'runs': [{'len': len(text.encode()), 'props': {}}], 'props': {}, 'objects': []}],
            'lastSection': SECTION, 'parts': {}, 'settings': {}, 'numbering': {},
            'passthrough': {'customXml/item1.xml': base64.b64encode(xml.encode()).decode()} if layout else {},
            'styles': {'defaultPara': {}, 'defaultChr': {'font': 'David', 'size': 12}, 'styles': [{'id': 'Normal', 'name': 'Normal', 'kind': 'paragraph'}]}}


def packed(doc):
    """קובץ docx מדומה: zip אמיתי שהמסמך בתוכו."""
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        # תאריך קבוע: בלעדיו אותו מסמך יוצא בבתים אחרים כשהשעון מתקדם, ונחשב מסמך שהשתנה
        z.writestr(zipfile.ZipInfo('doc.json'), json.dumps(doc, ensure_ascii=False), zipfile.ZIP_DEFLATED)
    return out.getvalue()


def unpacked(path):
    with zipfile.ZipFile(path) as z:
        return json.loads(z.read('doc.json'))


text_of = lambda doc: doc['body'][0]['text']


class FakeWordCraft:
    """שורת JSON לכל בקשה, כמו הערוץ של WordCraft, עם מסמך אחד פתוח והיסטוריית ביטול. has: האם יש בו file.restoreVersion."""

    def __init__(self, path, doc, has=True):
        self.token, self.path, self.doc, self.has = 'k' * 64, path, doc, has
        self.id, self.undo, self.redo, self.log = 1, [], [], []
        self.edits = 0  # עולה בכל שינוי וגם במעבר למסמך אחר, כמו ב־document.revision
        self.copy = 'whole'  # איך יוצא עותק: whole, cut (נקטע) או fails
        self.typed = None  # מה שהמשתמש עושה מיד אחרי שהעותק נכתב
        self.refuse = ''  # מה עונה file.restoreVersion במקום לשחזר
        self.late = {}  # פקודה שהחלון לא ענה עליה בזמן, ומה חוזר במקום תשובה
        self.locked = False  # הקובץ שנפתח שמור עם סיסמה
        self.views = {}  # מסמכים שנפתחו לצפייה: הנתיב, והאם שונו בחלון ולא נשמרו
        self.listener = socket.create_server(('127.0.0.1', 0))
        self.port = self.listener.getsockname()[1]
        threading.Thread(target=self.accept, daemon=True).start()

    def accept(self):
        while True:
            try:
                s, _ = self.listener.accept()
            except OSError:
                return
            threading.Thread(target=self.serve, args=(s,), daemon=True).start()

    def serve(self, s):
        for line in s.makefile('rb'):
            m = json.loads(line)
            p = m.get('params') or {}
            name = p.get('command') if m['method'] == 'engine.execute' else m['method']
            p = p.get('params') or {} if m['method'] == 'engine.execute' else p
            self.log.append((name, p))
            self.asked = (m.get('params') or {}).get('doc')
            try:
                r = {'ok': True, 'result': self.answer(name, p)}
            except KeyError:
                r = {'ok': False, 'error': f'unknown command `{name}`'}
            except ValueError as e:
                r = {'ok': False, 'error': str(e)}
            try:
                s.sendall((json.dumps({'id': m['id']} | r) + '\n').encode())
            except OSError:
                return

    def answer(self, name, p):
        if name == 'auth':
            return {}
        if name in self.late:
            raise ValueError(self.late[name])
        if name == 'ui.inspect':
            return {'document': self.id, 'documents': [{'id': self.id, 'title': 'x', 'path': self.path and str(self.path), 'dirty': bool(self.undo)}]
                    + [{'id': 100 + i, 'title': 'v', 'path': p, 'dirty': dirty} for i, (p, dirty) in enumerate(self.views.items())]}
        if name == 'document.revision':
            out, late = {'document': self.id, 'edits': self.edits, 'revision': self.edits}, self.typed
            self.typed = None
            if late:
                late()
            return out
        if name == 'edit.undoHistory':
            return {'depth': len(self.undo), 'undo': [label for label, _ in reversed(self.undo)], 'redo': self.redo[-1][0] if self.redo else None}
        if name == 'file.save' and p.get('copy'):
            to = Path(p['path'])
            if to.suffix == '.json':
                to.write_text(json.dumps(self.doc, ensure_ascii=False), encoding='utf-8')
            elif self.copy == 'fails':
                raise ValueError('No space left on device')
            else:
                data = packed(self.doc)
                to.write_bytes(data[:len(data) // 2] if self.copy == 'cut' else data)
            return {'saved': True}
        if name in ('file.open', 'ui.open') and (self.has or name == 'file.open'):
            if self.locked and name == 'file.open':
                raise ValueError('this document is protected with a password')
            return {'pending': 'password'} if self.locked else {'path': p['path']}
        if name == 'ui.roshem' and p.get('action') == 'settings':
            self.doc = self.doc | {'passthrough': document('', p['text'])['passthrough']}  # לא שלב בהיסטוריה, כמו ב־WordCraft
            return {}
        if name == 'file.restoreVersion' and self.has:
            if 'path' not in p:
                raise ValueError('path (string) is required')
            if self.refuse:
                raise ValueError(self.refuse)
            if self.asked != self.id:
                raise ValueError('the restore does not name its document')
            self.edit('Restore Version', unpacked(p['path']))
            return {'restored': True}
        raise KeyError(name)

    def edit(self, label, doc):
        self.undo.append((label, self.doc))
        self.redo, self.doc = [], doc
        self.edits += 1

    def switch(self):
        self.id += 1
        self.edits += 1

    def step(self, back, on):
        label, doc = back.pop()
        on.append((label, self.doc))
        self.doc = doc

    def names(self):
        return [n for n, _ in self.log]


KEY = 'p' * 16


class Running:
    """גשר מול WordCraft מדומה, ודף אחד שמקשיב לו."""

    def __init__(self, path, doc, has=True):
        self.wc = FakeWordCraft(path, doc, has)
        self.bridge = main.Bridge(None)
        self.bridge.channel = Channel(self.wc.port, self.wc.token)
        self.page = queue.Queue()
        self.bridge.pages.append(self.page)
        self.server = main.Server(('127.0.0.1', 0), main.handler(self.bridge, KEY))
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def do(self, **message):
        port = self.server.server_address[1]
        c = http.client.HTTPConnection('127.0.0.1', port, timeout=20)
        c.request('POST', f'/{KEY}/do', body=json.dumps(message), headers={'Host': f'127.0.0.1:{port}'})
        r = c.getresponse()
        out = r.status, r.read().decode()
        c.close()
        return out

    def told(self, kind):
        """ההודעה האחרונה מהסוג הזה שהגיעה לדף."""
        last = None
        while not self.page.empty():
            m = self.page.get()
            last = m if m['type'] == kind else last
        return last

    def list(self):
        self.told('versions')
        status, text = self.do(type='versions')
        m = self.told('versions')
        if status != 200 or not m:
            check(False, f'the pane gets the list of versions ({status} {text!r})')
            print(f'{len(bad)} failed')
            sys.exit(1)
        return m

    def close(self):
        self.server.shutdown()
        self.bridge.channel.close()
        self.wc.listener.close()


hebrew = lambda text: any('א' <= ch <= 'ת' for ch in text)
backups = tmp / 'data/backups'
viewed = lambda wc: [Path(p['path']) for n, p in wc.log if n in ('ui.open', 'file.open')]  # מה נפתח לצפייה
files = lambda: {f.name: f.read_bytes() for f in backups.iterdir() if f.suffix != '.jsonl'} if backups.is_dir() else {}


def cut_short():
    """דיסק שנגמר בו המקום באמצע ההעתקה."""
    def part(a, b, n):
        b.write(a.read(9))
        raise OSError('No space left on device')
    return mock.patch.object(main.versions.shutil, 'copyfileobj', part)


def bridge_part():
    home, other = tmp / 'א', tmp / 'ב'
    home.mkdir(), other.mkdir()
    path, twin = home / 'שם [1].docx', other / 'שם [1].docx'
    first, second = document('חלון ירוק', '{"v":3,"template":"classic"}'), document('שולחן עגול', '{"v":3,"template":"mb"}')
    path.write_bytes(packed(first))
    twin.write_bytes(packed(document('מסמך אחר לגמרי')))
    live = second | {'body': document('שולחן עגול וכיסא')['body']}
    r = Running(path, live)
    r.list()

    # ---- עותקים
    start = len(files())
    with mock.patch.object(main.versions.time, 'strftime', lambda f: '2026-01-02 03-04-05'):
        r.bridge.opened(1, str(path))
        path.write_bytes(packed(second))
        r.bridge.keep_version(path, 'open')
        r.bridge.keep_version(twin, 'open')
    check(len(files()) == start + 3, f'two versions and another document in the same second are three copies ({len(files()) - start})')
    r.bridge.keep_version(path, 'open')
    check(len(files()) == start + 3, 'opening an unchanged document adds no copy')
    with cut_short():
        path.write_bytes(packed(live))
        r.bridge.opened(5, str(path))
    path.write_bytes(packed(second))
    check(len(files()) == start + 3 and hebrew((r.told('error') or {'text': ''})['text']), 'a copy that could not be finished is not left behind as a version, and the user is told')
    # עותק מלפני שהייתה רשימה, ושורה שנקטעה בכתיבה
    old = backups / 'שם [1] 2020-01-02 03-04-05.docx'
    old.write_bytes(packed(first))
    with open(backups / 'index.jsonl', 'a', encoding='utf-8') as f:
        f.write('{"file": "שם')
    r.bridge.keep_version(twin, 'open')

    # ---- הרשימה
    m = r.list()
    check([v['reason'] for v in m['list']] == ['open'] * 3 and [v['sure'] for v in m['list']] == [True, True, False],
          f'the list has this document\'s copies, and says which is known only by its name ({m["list"]})')
    check(m['list'][-1]['id'] == old.name and m['list'][-1]['when'] == '2020-01-02 03-04-05', 'the newest is first')
    check(unpacked(backups / m['list'][0]['id']) == second and unpacked(backups / m['list'][1]['id']) == first, 'and each one is what it says')
    check(m['total'] == sum(f.stat().st_size for f in backups.iterdir()) and m['restore'] is True, 'the pane is told how much the copies take')
    newest, oldest = m['list'][0]['id'], m['list'][1]['id']

    # ---- צפייה
    was, disk = files(), path.read_bytes()
    r.wc.log.clear()
    status, text = r.do(type='version-view', id=oldest, document=m['document'])
    opened = viewed(r.wc)
    check(status == 200 and len(opened) == 1 and unpacked(opened[0]) == first, f'a version opens for viewing ({status} {text!r})')
    check(opened and opened[0].parent not in (backups, home) and set(r.wc.names()) == {'ui.inspect', 'ui.open'}, f'from a copy of its own, with nothing sent to the document ({r.wc.names()})')
    if opened:
        opened[0].write_bytes(b'edited while viewing')
        r.do(type='version-view', id=oldest, document=m['document'])
        again = Path(r.wc.log[-1][1]['path'])
        check(again != opened[0] and unpacked(again) == first and opened[0].read_bytes() == b'edited while viewing', 'viewing again keeps what was saved in the first view')
    views = set(opened[0].parent.iterdir())
    r.do(type='version-view', id=oldest, document=m['document'])
    check(set(opened[0].parent.iterdir()) == views, 'and one that was not changed there is not copied again')
    with cut_short():
        status, text = r.do(type='version-view', id=newest, document=m['document'])
    check(status == 409 and hebrew(text) and set(opened[0].parent.iterdir()) == views, f'no room for a copy to view: a Hebrew message, and no half a file ({text!r})')
    # הגרסה עדיין פתוחה לצפייה, והמשתמש כתב בה ולא שמר: הקובץ שלה לא השתנה, אבל בחלון זה כבר לא הטקסט של הגרסה
    r.wc.views = {str(again): True}
    r.do(type='version-view', id=oldest, document=m['document'])
    third = viewed(r.wc)[-1]
    check(third != again and unpacked(third) == first, 'viewing again does not show unsaved typing in the first view as if it were the version')
    r.wc.views = {str(again): True, str(third): False}
    r.do(type='version-view', id=oldest, document=m['document'])
    check(viewed(r.wc)[-1] == third, 'and an open view that was not typed in is used again')
    r.wc.views, r.wc.locked = {}, True
    status, text = r.do(type='version-view', id=oldest, document=m['document'])
    check(status == 200, f'a version with a password: WordCraft asks for it in its window ({status} {text!r})')
    r.wc.locked = False
    r.bridge.opened(2, str(opened[0]))
    check(files() == was and path.read_bytes() == disk, 'viewing adds, changes and removes no copy')

    # ---- שחזור
    r.bridge.refresh()
    r.told('settings')
    r.wc.edit('Bold', r.wc.doc)
    r.wc.log.clear()
    status, text = r.do(type='version-restore', id=oldest, document=m['document'])
    names = r.wc.names()
    check(status == 200, f'a version is restored ({status} {text!r})')
    check(text_of(r.wc.doc) == 'חלון ירוק' and [l for l, _ in r.wc.undo] == ['Bold', 'Restore Version'], 'into the open document, as one step')
    check('file.restoreVersion' in names and names.index('file.save') < names.index('file.restoreVersion'), f'after a copy of the present state ({names})')
    fresh = [v for v in files() if v not in was]
    check(len(fresh) == 1 and text_of(unpacked(backups / fresh[0])) == 'שולחן עגול וכיסא', f'which holds the unsaved text too ({fresh})')
    check(r.list()['list'][0] | {'when': '', 'size': 0} == {'id': fresh[0], 'when': '', 'size': 0, 'reason': 'before-restore', 'sure': True} if fresh else False, 'and is first in the list')
    check(path.read_bytes() == disk and 'file.save' in names and not any(n == 'file.save' and not p.get('copy') for n, p in r.wc.log), 'the document\'s file is not written')
    check({k: v for k, v in files().items() if k in was} == was, 'no copy was changed or deleted')

    # תוכנה אחרת שינתה את הקובץ בינתיים: שמירה אחרי השחזור תדרוס את מה שהיא כתבה, ולכן גם הוא נשמר לפני
    theirs = packed(document('נכתב בתוכנה אחרת'))
    path.write_bytes(theirs)
    before = files()
    r.do(type='version-restore', id=newest, document=m['document'])
    added = [data for name, data in files().items() if name not in before]
    check(theirs in added and len(added) == 2, f'a file that another program changed is kept too, beside the open document ({len(added)} copies)')
    path.write_bytes(disk)
    r.wc.step(r.wc.undo, r.wc.redo)
    r.bridge.refresh()

    # ---- הגדרות העימוד של הגרסה, ובביטול – של המסמך שהיה
    layout = lambda: (reader := Reader(), reader.whole(r.wc.doc), reader.settings())[2]
    check(r.bridge.layout == '{"v":3,"template":"classic"}' == layout(), f'the version keeps its own layout settings ({r.bridge.layout} {layout()})')
    r.wc.step(r.wc.undo, r.wc.redo)
    r.bridge.refresh()
    check(text_of(r.wc.doc) == 'שולחן עגול וכיסא' and r.bridge.layout == '{"v":3,"template":"mb"}' == layout(), f'Undo brings back the document with its settings ({r.bridge.layout} {layout()})')
    shown = r.told('settings')
    check(shown and shown['text'] == '{"v":3,"template":"mb"}', 'and the pane is told')
    r.wc.step(r.wc.redo, r.wc.undo)
    r.bridge.refresh()
    check(r.bridge.layout == '{"v":3,"template":"classic"}' == layout(), 'Redo brings back the version\'s')
    # ביטול של פעולה אחרת עדיין משאיר את הבחירה האחרונה בהגדרות, כמו קודם
    r.wc.edit('Bold', r.wc.doc)
    r.do(type='settings', text='{"v":3,"template":"sa"}')
    r.wc.step(r.wc.undo, r.wc.redo)
    r.bridge.refresh()
    check(r.bridge.layout == '{"v":3,"template":"sa"}' == layout(), f'undoing anything else keeps the last layout chosen ({r.bridge.layout} {layout()})')

    # ---- מה שלא מחליפים
    def refused(what, why='', **message):
        before, depth = r.wc.doc, len(r.wc.undo)
        r.wc.log.clear()
        status, text = r.do(**{'type': 'version-restore', 'id': oldest, 'document': m['document']} | message)
        ran = any(n == 'file.restoreVersion' and 'path' in p for n, p in r.wc.log)
        check(status == 409 and hebrew(text) and why in text and r.wc.doc is before and len(r.wc.undo) == depth, f'{what}: nothing changes, and the reason is in Hebrew ({status} {text!r})')
        return ran
    r.wc.copy = 'fails'
    check(not refused('no room for a copy'), 'and the restore is not even sent')
    r.wc.copy = 'cut'
    check(not refused('the copy was cut short'), 'and the restore is not even sent')
    r.wc.copy = 'whole'
    with mock.patch.object(main.versions, 'keep', side_effect=OSError('disk full')):
        check(not refused('the backups folder is full'), 'and the restore is not even sent')
    check(not refused('a path instead of an id', id=str(twin)), 'and nothing is read from there')
    check(not refused('another document\'s copy', id=next(n for n in was if text_of(unpacked(backups / n)) == 'מסמך אחר לגמרי')), 'and it is not sent')
    check(not refused('the user moved to another document', document=99), 'and it is not sent')
    # המשתמש ממשיך לכתוב, או עובר מסמך, בזמן שהעותק נשמר ונבדק
    r.wc.typed = lambda: r.wc.edit('Typing', r.wc.doc)
    r.wc.log.clear()
    text = r.do(type='version-restore', id=oldest, document=m['document'])[1]
    check('בינתיים' in text and 'file.restoreVersion' not in r.wc.names(), f'what was typed after the copy was made is not replaced ({text!r})')
    r.wc.typed = r.wc.switch
    check(not refused('the user moved to another document while the copy was made'), 'and the restore is not even sent')
    r.wc.id = m['document']
    r.wc.refuse = 'file.versions: stop protection before restoring a version'
    refused('a protected document', 'מוגן')
    r.wc.refuse = 'this document is protected with a password'
    refused('a version with another password', 'סיסמה')
    r.wc.refuse = ''
    # החלון ממוזער: WordCraft מוותר על הפקודה, או שהתחיל בה ולא סיים בזמן. שתי התשובות כמו שהוא כותב אותן
    queued = 'timeout: not run — the request was still queued when its 60s deadline passed'
    started = 'timeout: no reply in 60s — the command may still be running and may still apply'
    for step, answer in (('ui.inspect', queued), ('file.save', queued), ('file.save', started), ('document.revision', queued), ('file.restoreVersion', queued)):
        r.wc.late = {step: answer}
        refused(f'no answer in time to {step}', 'החזירו')
        check('file.restoreVersion' == step or 'file.restoreVersion' not in r.wc.names(), 'and the restore is not sent')
    r.wc.late = {'file.restoreVersion': started}
    refused('a restore that may still be running', 'לא ידוע')
    r.wc.late = {'ui.inspect': queued}
    for kind in ('versions', 'version-view'):
        status, text = r.do(type=kind, id=oldest, document=m['document'])
        check(status == 409 and 'החזירו' in text, f'{kind}: the reason is the window ({status} {text!r})')
    r.wc.late = {}
    # עותק שנכתב אחרת ממה שנקרא (דיסק פגום)
    def spoiled(a, b, n):
        b.write(a.read()[:-1] + b'?')
    now = files()
    with mock.patch.object(main.versions.shutil, 'copyfileobj', spoiled):
        path.write_bytes(theirs + b' ')
        check(not refused('a copy that differs from what was read'), 'and the restore is not even sent')
    path.write_bytes(disk)
    check(files() == now, 'and that copy is not left behind as a version')
    (backups / newest).write_bytes(packed(first)[:40])
    check(not refused('a damaged copy', id=newest), 'and it is not sent')
    old.write_bytes(packed(first)[:60])
    check(not refused('an old copy that was cut short', id=old.name), 'and it is not sent')
    r.wc.path, kept = None, r.wc.path
    check(r.list()['saved'] is False and r.list()['list'] == [], 'a document without a file has no versions')
    r.wc.path = kept
    r.close()

    # ---- WordCraft הרשמי: אין שחזור, ויש צפייה
    r = Running(path, live, has=False)
    m = r.list()
    status, text = r.do(type='version-restore', id=oldest, document=m['document'])
    check(m['restore'] is False and status == 409 and hebrew(text) and 'unknown' not in text, f'without the command the pane offers only viewing ({status} {text!r})')
    check(r.do(type='version-view', id=oldest, document=m['document'])[0] == 200, 'which works')
    r.wc.locked = True
    status, text = r.do(type='version-view', id=oldest, document=m['document'])
    place = str(viewed(r.wc)[-1])
    check(status == 409 and hebrew(text) and 'סיסמה' in text and 'protected' not in text and place in text, f'except with a password: where the file is, in Hebrew ({status} {text!r})')
    r.close()

    # ---- קובצי rtf ו־odt לא שומרים את הגדרות העימוד ואת מערכות ההערות: העותק של המסמך הפתוח הוא docx
    for suffix in ('.rtf', '.odt', '.docm'):
        path = home / f'פתק{suffix}'
        path.write_bytes(packed(first))
        r = Running(path, live)
        r.bridge.keep_version(path, 'open')
        m, was = r.list(), files()
        status, text = r.do(type='version-restore', id=m['list'][0]['id'], document=m['document'])
        copies = [Path(p['path']).suffix for n, p in r.wc.log if n == 'file.save' and not p['path'].endswith('.json')]
        want = '.docm' if suffix == '.docm' else '.docx'
        check(status == 200 and copies == [want], f'{suffix}: the open document is kept as {want} ({status} {text!r} {copies})')
        fresh = [n for n in files() if n not in was]
        check(len(fresh) == 1 and r.list()['list'][0]['id'] == fresh[0], f'{suffix}: and it is first in the list of the document ({fresh})')
        # עותק מלפני שהייתה רשימה, שנקטע באמצע, לא משוחזר גם בסוגים האלה
        cut = backups / f'פתק 2020-01-02 03-04-05{suffix}'
        cut.write_bytes(packed(first)[:60])
        r.wc.log.clear()
        status, text = r.do(type='version-restore', id=cut.name, document=m['document'])
        check(status == 409 and 'נפגם' in text and 'file.save' not in r.wc.names(), f'{suffix}: an old copy that was cut short is refused ({status} {text!r})')
        r.close()


def start_part():
    """main() עצמו, עם גשר שרק רושם מה ביקשו ממנו לפתוח."""
    opened, said = [], []

    class Bridge(main.Bridge):
        def open(self, url=None):
            opened.append(self.doc)
            self.port = 0

        def watch(self):
            pass

    def start(*args):
        opened.clear(), said.clear()
        with mock.patch.object(main, 'Bridge', Bridge), mock.patch.object(sys, 'argv', ['main.py', *map(str, args), '--no-pane']), \
                mock.patch.object(main.windows, 'say', lambda title, text: said.append(text), create=True), mock.patch('builtins.print'):
            main.main()

    was = files()
    for name in ('ספר.ktav', 'ספר.KTAV'):
        path = tmp / name
        path.write_text('{"version": 1}', encoding='utf-8')
        os.utime(path, (1_600_000_000, 1_600_000_000))
        start(path)
        check(opened == [], f'{name}: WordCraft is not started with it ({opened})')
        check(len(said) == 1 and hebrew(said[0]) and '.ktav' in said[0] and 'Word' in said[0], f'{name}: a Hebrew message says what to do ({said})')
        check(path.read_bytes() == b'{"version": 1}' and path.stat().st_mtime == 1_600_000_000 and files() == was, f'{name}: the file is as it was')
    path = tmp / 'מסמך.docx'
    path.write_bytes(packed(document('ענן לבן')))
    start(path)
    check(opened == [path.resolve()] and said == [], f'a Word document still opens ({opened})')
    check(sum(n.startswith('מסמך ') for n in files()) == 1, 'and a copy of it was kept first')
    # נפתח שוב באותה הפעלה, אחרי שהשתנה: עוד עותק. מעבר אליו וממנו – לא
    b = main.Bridge(None)
    b.opened(1, str(path))
    path.write_bytes(packed(document('ענן אפור')))
    b.opened(1, str(path))
    check(sum(n.startswith('מסמך ') for n in files()) == 1, 'coming back to its window adds no copy')
    b.opened(2, str(path))
    check(sum(n.startswith('מסמך ') for n in files()) == 2, 'opening it again after it changed keeps another')
    start(tmp / 'אין כזה.docx')
    check(len(opened) == 1, 'a file that is missing no longer ends the program without a word')
    if user32:
        main.windows.say('כותרת', 'טקסט')
        call = user32.MessageBoxW.call_args
        check(call is not None and call.args[1:3] == ('טקסט', 'כותרת'), 'the message is a window of its own, which pythonw shows too')


def engine_part():
    """השחזור של WordCraft עצמו: התוכן, הביטול, וההגדרות שבתוך המסמך."""
    sys.path.insert(0, str(ROOT / 'tests'))
    import wordxml
    from wordxml import note, para, ref, run, words
    cli = os.environ['WORDCRAFT_CLI']

    def write(path, layout, body, notes):
        """מסמך של wordxml, ובתוכו גם החלק של הגדרות העימוד."""
        wordxml.write(cli, path, body, notes)
        with zipfile.ZipFile(path) as z:
            parts = {n: z.read(n).decode() for n in z.namelist()}
        rel, uri = 'word/_rels/document.xml.rels', 'http://schemas.openxmlformats.org/officeDocument/2006/customXml'
        parts[rel] = parts[rel].replace('</Relationships>', f'<Relationship Id="rId9" Type="{wordxml.REL}customXml" Target="../customXml/item1.xml"/></Relationships>')
        parts['customXml/item1.xml'] = f'<layout xmlns="urn:roshem:layout">{layout}</layout>'
        parts['customXml/_rels/item1.xml.rels'] = f'{wordxml.X}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="{wordxml.REL}customXmlProps" Target="itemProps1.xml"/></Relationships>'
        parts['customXml/itemProps1.xml'] = f'{wordxml.X}<ds:datastoreItem ds:itemID="{{6B0F5B0E-52A4-4B0E-9C4B-1D3C0F7A5E21}}" xmlns:ds="{uri}"><ds:schemaRefs><ds:schemaRef ds:uri="urn:roshem:layout"/></ds:schemaRefs></ds:datastoreItem>'
        with zipfile.ZipFile(path, 'w') as z:
            for name, text in parts.items():
                z.writestr(name, text)
        return path
    # המסמכים, כל אחד עם הגדרות עימוד משלו
    old = write(tmp / 'old.docx', '{"v":3,"template":"classic"}', para(run(words(6)) + ref(1)) + para(run(words(4, 9))), {1: note('NoteB', [(words(3, 5), '')])})
    new = write(tmp / 'new.docx', '{"v":3,"template":"mb"}', para(run(words(8, 3))), {})

    def cli_run(commands, *save):
        script = tmp / 'script.json'
        script.write_text(json.dumps({'file': str(new), 'commands': commands, 'save': [str(s) for s in save]}, ensure_ascii=False), encoding='utf-8')
        return subprocess.run([cli, 'run', '--script', str(script)], capture_output=True, text=True, encoding='utf-8')

    def read(path):
        """הטקסט בגוף ובהערות, והגדרות העימוד שבמסמך."""
        doc = json.loads(Path(path).read_text(encoding='utf-8'))
        r = Reader()
        r.whole(doc)
        return [b['text'] for b in doc['body']], sorted(b['text'] for part in doc['parts'].values() if part['kind'] == 'footnote' for b in part['blocks']), r.settings()

    restore = {'command': 'file.restoreVersion', 'params': {'path': str(old)}}
    insert = {'command': 'text.insert', 'params': {'text': 'עוד מילה '}}
    disk = Path(new).read_bytes()
    states = {'old': None, 'typed': [insert], 'restored': [insert, restore], 'undone': [insert, restore, {'command': 'edit.undo'}],
              'redone': [insert, restore, {'command': 'edit.undo'}, {'command': 'edit.redo'}]}
    got = {}
    for name, commands in states.items():
        to = tmp / f'{name}.json'
        done = subprocess.run([cli, 'convert', str(old), str(to)], capture_output=True, text=True) if commands is None else cli_run(commands, to)
        if done.returncode:
            check(False, f'engine: {name} ({done.stderr.strip()[:300]})')
            return
        got[name] = read(to)
    check(len(got['old'][0]) == 2 and len(got['old'][1]) == 1 and got['old'][2] == '{"v":3,"template":"classic"}' and got['typed'][2] == '{"v":3,"template":"mb"}' and 'עוד מילה' in got['typed'][0][0],
          f'engine: a version with a note and settings, and a document with other text and settings ({got["old"]} {got["typed"]})')
    check(got['restored'] == got['old'], f'engine: the restored document is the version: text, notes and layout settings ({got["restored"]})')
    check(got['undone'] == got['typed'], f'engine: Undo brings back the unsaved document ({got["undone"]})')
    check(got['redone'] == got['old'], 'engine: Redo restores again')
    check(Path(new).read_bytes() == disk, 'engine: the document\'s file was not written')
    # העותק שלפני שחזור: בכל סוג קובץ שהגשר שומר בו, ההערות והגדרות העימוד נשארות
    for suffix in sorted(main.KEEPS):
        to, back = tmp / f'now{suffix}', tmp / 'now.json'
        done = cli_run([restore, {'command': 'file.save', 'params': {'path': str(to), 'copy': True}}])
        if done.returncode == 0:
            done = subprocess.run([cli, 'convert', str(to), str(back)], capture_output=True, text=True, encoding='utf-8')
        kept = read(back) if done.returncode == 0 else done.stderr.strip()[:200]
        styles = [(b.get('props') or {}).get('style') for part in json.loads(back.read_text(encoding='utf-8'))['parts'].values() for b in part['blocks']] if back.is_file() else []
        check(kept == got['old'] and 'NoteB' in styles, f'engine: a copy as {suffix} keeps the notes, their system and the layout settings ({kept} {styles})')
        back.unlink(missing_ok=True)
    cut = tmp / 'cut.docx'
    cut.write_bytes(Path(old).read_bytes()[:-400])
    done = cli_run([{'command': 'file.restoreVersion', 'params': {'path': str(cut)}}], tmp / 'cut.json')
    check(done.returncode != 0 and 'unknown command' not in done.stderr, f'engine: a damaged version is refused ({done.stderr.strip()[:120]})')


try:
    if '--engine' in sys.argv:
        engine_part()
    else:
        start_part()
        bridge_part()
finally:
    shutil.rmtree(tmp, ignore_errors=True)
print('all good' if not bad else f'{len(bad)} failed')
sys.exit(1 if bad else 0)
