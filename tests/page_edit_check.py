"""עריכה בעמוד המעומד – מה שהחלונית שולחת בגרירה, כפקודות של WordCraft. python page_edit_check.py

החלונית (features/page-edit) שולחת resize-image (פי כמה), resize-columns (בכמה מרוחב הטבלה זז הקו) ו־move-mark.
כאן הגשר (bridge/edits.py) הופך אותן לפקודות, הן רצות ב־wordcraft-cli, והמסמך שנשמר נקרא שוב:
התמונה גדלה פי כמה שנגרר, הקו בין שתי עמודות זז ורוחב הטבלה כולה נשאר, והציון של ההערה עבר.
"""
import json
import os
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'bridge'))
from edits import Edits, Refused, shown, step
from reader import Reader
import wordxml
from wordxml import cell, note, para, ref, run, table, words

CLI = os.environ.get('WORDCRAFT_CLI') or next((ROOT / 'app').glob('*/wordcraft-cli.exe'))
tmp = Path(tempfile.mkdtemp())
bad = []


def check(what, ok, more=''):
    print('ok  ' if ok else 'FAIL', what, more if not ok else '')
    if not ok:
        bad.append(what)


def png(w, h, rgb):
    raw = b''.join(b'\x00' + bytes(rgb) * w for _ in range(h))
    chunk = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d))
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b'')


def read(path):
    r = Reader()
    r.whole(json.loads(Path(path).read_text(encoding='utf-8')))
    return r


def cli(file, commands, name):
    script = tmp / f'{name}.script.json'
    script.write_text(json.dumps({'file': str(file), 'commands': commands, 'save': [str(tmp / f'{name}.docx')]}, ensure_ascii=False), encoding='utf-8')
    r = subprocess.run([str(CLI), 'run', '--script', str(script), '--print'], capture_output=True)
    if r.returncode:
        raise RuntimeError(r.stderr.decode()[:800])
    subprocess.run([str(CLI), 'convert', str(tmp / f'{name}.docx'), str(tmp / f'{name}.json')], check=True, capture_output=True)
    return read(tmp / f'{name}.json')


def images(r):
    return [o for b in r.doc['body'] if b['kind'] == 'para' for o in (b.get('objects') or []) if o.get('type') == 'image']


# ---- המסמך: פסקה עם הערה, תמונה בפסקה משלה (אחרי מילה), וטבלה של שלוש עמודות
(tmp / 'p.png').write_bytes(png(40, 20, (30, 90, 160)))
grid = (2000, 3000, 4000)
body = (para(run(words(6)) + ref(1) + run(' ' + words(5, 9)))
        + para(run(words(2, 3)))
        + table([cell(para(run(words(1, i))), width=g) for i, g in enumerate(grid)],
                [cell(para(run(words(1, i + 5))), width=g) for i, g in enumerate(grid)], grid=grid)
        + para(run(words(3, 12))))
base = wordxml.write(CLI, tmp / 'base.docx', body, {1: note('FootnoteText', [(words(4, 20), '')])})
r0 = read(base.with_suffix('.json'))
# התמונה נכנסת בסוף הפסקה השנייה, כמו שהמשתמש היה מוסיף אותה
end = {'story': 'body', 'path': [1], 'off': len(r0.doc['body'][1]['text'].encode())}
doc = tmp / 'pic.docx'
r1 = cli(base, [{'command': 'select.range', 'params': {'anchor': end, 'focus': end}},
                {'command': 'insert.picture', 'params': {'path': str(tmp / 'p.png'), 'width': 120}}], 'pic')
(tmp / 'pic.docx').replace(doc)
pics = images(r1)
check('the picture is in the document', len(pics) == 1, pics)
w0, h0 = pics[0]['w'], pics[0]['h']

# ---- תמונה: פי 1.5. המקום של התמונה כמו שהחלונית שולחת – מספר התווים שלפניה בפסקה
units = r1.spot({'story': 'body', 'path': [1], 'off': r1.doc['body'][1]['text'].encode().index('\ufffc'.encode())})
check('the pane counts the picture after the words', units and units['unit'] == len(words(2, 3)), units)
steps = Edits(r1).resize_image(units, 1.5)
r2 = cli(doc, steps, 'bigger')
p2 = images(r2)
check('resize-image: the picture is 1.5 times as wide', p2 and abs(p2[0]['w'] - w0 * 1.5) < 0.6, (w0, p2 and p2[0]['w']))
check('resize-image: and keeps its proportions', p2 and abs(p2[0]['h'] - h0 * 1.5) < 0.6, (h0, p2 and p2[0]['h']))
check('resize-image: the words around it stay', r2.doc['body'][1]['text'].replace('\ufffc', '') == r1.doc['body'][1]['text'].replace('\ufffc', ''))
try:
    Edits(r1).resize_image({'id': units['id'], 'unit': 0}, 1.5)
    check('resize-image on a word is refused', False)
