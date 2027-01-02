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
import ktav
import templates
import versions
import windows
from channel import Channel, CommandError, execute
from edits import Changed, Edits, Refused, step
from reader import Reader
from text import size

ROOT = Path(__file__).resolve().parent.parent
# מה שהגשר כותב (פרופיל, יומן, גיבויים). בהתקנה התיקייה של התוכנה לקריאה בלבד, ולכן המתקין נותן ROSHEM_DATA
# המתקין משאיר את installed.txt ליד התוכנה: אז הכול נכתב בתיקייה של המשתמש
if os.environ.get('ROSHEM_DATA'):
    DATA = Path(os.environ['ROSHEM_DATA'])
elif (ROOT / 'installed.txt').is_file():
    DATA = Path(os.environ.get('LOCALAPPDATA') or Path.home()) / 'Roshem-WordCraft'
else:
    DATA = ROOT
DATA.mkdir(parents=True, exist_ok=True)
# הגרסה עם הממשק העברי, אם נבנתה. WORDCRAFT_TRY=original – הגרסה הרשמית
HEBREW = ROOT / 'app-hebrew/wordcraft.exe'
if os.environ.get('WORDCRAFT_TRY') == 'original' or not HEBREW.is_file():
    # בלי תיקיית app (בדיקה בלי חלון) אין מה להפעיל, אבל את הגשר עצמו אפשר לטעון
    APP, PROFILE = next((ROOT / 'app').glob('*/wordcraft.exe'), None), DATA / 'profile'
else:
    APP, PROFILE = HEBREW, DATA / 'profile-hebrew'
    if not (PROFILE / 'config.toml').is_file():
        PROFILE.mkdir(exist_ok=True)
        (PROFILE / 'config.toml').write_text('schema_version = 1\nlanguage = "he"\n', encoding='utf-8')
INSIDE = APP == HEBREW  # החלונית קיימת רק בגרסה שבנינו
TYPES = {'.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
         '.gif': 'image/gif', '.webp': 'image/webp', '.bmp': 'image/bmp', '.svg': 'image/svg+xml'}
TICK = 0.12  # שניות בין שאלות
WAIT = 2.0  # הכי הרבה שמחכים להודעה על שינוי, כדי לראות מדי פעם שהתוכנה עוד פתוחה
GAP = 0.04  # אחרי שינוי – הפסקה קטנה, כדי ששינויים צפופים בהקלדה ייקראו יחד
CALM = 0.25  # שינוי שאינו הקלדה בפסקה אחת נקרא אחרי שקט כזה
PICTURE_TRIES = 12  # כמה פעמים לחכות שהמסמך ייקרא שוב, כשפריט זז בזמן שציירו אותו
CHECK = 1.2  # אחרי הפסקה כזאת בכתיבה כל המסמך נקרא שוב, למקרה שמשהו לא נתפס
LONGEST = 900_000  # שורה ארוכה ממיליון תווים נדחית בערוץ
PLACES = 20_000  # תוצאות חיפוש של פסקה אחת בבקשה אחת, כדי שגם פסקה ענקית תיכנס בשורה כזאת
# התשובות של file.save עם ifUnchanged (גם ב־0.22.0 הרשמית): הקובץ שונה בחוץ, או שאין רישום שלו להשוות אליו
OTHERS = 'was changed or removed by another program'
UNCHECKED = 'could not be checked against the file'
# כך עונה גרסה שאין בה ui.save (0.22.0 הרשמית): הפקודה לא מוכרת
USER_SAVE = 'unknown command `ui.save`'
MARKS = 'unknown command `view.markFound`'  # כנ"ל: בגרסה בלי הפקודה התוצאות מסומנות רק בעימוד
NOT_RUN = 'timeout: not run'  # כך WordCraft עונה כשהחלון לא צייר בזמן: ממוזער, מכוסה, או מחשב עמוס
LATE = 'timeout:'  # וכך גם כשהתחיל בפקודה ולא סיים בזמן: אולי היא עוד תיעשה
AWAY = 'רושםקראפט לא ענה בזמן, ולכן הפעולה לא הושלמה, והמסמך לא השתנה. אם החלון שלו ממוזער או מכוסה, החזירו אותו למסך ונסו שוב.'
UNSURE = 'רושםקראפט לא ענה עד הסוף, ולא ידוע אם השחזור נעשה. בדקו במסמך; Ctrl+Z מבטל אותו.'
KEPT = 'המסמך לא נשמר: תוכנה אחרת שינתה או מחקה את הקובץ מאז שנפתח או נשמר כאן, ולכן לא נכתב עליו דבר. ' \
       'השינויים שלכם עדיין פתוחים. כדי לשמור את שתי הגרסאות, השתמשו ב"שמירה בשם" בחלון רושםקראפט.'
