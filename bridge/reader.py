"""המסמך של WordCraft (העותק המלא ב־JSON) ← הנתונים שחלונית העימוד של רושם מקבלת."""
import json
import re

import marks
from pages import HEBREW, letters, read_page
from text import off_at, pieces, unit_at, units_in

OURS = 'רושם – '
INNER = 'רושם בתוך הערה – '
PLAIN_NOTES = 'הערות שוליים'
PICTURES = re.compile(r'\.(png|jpe?g|gif|webp|bmp|svg)$', re.I)
HIGHLIGHTS = {'yellow': '#ffff00', 'green': '#00ff00', 'cyan': '#00ffff', 'turquoise': '#00ffff', 'magenta': '#ff00ff', 'pink': '#ff00ff', 'blue': '#0000ff', 'red': '#ff0000',
              'darkBlue': '#000080', 'darkCyan': '#008080', 'teal': '#008080', 'darkGreen': '#008000', 'darkMagenta': '#800080', 'violet': '#800080', 'darkRed': '#800000',
              'darkYellow': '#808000', 'darkGray': '#808080', 'gray50': '#808080', 'lightGray': '#c0c0c0', 'gray25': '#c0c0c0', 'black': '#000000', 'white': '#ffffff'}


def color(c):
    c = c.get('Rgb') if isinstance(c, dict) else c
    return '#%02x%02x%02x' % tuple(c) if isinstance(c, (list, tuple)) and len(c) == 3 else ''


def over(base, more):
    return base | {k: v for k, v in (more or {}).items() if v is not None}


def mm(pt):
    return round(pt * 25.4 / 72, 1)


def cs(props, key):
    """לטקסט עברי יש ב־Word גופן, גודל והדגשה משלו."""
    v = props.get(key + 'Cs')
    return props.get(key) if v is None else v


def spacing(line):
    return line['value'] if isinstance(line, dict) and line.get('rule') == 'multiple' else None


