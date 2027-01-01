"""כל תוצאות החיפוש מסומנות גם בדפי הכתיבה: python find_marks_check.py

החיפוש עצמו (match.js) והעורך (editor.js) רצים ב־node על מה שהגשר שולח (find_marks_node.mjs). מה שהעורך שולח עובר
בגשר (Reader.found_in) ומגיע ל־wordcraft-cli בפקודה view.markFound. נבדק: כל תוצאה מסומנת, בגוף, בתא, בהערה, בהערה
פנימית, בשדה, בטקסט מנוקד ובין פסקאות; הסימון הוא בדיוק של הטקסט שנמצא; המסמך, ההיסטוריה והקובץ לא משתנים; פסקה
שהשתנתה אינה מסומנת במקומות הישנים; וסגירת החיפוש מוחקת הכול. הגשר נבדק מול ערוץ מדומה: שורה ארוכה מדי נחלקת,
ו־WordCraft בלי הפקודה (הרשמי) לא מפריע לחיפוש.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'bridge'))
try:
    import windows  # noqa: F401
except (AttributeError, OSError):
    sys.modules['windows'] = types.ModuleType('windows')  # רק ב־Windows יש חלונות להזיז
import main
from channel import CommandError
from reader import Reader
from text import MARK, byte_ranges, off_at, units_in
import wordxml
from wordxml import cell, note, para, ref, run, table, words

CLI = os.environ.get('WORDCRAFT_CLI') or next((ROOT / 'app').glob('*/wordcraft-cli.exe'))
PANE, NODE = ROOT / 'pane', shutil.which('node')
tmp = Path(tempfile.mkdtemp())
os.environ['ROSHEM_TEMPLATES'] = str(tmp)  # לא התבניות של מי שמריץ
bad = []
DOTTED = 'ס\u05b5פ\u05b6ר'  # ספר, בניקוד


def check(what, ok, more=''):
    print('ok  ' if ok else 'FAIL', what, more if not ok else '')
    if not ok:
        bad.append(what)


def finish():
    print('FAILED: ' + ', '.join(bad) if bad else 'all good')
    sys.exit(bool(bad))


def document():
    """ספר בכל מקום שיש בו טקסט: גוף (גם מנוקד, אחרי תו שהוא שניים ב־JavaScript, ובתוך שדה), תא, הערה והערה פנימית."""
    field = f'<w:fldSimple w:instr=" DOCPROPERTY Subject ">{run("גשר ספר נהר")}</w:fldSimple>'
    body = (para(run(words(5)) + ref(1) + run(f' ספר {words(3, 4)} {DOTTED} ענן'))
            + para(run('\U0001d11e ספר ') + '<w:bookmarkStart w:id="1" w:name="a"/>' + run('ספר') + '<w:bookmarkEnd w:id="1"/>' + run(' סוף'))
            + para(run('לפני ') + field + run(' אחרי'))
            + table([cell(para(run(f'{words(2, 7)} ספר')), para(run('ספר שני בתא'))), cell(para(run('בלי')) + '')])
            + para(run('עיר')) + para(run(words(4, 3) + ' ספר')) + para(run('ספר ' + words(4, 9))))
    notes = {1: note('FootnoteText', [(' ספר בהערה ', ''), ('ספר פנימי', 'InB')], [('פסקה שנייה בהערה ובה ספר', '')])}
    return wordxml.write(CLI, tmp / 'find.docx', body, notes)


def cli(file, commands, name):
    """הפקודות ב־wordcraft-cli: התוצאה של כל אחת, והמסמך שנשמר."""
    script, saved = tmp / f'{name}.script.json', tmp / f'{name}.out.json'
    script.write_text(json.dumps({'file': str(file), 'commands': commands, 'save': [str(saved)]}, ensure_ascii=False), encoding='utf-8')
    r = subprocess.run([str(CLI), 'run', '--script', str(script), '--print'], capture_output=True)
    if r.returncode:
        raise RuntimeError(r.stderr.decode()[:300])
    text, at, out = r.stdout.decode(), 0, []
    while (at := text.find('{', at)) >= 0:
        value, at = json.JSONDecoder().raw_decode(text, at)
        out.append(value)
    return out, saved.read_text(encoding='utf-8')


def covered(r, paras):
    """הטקסט שהבתים האלה מסמנים."""
    out = []
    for p in paras:
        b = r.stored(p['story'], p['path'])
        raw = b['text'].encode()
        out += [raw[a:z].decode() for a, z in p['at']]
    return out


# ---- המרת המקומות: כמו off_at, בכל תו ובכל אורך
mixed = {'text': f'אב{MARK}𝄞גד{MARK}ab\nהוז', 'runs': [{'len': len('אב'.encode())}, {'len': 3}, {'len': len('𝄞ג'.encode())}, {'len': len(f'ד{MARK}ab\nהוז'.encode())}],
         'objects': [{'type': 'bookmarkStart'}, {'type': 'field', 'result': 'חמש אותיות'}]}
n = units_in(mixed)
wrong = []
whole = [u for u in range(n + 1) if u != 3]  # 3 הוא באמצע התו הכפול
for a in whole:
    for z in [u for u in whole if u > a]:
        got = byte_ranges(mixed, [(a, z)])[0]
        # סוף של קטע הוא כמו off_at. בתוך השדה (תו אחד ב־WordCraft) הקטע מתרחב לכל השדה
        inside = 6 < z < 6 + len('חמש אותיות')
        if got is None or (not inside and got[1] != off_at(mixed, z)):
            wrong.append((a, z, got))
check('positions convert as they do one by one', not wrong, wrong[:3])
many = [(a, z) for a in whole for z in whole if a < z][::-1]
check('and together, in any order, as each alone', byte_ranges(mixed, many) == [byte_ranges(mixed, [r])[0] for r in many])

# ---- מהחיפוש ועד WordCraft
if not NODE or not (PANE / 'editor.js').is_file():
    print('SKIP: no node, or pane\\ was not built (python build-pane.py)')
    finish()
src = document()
r = Reader()
r.whole(json.loads(src.with_suffix('.json').read_text(encoding='utf-8')))
plain = {'nikud': True, 'where': '', 'fmt': {}}
asks = [['ספר', plain], ['ספר^pספר', plain], ['אין כזה', plain], ['ר', plain], ['ספר', plain | {'nikud': False}]]
(tmp / 'msg.json').write_text(json.dumps(r.everything(), ensure_ascii=False), encoding='utf-8')
(tmp / 'asks.json').write_text(json.dumps(asks, ensure_ascii=False), encoding='utf-8')
done = subprocess.run([NODE, str(ROOT / 'tests/find_marks_node.mjs'), str(PANE), str(tmp / 'msg.json'), str(tmp / 'asks.json')], capture_output=True)
if done.returncode:
    raise RuntimeError(done.stderr.decode()[:800])
pane = json.loads(done.stdout)
first = pane['searches'][0]
check('the word is found in the body, a field, a cell and a note', len(first['hits']) >= 11, len(first['hits']))
for s in pane['searches']:
    want = [{k: h.get(k) for k in ('id', 'last', 'from', 'to')} for h in s['hits']]
    got = [{k: h.get(k) for k in ('id', 'last', 'from', 'to')} for h in s['sent'][-1]['hits']] if s['sent'] else None
    check(f'"{s["q"]}": the editor asks to mark every result, not only the first', want == got, (len(want), got and len(got)))
check('closing the search clears the marks, once', [m['hits'] for m in pane['closed']] == [[]], pane['closed'])
check('fast typing: one request at a time, and the last one is the current search', pane['fast']['together'] == 1 and pane['fast']['last'] == 5, pane['fast'])

paras = r.found_in(first['hits'])
marks = covered(r, paras)
bare = lambda t: ''.join(ch for ch in t if not '\u0591' <= ch <= '\u05c7')
check('every result is marked, and exactly the text that was found', sorted(bare(m) for m in marks) == sorted([MARK] + ['ספר'] * (len(first['hits']) - 1)), marks)
where = {'note' if isinstance(p['story'], dict) else 'cell' if len(p['path']) > 1 else 'body' for p in paras}
check('in the body, in a cell and in a note', where == {'body', 'cell', 'note'}, where)
across = pane['searches'][1]
got = covered(r, r.found_in(across['hits']))
check('a result that runs from one paragraph into the next is marked in both', across['hits'] and got == ['ספר'] * 2 * len(across['hits']), (len(across['hits']), got))

mark = lambda paras, **more: {'command': 'view.markFound', 'params': {'paras': paras} | more}
ask = {'command': 'view.markFound', 'params': {'list': True}}
try:
    (made, listed), saved = cli(src, [mark(paras), ask], 'marked')
except (RuntimeError, ValueError) as e:
    check('WordCraft marks them (view.markFound)', False, e)
    finish()
_, as_it_was = cli(src, ['edit.undoHistory'], 'plain')  # פקודה שלא משנה דבר: בלי אף פקודה התוכנה לא שומרת
flat = lambda ps: sorted((json.dumps(p['story']), p['path'], p['at']) for p in ps)
check('WordCraft marks them', made == {'marked': len(first['hits']), 'dropped': 0} and flat(listed['paras']) == flat(paras), (made, listed))
# שתי השמירות נעשות בזו אחר זו, ושעה שנכתבת בקובץ יכולה להתחלף ביניהן. כל הבדל אחר מודפס במקום שבו הוא מתחיל
timeless = lambda text: re.sub(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d+)?', 'TIME', text)
one, two = timeless(saved), timeless(as_it_was)
apart = next((i for i, (x, y) in enumerate(zip(one, two)) if x != y), min(len(one), len(two)))
check('and the file that is saved is the same as without them', one == two, (one[max(0, apart - 80):apart + 80], two[max(0, apart - 80):apart + 80]))
spot = {'command': 'caret.set', 'params': {'pos': {'story': 'body', 'path': paras[0]['path'], 'off': 0}}}
_, one, _, two, _, three, history = cli(src, [spot, mark(paras), ask, {'command': 'text.insert', 'params': {'text': 'x'}}, ask, 'edit.undo', ask, 'edit.undoHistory'], 'edited')[0][-7:]
rest = [p for p in paras if p['path'] != paras[0]['path'] or p['story'] != 'body']
check('typing in a paragraph hides its old marks and only its own', flat(two['paras']) == flat(rest), two)
check('undoing the typing brings them back', flat(three['paras']) == flat(paras), three)
check('marking is not a step to undo', history['depth'] == 0, history)
old = [dict(paras[0], len=paras[0]['len'] + 1)] + paras[1:]
(late, none, empty), _ = cli(src, [mark(old), mark([]), ask], 'late')
check('a paragraph that changed since the bridge read it is not marked', late == {'marked': len(first['hits']) - len(paras[0]['at']), 'dropped': len(paras[0]['at'])}, late)
check('an empty list clears', none['marked'] == 0 and empty['paras'] == [], (none, empty))


# ---- הגשר מול ערוץ מדומה
class Fake:
    def __init__(self, answer=None):
        self.asked, self.answer, self.run = [], answer, None

    def many(self, requests, quiet=False):
        self.asked.append([p for _, p in requests])
        if self.answer:
            raise CommandError(self.answer)
        return [{} for _ in requests]


def bridge(channel):
    b = main.Bridge(None)
    b.reader, b.channel, b.document = r, channel, 7
    return b


b = bridge(Fake())
b.do({'type': 'found', 'edition': 0, 'hits': first['hits']})
sent = [p['params'] for p in b.channel.asked[0]]
check('the bridge sends them for this document only', flat(sent[0]['paras']) == flat(paras) and b.channel.asked[0][0]['doc'] == 7, sent)
main.LONGEST, kept = 400, main.LONGEST
b.do({'type': 'found', 'edition': 0, 'hits': first['hits']})
main.LONGEST = kept
parts = [p['params'] for p in b.channel.asked[1]]
check('a long list goes in several lines, and the first replaces what was', len(parts) > 1 and [p['add'] for p in parts] == [False] + [True] * (len(parts) - 1)
      and flat(sum((p['paras'] for p in parts), [])) == flat(paras), len(parts))
page = b.join()
check('a page that is loaded again starts without marks', b.channel.asked[-1][0]['params'] == {'paras': [], 'add': False}, b.channel.asked[-1])
count = len(b.channel.asked)
b.unmark()
check('and nothing is sent when there is nothing to clear', len(b.channel.asked) == count)
b = bridge(Fake('unknown command `view.markFound`'))
b.do({'type': 'found', 'edition': 0, 'hits': first['hits']})
b.do({'type': 'found', 'edition': 0, 'hits': first['hits']})
check('a WordCraft without the command is asked once, and the search goes on', len(b.channel.asked) == 1, len(b.channel.asked))
check('and nothing is worked out again for it', b.found == [])
# החלפה: הבקשה יצאה מחיפוש בטקסט הקודם, ומגיעה כשהגשר כבר מחזיק את החדש. האורך אז נכון, והמקומות לא
b = bridge(Fake())
page = b.join()
b.send({'blocks': []}, 0)
now = page.get_nowait()
while now['type'] != 'document' or 'whole' in now['data']:
    now = page.get_nowait()
b.do({'type': 'found', 'edition': now['edition'] - 1, 'hits': first['hits']})
check('results of a search in the text before a change are not marked', b.channel.asked == [], b.channel.asked)
b.do({'type': 'found', 'edition': now['edition'], 'hits': first['hits']})
check('and those of the search after it are', len(b.channel.asked) == 1)
finish()
