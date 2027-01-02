"""לחיצה בעמוד המעומד בזמן שהחלונית עסוקה בשינוי, בלי חלון: python busy_click_check.py

העורך של החלונית (editor.js) רץ ב־node ושולח את השינוי ואת הלחיצות; הגשר עצמו (Bridge.do) מקבל אותם, והפקודות רצות
ב־wordcraft-cli. הלחיצה נשמרת עד שהשינוי נגמר, האחרונה קובעת, והסמן מגיע למקום שלחצו עליו גם כשהטקסט שלפניו השתנה.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'bridge'))
try:
    import windows  # noqa: F401
except (AttributeError, OSError):
    sys.modules['windows'] = types.ModuleType('windows')  # רק ב־Windows יש חלונות להזיז
import main
import wordxml
from reader import Reader
from text import moved
from wordxml import cell, note, para, ref, run, table, words

CLI = os.environ.get('WORDCRAFT_CLI') or next((ROOT / 'app').glob('*/wordcraft-cli.exe'))
tmp = Path(tempfile.mkdtemp())
bad = []


def check(what, ok, more=''):
    print('ok  ' if ok else 'FAIL', what, more if not ok else '')
    if not ok:
        bad.append(what)


class Engine:
    """WordCraft בלי חלון: המסמך בקובץ, והסמן כאן."""

    def __init__(self, doc):
        self.doc, self.sel, self.n = doc, {'story': 'body', 'path': [0], 'off': 0}, 0

    def run(self, command, **p):
        if command == 'document.selection':
            return {'anchor': self.sel, 'focus': self.sel}
        if command == 'select.range':
            self.anchor, self.sel = p['anchor'], p['focus']
            return {}
        steps = p['steps'] if command == 'ui.roshem' else [{'command': 'select.range', 'params': {'anchor': self.sel, 'focus': self.sel}}, {'command': command, 'params': p}]
        self.n += 1
        script, out = tmp / 'script.json', tmp / f'now{self.n}.json'
        script.write_text(json.dumps({'file': str(self.doc), 'commands': steps, 'save': [str(out)]}, ensure_ascii=False), encoding='utf-8')
        done = subprocess.run([str(CLI), 'run', '--script', str(script)], capture_output=True)
        if done.returncode:
            raise RuntimeError(done.stderr.decode()[:500])
        self.doc = out
        return {}


def bridge_on(doc):
    b = main.Bridge(None)
    b.channel = Engine(doc)
    b.read_all = lambda: (json.loads(Path(b.channel.doc).read_text(encoding='utf-8')), 0)
    b.refresh()
    return b


def after(b, pos):
    """הטקסט שאחרי הסמן, כמו שהוא ב־WordCraft עכשיו."""
    r = Reader()
    r.whole(b.read_all()[0])
    return r.stored(pos['story'], pos['path'])['text'].encode()[pos['off']:].decode()


W = wordxml.WORDS
BODY = (para(run(words(8))) + para(run(f'😀 {words(4, 8)}') + ref(1) + run(' ' + words(4, 12))) + para('') + para('') + para(run(words(6, 16)))
        + table([cell(para(run(words(3, 22)))), cell(para(run(words(2, 25))))]) + para(run('בַּיִת סֵפֶר דֶּרֶךְ')))
doc = wordxml.write(CLI, tmp / 'doc.docx', BODY, {1: note('FootnoteText', [(f' {words(5, 3)}', '')])}).with_suffix('.json')
first = bridge_on(doc)
message = tmp / 'message.json'
message.write_text(json.dumps(first.reader.everything(), ensure_ascii=False), encoding='utf-8')
texts = {id: text for i in range(len(first.reader.items)) for id, text in first.reader.texts(i)}


def at(word, more=0):
    """המקום בעימוד של תחילת המילה, ואחריה עוד more תווים."""
    id, text = next((id, t) for id, t in texts.items() if t and word in t)
    return {'id': id, 'unit': main.size(text[:text.index(word)]) + more}


def swap(word, text):
    p = at(word)
    return {'id': p['id'], 'from': p['unit'], 'to': p['unit'] + len(word), 'text': text}


empty = [id for id, t in texts.items() if t == '']
LONG = 'מילהארוכהמאוד'
far, near = at(W[19]), at(W[5])
join = {'id': empty[0], 'from': 0, 'last': empty[1], 'to': 0, 'text': ''}
CASES = [
    # שם, השינוי, הלחיצות, ומה צריך לעמוד אחרי הסמן
    ('in the same paragraph, after the changed word', [swap(W[1], LONG)], [{'anchor': near}], words(3, 5)),
    ('before the changed word', [swap(W[6], LONG)], [{'anchor': near}], f'{W[5]} {LONG} {W[7]}'),
    ('between two changes in one paragraph', [swap(W[1], LONG), swap(W[7], '')], [{'anchor': near}], f'{W[5]} {W[6]} '),
    ('on the changed word itself', [swap(W[5], LONG)], [{'anchor': near | {'unit': near['unit'] + 2}}], f' {W[6]} {W[7]}'),
    ('at the start of the changed word', [swap(W[5], LONG)], [{'anchor': near}], f'{LONG} {W[6]} {W[7]}'),
    ('a word that came in right before the click', [{'id': near['id'], 'from': near['unit'], 'to': near['unit'], 'text': f'{LONG} '}], [{'anchor': near}], words(3, 5)),
    ('the last of three clicks', [swap(W[1], LONG)], [{'anchor': far}, {'anchor': at(W[13])}, {'anchor': near}], words(3, 5)),
    ('another paragraph', [swap(W[1], LONG)], [{'anchor': far}], words(3, 19)),
    ('after a mark and a character that is two units', [swap(W[8], LONG)], [{'anchor': at(W[13])}], words(3, 13)),
    ('a paragraph after one that was removed', [join], [{'anchor': far}], words(3, 19)),
    ('a cell, when a paragraph before the table was removed', [join], [{'anchor': at(W[23])}], words(2, 23)),
    ('in a note', [swap(W[1], LONG)], [{'anchor': {'id': 'n1', 'unit': len(W[3]) + 1}}], words(4, 4)),
    ('a note that changed', [{'id': 'n1', 'from': 0, 'to': len(W[3]), 'text': LONG}], [{'anchor': {'id': 'n1', 'unit': len(W[3]) + 1}}], words(4, 4)),
    ('a click when nothing is being changed', [], [{'anchor': far}], words(3, 19)),
]
asks = tmp / 'cases.json'
asks.write_text(json.dumps([{'edits': e, 'clicks': c} for _, e, c, _ in CASES], ensure_ascii=False), encoding='utf-8')
done = subprocess.run([shutil.which('node'), str(ROOT / 'tests/busy_click_node.mjs'), str(ROOT / 'pane'), str(message), str(asks)], capture_output=True)
if done.returncode:
    sys.exit(done.stderr.decode()[:800])
for (name, edits, clicks, want), got in zip(CASES, json.loads(done.stdout)):
    places = [m for m in got['sent'] if m['type'] == 'place']
    check(f'{name}: one click is sent, and only after the change', len(places) == 1 and got['early'] == 1 and got['together'] == 1, [got['early'], got['sent']])
    b = bridge_on(doc)
    try:
        for m in got['sent']:
            b.do(m)
        found = after(b, b.channel.sel)
    except Exception as e:  # כל שגיאה כאן היא הודעה למשתמש במקום סמן
        found = repr(e)
    check(f'{name}: the caret is where the click was', bool(places) and found == want, [found, want])

# סימון בגרירה, קדימה ואחורה
a, z = near, near | {'unit': near['unit'] + len(W[5])}
for name, one, two in (('a selection', a, z), ('a selection from its end', z, a)):
    b = bridge_on(doc)
    b.do({'type': 'change', 'edits': [swap(W[1], LONG)]})
    b.do({'type': 'place', 'anchor': one, 'head': two, 'was': {near['id']: texts[near['id']]}})
    ends = sorted([b.channel.anchor['off'], b.channel.sel['off']])
    text = f'{W[0]} {LONG} {words(6, 2)}'.encode()
    check(f'{name} stays on the same word', text[ends[0]:ends[1]].decode() == W[5] and (b.channel.anchor['off'] < b.channel.sel['off']) == (one is a), ends)

# הפסקה שלחצו עליה נמחקה: אין לאן להעביר את הסמן, והוא נשאר במקומו בלי הודעת שגיאה
b = bridge_on(doc)
b.do({'type': 'change', 'edits': [join]})
was = b.channel.sel
b.do({'type': 'place', 'anchor': {'id': 'b999', 'unit': 3}, 'head': None, 'was': {'b999': 'פסקה שכבר אינה'}})
b.do({'type': 'place', 'anchor': {'id': 'n9', 'unit': 3}, 'head': None, 'was': {'n9': 'הערה שכבר אינה'}})
check('a click on text that is gone leaves the caret', b.channel.sel == was, b.channel.sel)
# שתי פסקאות זהות: אי אפשר לדעת על איזו לחצו, ולא מנחשים
b = bridge_on(doc)
was = b.channel.sel
b.do({'type': 'place', 'anchor': {'id': 'b999', 'unit': 0}, 'head': None, 'was': {'b999': ''}})
check('a click that fits no paragraph for certain leaves the caret', b.channel.sel == was, b.channel.sel)

# פסקה ענקית עם מאות שינויים, ומילים שחוזרות בה הרבה: כל מקום נשאר על אותה מילה, בלי לעצור את הגשר
long = [W[k * k % 7] for k in range(40000)]
new = [LONG if k % 50 == 7 else '' if k % 50 == 30 else w for k, w in enumerate(long)]
start = time.monotonic()
for k in (3, 20, 20011, 39999):
    old, now = (main.size(' '.join([*x[:k], ''])) for x in (long, new))
    got = moved(' '.join(long), ' '.join(new), old)
    check(f'a huge paragraph with 1600 changes, word {k}', got == now, [got, now])
check('and it does not hold the bridge', time.monotonic() - start < 4, time.monotonic() - start)
# קטע גדול שהוחלף כולו: מה שלפניו ומה שאחריו נשמרים
one, two = ' '.join(W[:9]), ' '.join(W[9:18])
a, b = f'{one} {"אב " * 200}{two}', f'{one} {"גדה " * 300}{two}'
check('a large part that was replaced', [moved(a, b, k) for k in (5, len(a) - 5, len(one) + 50)] == [5, len(b) - 5, len(b) - len(two) - 1], [moved(a, b, k) for k in (5, len(a) - 5, len(one) + 50)])
check('no text at all, before or after', [moved('', 'אב', 0), moved('אב', '', 1), moved('', '', 0)] == [2, 0, 0], [moved('', 'אב', 0), moved('אב', '', 1)])

print('all good' if not bad else f'{len(bad)} failed')
sys.exit(1 if bad else 0)
