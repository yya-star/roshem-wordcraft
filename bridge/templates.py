"""תבניות העימוד של המשתמש, בתיקייה שמשותפת לתוכנות של רושם. קובץ לכל תבנית; המזהה שבתוכו קובע, ולא שם הקובץ."""
import json
import os
import re
from pathlib import Path

BIGGEST, MOST = 1 << 20, 300
ID = re.compile(r'[A-Za-z0-9_-]{1,40}')


def folder():
    return Path(os.environ.get('ROSHEM_TEMPLATES') or Path(os.environ['LOCALAPPDATA']) / 'Roshem' / 'templates')


def files():
    out, seen = [], set()
    for f in sorted(folder().glob('*.ktlayout')):
        try:
            if f.stat().st_size > BIGGEST or len(out) == MOST:
                continue
            text = f.read_text(encoding='utf-8-sig')
            id = json.loads(text).get('id')
        except (OSError, ValueError, AttributeError):
            continue  # קובץ פגום לא מפיל את האחרים
        if isinstance(id, str) and ID.fullmatch(id) and id not in seen:
            seen.add(id)
            out.append((f, id, text))
    return out


def texts():
    return [text for _, _, text in files()]


def save(id, name, text):
    data = json.loads(text)
    if not ID.fullmatch(id) or len(text.encode()) > BIGGEST or data.get('id') != id or data.get('kind') != 'ktav-layout':
        raise ValueError('התבנית אינה תקינה')
    folder().mkdir(parents=True, exist_ok=True)
    clean = re.sub(r'[\\/:*?"<>|\x00-\x1f.]+', ' ', name).strip()[:60]
    path = folder() / f'{clean}-{id}.ktlayout'
    fresh = path.with_suffix('.tmp')
    fresh.write_text(text, encoding='utf-8')
    os.replace(fresh, path)
    # שם חדש לאותה תבנית: הקובץ הקודם שלה יורד
    for f, other, _ in files():
        if other == id and f.name.lower() != path.name.lower():
            f.unlink()


def drop(id):
    for f, other, _ in files():
        if other == id:
            f.unlink()
