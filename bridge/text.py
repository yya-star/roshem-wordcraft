"""הטקסט של פסקה כפי שהעימוד סופר אותו.

ב־WordCraft מקום בפסקה הוא מספר בתים של UTF-8, וכל עצם (ציון, סימנייה, שדה) תופס בה תו אחד. בעימוד המקום הוא
מספר תווים של JavaScript: תמונה, ציון ומעבר שורה הם תו אחד, ומה שלא מוצג לא נספר.
"""
import re

MARK = '\ufffc'
BREAKS = {'\n': 'br', '\f': 'page', '\x0e': 'col'}
QUIET = ('bookmarkStart', 'bookmarkEnd', 'commentStart', 'commentEnd', 'controlStart', 'controlEnd', 'fieldEnd', 'moveStart', 'moveEnd')
XE = re.compile(r'^\s*XE\s+"((?:[^"\\]|\\.)*)"(.*)$', re.I | re.S)


def size(text):
    """אורך כמו ב־JavaScript: תו שמחוץ לטווח הבסיסי הוא שניים."""
    return len(text) + sum(ch > '\uffff' for ch in text)


def term_of(code):
    """XE "ערך:ערך משנה" \\t "ראה …" ← ערך למפתח."""
    m = XE.match(code)
    if not m:
        return None
    plain = lambda t: re.sub(r'\\(.)', r'\1', t).strip()
    term, *sub = re.findall(r'(?:[^:\\]|\\.)+', m[1]) or ['']
    see = re.search(r'\\t\s+"((?:[^"\\]|\\.)*)"', m[2], re.I)
    return {'term': plain(term), 'sub': plain(':'.join(sub)), 'see': re.sub(r'^ראה\s+', '', plain(see[1])) if see else ''}


def pieces(para, inside=None):
    """חלקי הפסקה לפי הסדר: (בית ראשון, מספר בתים, מספר תווים בעימוד, סוג, תוכן, מאפיינים).

    inside: מספר ההערה שהפסקה בתוכה, או None בגוף.
    """
    raw, at, objects = para['text'].encode(), 0, iter(para.get('objects') or [])
    for run in para['runs']:
        text, props = raw[at:at + run['len']].decode(), run.get('props') or {}
        hidden = bool(props.get('hidden') or props.get('del') is not None)
        for part in re.split(r'([\ufffc\n\f\x0e])', text):
            if not part:
                continue
            n, o = len(part.encode()), None
            if part == MARK:
                o = next(objects, {})
            if part != MARK:
                kind = BREAKS.get(part, 'text')
                yield at, n, 0 if hidden else 1 if kind != 'text' else size(part), 'none' if hidden else kind, part, props
            else:
                yield (at, n, *object_piece(o, inside, hidden), props)
            at += n


def object_piece(o, inside, hidden):
    kind = o.get('type')
    if kind == 'field' and (term := term_of(o.get('instr') or '')):
        return 0, 'xe', term  # גם בקטע מוסתר: ערך אינו טקסט
    if hidden or kind in QUIET or kind == 'fieldStart':
        return 0, 'none', o
    if kind == 'noteRef':
        return (0, 'none', o) if inside is not None else (1, 'note', o)
    if kind == 'field':
        text = o.get('result') or ''
        return size(text), 'text' if text else 'none', text
    if kind == 'equation':
        text = o.get('linear') or ''
        return size(text), 'text' if text else 'none', text
    if kind == 'image':
        return 1, 'image', o
    if kind in ('shape', 'chart', 'opaque', 'picture', 'diagram', 'ink'):
        return 1, 'missing', o
    return 0, 'none', o


def unit_at(para, off, inside=None):
    """מקום בבתים ← מספר התווים שלפניו בעימוד."""
    unit = 0
    for at, n, units, _, text, _ in pieces(para, inside):
        if off <= at:
            break
        if off < at + n:
            return unit + (size(para['text'].encode()[at:off].decode(errors='ignore')) if units and text != MARK and isinstance(text, str) and n == len(text.encode()) else 0)
        unit += units
    return unit


def units_in(para, inside=None):
    return sum(p[2] for p in pieces(para, inside))


def off_at(para, unit, inside=None):
    """מספר תווים בעימוד ← מקום בבתים. אחרי התו ולא לפני הבא, כדי שהקלדה תמשיך את העיצוב של מה שלפניה."""
    passed, last = 0, None
    for at, n, units, kind, text, _ in pieces(para, inside):
        if not units:
            continue
        if passed == unit and last is None:
            return at
        if unit <= passed + units:
            if n == len(text.encode()) if isinstance(text, str) else False:
                out, left = 0, unit - passed
                for ch in text:
                    if left <= 0:
                        break
                    left -= size(ch)
                    out += len(ch.encode())
                return at + out
            return at + n if unit == passed + units else at
        passed += units
        last = at + n
    return len(para['text'].encode()) if last is None else last
