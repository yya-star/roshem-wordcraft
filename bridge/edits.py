"""שינויים שהחלונית מבקשת במסמך ← הפקודות של WordCraft, לפעולה אחת שביטול אחד מחזיר."""
import re

import marks
from reader import OURS
from text import DRAWINGS, MARK, off_at, pieces, size, unit_at


class Changed(Exception):
    """המסמך השתנה מאז שהחלונית קראה אותו."""


class Refused(Exception):
    """שינוי שאי אפשר לעשות כך. הטקסט – למשתמש."""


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
        elif 'was' in e and self.across(e) != e['was']:
            raise Changed
        if a != b and self.prompt(p, a['off'], b['off'] if a['path'] == b['path'] else len(p['text'].encode())):
            return
        if a != b and any(e.get(k) is not None for k in ('text', 'parts', 'note')):
            # הערה שהופכת לסוגריים: הציון עצמו מוחלף בטקסט שלה, וזה מה שביקשו
            lost, to_text = self.objects_in(a, b), e.get('parts') is not None and e.get('note') is None and e['to'] - e['from'] == 1
            if lost and not (to_text and lost == ['noteRef']):
                raise Refused('בטקסט שאמור להשתנות יש הערה או תמונה, והיא הייתה נמחקת. לכן לא השתנה דבר. אפשר לשנות בנפרד את הטקסט שלפניה ואת הטקסט שאחריה.')
        if e.get('last') and e.get('text') == '':
            a, b = self.beside_break(a, b)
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

    def across(self, e):
        """מה שהחלונית רואה עכשיו בשינוי שנמשך לפסקה אחרת, כמו שהעורך שלה (editor.js) מחבר אותו."""
        index, name = self.reader.index, lambda id: id.split('-')[0]
        cut = lambda text, a, b: text.encode('utf-16-le')[2 * a:b and 2 * b].decode('utf-16-le', errors='ignore')
        if not e.get('last'):  # הערה של כמה פסקאות היא טקסט אחד
            i = self.reader.note_block.get(int(e['id'][1:]))
            if i is None:
                raise Changed
            return cut(next((text for id, text in self.reader.texts(i) if id == e['id']), ''), e['from'], e['to'])
        rows = [row for i in range(index[name(e['id'])], index[name(e['last'])] + 1) for row in self.reader.texts(i) if row[0][0] != 'n']
        ids = [id for id, _ in rows]
        if e['id'] not in ids or e['last'] not in ids:
            raise Changed
        rows = rows[ids.index(e['id']):ids.index(e['last']) + 1]
        if any(text is None for _, text in rows):
            raise Refused('בין הפסקאות שאמורות להתחבר נמצא תוכן העניינים, והוא היה נמחק. לכן לא השתנה דבר. אפשר למחוק ביד את הפסקאות הריקות שלידו.')
        all = [text for _, text in rows]
        all[-1] = cut(all[-1], 0, e['to'])
        return '\r'.join([cut(all[0], e['from'], None), *all[1:]])

    def beside_break(self, a, b):
        """ניקוי של פסקה ריקה: פסקה שיש בה רק מעבר עמוד לא מגיעה לכלים, ולכן שתי פסקאות ריקות שהיא ביניהן נראות להם צמודות.
        נמחקת הפסקה הריקה, ומעבר העמוד נשאר."""
        body, (first, *_), (last, *_) = self.reader.doc['body'], a['path'], b['path']
        if a['story'] != 'body' or len(a['path']) > 1 or len(b['path']) > 1 or b['off'] or first == last:
            return a, b
        only = [body[i]['kind'] == 'para' and shown(body[i]) for i in range(first, last)]
        if only[0] == '\f':
            return a | {'off': len(body[first]['text'].encode())}, b
        if only[0] == '' and '\f' in only:
            return a, a | {'path': [first + only.index('\f')], 'off': 0}
        return a, b

    def objects_in(self, a, b):
        """הציונים, התמונות והצורות שבין שני מקומות: מה שכתיבה במקום הקטע הייתה מוחקת."""
        blocks = self.reader.doc['body'] if a['story'] == 'body' else self.reader.doc['parts'][str(a['story']['part'])]['blocks']
        top, start, end = a['path'][0], (*a['path'], a['off']), (*b['path'], b['off'])
        return [what.get('type') for (k, *inside), p in self.reader.paras_in(blocks[top:b['path'][0] + 1])
                for at, _, _, _, what, _ in pieces(p) if isinstance(what, dict) and what.get('type') in ('noteRef', 'image', *DRAWINGS)
                and start <= (top + k, *inside, at) < end]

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

    def whole_note(self, note):
        """הסימון של כל הטקסט של הערה, מתחילת הפסקה הראשונה עד סוף האחרונה."""
        part = self.reader.doc['parts'].get(str(note))
        paras = list(self.reader.paras_in(part['blocks'])) if part else []
        if not paras:
            raise Changed
        story = {'part': note}
        return step('select.range', anchor={'story': story, 'path': list(paras[0][0]), 'off': 0},
                    focus={'story': story, 'path': list(paras[-1][0]), 'off': len(paras[-1][1]['text'].encode())})

    def split(self, jobs):
        """הפרדת הערות למערכות: כל הפסקאות של הערה מקבלות את הסגנון של המערכת שלה. jobs: [{to, name?, color?, notes}];
        to – 'main', 'w-<סגנון>' או 'new', ואז נוצר הסגנון "רושם – <name>" בצבע color, על בסיס הערות השוליים."""
        for job in jobs:
            notes = [int(n[1:]) for n in job['notes'] if re.fullmatch(r'n\d+', n) and int(n[1:]) in self.reader.note_block]
            if job['to'] == 'new':
                style = OURS + job['name'].strip()
                if not job['name'].strip() or any(s['name'] == style for s in self.reader.styles.values()):
                    raise ValueError(style)
                exists = False
            else:
                style = self.reader.plain_note if job['to'] == 'main' else job['to'][2:]
                exists = True
                notes = [n for n in notes if self.reader.system_of(n) != job['to']]
            for n in notes:
                self.steps.append(self.whole_note(n))
                if not exists:
                    # הסגנון החדש נקבע מיד לפסקאות שבסימון, ולכן נוצר כשהסימון כבר בהערה הראשונה
                    rgb = [int(job['color'][i:i + 2], 16) for i in (1, 3, 5)] if re.fullmatch(r'#[0-9a-fA-F]{6}', job.get('color') or '') else None
                    self.steps.append(step('styles.create', name=style, basedOn=self.reader.plain_note, fromSelection=False))
                    if rgb:
                        self.steps.append(step('styles.modify', style=style, chr={'color': {'Rgb': rgb}}))
                    exists = True
                else:
                    self.steps.append(step('para.style', style=style))
        return self.steps

    def move_note(self, note, to):
        """הציון של הערה עובר למקום אחר בגוף (שולחן ההערות). הטקסט והמערכת שלה נשארים."""
        at = self.reader.place(to)
        if not re.fullmatch(r'n\d+', note) or int(note[1:]) not in self.reader.note_block or not at or at['story'] != 'body':
            raise Changed
        self.steps.append(step('references.moveNote', id=int(note[1:]), to=at))
        return self.steps

    # ---- עריכה בעמוד המעומד (features/page-edit של החלונית)
    def resize_image(self, at, by):
        """תמונה שהוגדלה או הוקטנה בגרירה של ידית: by – פי כמה מהגודל שלה עכשיו. הפרופורציות נשמרות."""
        if not isinstance(by, (int, float)) or not 0.05 <= by <= 20:
            raise Refused('גודל לא סביר לתמונה')
        here, p = self.spot(at['id'], at['unit'])
        note = None if here['story'] == 'body' else here['story']['part']
        # המקום שהחלונית שולחת הוא מספר התווים שלפני התמונה, והתו הבא שנראה בעימוד הוא התמונה עצמה
        found = next(((off, n, kind) for off, n, units, kind, _, _ in pieces(p, note) if units and off + n > here['off']), None)
        if found and found[2] == 'missing':
            raise Refused('את הגודל של צורה או תרשים משנים בחלון של רושםקראפט')
        if not found or found[2] != 'image':
            raise Refused('אין כאן תמונה')
        off, n, _ = found
        self.steps += [step('select.range', anchor=here | {'off': off}, focus=here | {'off': off + n}), step('picture.size', scale=round(by * 100, 2))]
        return self.steps

    def resize_columns(self, at, by):
        """הקו שבין עמודה לבאה אחריה נגרר: by – בכמה מרוחב הטבלה. העמודה גדלה, הבאה קטנה בדיוק כך, ורוחב הטבלה נשאר."""
        here = self.reader.place(at)
        if not here or here['story'] != 'body' or len(here['path']) < 4 or not isinstance(by, (int, float)):
            raise Changed
        *outer, r, c, _ = here['path']
        t = self.reader.doc['body'][outer[0]]
        for k in range(1, len(outer), 3):
            t = t['rows'][outer[k]]['cells'][outer[k + 1]]['blocks'][outer[k + 2]]
        grid = t.get('grid') or []
        cells = t['rows'][r]['cells']
        col = sum((x.get('props') or {}).get('span') or 1 for x in cells[:c])
        last = col + ((cells[c].get('props') or {}).get('span') or 1) - 1
        if not grid or last + 1 >= len(grid):
            raise Refused('את הקו החיצוני של הטבלה אי אפשר לגרור')
        # עמודה לא נעשית צרה מ־6 נקודות (הגבול של WordCraft)
        d = max(6 - grid[last], min(by * sum(grid), grid[last + 1] - 6))
        if abs(d) < 0.5:
            return self.steps
        for column, width in ((last, grid[last] + d), (last + 1, grid[last + 1] - d)):
            spot = self.cell_at(t, outer, column)
            if not spot:
                raise Refused('בעמודה הזאת כל התאים ממוזגים')
            self.steps += [step('select.range', anchor=spot, focus=spot), step('table.columnWidth', width=round(width, 2))]
        return self.steps

    @staticmethod
    def cell_at(t, outer, column):
        """תחילת התא הראשון שתופס רק את העמודה הזאת – הפקודה של הרוחב חלה על העמודה של הסמן."""
        for r, row in enumerate(t['rows']):
            col = 0
            for c, x in enumerate(row['cells']):
                span = (x.get('props') or {}).get('span') or 1
                if col == column and span == 1 and x.get('blocks') and x['blocks'][0].get('kind') == 'para':
                    return {'story': 'body', 'path': [*outer, r, c, 0], 'off': 0}
                col += span
        return None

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
