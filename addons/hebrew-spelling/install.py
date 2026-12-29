"""תוסף בדיקת איות בעברית ל־WordCraft: מתקין את המילון העברי (hspell, ברישיון AGPL) לתיקיית המילונים של WordCraft.

    python install.py               מתקין לתיקייה של WordCraft (ב־Windows: ‎%LOCALAPPDATA%\\WordCraft\\dictionaries)
    python install.py --uninstall   מסיר
    python install.py --target DIR  מתקין לתיקייה אחרת (למשל זו שנבחרה ב־קובץ › אפשרויות › שפה › תיקיית מילונים)
    python install.py --fetch       מוריד את המילון מהמקור הנעול, אם אין אותו ליד הסקריפט

בלי הרשאות מנהל ובלי ספריות חיצוניות. אחרי ההתקנה – לסגור את WordCraft ולפתוח מחדש.
"""
import argparse
import hashlib
import os
import sys
import tempfile
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
# המקור הנעול: המילון שנוצר מ־hspell 1.4, במאגר המילונים של LibreOffice
REPO = 'https://github.com/LibreOffice/dictionaries'
COMMIT = '79195b017e6d70151337856c59e7d13d311d6630'
RAW = f'https://raw.githubusercontent.com/LibreOffice/dictionaries/{COMMIT}/he_IL/'
SHA256 = {
    'he_IL.aff': '6caf86b3a545be5614f135d33a48baa244a59aca43f051dda6173d5d9cbc7700',
    'he_IL.dic': '5f5331f90ed775bd527f6fb7ad1ead9a1b7d8ce46ad640c2387d9d1dc91d3058',
}
MARKER = 'he_IL.hebrew-spelling.txt'
CHANGED = '2026-12-29'

# ניקוד וטעמים: WordCraft משאיר אותם בתוך המילה, והמילון כתוב בלעדיהם – לכן מתעלמים מהם (IGNORE)
POINTS = ''.join(map(chr, [*range(0x0591, 0x05BE), 0x05BF, 0x05C1, 0x05C2, 0x05C4, 0x05C5, 0x05C7, 0x034F]))
# המילון כותב ראשי תיבות וגרש בסימני ASCII; בטקסט באים גם גרשיים וגרש עבריים, ומרכאות חכמות (” ’) שהקלדה יוצרת
ICONV = [('\u05F4', '"'), ('\u201D', '"'), ('\u05F3', "'"), ('\u2019', "'")]


def say(*lines):
    print(*lines, sep='\n', flush=True)


def default_target():
    if os.name == 'nt':
        base = os.environ.get('LOCALAPPDATA') or str(Path.home() / 'AppData' / 'Local')
        return Path(base) / 'WordCraft' / 'dictionaries'
    if sys.platform == 'darwin':
        return Path.home() / 'Library' / 'Application Support' / 'WordCraft' / 'dictionaries'
    return Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local' / 'share') / 'wordcraft' / 'dictionaries'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def checked(name, data):
    """הקובץ כמו במקור, גם אם git ב־Windows הפך את סופי השורות ל־CRLF."""
    if sha(data) == SHA256[name]:
        return data
    lf = data.replace(b'\r\n', b'\n')
    if sha(lf) == SHA256[name]:
        return lf
    raise SystemExit(f'{name}: הקובץ שונה מהמקור הנעול (sha256 {sha(data)}). לא מתקין.')


def pristine(fetch):
    """שני קובצי המילון המקוריים: מהתיקייה dictionary/ שליד הסקריפט, או (עם --fetch) מהמקור הנעול."""
    out = {}
    for name in SHA256:
        local = HERE / 'dictionary' / name
        if local.is_file():
            out[name] = checked(name, local.read_bytes())
        elif fetch:
            say(f'מוריד {name} ...')
            with urllib.request.urlopen(RAW + name, timeout=120) as r:
                out[name] = checked(name, r.read())
        else:
            raise SystemExit(f'חסר {local}. אפשר להריץ עם --fetch כדי להוריד מהמקור.')
    return out


