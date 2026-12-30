"""גרסאות קודמות: עותק של המסמך בכל פתיחה ולפני כל שחזור, ורשימת העותקים של כל מסמך.

העותקים והרשימה שלהם (index.jsonl) יושבים בתיקייה אחת. שום עותק לא נמחק כאן ושום עותק לא נדרס.
הרשימה היא שורה לכל עותק, ורק מוסיפים לה: שתי הפעלות של הגשר לא מוחקות זו לזו, ושורה פגומה לא מפילה את האחרות.
בלי הרשימה (עותקים מלפני שהייתה) המסמך מזוהה רק לפי השם, והחלונית אומרת זאת.
"""
import hashlib
import json
import os
import re
import shutil
import time
import zipfile
from pathlib import Path

INDEX = 'index.jsonl'
STAMP = '%Y-%m-%d %H-%M-%S'
LONG = 120  # שם ארוך מזה, עם התאריך, עלול לעבור את מה ש־Windows מרשה
OLE = b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1'  # מסמך עם סיסמה


def key(path):
    """אותו קובץ בכל צורת כתיבה של הנתיב: אותיות גדולות, קיצורי דרך וכוננים ממופים."""
    return os.path.normcase(os.path.realpath(path))


def digest(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        while part := f.read(1 << 20):
            h.update(part)
    return h.hexdigest()


def index(folder):
    try:
        lines = (folder / INDEX).read_text(encoding='utf-8', errors='replace').splitlines()
    except OSError:
        return []
    out = []
    for line in lines:
        try:
            m = json.loads(line)
            if all(isinstance(m[k], str) for k in ('file', 'path', 'when', 'sha256', 'reason')) and isinstance(m['size'], int):
                out.append(m)
        except (ValueError, KeyError, TypeError):
            continue  # שורה שנקטעה באמצע
    return out


def whole(path):
    """האם זה קובץ מסמך שלם. עותק שנקטע (דיסק מלא) לא יחליף מסמך פתוח."""
    try:
        with open(path, 'rb') as f:
            head = f.read(8)
        if head[:4] == b'PK\x03\x04':
            with zipfile.ZipFile(path) as z:
                return z.testzip() is None
        return head == OLE or head[:5] == b'{\\rtf'
    except (OSError, zipfile.BadZipFile, EOFError, ValueError, RuntimeError, NotImplementedError):
        return False


def intact(folder, m):
    """האם העותק נשאר כמו שנשמר."""
    try:
        return digest(folder / m['file']) == m['sha256']
    except OSError:
        return False


def copy(source, folder, stem, mark):
    """עותק של source בשם שעוד אין בתיקייה, אחרי שנקרא שוב והושווה ל־mark."""
    n = 1
    while True:
        # 'x': עותק קיים לא נדרס גם כששתי פתיחות יוצאות באותה שנייה
        to = folder / f'{stem}{f" ({n})" if n > 1 else ""}{source.suffix}'
        try:
            b = open(to, 'xb')
            break
        except FileExistsError:
            n += 1
    try:
        with b, open(source, 'rb') as a:
            shutil.copyfileobj(a, b, 1 << 20)
            b.flush()
            os.fsync(b.fileno())
        if digest(to) != mark:
            raise OSError(f'{to.name}: the copy differs from {source.name}')
    except OSError:
        # עותק שלא הושלם אינו גרסה: בלי זה הוא היה מופיע ברשימה כעותק ישן, לפי השם
        to.unlink(missing_ok=True)
        raise
    return to


def keep(folder, source, reason, of=None):
    """עותק של source, ששייך למסמך of (או ל־source עצמו). מחזיר את הרשומה שלו, אחרי שהעותק נקרא שוב והושווה.
    קובץ שזהה לעותק האחרון של אותו מסמך לא נשמר שוב – אחרת כל פתיחה הייתה מוסיפה עותק."""
    source, of = Path(source), Path(of or source)
    folder.mkdir(parents=True, exist_ok=True)
    mine = [m for m in index(folder) if m['path'] == key(of)]
    mark = digest(source)
    if mine and mine[-1]['sha256'] == mark and intact(folder, mine[-1]):
        return mine[-1]
    when = time.strftime(STAMP)
    to = copy(source, folder, f'{of.stem[:LONG]} {when}', mark)
    m = {'file': to.name, 'path': key(of), 'when': when, 'size': to.stat().st_size, 'sha256': mark, 'reason': reason}
    with open(folder / INDEX, 'ab') as f:
        # שורה חדשה גם לפני: אולי הקודמת נקטעה
        f.write(('\n' + json.dumps(m, ensure_ascii=False) + '\n').encode())
    return m


def listing(folder, path):
    """העותקים של המסמך שבנתיב הזה, מהחדש לישן. רק שמות וגדלים – בלי לפתוח אף מסמך. sure: ידוע שהעותק שלו, ולא רק באותו שם."""
    path, known, out = Path(path), {}, []
    for m in index(folder):
        known[m['file']] = m
    named = re.compile(re.escape(path.stem[:LONG]) + r' (\d{4}-\d\d-\d\d \d\d-\d\d-\d\d)(?: \((\d+)\))?' + re.escape(path.suffix), re.IGNORECASE)
    try:
        files = list(folder.iterdir())
    except OSError:
        return []
    order = {name: i for i, name in enumerate(known)}
    for f in files:
        m, old = known.get(f.name), named.fullmatch(f.name)
        if m['path'] != key(path) if m else not old:
            continue
        try:
            size = f.stat().st_size
        except OSError:
            continue
        out.append({'id': f.name, 'when': m['when'] if m else old[1], 'size': size, 'reason': m['reason'] if m else 'open', 'sure': bool(m)})
    return sorted(out, key=lambda v: (v['when'], order.get(v['id'], -1)), reverse=True)


def pick(folder, path, id):
    """עותק מהרשימה לפי השם שלו: (הקובץ, מה שידוע עליו). מה שאינו ברשימה של המסמך הזה – None, ולכן הדף לא יכול לבקש קובץ אחר."""
    found = next((v for v in listing(folder, path) if v['id'] == id), None)
    if not found:
        return None
    return folder / found['id'], next((m for m in reversed(index(folder)) if m['file'] == found['id']), None)


def when(name):
    """התאריך שבשם של עותק."""
    found = re.search(r' (\d{4}-\d\d-\d\d \d\d-\d\d-\d\d)(?: \(\d+\))?\.[^.]*$', name)
    return found and found[1]


def total(folder):
    """כמה מקום תופסים כל העותקים, של כל המסמכים."""
    try:
        return sum(f.stat().st_size for f in folder.iterdir() if f.is_file())
    except OSError:
        return 0


def show(source, folder, at, typed=()):
    """עותק של העותק, לפתיחה לצפייה: מה שישונה ויישמר שם לא נוגע בגרסה השמורה, ולא במה שכבר שונה בצפייה קודמת.
    typed: קבצים (key) שפתוחים עכשיו עם שינויים שלא נשמרו."""
    folder.mkdir(parents=True, exist_ok=True)
    stem = re.sub(r' \d{4}-\d\d-\d\d \d\d-\d\d-\d\d(?: \(\d+\))?$', '', source.stem)[:LONG]
    stem, mark = f'{stem} – גרסה מ־{at}', digest(source)
    # אותה גרסה שכבר נפתחה לצפייה ולא שונתה שם – אין צורך בעוד עותק
    for f in folder.iterdir():
        if f.name.startswith(stem) and f.suffix == source.suffix and key(f) not in typed and digest(f) == mark:
            return f
    return copy(source, folder, stem, mark)
