"""שינויים שהחלונית מבקשת במסמך ← הפקודות של WordCraft, לפעולה אחת שביטול אחד מחזיר."""
import marks
from text import MARK, off_at, pieces, size, unit_at


class Changed(Exception):
    """המסמך השתנה מאז שהחלונית קראה אותו."""


def step(command, **params):
    return {'command': command, 'params': params}


def start_at(para, unit, inside=None):
    """המקום שלפני התו: סימנייה או שדה שעומדים לפניו נשארים מחוץ לסימון."""
    passed = 0
    for at, n, units, kind, what, _ in pieces(para, inside):
        if units and unit < passed + units:
            return at + (len(js_cut(what, unit - passed).encode()) if kind == 'text' and isinstance(what, str) and len(what.encode()) == n else 0)
        passed += units
    return off_at(para, unit, inside)


def js_cut(text, units):
    out = ''
    for ch in text:
        if size(out) >= units:
            break
        out += ch
    return out


def props_of(look):
    """עיצוב של החלונית ← מאפיינים של WordCraft. לעברית גופן, גודל והדגשה משלה."""
    out = {}
    for ours, theirs in (('b', 'bold'), ('i', 'italic')):
        if ours in look:
            out[theirs] = out[theirs + 'Cs'] = bool(look[ours])
    if 'u' in look:
        out['underline'] = 'single' if look['u'] else 'none'
    if look.get('z'):
        out['size'] = out['sizeCs'] = look['z']
    if look.get('f'):
        out['font'] = out['fontCs'] = look['f']
    if look.get('k'):
        out['color'] = {'Rgb': [int(look['k'][i:i + 2], 16) for i in (1, 3, 5)]}
    return out


def shown(para, inside=None):
    """הטקסט כמו שהחלונית רואה אותו."""
    signs = {'note': '\x02', 'image': MARK, 'missing': MARK, 'br': '\n', 'page': '\f', 'col': '\v'}
    return ''.join(signs.get(kind) or (what if kind == 'text' else '') for _, _, _, kind, what, _ in pieces(para, inside))