# פעולה אחת שמחליפה את כל המסמך ומחזירה גם את הגדרות העימוד שלו. כך היא רשומה בהיסטוריית הביטול (באנגלית, בכל שפה)
RESTORED = 'Restore Version'
NOT_KEPT = 'לא נשמר עותק של המסמך מלפני הפתיחה, ולכן המצב הזה לא יופיע ב"גרסאות קודמות". אולי הדיסק מלא, או שאין גישה לקובץ.'
# סוגי קבצים שעותק של המסמך הפתוח נשמר בהם בלי לאבד דבר; כל השאר נשמר כ־docx. קובצי odt ו־rtf אינם כאן:
# הגדרות העימוד לא נשמרות בהם, וב־rtf גם לא מערכות ההערות
KEEPS = {'.docx', '.docm', '.dotx', '.dotm'}
# ובאלה רואים אם העותק נקטע באמצע
CHECKED = KEEPS | {'.odt', '.rtf'}
KTAV = 'קובץ ה־\u200e.ktav (מסמך של "רושם") לא נפתח, ולא השתנה.\n\n{}\n\nאפשר לנסות לפתוח אותו ב"רושם", לייצא משם ל־Word, ולפתוח כאן את קובץ ה־Word.'
KTAV_LATE = 'רושםקראפט לא ענה עד הסוף, ולא ידוע אם המסמך של "רושם" נפתח. בדקו בחלון שלו; אם לא – נסו שוב. קובץ ה־\u200e.ktav עצמו לא השתנה.'
FROM_KTAV = 'המסמך של "רושם" נפתח כאן כמסמך חדש, והקובץ המקורי לא השתנה. כדי לשמור את החדש – "שמירה בשם".'
log = logging.getLogger('bridge')


class Kept(Exception):
    """שמירה שלא נכתבה, כדי לא למחוק שינוי של תוכנה אחרת. הטקסט מוצג בחלונית כמו שהוא."""


