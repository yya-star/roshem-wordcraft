"""הטקסט של פסקה כפי שהעימוד סופר אותו.

ב־WordCraft מקום בפסקה הוא מספר בתים של UTF-8, וכל עצם (ציון, סימנייה, שדה) תופס בה תו אחד. בעימוד המקום הוא
מספר תווים של JavaScript: תמונה, ציון ומעבר שורה הם תו אחד, ומה שלא מוצג לא נספר.
"""
import re

MARK = '\ufffc'
BREAKS = {'\n': 'br', '\f': 'page', '\x0e': 'col'}
QUIET = ('bookmarkStart', 'bookmarkEnd', 'commentStart', 'commentEnd', 'controlStart', 'controlEnd', 'fieldEnd', 'moveStart', 'moveEnd')
# מה ש־WordCraft מצייר ולא החלונית. אלה השמות של type במסמך: תרשים, דיאגרמה ודיו הם graphic, וקבוצה וגם קנבס – group
DRAWINGS = ('shape', 'graphic', 'group', 'opaque')
FAR = 100  # כמה מילים וסימנים יחד, משני הטקסטים, יכול שינוי אחד לתפוס כשמחפשים איפה הם שוב שווים
XE = re.compile(r'^\s*XE\s+"((?:[^"\\]|\\.)*)"(.*)$', re.I | re.S)


def size(text):
    """אורך כמו ב־JavaScript: תו שמחוץ לטווח הבסיסי הוא שניים."""
    return len(text) + sum(ch > '\uffff' for ch in text)


def moved(was, now, unit):
    """מקום בטקסט שהשתנה בינתיים: אותו מקום בטקסט החדש. מקום בתוך קטע שהוחלף עובר לסוף מה שבא במקומו.

    עוברים על שני הטקסטים יחד, מילה מילה, ואחרי כל שינוי מחפשים את המקום הקרוב שבו הם שוב שווים. השוואה כללית
    (difflib) נמשכת כמה שניות בפסקה ענקית, וטועה בה."""
    # תו אחד לכל יחידה של JavaScript, כי כך המקום נספר
    was, now = (''.join(map(chr, memoryview(t.encode('utf-16-le')).cast('H'))) for t in (was, now))
    a, b = (re.findall(r'\w+|\W', t) for t in (was, now))
    i = j = at = to = 0  # המילה בכל אחד מהטקסטים, והתו שבו היא מתחילה
    while i < len(a) or j < len(b):
        if a[i:i + 1] == b[j:j + 1]:
            if unit < at + len(a[i]):
                return to + unit - at
            at, to, i, j = at + len(a[i]), to + len(b[j]), i + 1, j + 1
            continue
        k, m = next(((i + x, j + n - x) for n in range(1, FAR) for x in range(n + 1) if a[i + x:i + x + 4] == b[j + n - x:j + n - x + 4]), (None, None))
        if k is None:
            # כאן הטקסט אחר לגמרי: נשאר רק מה ששווה בסוף שלהם
            same = next((n for n, (x, y) in enumerate(zip(reversed(was[at:]), reversed(now[to:]))) if x != y), min(len(was) - at, len(now) - to))
            return len(now) - min(same, len(was) - unit) if unit > at else to
        old, new = sum(map(len, a[i:k])), sum(map(len, b[j:m]))
        if old and unit < at + old:
            return to + (new if unit > at else 0)
        at, to, i, j = at + old, to + new, k, m
    return to


def term_of(code):
    """XE "ערך:ערך משנה" \\t "ראה …" ← ערך למפתח."""
    m = XE.match(code)
    if not m:
        return None
    plain = lambda t: re.sub(r'\\(.)', r'\1', t).strip()
    term, *sub = re.findall(r'(?:[^:\\]|\\.)+', m[1]) or ['']
    see = re.search(r'\\t\s+"((?:[^"\\]|\\.)*)"', m[2], re.I)
    return {'term': plain(term), 'sub': plain(':'.join(sub)), 'see': re.sub(r'^ראה\s+', '', plain(see[1])) if see else ''}


def name_of(o):
    """השם של פריט מצויר, לסימן שבא במקומו כשאי אפשר להציג אותו."""
    kind = o.get('type')
    if kind == 'graphic':
        return {'chart': 'תרשים', 'diagram': 'דיאגרמה', 'ink': 'כתב יד'}.get((o.get('graphic') or {}).get('kind'), 'תרשים')
    if kind == 'shape' and o.get('story') is not None:
        return 'תיבת טקסט'
    return {'image': 'תמונה', 'shape': 'צורה', 'group': 'קבוצת צורות'}.get(kind, 'פריט')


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
    if kind in DRAWINGS:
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


def byte_ranges(para, ranges, inside=None):
    """כמה קטעים [מתו, עד תו] של העימוד ← [מבית, עד בית], באותו סדר. קטע ריק חוזר None.

    מעבר אחד על הפסקה לכל הקטעים יחד: off_at עובר עליה מההתחלה לכל מקום, ובאלפי תוצאות חיפוש זה עוצר את הגשר.
    שדה הוא תו אחד ב־WordCraft וכמה תווים כאן: תוצאה שבתוכו מסמנת את כולו.
    """
    raw, out = para['text'].encode(), [[None, None] for _ in ranges]
    # סוף לפני התחלה באותו מקום: הסוף שייך לקטע שלפניו, וההתחלה לקטע שאחריו
    asks = sorted([(z, 0, i) for i, (_, z) in enumerate(ranges)] + [(a, 1, i) for i, (a, _) in enumerate(ranges)])
    rows = ((at, n, k, text) for at, n, k, _, text, _ in pieces(para, inside) if k)
    row, base, ch, units, wide = next(rows, None), 0, 0, 0, 0  # ch, units, wide: עד איפה הגענו בתוך הקטע הנוכחי
    end = 0
    for unit, start, i in asks:
        while row and (unit > base + row[2] or (start and unit == base + row[2])):
            base, end = base + row[2], row[0] + row[1]
            row, ch, units, wide = next(rows, None), 0, 0, 0
        if row is None:
            out[i][1 - start] = end
            continue
        at, n, k, text = row
        left = unit - base
        if left <= 0 or left >= k:
            out[i][1 - start] = at if left <= 0 else at + n
        elif raw[at:at + n] == MARK.encode():
            out[i][1 - start] = at if start else at + n
        else:
            if len(text) == k:
                wide, ch, units = wide + len(text[ch:left].encode()), left, left
            while units < left:  # יש תווים שהם שניים ב־JavaScript
                units, wide, ch = units + size(text[ch]), wide + len(text[ch].encode()), ch + 1
            out[i][1 - start] = at + wide
    return [r if r[0] < r[1] else None for r in out]
