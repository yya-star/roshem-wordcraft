"""שמירה מהחלונית (Ctrl+S) מול ערוץ שליטה מדומה, בלי WordCraft ובלי חלון: python save_check.py

בגרסה שבנינו הגשר שולח ui.save – השמירה של המשתמש עצמו – ו־WordCraft שואל בחלון שלו לפני שהוא כותב מעל קובץ
שתוכנה אחרת שינתה. החלונית לא מציגה אז הודעה משלה, ו־file.save לא נשלח בכלל.
ב־0.22.0 הרשמית (אין ui.save) הגשר שולח file.save עם ifUnchanged, כדי לא לכתוב מעל קובץ שתוכנה אחרת שינתה או מחקה.
כש־WordCraft מסרב – החלונית מקבלת הסבר בעברית, ושום שמירה רגילה לא נשלחת אחריו.
בלי רישום של הקובץ (תשובה שאי אפשר לבדוק) – שמירה רגילה, כמו קודם."""
import http.client
import json
import socket
import sys
import threading
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'bridge'))
try:
    import windows  # noqa: F401
except (AttributeError, OSError):
    sys.modules['windows'] = types.ModuleType('windows')  # רק ב־Windows יש חלונות להזיז
import main
from channel import Channel

# התשובות של 0.22.0 (crates/engine/src/cmd/file.rs) לשמירה מותנית
REFUSED = {
    'changed': 'doc.docx was changed or removed by another program after it was opened or saved here',
    'unchecked': 'doc.docx could not be checked against the file as it was opened or saved here',
}
bad = []


def check(ok, text):
    print(('ok    ' if ok else 'FAIL  ') + text, flush=True)
    if not ok:
        bad.append(text)


class FakeWordCraft:
    """שורת JSON לכל בקשה, כמו הערוץ של WordCraft. disk: 'same', 'changed' או 'unchecked' – מה השמירה המותנית עונה.
    user_save: האם יש בו ui.save (הגרסה שבנינו); בלעדיו הוא עונה כמו 0.22.0 על פקודה שאינה מוכרת."""

    def __init__(self, user_save=False):
        self.token, self.disk, self.saves, self.user_save = 'k' * 64, 'same', [], user_save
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
            if m['method'] == 'auth':
                r = {'ok': True, 'result': {'authenticated': True}}
            elif m['method'] == 'engine.execute' and p.get('command') == 'ui.save' and self.user_save:
                self.saves.append('ui.save')
                if self.disk == 'nodoc':
                    r = {'ok': False, 'error': 'no document is open; create one (file.new) or open one (file.open) first'}
                    s.sendall((json.dumps({'id': m['id']} | r) + '\n').encode())
                    continue
                # כמו WordCraft: קובץ ששונה בחוץ פותח שאלה בחלון, ושום דבר לא נכתב עד התשובה
                r = {'ok': True, 'result': {'pending': 'saveChangedFile', 'name': 'doc.docx'} if self.disk == 'changed' else {'saved': True, 'path': '/x/doc.docx'}}
            elif m['method'] == 'engine.execute' and p.get('command') == 'file.save':
                params = p.get('params') or {}
                self.saves.append(params)
                if params.get('ifUnchanged') and self.disk in REFUSED:
                    r = {'ok': False, 'error': REFUSED[self.disk]}
                else:
                    r = {'ok': True, 'result': {'saved': True, 'path': '/x/doc.docx'}}
            else:
                # התשובה של 0.22.0 (crates/engine/src/lib.rs, CmdError::Unknown)
                r = {'ok': False, 'error': f'unknown command `{p.get("command") or m["method"]}`'}
            try:
                s.sendall((json.dumps({'id': m['id']} | r) + '\n').encode())
            except OSError:
                return

    def close(self):
        self.listener.close()


def press_save(port, key):
    """מה שהחלונית שולחת ב־Ctrl+S, ומה שהיא מקבלת: הקוד והטקסט שמוצג בהודעה."""
    c = http.client.HTTPConnection('127.0.0.1', port, timeout=10)
    c.request('POST', f'/{key}/do', body=json.dumps({'type': 'save'}), headers={'Host': f'127.0.0.1:{port}'})
    r = c.getresponse()
    out = r.status, r.read().decode('utf-8')
    c.close()
    return out