class Bridge:
    def __init__(self, doc):
        self.doc, self.title, self.document = doc, '', None
        self.token, self.reader, self.lock = secrets.token_hex(32), Reader(), threading.RLock()
        self.reader.drawn = INSIDE  # רק בגרסה שבנינו יש object.png
        self.pages = []  # התורים של חלונות העימוד הפתוחים
        self.caret = None  # מה שנשלח לאחרונה על מקום הסמן
        self.layout = None  # הגדרות העימוד של המסמך הפתוח
        self.fonts = None
        self.copy = Path(tempfile.mkdtemp(prefix='roshem-wc-')) / 'doc.json'
        self.times = []
        # תמונות של צורות מבוקשות בערוץ משלהן, אחת בכל פעם: ציור במסמך ארוך יכול להימשך, והקלדה לא מחכה לו
        self.artist, self.drawing = None, threading.Lock()
        self.user_save = None  # האם יש ב־WordCraft ui.save; None – עוד לא ידוע
        self.edition = 0  # מספר השליחה האחרונה של המסמך: תוצאות של חיפוש בטקסט קודם אינן מסומנות
        self.found, self.marked, self.can_mark = [], [], True  # תוצאות החיפוש שהחלונית ביקשה לסמן, ומה שנשלח בשבילן ל־WordCraft
        self.found_in = 0  # ובאיזו שליחה היא חיפשה אותן
        self.can_restore = None  # האם יש בו file.restoreVersion; None – עוד לא ידוע
        self.restores = 0  # כמה שחזורי גרסה יש בהיסטוריית הביטול, בקריאה האחרונה
        self.kept = set()  # המסמכים (לפי המזהה, שמתחלף בכל פתיחה) שכבר נשמר עותק שלהם
        self.notes = []  # הודעות מלפני שהחלונית נפתחה

    # ---- WordCraft
    def open(self, url=None):
        with socket.socket() as s:
            s.bind(('127.0.0.1', 0))
            port = s.getsockname()[1]
        env = dict(os.environ, WORDCRAFT_CONTROL_TOKEN=self.token, WORDCRAFT_PROFILE_DIR=str(PROFILE))
        if url:
            env.update(ROSHEM_PANE_URL=url, ROSHEM_PANE_DATA=str(DATA / 'pane-data'))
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

    def adopt(self, data, title, lost):
        """מסמך של "רושם" שהומר נפתח כמסמך חדש, בלי קובץ: שמירה שואלת לאן, ולא יכולה להגיע לקובץ המקורי."""
        file = self.copy.with_name('ktav.docx')
        try:
            file.write_bytes(data)
            end = time.monotonic() + 60
            while True:
                try:
                    self.channel.run('file.newFromTemplate', path=str(file), replaceBlank=True)
                    break
                except CommandError as e:
                    # החלון עוד נפתח. רק תשובה שהפקודה לא התחילה מרשה לנסות שוב: אחרת היו נפתחים שניים
                    if NOT_RUN not in str(e) or time.monotonic() > end:
                        raise
                    time.sleep(0.3)
        except (CommandError, OSError) as e:
            log.exception('a .ktav document')
            late = isinstance(e, OSError) or (LATE in str(e) and NOT_RUN not in str(e))
            return windows.say('רושםקראפט', KTAV_LATE if late else KTAV.format(f'({e})'))
        finally:
            file.unlink(missing_ok=True)
        try:
            # בלי זה הנתיב של הקובץ הזמני היה נשמר במסמך של המשתמש, כתבנית שלו
            self.channel.run('tools.detachTemplate')
        except (CommandError, OSError):
            log.exception('detaching the temporary file')  # המסמך כבר פתוח ושלם
        log.info('from .ktav: %s; not kept: %s', title, lost)
        if lost:
            self.warn(FROM_KTAV + ' לא הכול עבר: ' + ', '.join(f'{what} ({n})' if n > 1 else what for what, n in lost) + '.')

    def read_all(self):
        """המסמך, וכמה שחזורי גרסה יש בהיסטוריה שלו – באותו ציור, כדי ששום פעולה לא תיכנס ביניהם."""
        saved, undo = self.channel.many([execute('file.save', path=str(self.copy), copy=True), execute('edit.undoHistory')], quiet=True)
        if isinstance(saved, CommandError):
            raise saved
        restores = 0 if isinstance(undo, CommandError) else undo['undo'].count(RESTORED)
        return json.loads(self.copy.read_text(encoding='utf-8')), restores

    def notice(self):
        """ערוץ שני, שרק מחכים בו להודעה על שינוי. בגרסה בלי document.waitChange (0.22.0 הרשמית) – None, ושואלים כל TICK."""
        while self.app.poll() is None:
            try:
                r = self.channel.many([('document.revision', {})], quiet=True)[0]
                if isinstance(r, CommandError) and NOT_RUN in str(r):
                    continue  # מחשב עמוס: החלון עוד לא צייר, וזה לא אומר שאין בו הודעות
                if not isinstance(r, dict) or 'revision' not in r:
                    return None
                return Channel(self.port, self.token)
            except OSError:
                self.again()
        return None

    def again(self):
        """חיבור חדש אחרי שתיקה ארוכה או ניתוק. False – WordCraft נסגר."""
        while self.app.poll() is None:
            try:
                self.channel.close()
                self.channel = Channel(self.port, self.token)
                log.info('connected again')
                return True
            except OSError:
                time.sleep(0.2)
        return False

    def watch(self):
        """שואל את WordCraft מה השתנה, עד שהוא נסגר. אם יש בו הודעה על שינוי – שואל רק אחריה."""
        last, spot, due, check, look = None, None, 0, 0, 0
        notice, seen = self.notice(), None
        log.info('change notice: %s', 'yes' if notice else 'no, asking every %.2f s' % TICK)
        while self.app.poll() is None:
            if notice is None:
                time.sleep(TICK)
            else:
                # מחכים לשינוי, אבל לא אחרי מועד שכבר נקבע (קריאה אחרי שקט, בדיקה)
                time.sleep(GAP)
                left = min([WAIT] + [t - time.monotonic() for t in (due, check) if t])
                try:
                    # בפעם הראשונה רק לוקחים את המספר, וקוראים את המסמך מיד
                    r = notice.change(seen, left) if seen is not None else notice.many([('document.revision', {})])[0]
                except CommandError:
                    r = None  # חלון שלא מצייר לא עונה; שואלים כרגיל, ושם זה נתפס
                except OSError as e:
                    log.info('notice: %s', e)
                    notice.close()
                    notice, seen, look = self.notice(), None, 0
                    continue
                if r is not None:
                    if r['document'] != self.document:
                        look = 0  # מסמך אחר: קוראים את שמו
                    elif seen is not None and not r['changed'] and left >= WAIT:
                        seen = r['revision']
                        continue  # שום דבר לא השתנה ואין מועד שהגיע
                    seen = r['revision']
            now = time.monotonic()
            try:
                if now > look:
                    look = now + 1 if notice is None else float('inf')
                    ui = self.channel.many([('ui.inspect', {})])[0]
                    if ui.get('document') != self.document:
                        self.document, last, spot = ui.get('document'), None, None
                        doc = next((d for d in ui.get('documents', []) if d['id'] == self.document), {})
                        self.title = doc.get('title', '')
                        self.opened(self.document, doc.get('path'))
                        with self.lock:
                            self.reader.reset()
                            self.layout = self.caret = None
                            self.found, self.marked = [], []  # היו של המסמך הקודם, ו־WordCraft לא מראה אותם באחר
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
                if NOT_RUN in str(e):
                    continue  # חלון ממוזער או מכוסה לא מצייר ולא עונה. אין בו גם מה להראות
                log.exception('watch')
                self.tell({'type': 'error', 'text': f'קריאת המסמך נכשלה: {e}'})
                due = time.monotonic() + 2
            except OSError:
                if not self.again():
                    break
                look = 0
        if notice:
            notice.close()
        self.tell({'type': 'closed'})
        self.tell(None)
        time.sleep(1)  # שההודעה תגיע לחלון העימוד לפני שהגשר יוצא

    def picture(self, key):
        """הפריט כתמונה מ־WordCraft (object.png). None – המסמך השתנה והמפתח כבר לא בו; {} – אי אפשר לצייר אותו.

        lock נתפס רק כדי למצוא את המקום, ולא בזמן הציור. לכן נשאלת אחריו גם הפסקה: אם היא כבר אחרת, במקום הזה יכול היה
        לעמוד פריט אחר, והתמונה לא נמסרת. מחכים שהמסמך ייקרא שוב ומנסים במקום החדש."""
        with self.drawing:
            for _ in range(PICTURE_TRIES):
                with self.lock:
                    at = self.reader.drawing(key)
                    para = at and dict(self.reader.stored(at['story'], at['path']))
                if not at:
                    return None
                try:
                    if self.artist is None:
                        self.artist = Channel(self.port, self.token)
                    got, now = self.artist.many([execute('object.png', at=at, scale=2), execute('document.paragraph', story=at['story'], path=at['path'])], quiet=True)
                except OSError as e:
                    # ניתוק, או WordCraft שלא ענה: חיבור חדש בפעם הבאה
                    log.info('object.png: %s', e)
                    if self.artist:
                        self.artist.close()
                    self.artist = None
                    now = got = None
                if not isinstance(now, (CommandError, type(None))) and self.reader.same(para, now['paragraph']):
                    if not isinstance(got, CommandError):
                        return got
                    if NOT_RUN not in str(got):
                        log.info('object.png: %s', got)
                        return {}
                time.sleep(CALM)
        return {}

    def refresh(self, started=None):
        """קורא את כל המסמך ושולח את מה שהשתנה."""
        started = started or time.monotonic()
        doc, restores = self.read_all()
        data = self.reader.whole(doc)
        kept = self.reader.settings()
        # שחזור של גרסה, וגם ביטול שלו, מביאים מסמך אחר עם הגדרות משלו: הן שלו, ולא נדרסות
        other, self.restores = restores != self.restores, restores
        if self.layout is None or (other and kept != self.layout):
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
            self.edition += 1
            self.tell({'type': 'document', 'data': data, 'edition': self.edition, 'title': self.title, 'at': time.time() - (time.monotonic() - started)})
        elif self.found and self.found_in == self.edition and self.reader.found_in(self.found) != self.marked:
            # השתנה משהו שהחלונית לא רואה (סימנייה, למשל), ולכן היא לא תחפש שוב; המקומות בבתים זזו
            self.mark(self.found)

    def mark(self, hits):
        """תוצאות החיפוש מסומנות בדפי הכתיבה. סימון על המסך בלבד: כישלון שלו נרשם ביומן ולא מפריע לחיפוש."""
        if self.reader.doc is None or not self.can_mark:
            return
        self.found, self.marked, self.found_in = hits, self.reader.found_in(hits), self.edition
        asks, part, long = [], [], 0
        for p in self.marked:
            for i in range(0, len(p['at']), PLACES):
                piece = p | {'at': p['at'][i:i + PLACES]}
                n = len(json.dumps(piece, ensure_ascii=False))
                if part and long + n > LONGEST:
                    asks, part, long = asks + [part], [], 0
                part.append(piece)
                long += n
        asks.append(part)  # גם רשימה ריקה: היא מוחקת את הסימון
        try:
            # doc: מסמך אחר שנפתח בינתיים לא יקבל סימנים של זה
            self.channel.many([('engine.execute', {'doc': self.document, 'command': 'view.markFound', 'params': {'paras': part, 'add': i > 0}})
                               for i, part in enumerate(asks)])
        except (CommandError, OSError) as e:
            self.can_mark = MARKS not in str(e)
            if not self.can_mark:
                self.found, self.marked = [], []  # ואין מה לחשב שוב בכל קריאה
            log.info('mark: %s', e)

    def unmark(self):
        if self.found:
            self.mark([])

    def tell(self, message):
        for q in list(self.pages):
            q.put(message)

    def warn(self, text):
        """הודעה למשתמש. כשהחלונית עוד לא נפתחה היא מחכה לה."""
        with self.lock:
            if self.pages:
                self.tell({'type': 'error', 'text': text})
            else:
                self.notes.append(text)

    def join(self):
        q = queue.Queue()
        if self.fonts is None:
            self.fonts = fonts.shown(ROOT / 'pane/pane/fonts.css')
        with self.lock:
            self.unmark()  # דף שנטען מחדש מתחיל כשהחיפוש סגור
            q.put({'type': 'fonts', 'list': self.fonts})
            q.put({'type': 'templates', 'list': templates.texts()})
            for text in self.notes:
                q.put({'type': 'error', 'text': text})
            self.notes = []
            if self.reader.doc:
                q.put(self.look())
                q.put({'type': 'document', 'data': self.reader.everything(), 'edition': self.edition, 'title': self.title, 'at': time.time()})
                if self.caret:
                    q.put(self.caret)
            self.pages.append(q)
        return q

    def place(self, anchor, head=None):
        at, to = self.reader.place(anchor), self.reader.place(head or anchor)
        if at and to:
            self.channel.run('select.range', anchor=at, focus=to)

    def place_late(self, anchor, head, was):
        """לחיצה שחיכתה לסוף של שינוי: was – הטקסט שהחלונית הראתה כשלחצו, לפי מזהה."""
        self.refresh()
        ends = [self.reader.since(p, was[p['id']]) if p['id'] in was else None for p in (anchor, head or anchor)]
        if all(ends):
            self.place(*ends)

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
                    self.tell({'type': 'document', 'data': self.reader.everything(), 'edition': self.edition, 'title': self.title, 'at': time.time(), 'again': True})
                return
            if kind == 'settings':
                if m['text'] != self.layout:
                    self.layout = m['text']
                    self.keep(m['text'], bool(m.get('quiet')))
                return
            if kind == 'found':
                if m['hits'] and m['edition'] != self.edition:
                    return  # חיפוש בטקסט שכבר השתנה (החלפה): מסמך חדש בדרך לחלונית, והיא תחפש בו שוב
                return self.mark(m['hits'])
            if kind in ('template-save', 'template-drop'):
                templates.save(m['id'], m['name'], m['text']) if kind == 'template-save' else templates.drop(m['id'])
                return
            if kind == 'templates':
                return self.tell({'type': 'templates', 'list': templates.texts()})
            if kind == 'share':
                return self.share(m['name'], m['text'])
            if kind == 'save':
                return self.save()
            if kind in ('versions', 'version-view', 'version-restore'):
                return self.version_do(kind, m)
            if kind == 'hide':
                return run('ui.roshemPane', value=False)
            if kind == 'place':
                if 'was' in m:
                    self.place_late(m['anchor'], m.get('head'), m['was'])
                else:
                    self.place(m['anchor'], m.get('head'))
            elif kind == 'insert':
                run('text.insert', text=m['text'], raw=True)
            elif kind == 'change':
                self.edit(lambda e: e.change(m['edits']), m['edits'])
            elif kind == 'split':
                self.edit(lambda e: e.split(m['jobs']))
            elif kind == 'move-note':
                self.edit(lambda e: e.move_note(m['note'], m['to']))
            elif kind == 'resize-image':
                self.edit(lambda e: e.resize_image(m['at'], m['by']))
            elif kind == 'resize-columns':
                self.edit(lambda e: e.resize_columns(m['at'], m['by']))
            elif kind == 'header':
                # לחיצה כפולה על הכותרת או על מספר העמוד בעמוד המעומד: עריכת הכותרת ב־WordCraft, כמו לחיצה כפולה שם
                run('insert.editHeader' if m.get('top') else 'insert.editFooter')
            elif kind == 'polish':
                self.edit(lambda e: e.polish(m['items']))
            elif kind == 'term-add':
                self.edit(lambda e: e.add_terms(m['places'], m['term']))
            elif kind == 'term-drop':
                self.edit(lambda e: e.drop_term(m['term']))
            else:
                raise ValueError(kind)

    def save(self):
        """Ctrl+S בחלונית. לא כותבת מעל קובץ שתוכנה אחרת שינתה או מחקה מאז שנפתח או נשמר כאן – הייתה מוחקת את השינוי שלה בשקט."""
        if self.user_save is not False:
            try:
                # השמירה של המשתמש עצמו (ui.save, בגרסה שבנינו): WordCraft שואל בחלון שלו – החלפה, שמירה בשם או ביטול –
                # כמו ב־Ctrl+S בעמוד, ובמסמך חדש פותח "שמירה בשם". התשובה pending: השאלה פתוחה, ואין מה להודיע בחלונית
                r = self.channel.run('ui.save')
                self.user_save = True
                return r
            except CommandError as e:
                if USER_SAVE not in str(e):
                    raise
                self.user_save = False  # 0.22.0 הרשמית: אין ui.save. שואלים פעם אחת, ומכאן השמירה המותנית כמו קודם
        try:
            return self.channel.run('file.save', ifUnchanged=True)
        except CommandError as e:
            if OTHERS in str(e):
                raise Kept(KEPT) from e
            if UNCHECKED not in str(e):
                raise
        # אין רישום של הקובץ כמו שנקרא (מסמך שנפתח מבתים, קובץ שחסר ברגע הקריאה): שמירה רגילה, כמו השמירה של WordCraft עצמו
        return self.channel.run('file.save')

    # ---- גרסאות קודמות
    def version_do(self, kind, m):
        try:
            if kind == 'versions':
                return self.list_versions()
            return (self.view_version if kind == 'version-view' else self.restore_version)(m['id'], m['document'])
        except CommandError as e:
            if LATE in str(e):  # כל שלב יכול לקבל את זה, גם השאלה הראשונה איזה מסמך פתוח
                raise Refused(AWAY) from e
            raise

    def keep_version(self, path, *more):
        return versions.keep(DATA / 'backups', path, *more)

    def opened(self, document, path):
        """מסמך שנפתח בתוך WordCraft (קובץ > פתיחה): גם שלו נשמר עותק, כמו של מסמך שהגשר פותח. פעם אחת לכל פתיחה, ולא בכל מעבר אליו."""
        if not path or document in self.kept or any(Path(path).is_relative_to(DATA / d) for d in ('backups', 'versions-view')):
            return
        self.kept.add(document)
        try:
            self.keep_version(path, 'open')
        except OSError as e:
            log.warning('backup: %s', e)
            self.warn(NOT_KEPT)

    def active(self):
        """המסמך שבחלון עכשיו: המזהה והנתיב (None – עוד לא נשמר). נשאל מחדש, כי המשתמש אולי עבר מסמך."""
        ui = self.channel.many([('ui.inspect', {})])[0]
        doc = next((d for d in ui.get('documents', []) if d['id'] == ui.get('document')), {})
        return ui.get('document'), doc.get('path')

    def restorable(self):
        """האם יש פקודת שחזור. ב־0.22.0 הרשמית אין, ואז אפשר רק לפתוח גרסה לצפייה."""
        if self.can_restore is None:
            try:
                self.channel.run('file.restoreVersion')  # בלי נתיב: לא עושה דבר, רק עונה אם היא מוכרת
            except CommandError as e:
                if NOT_RUN in str(e):
                    return True  # עוד לא ידוע; השחזור עצמו יגיד
                self.can_restore = 'unknown command' not in str(e)
        return self.can_restore

    def list_versions(self):
        document, path = self.active()
        folder = DATA / 'backups'
        self.tell({'type': 'versions', 'document': document, 'saved': bool(path), 'restore': self.restorable(),
                   'list': versions.listing(folder, path) if path else [], 'folder': str(folder), 'total': versions.total(folder)})

    @staticmethod
    def of(document, command, **params):
        """פקודה על המסמך הזה דווקא, גם אם המשתמש עבר בינתיים לאחר."""
        method, p = execute(command, **params)
        return method, p | {'doc': document}

    def version(self, id, document):
        """העותק שנבחר ברשימה, רק אם המסמך שהרשימה הייתה שלו הוא עדיין זה שבחלון."""
        now, path = self.active()
        if now != document or not path:
            raise Refused('בינתיים עברתם למסמך אחר, ולכן לא נעשה דבר. פתחו שוב את רשימת הגרסאות.')
        found = versions.pick(DATA / 'backups', path, id)
        if not found:
            raise Refused('הגרסה הזאת כבר לא נמצאת ברשימה של המסמך.')
        return path, *found

    def view_version(self, id, document):
        _, file, _ = self.version(id, document)
        when = versions.when(file.name) or ''
        # גרסה שעדיין פתוחה לצפייה ושכתבו בה בלי לשמור: הקובץ שלה לא השתנה, אבל בחלון זה כבר לא הטקסט של הגרסה
        docs = self.channel.many([('ui.inspect', {})])[0].get('documents', [])
        typed = {versions.key(d['path']) for d in docs if d.get('dirty') and d.get('path')}
        try:
            shown = versions.show(file, DATA / 'versions-view', when, typed)
        except OSError as e:
            log.exception('a version to view')
            raise Refused('לא הצלחנו להכין עותק של הגרסה לצפייה. בדקו שיש מקום פנוי בדיסק ונסו שוב.') from e
        try:
            try:
                # הפתיחה של המשתמש עצמו (ui.open, בגרסה שבנינו): על קובץ עם סיסמה WordCraft שואל בחלון שלו
                self.channel.run('ui.open', path=str(shown))
            except CommandError as e:
                if 'unknown command' not in str(e):
                    raise
                self.channel.run('file.open', path=str(shown))  # 0.22.0 הרשמית: אין ui.open, וקובץ עם סיסמה חוזר כשגיאה
        except CommandError as e:
            if LATE in str(e):
                raise
            log.exception('opening a version')
            if 'password' in str(e):
                raise Refused(f'הגרסה הזאת שמורה עם סיסמה, ואי אפשר לפתוח אותה מכאן. אפשר לפתוח אותה ברושםקראפט ("קובץ", "פתיחה"): {shown}') from e
            raise Refused(f'הגרסה לא נפתחה, והמסמך לא השתנה: {e}') from e

    def restore_version(self, id, document):
        """הגרסה מחליפה את המסמך הפתוח כפעולה אחת, ש־Ctrl+Z מבטל. הקובץ עצמו לא משתנה עד השמירה.
        שום דבר לא מוחלף לפני שיש עותק שלם של המצב הנוכחי, גם של מה שעוד לא נשמר."""
        path, file, known = self.version(id, document)
        folder = DATA / 'backups'
        # עותק ישן שאינו רשום אין למה להשוות, אבל רואים אם הוא נקטע באמצע
        if not (versions.intact(folder, known) if known else file.suffix.lower() not in CHECKED or versions.whole(file)):
            raise Refused('העותק של הגרסה הזאת נפגם או השתנה מאז שנשמר, ולכן היא לא שוחזרה. המסמך לא השתנה. אפשר לפתוח אותה לצפייה.')
        if not self.restorable():
            raise Refused('בגרסה הזאת של רושםקראפט אין שחזור במקום. אפשר לפתוח את הגרסה לצפייה, ולשמור אותה בשם.')
        suffix = Path(path).suffix.lower()
        now = self.copy.with_name('now' + (suffix if suffix in KEEPS else '.docx'))
        try:
            now.unlink(missing_ok=True)
            if Path(path).is_file():
                self.keep_version(path, 'before-restore')  # הקובץ כמו שהוא בדיסק, אם הוא שונה מהעותק האחרון
            _, copied = self.channel.many([self.of(document, 'file.save', path=str(now), copy=True), ('document.revision', {})])
            if not versions.whole(now):
                raise OSError('the copy of the open document is not whole')
            self.keep_version(now, 'before-restore', path)
        except (CommandError, OSError) as e:
            log.exception('before a restore')
            if LATE in str(e):
                raise Refused(AWAY) from e  # החלון לא ענה; זה לא הדיסק
            raise Refused('לא הצלחנו לשמור עותק של המצב הנוכחי, ולכן שום דבר לא שוחזר והמסמך לא השתנה. '
                          'בדקו שיש מקום פנוי בדיסק ונסו שוב.') from e
        finally:
            now.unlink(missing_ok=True)
        try:
            # ספר גדול נשמר כמה שניות, והחלון פתוח: מה שהוקלד בינתיים עוד לא בעותק
            ready = self.channel.many([('document.revision', {})])[0]
            if (ready['document'], ready['edits']) != (document, copied['edits']):
                raise Refused('המסמך השתנה בזמן שנשמר העותק של המצב הנוכחי, ולכן שום דבר לא שוחזר. נסו שוב, בלי לכתוב במסמך בינתיים.')
            self.channel.many([self.of(document, 'file.restoreVersion', path=str(file))])
        except CommandError as e:
            log.exception('restore')
            if 'stop protection' in str(e):
                raise Refused('המסמך מוגן מפני שינויים. בטלו קודם את ההגנה בלשונית "סקירה", ואז שחזרו.') from e
            if 'password' in str(e):
                raise Refused('הגרסה הזאת שמורה עם סיסמה שאינה של המסמך הפתוח, ולכן אי אפשר לשחזר אותה כאן. '
                              'אפשר לפתוח אותה לצפייה: רושםקראפט יבקש את הסיסמה. המסמך לא השתנה.') from e
            if LATE in str(e):
                raise Refused(AWAY if NOT_RUN in str(e) else UNSURE) from e
            raise Refused(f'הגרסה לא שוחזרה, והמסמך לא השתנה: {e}') from e
        except OSError as e:
            log.exception('restore')
            raise Refused('הקשר עם רושםקראפט נותק באמצע השחזור, ולא ידוע אם הוא נעשה. בדקו במסמך; Ctrl+Z מבטל אותו.') from e
        # מכאן השחזור כבר נעשה: קריאה שנכשלת לא הופכת אותו לכישלון, ו־watch יקרא שוב
        self.reader.reset()
        self.layout = self.caret = None
        try:
            self.refresh()
        except (CommandError, OSError, KeyError, ValueError):
            log.exception('reading after a restore')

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
    # ברירת המחדל היא 5 ממתינים. החלונית טוענת מעל מאה קבצים יחד, Windows דוחה את השאר, וקובץ אחד שחסר משאיר אותה ריקה
    request_queue_size = socket.SOMAXCONN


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
            if name.startswith('object/'):
                return self.drawing(name[7:])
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

        def drawing(self, key):
            """צורה, תרשים או תמונה שהחלונית לא מציירת: WordCraft מצייר אותם כ־PNG (object.png)."""
            got = bridge.picture(key)
            if got is None:
                return self.send_error(410)  # כבר לא במסמך: אין מה לסמן במקומו
            if not got.get('png'):
                return self.send_error(404)
            # המקום בעמוד של WordCraft, בנקודות – לתמונה צפה בכותרת (shell-src/pane-heads.js)
            place = {k: got[k] for k in ('x', 'y', 'width', 'height', 'pageWidth', 'pageHeight', 'page') if got.get(k) is not None}
            self.give(base64.b64decode(got['png']), 'image/png', {'X-Place': json.dumps(place)})

        def give(self, body, kind, more=None):
            self.send_response(200)
            self.send_header('Content-Type', kind)
            for k, v in (more or {}).items():
                self.send_header(k, v)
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
                with bridge.lock:
                    bridge.pages.remove(q)
                    if not bridge.pages:
                        bridge.unmark()

        def do_POST(self):
            if self.mine() != 'do':
                return
            why = ''
            try:
                bridge.do(json.loads(self.rfile.read(int(self.headers['Content-Length']))))
            except Changed:
                why = 'המסמך השתנה בינתיים. נסו שוב'
            except (Kept, Refused) as e:
                why = str(e)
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
    return subprocess.Popen([str(edge), f'--app={url}', f'--user-data-dir={DATA / "pane-profile"}', '--no-first-run', '--no-default-browser-check',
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


def of_roshem(path):
    """מסמך של "רושם". נקודות ורווחים בסוף השם – Windows מתעלם מהם ופותח את אותו קובץ."""
    return str(path).rstrip(' .').lower().endswith('.ktav')


def main():
    logging.basicConfig(filename=DATA / 'bridge.log', level=logging.INFO, encoding='utf-8', format='%(asctime)s %(message)s')
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    doc = Path(args[0]).resolve() if args else None
    made = None
    if doc and (of_roshem(args[0]) or of_roshem(doc)):
        # הקובץ עצמו לא מגיע ל־WordCraft: הוא היה מציג את התוכן שלו כטקסט גולמי, ושמירה הייתה מיועדת אליו
        try:
            made = ktav.convert(doc)
        except (ktav.Unreadable, OSError) as e:
            log.warning('a .ktav document was not opened: %r', e)
            return windows.say('רושםקראפט', KTAV.format(e if isinstance(e, ktav.Unreadable) else 'אי אפשר לקרוא את הקובץ. בדקו שהוא קיים ושיש אליו גישה.'))
        doc = None
    if doc and DATA != ROOT and doc.is_relative_to(ROOT):
        # מסמך דוגמה מתיקיית ההתקנה: עובדים על עותק, כי שם אי אפשר לשמור
        mine = DATA / 'samples' / doc.name
        if not mine.is_file():
            mine.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(doc, mine)
        doc = mine
    bridge = Bridge(doc)
    if doc:
        try:
            bridge.keep_version(doc, 'open')
        except OSError as e:
            # קובץ חסר או דיסק מלא: בלי העותק המסמך עדיין נפתח, וזה נאמר בחלונית. קודם זו הייתה נפילה בלי שום הודעה
            log.warning('backup: %s', e)
            bridge.warn(NOT_KEPT)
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
    if made:
        bridge.adopt(*made)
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