except Refused:
    check('resize-image on a word is refused', True)

# ---- החלפה ומחיקה על קטע שיש בו ציון או תמונה (חיפוש לפי עיצוב מוצא רצף שלם): נעצרת בהודעה, ולא מוחקת אותם
first, second = (r1.spot({'story': 'body', 'path': [i], 'off': 0})['id'] for i in (0, 1))
seen0, seen1 = (shown(r1.doc['body'][i]) for i in (0, 1))
mark = seen0.index('\x02')
over = {
    'words with a note between them': {'id': first, 'from': mark - 3, 'to': mark + 3, 'text': 'חדש', 'was': seen0[mark - 3:mark + 3]},
    'the mark of a note alone': {'id': first, 'from': mark, 'to': mark + 1, 'text': '', 'was': '\x02'},
    'a word and the picture after it': {'id': second, 'from': 0, 'to': len(seen1), 'text': 'חדש', 'was': seen1},
    'from one paragraph to the next, with the picture': {'id': first, 'from': len(seen0), 'last': second, 'to': len(seen1), 'text': ''},
    'from one paragraph to the next, with the note': {'id': first, 'from': 2, 'last': second, 'to': 2, 'text': 'חדש'},
    'text that becomes a note': {'id': first, 'from': mark - 3, 'to': mark + 3, 'note': 'main', 'parts': [{'t': 'חדש'}], 'was': seen0[mark - 3:mark + 3]},
}
for what, e in over.items():
    try:
        check(f'replace over {what} is refused', False, Edits(r1).change([e]))
    except Refused as why:
        check(f'replace over {what} is refused', 'הערה או תמונה' in str(why), why)
# ומה היה קורה בלי העצירה: אותן פקודות ישר ל־WordCraft. מודפס בלבד, כי זו ההתנהגות שלו ולא שלנו
ends = [r1.place({'id': first, 'unit': u}) for u in (mark - 3, mark + 3)]
gone = cli(doc, [step('select.range', anchor=ends[0], focus=ends[1]), step('text.insert', text='חדש', raw=True)], 'gone')
print('---  without the stop, WordCraft', 'keeps the note' if gone.note_block else 'deletes the note')
# בהחלפת הכול: קטע אחד כזה עוצר את כולם, ולא נשארת החלפה חלקית
plain = {'id': first, 'from': 0, 'to': 2, 'text': 'חדש', 'was': seen0[:2]}
try:
    check('replace all with one of these among them is refused', False, Edits(r1).change([plain, over['a word and the picture after it']]))
except Refused:
    check('replace all with one of these among them is refused', True)
# צמוד לציון ולתמונה מכל צד, ועיצוב מעליהם: מותר, והם נשארים
beside = [{'id': first, 'from': mark - 2, 'to': mark, 'text': 'חדש', 'was': seen0[mark - 2:mark]},
          {'id': first, 'from': mark + 1, 'to': mark + 3, 'text': ' חדש', 'was': seen0[mark + 1:mark + 3]},
          {'id': second, 'from': 0, 'to': len(seen1) - 1, 'text': 'חדש', 'was': seen1[:-1]}]
b = cli(doc, Edits(r1).change(beside), 'beside')
check('replace right beside them works, and they stay', shown(b.doc['body'][0]) == seen0[:mark - 2] + 'חדש\x02 חדש' + seen0[mark + 3:]
      and shown(b.doc['body'][1]) == 'חדש' + seen1[-1] and len(b.note_block) == 1 and len(images(b)) == 1, [shown(x) for x in b.doc['body'][:2]])
b = cli(doc, Edits(r1).change([{'id': first, 'from': 0, 'to': len(seen0), 'look': {'b': True}, 'was': seen0}, {'id': second, 'from': 0, 'to': len(seen1), 'look': {'b': True}, 'was': seen1}]), 'bold')
check('formatting over them works, and they stay', [shown(x) for x in b.doc['body'][:2]] == [seen0, seen1] and len(b.note_block) == 1 and len(images(b)) == 1)
b = cli(doc, Edits(r1).change([{'id': first, 'from': mark, 'to': mark + 1, 'parts': [{'t': ' (חדש)'}], 'was': '\x02'}]), 'brackets')
check('a note that becomes text in brackets still does', shown(b.doc['body'][0]) == seen0[:mark] + ' (חדש)' + seen0[mark + 1:] and not b.note_block, shown(b.doc['body'][0]))