class Edits:
    def __init__(self, reader):
        self.reader, self.steps, self.moves = reader, [], []

    def spot(self, id, unit, start=False):
        """המקום, ואיתו הפסקה עצמה."""
        at = self.reader.place({'id': id, 'unit': unit})
        if not at:
            raise Changed
        p = self.reader.stored(at['story'], at['path'])
        if start:
            note = None if at['story'] == 'body' else at['story']['part']
            first = self.reader.spot(at)['unit'] if note else unit
            if first == unit:
                at = at | {'off': max(at['off'], start_at(p, unit_at(p, at['off'], note), note))}
        return at, p

    def add(self, e):
        a, p = self.spot(e['id'], e['from'], e['from'] != e['to'] or bool(e.get('last')))
        b, q = self.spot(e.get('last') or e['id'], e['to'])
        note = None if a['story'] == 'body' else a['story']['part']
        if a['path'] == b['path']:
            if b['off'] < a['off']:
                b = a
            raw = p['text'].encode()[a['off']:b['off']].decode(errors='ignore').replace(MARK, '')
            if 'was' in e and raw != ''.join(ch for ch in e['was'] if ch not in ('\x02', MARK)).replace('\v', '\x0e'):
                raise Changed
        if a != b and self.prompt(p, a['off'], b['off'] if a['path'] == b['path'] else len(p['text'].encode())):
            return
        before = len(self.steps)
        self.steps.append(step('select.range', anchor=a, focus=b))
        if e.get('note') is not None:
            if a != b:
                self.steps.append(step('text.delete'))
            system = e['note']
            self.steps.append(step('references.footnote'))
            if system.startswith('w-'):
                self.steps.append(step('para.style', style=system[2:]))
            self.type(e['parts'])
        elif e.get('parts') is not None:
            if a != b:
                self.steps.append(step('text.delete'))
            self.type(e['parts'])
        elif e.get('text') is not None:
            self.write(e['text'], a != b)
        if e.get('para'):
            self.steps.append(step('para.style', style=e['para']))
        if e.get('look'):
            if e.get('text'):
                self.steps.append(step('select.range', anchor=a, focus=a | {'off': a['off'] + len(e['text'].replace('\r', '').encode())}))
            props = props_of(e['look'])
            if e['look'].get('c'):
                self.steps.append(step('format.charStyle', style=e['look']['c']))
            if props:
                self.steps.append(step('format.set', props=props))
        if len(self.steps) == before + 1:
            self.steps.pop()

    def prompt(self, p, start, end):
        """טקסט הנחיה של פקד טופס: הוא נמחק כולו כשכותבים בו, ולכן לא משנים אותו."""
        styles = self.reader.styles
        return any(at < end and at + n > start and styles.get(props.get('style'), {}).get('name', '').lower() == 'placeholder text' for at, n, _, _, _, props in pieces(p))

    def write(self, text, over):
        """\\r הוא פסקה חדשה, ו־\\n שורה חדשה."""
        if not text:
            if over:
                self.steps.append(step('text.delete'))
            return
        for i, part in enumerate(text.split('\r')):
            if i:
                self.steps.append(step('text.newParagraph'))
            if part:
                self.steps.append(step('text.insert', text=part, raw=True))
            elif not i and over:
                self.steps.append(step('text.delete'))

    def type(self, parts):
        """קטעים מעוצבים במקום הסמן: העיצוב נקבע לפני שהקטע נכתב."""
        for part in parts:
            if not part['t']:
                continue
            look = part.get('l') or {}
            for key, command in (('b', 'format.bold'), ('i', 'format.italic'), ('u', 'format.underline')):
                if look.get(key):
                    self.steps.append(step(command, value=True))
            self.steps.append(step('text.insert', text=part['t'], raw=True))
            for key, command in (('b', 'format.bold'), ('i', 'format.italic'), ('u', 'format.underline')):
                if look.get(key):
                    self.steps.append(step(command, value=False))

    def order(self, edits):
        """מהסוף להתחלה, וכך המקומות שעוד לא טופלו נשארים נכונים."""
        def key(e):
            at = self.reader.place({'id': e['id'], 'unit': e['from']})
            if not at:
                raise Changed
            return (at['story'] != 'body', 0 if at['story'] == 'body' else at['story']['part'], at['path'], at['off'])
        return sorted(edits, key=key, reverse=True)

    def change(self, edits):
        for e in self.order(edits):
            self.add(e)
        return self.steps

    def polish(self, items):
        """items: [{id, values}] – מה לשנות בכל פסקה; 0 מסיר."""
        for item in items:
            i = self.reader.index.get(item['id'])
            if i is None:
                raise Changed
            p = self.reader.doc['body'][i]
            if p['kind'] != 'para':
                continue
            for name in marks.names(p):
                self.steps.append(step('insert.deleteBookmark', name=name))
            name = marks.name_of((marks.read(p) or {}) | item['values'])
            if name:
                at = {'story': 'body', 'path': [i], 'off': 0}
                self.steps += [step('select.range', anchor=at, focus=at), step('insert.bookmark', name=name)]
        return self.steps

    def add_terms(self, places, term):
        # הפקודה הכללית להוספת שדה מעדכנת את כל השדות, וגם את תוכן העניינים. הפקודה של המפתח לא, אבל היא משמיטה
        # מירכאות ומסתירה את הערך, ו־Word מדלג על ערך מוסתר כשהוא בונה את המפתח
        plain = lambda t: (t or '').strip().replace('"', '״').replace('\\', '\\\\').replace(':', '\\:')
        entry = {'entry': plain(term['term'])}
        if term.get('sub'):
            entry['subentry'] = plain(term['sub'])
        if term.get('see'):
            entry['crossReference'] = 'ראה ' + plain(term['see'])
        for e in self.order([p | {'from': p['unit']} for p in places]):
            at, _ = self.spot(e['id'], e['unit'], True)
            self.steps += [step('select.range', anchor=at, focus=at), step('references.markEntry', **entry),
                           step('select.range', anchor=at, focus=at | {'off': at['off'] + len(MARK.encode())}), step('format.set', props={'hidden': False})]
        return self.steps

    def drop_term(self, term):
        found = []
        paras = [('body', path, p, None) for path, p in self.reader.paras_in(self.reader.doc['body'])]
        for n in self.reader.note_block:
            paras += [({'part': n}, path, p, n) for path, p in self.reader.paras_in(self.reader.doc['parts'][str(n)]['blocks'])]
        for story, path, p, inside in paras:
            for at, n, _, kind, what, _ in pieces(p, inside):
                if kind == 'xe' and what['term'] == term['term'] and what['sub'] == term['sub']:
                    found.append((story, list(path), at, n))
        for story, path, at, n in reversed(found):
            here = {'story': story, 'path': path}
            self.steps += [step('select.range', anchor=here | {'off': at}, focus=here | {'off': at + n}), step('text.delete')]
        return self.steps