def start(wc):
    """גשר חדש מול wc, ושרת החלונית שלו."""
    bridge = main.Bridge(None)
    bridge.channel = Channel(wc.port, wc.token)
    server = main.Server(('127.0.0.1', 0), main.handler(bridge, key))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return bridge, server, server.server_address[1]


key = 'p' * 16

# ---- 0.22.0 הרשמית: אין ui.save
wc = FakeWordCraft()
bridge, server, port = start(wc)

# קובץ שאף אחד לא נגע בו: נשמר, בבקשה אחת עם הסימון
status, text = press_save(port, key)
check(status == 200, f'an unchanged file saves ({status} {text!r})')
check(wc.saves == [{'ifUnchanged': True}], f'without ui.save the pane\'s save is sent with ifUnchanged ({wc.saves})')
check(getattr(bridge, 'user_save', None) is False, 'the bridge noted that this WordCraft has no ui.save')

# תוכנה אחרת שינתה או מחקה את הקובץ: לא נכתב, והחלונית מסבירה בעברית
wc.disk, wc.saves = 'changed', []
status, text = press_save(port, key)
check(status == 409, f'a changed file is refused ({status})')
check(wc.saves == [{'ifUnchanged': True}], f'nothing else is sent after the refusal, so nothing is written ({wc.saves})')
check(text == main.KEPT, f'the pane shows the bridge\'s own message ({text!r})')
check(any('\u05d0' <= ch <= '\u05ea' for ch in text) and 'another program' not in text, 'the message is Hebrew, without the English error')
check('שמירה בשם' in text, 'the message says how to keep both versions')

# אין רישום של הקובץ להשוות אליו: שמירה רגילה, כמו לפני הבדיקה
wc.disk, wc.saves = 'unchecked', []
status, text = press_save(port, key)
check(status == 200, f'a file with nothing to check against still saves ({status} {text!r})')
check(wc.saves == [{'ifUnchanged': True}, {}], f'by a plain save after the conditional one ({wc.saves})')

# ui.save נשאל פעם אחת בלבד: שמירה נוספת הולכת ישר לשמירה המותנית
wc.disk, wc.saves = 'same', []
status, text = press_save(port, key)
check(status == 200 and wc.saves == [{'ifUnchanged': True}], f'the next save doesn\'t ask for ui.save again ({status} {wc.saves})')

server.shutdown()
bridge.channel.close()
wc.close()

# ---- הגרסה שבנינו: יש ui.save, ו־WordCraft שואל בעצמו
wc = FakeWordCraft(user_save=True)
bridge, server, port = start(wc)

status, text = press_save(port, key)
check(status == 200 and text == '', f'an unchanged file saves, with nothing to show in the pane ({status} {text!r})')
check(wc.saves == ['ui.save'], f'the pane\'s save is the user\'s Save, ui.save, and nothing else ({wc.saves})')

# תוכנה אחרת שינתה את הקובץ: WordCraft פותח את השאלה שלו; החלונית לא מוסיפה הודעה, והגשר לא שומר בעצמו
wc.disk, wc.saves = 'changed', []
status, text = press_save(port, key)
check(status == 200 and text == '', f'WordCraft asks in its own window, so the pane shows no message ({status} {text!r})')
check(wc.saves == ['ui.save'], f'no file.save follows, so nothing is written behind the question ({wc.saves})')

# שגיאה אחרת של ui.save (אין מסמך פתוח, למשל) מגיעה לחלונית כמו שהיא, ושום שמירה אחרת לא נשלחת אחריה
wc.disk, wc.saves = 'nodoc', []
status, text = press_save(port, key)
check(status == 409 and 'no document' in text, f'another ui.save error reaches the pane ({status} {text!r})')
check(wc.saves == ['ui.save'] and getattr(bridge, 'user_save', None) is True, f'and no other save is tried ({wc.saves})')

server.shutdown()
bridge.channel.close()
wc.close()
print('all good' if not bad else f'{len(bad)} failed')
sys.exit(1 if bad else 0)