class Reader:
    def __init__(self):
        self.next_id = 0
        self.reset()

    def reset(self):
        self.doc = None
        self.items = []  # [מזהה, הטקסט של הנתונים, הנתונים] לכל פסקה, לפי הסדר
        self.note_block = {}  # הערה ← מספר הפסקה שבה הציון
        self.skips = {}  # הערה ← כמה רווחים הושמטו בתחילתה
        self.index = {}

    # ---- סגנונות
    def load_styles(self):
        st = self.doc['styles']
        self.styles = {s['id']: s for s in st['styles']}
        self.defaults = st['defaultPara'], st['defaultChr']
        self.shapes = {}
        by_name = {s['name'].lower(): s['id'] for s in st['styles'] if s['kind'] == 'paragraph'}
        self.normal = by_name.get('normal', 'Normal')
        self.usual = self.style(self.normal)
        chr_ = self.usual[1]
        self.base = {'font': cs(chr_, 'font') or '', 'size': cs(chr_, 'size') or 12}
        self.plain_note = by_name.get('footnote text', 'FootnoteText')
        ours = {s['name'][len(OURS):]: 'w-' + s['id'] for s in st['styles'] if s['kind'] == 'paragraph' and s['name'].startswith(OURS)}
        self.inner = {s['id']: 'main' if s['name'][len(INNER):] == PLAIN_NOTES else ours.get(s['name'][len(INNER):])
                      for s in st['styles'] if s['kind'] == 'character' and s['name'].startswith(INNER)}
        self.heads = []
        for level in range(1, 5):
            id = by_name.get(f'heading {level}')
            shape, look = self.style(id) if id else self.usual
            self.heads.append({'font': cs(look, 'font') or '', 'size': cs(look, 'size') or 0, 'align': self.side(shape) if self.side(shape) in ('center', 'left', 'right') else 'right'})

    def style(self, id, seen=()):
        """המאפיינים של סגנון, כולל מה שהוא יורש: של פסקה ושל תו."""
        if id not in self.shapes:
            s = self.styles.get(id)
            up = s and s.get('basedOn')
            para, chr_ = self.style(up, (*seen, id)) if up and up not in (*seen, id) else self.defaults if not s or s['kind'] == 'paragraph' else ({}, {})
            self.shapes[id] = (over(para, s.get('para')), over(chr_, s.get('chr'))) if s else (para, chr_)
        return self.shapes[id]

    @staticmethod
    def side(shape):
        """ב־Word יישור "שמאל" של פסקה מימין לשמאל הוא צד ההתחלה שלה."""
        a = shape.get('align') or 'left'
        if a in ('justify', 'both', 'distribute'):
            return 'justify'
        return {'left': 'right', 'right': 'left'}.get(a, a) if shape.get('bidi') else a

    def system_of(self, note):
        """מערכת הביאורים של הערה, לפי סגנון הפסקה הראשונה שלה."""
        part = self.doc['parts'][str(note)]
        if part['kind'] == 'endnote':
            return 'end'
        style = next(((b.get('props') or {}).get('style') for b in part['blocks'] if b['kind'] == 'para'), None)
        return 'w-' + style if self.styles.get(style, {}).get('name', '').startswith(OURS) else 'main'

    def systems(self):
        def one(id, style, name):
            c = self.style(style)[1]
            return {'id': id, 'name': name, 'main': id == 'main', 'color': color(c.get('color')) or None, 'font': cs(c, 'font') or '', 'size': cs(c, 'size') or 10}
        return [one('main', self.plain_note, 'הערת שוליים')] + [
            one('w-' + s['id'], s['id'], s['name']) for s in self.styles.values() if s['kind'] == 'paragraph' and s['name'].startswith(OURS)]

    # ---- פסקאות
    def look(self, props, own, plain, in_note):
        """העיצוב של רצף: גופן וגודל – במה שהם שונים מאלה של הפסקה, והשאר – במה שהוא שונה מהטקסט הרגיל."""
        style = props.get('style')
        p = over(over(own, self.style(style)[1] if style in self.styles else {}), props)
        out = {}
        for ours, theirs in (('b', 'bold'), ('i', 'italic')):
            if bool(cs(p, theirs)) != bool(cs(plain, theirs)):
                out[ours] = bool(cs(p, theirs))
        if p.get('underline') not in (None, False, 'none') and plain.get('underline') in (None, False, 'none'):
            out['u'] = True
        if p.get('strike') or p.get('doubleStrike'):
            out['s'] = True
        if p.get('vertAlign') in ('superscript', 'subscript'):
            out['v'] = p['vertAlign'][:3]
        if cs(p, 'font') and cs(p, 'font') != cs(own, 'font'):
            out['f'] = cs(p, 'font')
        if cs(p, 'size') and cs(p, 'size') != cs(own, 'size'):
            out['z'] = cs(p, 'size')
        if color(p.get('color')) and color(p.get('color')) != color(plain.get('color')):
            out['c'] = color(p['color'])
        if p.get('highlight') in HIGHLIGHTS:
            out['h'] = HIGHLIGHTS[p['highlight']]
        if style in self.styles:
            out['cs'] = self.styles[style]['name']
        if in_note and self.inner.get(style):
            out['n'] = self.inner[style]
            out.pop('c', None)  # הצבע הוא של המערכת, ורק בדפי הכתיבה
        return out

    @staticmethod
    def own(chr_):
        """לכלי הטקסט: העיצוב של הפסקה, שמה שברצפים הוא ההבדל ממנו."""
        return {'f': cs(chr_, 'font') or '', 'z': cs(chr_, 'size') or 0, 'b': bool(cs(chr_, 'bold')), 'i': bool(cs(chr_, 'italic')), 'k': color(chr_.get('color'))}

    def picture(self, o):
        if not PICTURES.search(o.get('media') or '') or o['media'] not in (self.doc.get('media') or {}):
            return {'missing': True}
        top, right, bottom, left = (o.get('crop') or [0, 0, 0, 0])
        cut = [round(v * 100 if abs(v) <= 1 else v, 2) for v in (top, right, bottom, left)]
        return {'img': 'media/' + o['media'], 'w': round(100 * o['w'] / self.width, 1), 'mm': mm(o['w']), 'crop': cut if any(cut) else None}

    def runs(self, para, own, plain, inside=None):
        out = []
        for _, _, units, kind, what, props in pieces(para, inside):
            if kind == 'text':
                look = self.look(props, own, plain, inside is not None)
                if out and 't' in out[-1] and out[-1]['l'] == look:
                    out[-1]['t'] += what
                else:
                    out.append({'t': what, 'l': look})
            elif kind in ('br', 'page', 'col'):
                out.append({kind: True})
            elif kind == 'xe':
                out.append({'xe': what})
            elif kind == 'note':
                self.found.append(what['id'])
                first = next(iter(self.note_paras(what['id'])), {})
                style = (first.get('props') or {}).get('style') or self.normal
                out.append({'note': f"n{what['id']}", 'sys': self.system_of(what['id']), 'runs': self.note_runs(what['id']), 'own': self.own(self.style(style)[1])})
            elif kind == 'image':
                out.append(self.picture(what))
            elif kind == 'missing':
                out.append({'missing': True})
        return out

    def note_paras(self, note):
        return [b for _, b in self.paras_in(self.doc['parts'][str(note)]['blocks'])]

    def note_runs(self, note):
        out = []
        for i, b in enumerate(self.note_paras(note)):
            own = self.style((b.get('props') or {}).get('style') or self.normal)[1]
            out += ([{'br': True}] if i else []) + self.runs(b, own, own, note)
        self.skips[note] = 0
        if out and 't' in out[0]:
            text = out[0]['t'].lstrip()
            self.skips[note] = len(out[0]['t']) - len(text)
            out[0]['t'] = text
        return [r for r in out if r.get('t') != '']

    def shape(self, both, chr_, level):
        """מה שנקבע לפסקה, או לסגנון שלה, ושונה מהטקסט הרגיל: הזחות במילימטרים, מרווחים בנקודות."""
        base, plain = self.usual
        out = {}
        if level:
            both = over({'indentLeft': level.get('indent'), 'indentFirst': -(level.get('hanging') or 0)}, {k: v for k, v in both.items() if not (k in ('indentLeft', 'indentFirst') and not v)})
        for ours, theirs in (('start', 'indentLeft'), ('end', 'indentRight'), ('first', 'indentFirst')):
            if abs((both.get(theirs) or 0) - (base.get(theirs) or 0)) > 0.15:
                out[ours] = mm(both.get(theirs) or 0)
        for ours, theirs in (('before', 'spaceBefore'), ('after', 'spaceAfter')):
            if abs((both.get(theirs) or 0) - (base.get(theirs) or 0)) > 0.05:
                out[ours] = round(both.get(theirs) or 0, 1)
        line, usual = spacing(both.get('lineSpacing')), spacing(base.get('lineSpacing')) or 1
        if line and abs(line - usual) > 0.01:
            out['line'] = line / usual
        if cs(chr_, 'font') and cs(chr_, 'font') != cs(plain, 'font'):
            out['font'] = cs(chr_, 'font')
        if cs(chr_, 'size') and cs(chr_, 'size') != cs(plain, 'size'):
            out['size'] = cs(chr_, 'size')
        if color(both.get('shading')):
            out['shade'] = color(both['shading'])
        if both.get('keepNext'):
            out['next'] = True
        if both.get('keepLines'):
            out['whole'] = True
        return out

    def para(self, p, id=None, label='', level=None, page=False):
        props = p.get('props') or {}
        style = props.get('style') or self.normal
        name = self.styles.get(style, {}).get('name', '')
        if re.fullmatch(r'toc \d', name, re.I):
            return {'id': id, 'kind': 'toc', 'level': int(name[-1])}
        shape, chr_ = self.style(style)
        both = over(shape, props)
        outline = both.get('outlineLevel')
        body = outline is None or outline > 8
        side = self.side(both)
        usual = self.side(self.usual[0])
        return {'id': id, 'kind': 'p', 'style': name, 'level': 0 if body else outline + 1,
                # יישור שלא נקבע במפורש, ושווה לזה של הטקסט הרגיל, נקבע בעימוד
                'align': '' if side == usual and side != 'center' and props.get('align') is None else side,
                'shape': self.shape(both, chr_, level) if body else {},
                'rtl': bool(both.get('bidi')), 'page': page or bool(both.get('pageBreakBefore')), 'label': label, 'polish': marks.read(p),
                'own': self.own(chr_) | {'b': bool(cs(self.usual[1] if body else chr_, 'bold')), 'i': bool(cs(self.usual[1] if body else chr_, 'italic'))},
                'runs': self.runs(p, chr_, self.usual[1] if body else chr_)}

    def number(self):
        """מספור רשימות: לכל פסקה בגוף, התווית שלה ורמת הרשימה."""
        num = self.doc.get('numbering') or {}
        abstracts = {a['id']: a for a in num.get('abstracts', [])}
        lists = {n['id']: n for n in num.get('nums', [])}
        counts, out = {}, []
        for b in self.doc['body']:
            n = None
            if b['kind'] == 'para':
                props = b.get('props') or {}
                n = props.get('numbering') or self.style(props.get('style') or self.normal)[0].get('numbering')
            own = lists.get(n['num']) if n else None
            levels = (abstracts.get(own.get('abstractId')) or {}).get('levels') if own else None
            if not levels or n['level'] >= len(levels):
                out.append(('', None))
                continue
            at, lv = n['level'], levels[n['level']]
            key = own['abstractId']
            for k in [k for k in counts if k[0] == key and k[1] > at]:
                del counts[k]
            if lv.get('format') == 'bullet':
                text = lv.get('text') or ''
                # תווים של גופני סמלים אינם מוצגים בגופן רגיל
                out.append(('•' if not text or '\ue000' <= text[0] <= '\uf8ff' or text == 'o' else text, lv))
                continue
            counts[key, at] = counts.get((key, at), (lv.get('start') or 1) - 1) + 1
            label = re.sub(r'%(\d)', lambda m: letters(counts.get((key, int(m[1]) - 1), levels[int(m[1]) - 1].get('start') or 1), levels[int(m[1]) - 1].get('format')), lv.get('text') or '')
            out.append(('' if lv.get('format') == 'none' else label.strip(), lv))
        return out

    def paras_in(self, blocks, path=()):
        """כל הפסקאות, גם שבתוך טבלאות, עם המקום שלהן."""
        for k, b in enumerate(blocks):
            if b['kind'] == 'para':
                yield (*path, k), b
            elif b['kind'] == 'table':
                for r, row in enumerate(b['rows']):
                    for c, cell in enumerate(row['cells']):
                        yield from self.paras_in(cell['blocks'], (*path, k, r, c))

    def block(self, i):
        """הנתונים של פסקה או טבלה אחת בגוף. המזהים שבתוך טבלה יחסיים, כדי שלא ישתנו כשהטבלה זזה."""
        b, self.found = self.doc['body'][i], []
        if b['kind'] == 'table':
            rows = []
            for r, row in enumerate(b['rows']):
                cells = []
                for c, cell in enumerate(row['cells']):
                    props = cell.get('props') or {}
                    if props.get('vmerge') == 'continue':
                        continue
                    cells.append({'span': props.get('span') or 1, 'paras': [self.para(p, '-'.join(map(str, (r, c, *path)))) for path, p in self.paras_in(cell['blocks'])]})
                rows.append(cells)
            data = [{'kind': 'table', 'rows': rows}]
        elif b['kind'] == 'para':
            data = [self.para(b, None, *self.label[i], self.breaks[i])]
            # מעבר עמוד בסוף הפסקה שייך לפסקה שאחריה
            runs = data[0].get('runs')
            if runs and runs[-1].get('page'):
                runs.pop()
                if not runs and not self.breaks[i]:
                    data = []
        else:
            data = []
        for n in self.found:
            self.note_block[n] = i
        return data

    # ---- עדכונים
    def whole(self, doc):
        """כל המסמך נקרא; מוחזר מה שהשתנה מאז הקריאה הקודמת. פסקה שלא השתנתה שומרת על המזהה שלה."""
        first = self.doc is None
        self.doc = doc
        self.load_styles()
        last = doc['lastSection']
        section = next((b['section'] for b in doc['body'] if b.get('section')), last)
        self.width = max(50, section['pageW'] - section['marginLeft'] - section['marginRight'] - (section.get('gutter') or 0))
        self.note_block, self.skips = {}, {}
        self.label = self.number()
        ends = [b['kind'] == 'para' and b['text'].endswith('\f') for b in doc['body']]
        self.breaks = [False] + ends[:-1]
        new = [[None, json.dumps(d, ensure_ascii=False), d] for d in (self.block(i) for i in range(len(doc['body'])))]
        old, a, z = self.items, 0, 0
        while a < min(len(old), len(new)) and old[a][1] == new[a][1]:
            a += 1
        while z < min(len(old), len(new)) - a and old[-1 - z][1] == new[-1 - z][1]:
            z += 1
        same = len(old) == len(new)
        changed = {}
        for i, item in enumerate(new):
            if i < a:
                item[0] = old[i][0]
            elif i >= len(new) - z:
                item[0] = old[i - len(new)][0]
            elif same:
                item[0] = old[i][0]
                if item[1] != old[i][1]:
                    changed[item[0]] = item[2]
            else:
                self.next_id += 1
                item[0] = f'b{self.next_id}'
                changed[item[0]] = item[2]
        self.items = new
        self.index = {item[0]: i for i, item in enumerate(new)}
        self.page = read_page(self, section)
        # גם שינוי בדף, בכותרות או בסגנונות בלבד
        state = json.dumps([self.page, self.heads, self.base, self.systems()], ensure_ascii=False)
        other, self.state = state != getattr(self, 'state', None), state
        if not (changed or first or not same or other):
            return None
        return self.message(changed, first, None if same and not first else [i[0] for i in new])

    def stored(self, story, path):
        """הפסקה כפי שנקראה לאחרונה, או None אם אין כזאת."""
        try:
            blocks = self.doc['body'] if story == 'body' else self.doc['parts'][str(story['part'])]['blocks']
            b = blocks[path[0]]
            for r, c, k in zip(*[iter(path[1:])] * 3):
                b = b['rows'][r]['cells'][c]['blocks'][k]
            return b if b['kind'] == 'para' else None
        except (KeyError, IndexError, TypeError):
            return None

    @staticmethod
    def same(a, b):
        return all((a.get(k) or None) == (b.get(k) or None) for k in ('text', 'runs', 'props', 'objects'))

    def one(self, story, path, para):
        """רק הפסקה הזאת השתנתה."""
        self.stored(story, path).update({k: para.get(k) for k in ('text', 'runs', 'props', 'objects')})
        i = path[0] if story == 'body' else self.note_block.get(story['part'])
        if i is None:
            return None
        data = self.block(i)
        text = json.dumps(data, ensure_ascii=False)
        if text == self.items[i][1]:
            return None
        self.items[i][1:] = text, data
        return self.message({self.items[i][0]: data}, False, None)

    def named(self, id, data):
        """המזהים שהעימוד מקבל: של הפסקה עצמה, ושל כל פסקה שבתוך טבלה."""
        out = []
        for b in data:
            if b['kind'] == 'table':
                b = b | {'id': id, 'rows': [[cell | {'paras': [p | {'id': f"{id}-{p['id']}"} for p in cell['paras']]} for cell in row] for row in b['rows']]}
            out.append(b | {'id': id})
        return out

    def names(self):
        """הסגנונות שאפשר לבחור בכלי הטקסט."""
        out = {'para': [], 'char': []}
        for s in self.styles.values():
            kind = {'paragraph': 'para', 'character': 'char'}.get(s['kind'])
            if kind and not s.get('hidden') and not s.get('semiHidden'):
                out[kind].append({'id': s['name'], 'name': s['name'], 'quick': bool(s.get('quick', s.get('qFormat', True)))})
        return out

    def message(self, blocks, whole, order):
        return ({'names': self.names()} if whole or order else {}) | {'whole': whole, 'blocks': {id: self.named(id, data) for id, data in blocks.items()}, 'order': order,
                'systems': self.systems(), 'base': self.base, 'heads': self.heads, 'page': self.page_with_ids()}

    def page_with_ids(self):
        ids = lambda i: self.items[i][0] if i is not None and i < len(self.items) else ''
        return self.page | {'sections': [s | {'before': ids(s['before'])} for s in self.page['sections']]}

    def everything(self):
        return self.message({i[0]: i[2] for i in self.items}, True, [i[0] for i in self.items])

    # ---- מקומות
    def id_at(self, story, path):
        """הפסקה שבגוף: של הסמן, או של הציון של ההערה שהסמן בה."""
        i = path[0] if story == 'body' else self.note_block.get(story['part']) if isinstance(story, dict) else None
        return self.items[i][0] if i is not None and i < len(self.items) else None

    def spot(self, pos):
        """מקום ב־WordCraft ← {id, unit} של העימוד, או None במקום שהעימוד לא מכיר."""
        story, path = pos['story'], pos['path']
        p = self.stored(story, path)
        if p is None:
            return None
        if story == 'body':
            id = self.id_at(story, path)
            return id and {'id': id if len(path) == 1 else f"{id}-{'-'.join(map(str, path[1:]))}", 'unit': unit_at(p, pos['off'])}
        note = story['part']
        if note not in self.note_block:
            return None
        unit = -self.skips.get(note, 0)
        for where, b in self.paras_in(self.doc['parts'][str(note)]['blocks']):
            if list(where) == list(path):
                return {'id': f'n{note}', 'unit': max(0, unit + unit_at(b, pos['off'], note))}
            unit += units_in(b, note) + 1
        return None

    def place(self, spot):
        """{id, unit} של העימוד ← מקום ב־WordCraft."""
        id, unit = spot['id'], spot['unit']
        if m := re.fullmatch(r'n(\d+)', id):
            note = int(m[1])
            left, paras = unit + self.skips.get(note, 0), list(self.paras_in(self.doc['parts'][str(note)]['blocks']))
            for where, b in paras:
                n = units_in(b, note)
                if left <= n or where == paras[-1][0]:
                    return {'story': {'part': note}, 'path': list(where), 'off': self.after_mark(b, off_at(b, min(left, n), note), note)}
                left -= n + 1
            return None
        block, *inside = id.split('-')
        i = self.index.get(block)
        if i is None:
            return None
        path = [i, *map(int, inside)]
        p = self.stored('body', path)
        return p and {'story': 'body', 'path': path, 'off': off_at(p, unit)}

    @staticmethod
    def after_mark(p, off, note):
        """בהערה לא מעמידים סמן לפני המספר שלה."""
        for at, n, _, _, what, _ in pieces(p, note):
            if isinstance(what, dict) and what.get('type') == 'noteRef':
                return max(off, at + n)
        return off

    # ---- ליטוש
    def picked(self, sel):
        """הפסקאות בגוף שבסמן או בסימון: המספרים שלהן."""
        a, b = sel['anchor'], sel['focus']
        if a['story'] != 'body' or b['story'] != 'body':
            return []
        first, last = sorted((a['path'][0], b['path'][0]))
        return [i for i in range(first, last + 1) if i < len(self.doc['body']) and self.doc['body'][i]['kind'] == 'para' and len(a['path']) == len(b['path']) == 1]

    def polished(self, i):
        b = self.doc['body'][i]
        return {'id': self.items[i][0], 'values': marks.read(b) or {}, 'text': ''.join(w for _, _, _, k, w, _ in pieces(b) if k == 'text')[:80]}

    def polishes(self):
        return [self.polished(i) for i, b in enumerate(self.doc['body']) if b['kind'] == 'para' and marks.names(b)]

    # ---- הגדרות העימוד ששמורות במסמך
    def settings(self):
        import base64
        from xml.etree import ElementTree
        for name, data in (self.doc.get('passthrough') or {}).items():
            if not re.fullmatch(r'customXml/item\d+\.xml', name) or len(data) > 1 << 20:
                continue
            raw = base64.b64decode(data)
            if b'urn:roshem:layout' in raw and b'<!DOCTYPE' not in raw:
                try:
                    root = ElementTree.fromstring(raw)
                except ElementTree.ParseError:
                    continue
                if root.tag == '{urn:roshem:layout}layout':
                    return root.text or ''
        return ''