# ---- טבלה: הקו בין העמודה הראשונה לשנייה זז ב־10% מרוחב הטבלה
t = next(i for i, b in enumerate(r1.doc['body']) if b['kind'] == 'table')
g1 = r1.doc['body'][t]['grid']
spot = r1.spot({'story': 'body', 'path': [t, 0, 0, 0], 'off': 0})
check('the pane names the first cell', spot is not None, spot)
steps = Edits(r1).resize_columns(spot, 0.1)
r3 = cli(doc, steps, 'columns')
g3 = r3.doc['body'][t]['grid']
d = 0.1 * sum(g1)
check('resize-columns: the first column is wider', abs(g3[0] - (g1[0] + d)) < 0.6, (g1, g3))
check('resize-columns: the second narrower by as much', abs(g3[1] - (g1[1] - d)) < 0.6, (g1, g3))
check('resize-columns: the third stays', abs(g3[2] - g1[2]) < 0.6, (g1, g3))
# קו שנגרר יותר מהעמודה שלידו: העמודה נשארת ברוחב הקטן ביותר, והטבלה לא גדלה
r4 = cli(doc, Edits(r1).resize_columns(spot, 0.9), 'far')
g4 = r4.doc['body'][t]['grid']
check('resize-columns: past the next column, it keeps a narrow column', g4[1] >= 5.9 and abs(sum(g4) - sum(g1)) < 1, (g1, g4))
last = r1.spot({'story': 'body', 'path': [t, 0, 2, 0], 'off': 0})
try:
    Edits(r1).resize_columns(last, 0.1)
    check('resize-columns on the outer line is refused', False)
except Refused:
    check('resize-columns on the outer line is refused', True)

# ---- גרירת ציון (move-mark): הציון עובר לסוף הפסקה האחרונה
note_id = 'n1'
to = r1.spot({'story': 'body', 'path': [len(r1.doc['body']) - 1], 'off': len(r1.doc['body'][-1]['text'].encode())})
r5 = cli(doc, Edits(r1).move_note(note_id, to), 'mark')
refs = [i for i, b in enumerate(r5.doc['body']) if b['kind'] == 'para' and any(o.get('type') == 'noteRef' for o in b.get('objects') or [])]
check('move-mark: the mark is now in the last paragraph', refs == [len(r5.doc['body']) - 1], refs)

# ---- צורה: הקורא מבקש אותה כתמונה מ־WordCraft (object.png), במקום "פריט לא מוצג"
r6 = cli(doc, [{'command': 'select.range', 'params': {'anchor': end, 'focus': end}},
               {'command': 'insert.shape', 'params': {'kind': 'star', 'width': 50, 'height': 40, 'fill': 'C00000'}}], 'shape')
r6 = Reader()
r6.drawn = True
r6.whole(json.loads((tmp / 'shape.json').read_text(encoding='utf-8')))
msg = r6.everything()
found = []
def walk(x):
    if isinstance(x, dict):
        if str(x.get('img', '')).startswith('object/'):
            found.append(x)
        for v in x.values():
            walk(v)
    elif isinstance(x, list):
        for v in x:
            walk(v)
walk(msg)
check('drawing: the shape is asked for as a picture', len(found) == 1 and abs(found[0]['mm'] - 50 * 25.4 / 72) < 0.2, found)
at = found and r6.drawing(found[0]['img'][7:])
check('drawing: its key leads back to the shape itself', at and r6.stored(at['story'], at['path'])['text'].encode()[at['off']:at['off'] + 3].decode() == '\ufffc', at)
HAS_PNG = 'object.png' in subprocess.run([str(CLI), 'commands'], capture_output=True).stdout.decode()
if not HAS_PNG:
    print('skip drawing: this wordcraft-cli has no object.png (build it from roshem.patch)')
if at and HAS_PNG:
    script = tmp / 'png.script.json'
    script.write_text(json.dumps({'file': str(tmp / 'shape.docx'), 'commands': [{'command': 'object.png', 'params': {'at': at, 'scale': 2}}]}), encoding='utf-8')
    out = subprocess.run([str(CLI), 'run', '--script', str(script), '--print'], capture_output=True)
    got = out.stdout.decode()
    check('drawing: WordCraft draws it at that place', out.returncode == 0 and '"kind":"shape"' in got and '"pixelWidth":100' in got, (out.returncode, got[:200], out.stderr.decode()[:300]))
r7 = read(tmp / 'shape.json')
check('drawing: without our WordCraft it stays "not shown"', 'object/' not in json.dumps(r7.everything(), ensure_ascii=False))

print('nothing failed' if not bad else f'{len(bad)} failed')
sys.exit(1 if bad else 0)
