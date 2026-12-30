"""הדף של המסמך: מידות, שוליים, מקטעים, וכותרות עליונות ותחתונות כשלושה אזורים – ימין, מרכז ושמאל."""
import re

from text import MARK

HEBREW = re.compile('[\u0590-\u05ff\ufb1d-\ufb4f]')
START = {'continuous': 'continuous', 'oddPage': 'odd', 'evenPage': 'even'}


def mm(pt):
    return round((pt or 0) * 25.4 / 72, 1)


def gematria(n):
    out = ''
    if n >= 1000:
        out, n = gematria(n // 1000) + '׳', n % 1000
    for value, ch in ((400, 'ת'), (300, 'ש'), (200, 'ר'), (100, 'ק')):
        while n >= value:
            out, n = out + ch, n - value
    if n in (15, 16):
        return out + {15: 'טו', 16: 'טז'}[n]
    if n >= 10:
        out, n = out + 'יכלמנסעפצ'[n // 10 - 1], n % 10
    return out + (' אבגדהוזחט'[n].strip() if n else '')


def roman(n):
    out = ''
    for value, ch in ((1000, 'M'), (900, 'CM'), (500, 'D'), (400, 'CD'), (100, 'C'), (90, 'XC'), (50, 'L'), (40, 'XL'), (10, 'X'), (9, 'IX'), (5, 'V'), (4, 'IV'), (1, 'I')):
        while n >= value:
            out, n = out + ch, n - value
    return out


def letters(n, form):
    """המספר בצורה שנבחרה לרמה של רשימה."""
    if n < 1:
        return str(n)
    if form == 'hebrew1':
        return gematria(n)
    if form == 'hebrew2':
        # א–ת, ואחר כך תא, תב… כמו ב־Word
        return 'ת' * ((n - 1) // 22) + 'אבגדהוזחטיכלמנסעפצקרשת'[(n - 1) % 22]
    if form in ('lowerLetter', 'upperLetter'):
        ch = chr(97 + (n - 1) % 26) * ((n - 1) // 26 + 1)
        return ch.upper() if form == 'upperLetter' else ch
    if form in ('lowerRoman', 'upperRoman'):
        return roman(n) if form == 'upperRoman' else roman(n).lower()
    if form == 'decimalZero':
        return f'{n:02}'
    return '' if form == 'none' else str(n)


def field(o):
    """שדה של Word ← שדה של העימוד; שדה בלי מקבילה – התוצאה האחרונה שלו."""
    name, _, rest = (o.get('instr') or '').strip().partition(' ')
    name = name.upper()
    if name == 'PAGE':
        return '{עמוד}'
    if name in ('NUMPAGES', 'SECTIONPAGES'):
        return '{עמודים}'
    if name == 'TITLE':
        return '{שם}'
    if name == 'STYLEREF':
        return '{כותרת 1}' if '1' in rest else '{כותרת 2}' if '2' in rest else '{פרק}'
    return o.get('result') or ''


def read_line(reader, p):
    """@returns הטקסט, והגופן והגודל של תחילתו."""
    raw, at, objects, text, look = p['text'].encode(), 0, iter(p.get('objects') or []), '', None
    own = reader.style((p.get('props') or {}).get('style') or reader.normal)[1]
    for run in p['runs']:
        part, props = raw[at:at + run['len']].decode(), run.get('props') or {}
        at += run['len']
        shown = ''
        for ch in part:
            o = next(objects, {}) if ch == MARK else None
            shown += field(o) if o and o.get('type') == 'field' else '' if o is not None else ' ' if ch == '\n' else ch
        if props.get('hidden') or props.get('del') is not None:
            continue
        text += shown
        if look is None and shown.strip():
            q = own | {k: v for k, v in props.items() if v is not None}
            end = 'Cs' if HEBREW.search(shown) or shown.strip()[0] == '{' else ''
            look = {'font': q.get('font' + end) or q.get('font') or '', 'size': q.get('size' + end) or q.get('size') or 0}
    return text, look


def areas(reader, p, text):
    """טאבים מחלקים את השורה: שניים – לשלושה אזורים, ואחד – לפי העצירה הראשונה שהוגדרה."""
    shape = reader.style((p.get('props') or {}).get('style') or reader.normal)[0] | {k: v for k, v in (p.get('props') or {}).items() if v is not None}
    parts, line, stops = [t.strip() for t in text.split('\t')], ['', '', ''], shape.get('tabs') or []
    if len(parts) > 2:
        line = [parts[0], parts[1], ' '.join(t for t in parts[2:] if t)]
    elif len(parts) == 2:
        line[0] = parts[0]
        line[1 if len(stops) > 1 and stops[0].get('align') == 'center' else 2] = parts[1]
    else:
        frame = shape.get('frame') or {}
        line[{'center': 1, 'right': 2}.get(frame.get('xAlign') or shape.get('align'), 0)] = parts[0]
    return line if shape.get('bidi') else line[::-1]


def read_part(reader, id):
    part = reader.doc['parts'].get(str(id)) if id is not None else None
    if not part:
        return None
    zones, look, rule = ['', '', ''], None, False

    def line_of(p):
        nonlocal look, rule
        text, own = read_line(reader, p)
        look = look or own
        borders = (reader.style((p.get('props') or {}).get('style') or reader.normal)[0] | {k: v for k, v in (p.get('props') or {}).items() if v is not None}).get('borders') or {}
        rule = rule or bool(borders.get('bottom') or borders.get('top'))
        return areas(reader, p, text)

    def add(line):
        for i, t in enumerate(line):
            if t:
                zones[i] += (' ' if zones[i] else '') + t

    for b in part['blocks']:
        if b['kind'] == 'table' and len(b['rows']) == 1 and len(b['rows'][0]['cells']) in (2, 3):
            cells = [' '.join(t for _, p in reader.paras_in(c['blocks']) for t in line_of(p) if t) for c in b['rows'][0]['cells']]
            if not (b.get('props') or {}).get('bidiVisual'):
                cells.reverse()
            add(cells if len(cells) == 3 else [cells[0], '', cells[1]])
        else:
            for _, p in reader.paras_in([b]):
                add(line_of(p))
    return {'zones': zones, 'look': look, 'rule': rule} if any(zones) else None


def read_page(reader, first):
    doc = reader.doc
    # מקטע נגמר בפסקה שהוא רשום עליה, והבא מתחיל אחריה
    marks = [(i, b['section']) for i, b in enumerate(doc['body']) if b.get('section')]
    sections = [s for _, s in marks] + [doc['lastSection']]
    befores = [None] + [i + 1 for i, _ in marks]
    # הכותרות של המקטע הראשון שיש לו. מקטע בלי כותרת משלו ממשיך את הקודם
    with_heads = next((s for s in sections if (s.get('headers') or {}).get('default') is not None or (s.get('footers') or {}).get('default') is not None), first)
    settings = doc['settings']

    def both(which):
        return {'top': read_part(reader, (with_heads.get('headers') or {}).get(which)), 'bottom': read_part(reader, (with_heads.get('footers') or {}).get(which))}

    out = []
    for s, before in zip(sections, befores):
        c = s.get('columns') or {}
        if before is not None and before >= len(doc['body']):
            continue
        out.append({'before': before, 'start': START.get(s.get('start'), 'page'), 'cols': min(6, max(1, c.get('count') or 1)), 'gap': mm(c.get('space')), 'rule': bool(c.get('separator'))})
    return {'sections': out, 'w': mm(first['pageW']), 'h': mm(first['pageH']), 'top': mm(first['marginTop']), 'bottom': mm(first['marginBottom']),
            'left': mm(first['marginLeft']), 'right': mm(first['marginRight']), 'gutter': mm(first.get('gutter')), 'head': mm(first.get('header')), 'foot': mm(first.get('footer')),
            'mirror': bool(settings.get('mirrorMargins')), 'start': max(1, first.get('pageNumStart') or 1), 'letters': with_heads.get('pageNumFormat') in ('hebrew1', 'hebrew2'),
            'odd': both('default'), 'even': both('even') if settings.get('evenOddHeaders') else None, 'first': both('first') if with_heads.get('titlePage') else None}
