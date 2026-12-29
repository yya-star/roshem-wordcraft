"""מה שבתוך דבר אחר: הערה בתוך הערה, ופסקאות בתוך טבלה. python nested_check.py

המסמכים נבנים כאן (XML של Word, מילים אקראיות) ועוברים ב־wordcraft-cli. נבדק: מה שהקורא מוסר, מה שמגיע לחלונית
(pane_node.mjs, כשיש node ו־pane\\ בנוי), הסמן הלוך ושוב בכל מקום (WordCraft ← הגשר ← העימוד ובחזרה),
שינויים מהחלונית בתוך תא ובתוך הערה פנימית, הקלדה בתא (הדרך המהירה, Reader.one), ושמירה חוזרת.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'bridge'))
from edits import Edits, shown
from reader import Reader
from text import units_in
import wordxml
from wordxml import SYS, cell, note, para, ref, run, table, words

CLI = os.environ.get('WORDCRAFT_CLI') or next((ROOT / 'app').glob('*/wordcraft-cli.exe'))
PANE = ROOT / 'pane' / 'pane'
NODE = shutil.which('node')
tmp = Path(tempfile.mkdtemp())
bad = []


def check(what, ok, more=''):
    print('ok  ' if ok else 'FAIL', what, more if not ok else '')
    if not ok:
        bad.append(what)


def write(name, body, notes):
    return wordxml.write(CLI, tmp / f'{name}.docx', body, notes)


def read(path):
    r = Reader()
    r.whole(json.loads(Path(path).read_text(encoding='utf-8')))
    return r


def cli(file, commands, name, print_=False):
    """פקודות ב־wordcraft-cli, ושמירה ל־JSON ול־docx. עם print_ – גם התוצאה של כל פקודה."""
    script = tmp / f'{name}.script.json'
    script.write_text(json.dumps({'file': str(file), 'commands': commands, 'save': [str(tmp / f'{name}.json'), str(tmp / f'{name}.docx')]}, ensure_ascii=False), encoding='utf-8')
    r = subprocess.run([str(CLI), 'run', '--script', str(script)] + (['--print'] if print_ else []), capture_output=True)
    if r.returncode:
        raise RuntimeError(r.stderr.decode()[:500])
    return read(tmp / f'{name}.json'), r.stdout.decode()


def in_pane(r, name, spots=(), view=''):
    """ההודעה של הקורא אחרי Book של החלונית; וכל מקום – לצומת ובחזרה. view='strip' – בתצוגה הרציפה. None כשאין node או חלונית בנויה."""
    if not NODE or not (PANE / 'pane/book.js').is_file():
        return None
    msg, where = tmp / f'{name}.msg.json', tmp / f'{name}.spots.json'
    msg.write_text(json.dumps(r.everything(), ensure_ascii=False), encoding='utf-8')
    where.write_text(json.dumps(list(spots)), encoding='utf-8')
    out = subprocess.run([NODE, str(ROOT / 'tests' / 'pane_node.mjs'), str(PANE), str(msg), str(where), view], capture_output=True)
    if out.returncode:
        raise RuntimeError(out.stderr.decode()[:800])
    return json.loads(out.stdout)


def places(r):
    """כל פסקה שהעימוד מכיר: מזהה ← (story, path, הפסקה, הערה או None). בגוף, בתאים (גם בטבלה שבתוך תא) ובהערות."""
    out = {}
    for i, b in enumerate(r.doc['body']):
        for path, p in r.paras_in([b]):
            out[r.items[i][0] + ''.join(f'-{k}' for k in path[1:])] = ('body', [i, *path[1:]], p, None)
    for n in r.note_block:
        out[f'n{n}'] = ({'part': n}, None, None, n)
    return out


def units_of(r, id, where):
    story, path, p, n = where
    if n is None:
        return units_in(p)
    return sum(units_in(q, n) + 1 for q in r.note_paras(n)) - 1 - r.skips.get(n, 0)


def all_text(r):
    out = {}
    for id, (story, path, p, n) in places(r).items():
        out[id] = shown(p) if n is None else '\r'.join(shown(q, n) for q in r.note_paras(n))[r.skips.get(n, 0):]
    return out


def round_trip(r, name):
    """כל מקום של סמן: העימוד ← WordCraft ← העימוד, ובחלונית: העורך ← הצומת ← העורך."""
    spots, wrong = [], []
    for id, where in places(r).items():
        for unit in range(units_of(r, id, where) + 1):
            spot = {'id': id, 'unit': unit}
            pos = r.place(spot)
            back = pos and r.spot(pos)
            if back != spot:
                wrong.append((spot, pos, back))
            spots.append(spot)
    check(f'{name}: every caret place, bridge and back ({len(spots)})', not wrong, wrong[:3])
    return spots


def strip(r, name):
    """בתצוגה הרציפה ההערות, גם הפנימיות, הן פסקאות משלהן אחרי הפסקה: גם שם הסמן הולך וחוזר."""
    spots = json.loads((tmp / f'{name}.spots.json').read_text())
    pane = in_pane(r, name + '-strip', spots, 'strip')
    wrong = [(s, x) for s, x in zip(spots, pane['round']) if not x['node'] or x['back'] != s]
    check(f'{name}: caret in the continuous view, and back', not wrong, wrong[:3])


# ======== הערה בתוך הערה
INNER = {1: [[(' ' + words(3), ''), (words(3, 3), 'InB'), (' ' + words(2, 6), '')]],
         2: [[(' ' + words(2, 8), ''), (words(2, 10), 'InMain'), (' ' + words(1, 12), '')], [(words(2, 13) + ' ', ''), (words(2, 15), 'InMain')]],
         # הערה פנימית מיד בתחילת ההערה, ושתיים באותה פסקה
         3: [[(' ' + words(2, 17), 'InB'), (' ' + words(1, 19) + ' ', ''), (words(2, 20), 'InB')]]}
STYLE_OF = {1: 'FootnoteText', 2: 'NoteB', 3: 'FootnoteText'}
src = write('inner', para(run(words(3, 22) + ' ') + ref(1) + run(' ' + words(2, 25) + ' ') + ref(2)) + para(run(words(2)) + ref(3) + run(' ' + words(2, 4))),
            {n: note(STYLE_OF[n], *ps) for n, ps in INNER.items()})
r = read(src.with_suffix('.json'))
want = {n: [(t, SYS.get(s)) for p in ps for t, s in p] for n, ps in INNER.items()}
got = {n: [(x['t'], x['l'].get('n')) for x in r.note_runs(n) if 't' in x] for n in r.note_block}
# הרווח שבתחילת ההערה, אחרי הציון, לא מוצג
plain = lambda runs: [(t, s) for t, s in runs if t]
check('inner notes: each one is read with its system', got == {n: plain([(w[0][0].lstrip(), w[0][1])] + w[1:]) for n, w in want.items()}, got)
check('inner notes: and the outer note keeps its own system', [r.system_of(n) for n in sorted(r.note_block)] == ['main', 'w-NoteB', 'main'])
pane = in_pane(r, 'inner', round_trip(r, 'inner notes'))
if pane is None:
    print('---  not checked in the pane (no node, or pane\\ was not built)')
else:
    notes = {n['attrs']['id']: n for n in pane['nodes'] if n['type'] == 'note'}
    inner = {k: (v['attrs']['sys'], v['text']) for k, v in notes.items() if '~' in k}
    expect = {f'n{n}~{k + 1}': x for n, w in want.items() for k, x in enumerate((s, t.strip()) for t, s in w if s)}
    check('the pane makes each inner note a note of its system, inside the outer one', {k: (s, t.strip()) for k, (s, t) in inner.items()} == expect, inner)
    outer = {k: v['text'] for k, v in notes.items() if '~' not in k}
    check('and the outer note keeps the rest of its text', all(outer[f'n{n}'].replace(' ', '') == ''.join(t for t, s in w if not s).replace(' ', '') for n, w in want.items()), outer)
    wrong = [(s, x) for s, x in zip(json.loads((tmp / 'inner.spots.json').read_text()), pane['round']) if not x['node'] or x['back'] != s]
    check('caret in the pane, to the note and back', not wrong, wrong[:3])
    # מקום בתוך הטקסט של ההערה הפנימית – בצומת שלה
    n1 = [x['node']['id'] for s, x in zip(json.loads((tmp / 'inner.spots.json').read_text()), pane['round']) if s['id'] == 'n1']
    a = len(INNER[1][0][0][0].lstrip())
    check('a place inside the inner note is in its node', set(n1[a + 1:a + 1 + len(INNER[1][0][1][0])]) == {'n1~1'} and n1[a] == 'n1' and n1[-1] == 'n1', n1)
    strip(r, 'inner')

# שינוי בתוך ההערה הפנימית: החלפת מילה ועיצוב – והטקסט נשאר שלה
was = all_text(r)
inner_text = INNER[1][0][1][0]
at = was['n1'].index(inner_text)
word = inner_text.split()[1]
start = at + inner_text.index(word)
e, _ = cli(src, Edits(r).change([{'id': 'n1', 'from': start, 'to': start + len(word), 'text': 'חדשה', 'was': word}]), 'inner-replace')
runs = [(x['t'], x['l'].get('n')) for x in e.note_runs(1) if 't' in x]
check('replace a word inside an inner note', all_text(e)['n1'] == was['n1'][:start] + 'חדשה' + was['n1'][start + len(word):]
      and any(s == 'w-NoteB' and 'חדשה' in t for t, s in runs), runs)
f, _ = cli(src, Edits(r).change([{'id': 'n1', 'from': start, 'to': start + len(word), 'look': {'b': True}}]), 'inner-bold')
runs = [(x['t'], x['l'].get('n'), x['l'].get('b')) for x in f.note_runs(1) if 't' in x]
check('bold a word inside an inner note, and it stays inner', all_text(f)['n1'] == was['n1'] and (word, 'w-NoteB', True) in runs, runs)
# שמירה וקריאה חוזרת: ההערות הפנימיות נשארות
subprocess.run([str(CLI), 'convert', str(tmp / 'inner-bold.docx'), str(tmp / 'inner-again.json')], check=True, capture_output=True)
g = read(tmp / 'inner-again.json')
check('inner notes after a save', {n: [(x['t'], x['l'].get('n'), x['l'].get('b')) for x in g.note_runs(n) if 't' in x] for n in g.note_block}
      == {n: [(x['t'], x['l'].get('n'), x['l'].get('b')) for x in f.note_runs(n) if 't' in x] for n in f.note_block})

# ======== פסקאות בתוך טבלה
TABLE = table(
    [cell(para(run(words(3, 1)))), cell(para(run(words(3, 4))), para(run(words(2, 7)) + ref(1) + run(' ' + words(1, 9))))],
    [cell(para(run(words(2, 10))), table([cell(para(run(words(1, 12))), width=1400), cell(para(run(words(2, 13))), width=1400)], grid=(1400, 1400)), para(run(words(1, 15)))),
     cell(para(run(words(4, 16))))])
src = write('cells', para(run(words(5, 20))) + TABLE + para(run(words(4, 25)) + ref(2) + run(' ' + words(2, 2))),
            {1: note('FootnoteText', [(' ' + words(2, 5), ''), (words(2, 8), 'InB')]), 2: note('NoteB', [(' ' + words(3, 11), '')])})
r = read(src.with_suffix('.json'))
ids = list(places(r))
cells = [i for i in ids if '-' in i]
tid = r.items[1][0]
# בתא 1,0: פסקה, טבלה ובה שני תאים, ועוד פסקה
check('every paragraph in a cell has its own id', cells == [f'{tid}-{x}' for x in ('0-0-0', '0-1-0', '0-1-1', '1-0-0', '1-0-1-0-0-0', '1-0-1-0-1-0', '1-0-2', '1-1-0')], cells)
sent = r.everything()['blocks'][tid][0]
check('and the pane gets those ids', [p['id'] for row in sent['rows'] for c in row for p in c['paras']] == cells)
check('a note inside a cell belongs to the table', r.note_block.get(1) == 1 and r.system_of(1) == 'main' and [x.get('n') for x in (y['l'] for y in r.note_runs(1) if 't' in y)] == [None, 'w-NoteB'])
spots = round_trip(r, 'table')
pane = in_pane(r, 'cells', spots)
if pane is not None:
    wrong = [(s, x) for s, x in zip(spots, pane['round']) if not x['node'] or x['back'] != s]
    check('caret in the pane, in every cell and back', not wrong, wrong[:3])
    check('the pane knows every paragraph of the table', all(i in pane['ids'] for i in cells), [i for i in cells if i not in pane['ids']])
    strip(r, 'cells')
    # הפסקה של הסמן, כשאין סימון שאפשר להראות: גם בתא
    at = r.id_at('body', [1, 0, 1, 1])
    check('the caret paragraph in a cell is one the pane knows', at == f'{tid}-0-1-1' and at in pane['ids'], at)
    at = r.id_at({'part': 1}, [0])
    check('and of a note in a cell: the paragraph of its mark', at == f'{tid}-0-1-1', at)

# הקלדה בתא: WordCraft מוסר רק את הפסקה, והקורא מעדכן רק אותה – כמו קריאה של כל המסמך
was = all_text(r)
here = {'story': 'body', 'path': [1, 0, 1, 1], 'off': 0}
typed, out = cli(src, [{'command': 'select.range', 'params': {'anchor': here, 'focus': here}}, {'command': 'text.insert', 'params': {'text': 'צ', 'raw': True}},
                       {'command': 'document.paragraph', 'params': {'story': 'body', 'path': here['path']}}], 'typed', True)
got = json.loads(re.search(r'^document\.paragraph: (.*)$', out, re.M)[1])['paragraph']
fast = read(src.with_suffix('.json'))
quick = fast.one('body', here['path'], got)
whole = read(src.with_suffix('.json'))
slow = whole.whole(typed.doc)
check('typing in a cell: only the table is sent', quick and list(quick['blocks']) == [tid] and slow and list(slow['blocks']) == [tid] and slow['order'] is None,
      [quick and list(quick['blocks']), slow and list(slow['blocks'])])
check('and the same as reading it all', quick and slow and quick['blocks'] == slow['blocks'])
check('and the letter is in that cell only', all_text(whole) == was | {f'{tid}-0-1-1': 'צ' + was[f'{tid}-0-1-1']})
# אחרי שינוי בתא, המזהים של הטבלה ושל התאים נשארים
check('ids stay after a change in a cell', list(places(whole)) == ids)

# שינויים מהחלונית בתוך תאים: החלפה, עיצוב, מחיקה בין שתי פסקאות של תא, הערה מסוגריים, ובטבלה שבתוך תא
c01, c011, c10, nested, c11 = (f'{tid}-{x}' for x in ('0-1-0', '0-1-1', '1-0-0', '1-0-1-0-1-0', '1-1-0'))
w1 = re.search(r'[א-ת]{3,}', was[c011])
e, _ = cli(src, Edits(r).change([{'id': c011, 'from': w1.start(), 'to': w1.end(), 'text': 'חדשה', 'was': w1[0]}]), 'cell-replace')
check('replace a word in a cell', all_text(e) == was | {c011: was[c011][:w1.start()] + 'חדשה' + was[c011][w1.end():]}, all_text(e)[c011])
w2 = list(re.finditer(r'[א-ת]{3,}', was[c11]))[1]
e, _ = cli(src, Edits(r).change([{'id': c11, 'from': w2.start(), 'to': w2.end(), 'look': {'b': True}}]), 'cell-bold')
bold = [x for item in e.items for b in item[2] if b['kind'] == 'table' for row in b['rows'] for c in row for p in c['paras'] for x in p['runs'] if x.get('l', {}).get('b')]
check('bold a word in a cell', all_text(e) == was and [x['t'] for x in bold] == [w2[0]], bold)
e, _ = cli(src, Edits(r).change([{'id': c01, 'from': 2, 'to': 3, 'last': c011, 'text': ''}]), 'cell-join')
got = all_text(e)
check('delete across two paragraphs of a cell', got.get(c01) == was[c01][:2] + was[c011][3:] and c011 not in got and {k: v for k, v in got.items() if k not in (c01, c011) and not k.startswith(tid + '-0-1')} == {k: v for k, v in was.items() if k not in (c01, c011) and not k.startswith(tid + '-0-1')},
      got.get(c01))
w3 = re.search(r'[א-ת]{3,}', was[c10])
e, _ = cli(src, Edits(r).change([{'id': c10, 'from': w3.start(), 'to': w3.end(), 'note': 'w-NoteB', 'parts': [{'t': 'טקסט ', 'l': {}}, {'t': 'מודגש', 'l': {'b': True}}]}]), 'cell-note')
new = [n for n in e.note_block if n not in r.note_block or all_text(e)[f'n{n}'] == 'טקסט מודגש']
check('text to a note inside a cell', len(e.note_block) == 3 and all_text(e)[c10] == was[c10][:w3.start()] + '\x02' + was[c10][w3.end():]
      and any(all_text(e)[f'n{n}'] == 'טקסט מודגש' and e.system_of(n) == 'w-NoteB' and e.note_block[n] == 1 for n in e.note_block), all_text(e)[c10])
e, _ = cli(src, Edits(r).change([{'id': nested, 'from': 0, 'to': 1, 'text': 'ק', 'was': was[nested][0]}]), 'nested-cell')
check('change a letter in a table inside a cell', all_text(e) == was | {nested: 'ק' + was[nested][1:]}, all_text(e).get(nested))
# כמה שינויים יחד, בגוף ובתאים: מהסוף להתחלה, וכל אחד במקומו
# בכל פסקה: אות בתחילתה; ובכל פסקה והערה (גם בהערה שבתא ובהערה הפנימית שבה) – המילה האחרונה מתחלפת
many, want = [], {}
for i in ids:
    last = list(re.finditer(r'[א-ת]{3,}', was[i]))[-1]
    many.append({'id': i, 'from': last.start(), 'to': last.end(), 'text': 'טטט', 'was': last[0]})
    want[i] = was[i][:last.start()] + 'טטט' + was[i][last.end():]
    if not i.startswith('n'):
        many.append({'id': i, 'from': 0, 'to': 0, 'text': 'ט'})
        want[i] = 'ט' + want[i]
e, _ = cli(src, Edits(r).change(many), 'many')
check('many changes at once, in the body, in cells and in notes', all_text(e) == want, [(k, v, all_text(e).get(k)) for k, v in want.items() if all_text(e).get(k) != v][:3])
check('and the inner note in the cell stays inner', [x['l'].get('n') for x in e.note_runs(1) if 't' in x] == [None, 'w-NoteB'], e.note_runs(1))

print('FAILED: ' + ', '.join(bad) if bad else 'all good')
sys.exit(bool(bad))