def prepared(aff, dic):
    """המילון כפי שהוא מותקן: המקור, ושלושה שינויים שמתאימים אותו לאופן ש־WordCraft מפרק מילים (רשומים בראש ה־.aff)."""
    aff_text = aff.decode('utf-8')
    dic_text = dic.decode('utf-8')
    lines = aff_text.split('\n')
    assert not any(l.startswith(('IGNORE', 'ICONV')) for l in lines), 'המקור כבר מגדיר IGNORE או ICONV'
    at = next(i for i, l in enumerate(lines) if l.startswith('SET ')) + 1
    added = [
        f'# Modified {CHANGED} by the hebrew-spelling add-on (AGPL-3.0-or-later, as the original):',
        '# IGNORE: Hebrew points and cantillation marks; ICONV: the Hebrew geresh and gershayim and the',
        '# typographic closing quotes read as the ASCII marks the word list uses; the .dic also lists each',
        "# word that ends in an apostrophe without it, since WordCraft checks a word without a final apostrophe.",
        f'IGNORE {POINTS}',
        f'ICONV {len(ICONV)}',
        *(f'ICONV {a} {b}' for a, b in ICONV),
    ]
    aff_out = '\n'.join(lines[:at] + added + lines[at:])
    # מילים שנגמרות בגרש (וכו', עמ'): WordCraft מוריד את הגרש שבסוף לפני הבדיקה, ולכן מוסיפים גם אותן בלעדיו
    rows = dic_text.split('\n')
    words = {r.split('/', 1)[0] for r in rows[1:] if r}
    extra = []
    for r in rows[1:]:
        word, _, flags = r.partition('/')
        bare = word[:-1]
        if word.endswith("'") and len(bare) > 1 and bare not in words and "'" not in bare:
            extra.append(bare + ('/' + flags if flags else ''))
            words.add(bare)
    body = [r for r in rows[1:] if r] + extra
    dic_out = f'{len(body)}\n' + '\n'.join(body) + '\n'
    return aff_out.encode('utf-8'), dic_out.encode('utf-8'), len(extra)


def write(path, data):
    """כתיבה לקובץ זמני ואז החלפה, כדי ש־WordCraft לא יקרא חצי קובץ."""
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=path.name + '.')
    with os.fdopen(fd, 'wb') as f:
        f.write(data)
    os.replace(tmp, path)


def ours(target):
    """האם he_IL שבתיקייה הותקן על ידי התוסף ולא שונה מאז."""
    marker = target / MARKER
    if not marker.is_file():
        return False
    want = dict(l.split(' ', 1)[::-1] for l in marker.read_text(encoding='utf-8').splitlines() if l.count(' ') == 1 and len(l.split(' ')[0]) == 64)
    return all((target / n).is_file() and sha((target / n).read_bytes()) == want.get(n) for n in SHA256)


def install(target, fetch, force):
    target.mkdir(parents=True, exist_ok=True)
    existing = [n for n in SHA256 if (target / n).exists()]
    if existing and not ours(target) and not force:
        raise SystemExit(f'כבר יש מילון עברי אחר ב־{target} ({", ".join(existing)}). לא דורס. להחלפה: --force')
    src = pristine(fetch)
    aff, dic, extra = prepared(src['he_IL.aff'], src['he_IL.dic'])
    write(target / 'he_IL.aff', aff)
    write(target / 'he_IL.dic', dic)
    write(target / MARKER, (
        'hebrew-spelling add-on: Hebrew Hunspell dictionary generated from Hspell 1.4, AGPL-3.0-or-later.\n'
        f'Source: {REPO} commit {COMMIT}, folder he_IL\n'
        f'Changed {CHANGED}: see the comment at the top of he_IL.aff ({extra} words added without a final apostrophe).\n'
        f'{sha(aff)} he_IL.aff\n{sha(dic)} he_IL.dic\n').encode('utf-8'))
    say(f'הותקן: {target}', 'עכשיו לסגור את WordCraft ולפתוח מחדש. טקסט בעברית ייבדק באיות.')


def uninstall(target, force):
    if not any((target / n).exists() for n in SHA256):
        say(f'אין מילון עברי ב־{target}. אין מה להסיר.')
        return
    if not ours(target) and not force:
        raise SystemExit(f'המילון העברי ב־{target} לא הותקן על ידי התוסף, או שונה מאז. לא מוחק. להסרה בכל זאת: --force')
    for n in [*SHA256, MARKER]:
        (target / n).unlink(missing_ok=True)
    say(f'הוסר מ־{target}. לסגור את WordCraft ולפתוח מחדש.')


def main(argv=None):
    p = argparse.ArgumentParser(description='Hebrew spelling for WordCraft (hspell, AGPL-3.0-or-later)')
    p.add_argument('--target', type=Path, default=None, help='the dictionaries folder (default: WordCraft\'s own)')
    p.add_argument('--uninstall', action='store_true')
    p.add_argument('--fetch', action='store_true', help='download the pinned dictionary when dictionary/ is missing')
    p.add_argument('--force', action='store_true', help='replace or remove a Hebrew dictionary the add-on did not install')
    a = p.parse_args(argv)
    target = (a.target or default_target()).expanduser()
    if a.uninstall:
        uninstall(target, a.force)
    else:
        install(target, a.fetch, a.force)


if __name__ == '__main__':
    main()
