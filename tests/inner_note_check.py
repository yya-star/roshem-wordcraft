"""הערה בתוך הערה והזזת ציון – מ־WordCraft עצמו. python inner_note_check.py

הפקודות references.innerNote ו־references.moveNote רצות ב־wordcraft-cli (שלנו; ברשמי אין אותן), המסמך נשמר,
והגשר (bridge/reader.py) קורא אותו: ההערה הפנימית נקראת עם המערכת שלה, והציון שזז שומר על ההערה ועל המערכת שלה.
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'bridge'))
from reader import Reader
import wordxml
from wordxml import note, para, ref, run, words

CLI = os.environ.get('WORDCRAFT_CLI') or next((ROOT / 'app').glob('*/wordcraft-cli.exe'))
tmp = Path(tempfile.mkdtemp())
bad = []


def check(what, ok, more=''):
    print('ok  ' if ok else 'FAIL', what, more if not ok else '')
    if not ok:
        bad.append(what)


def read(path):
    r = Reader()
    r.whole(json.loads(Path(path).read_text(encoding='utf-8')))
    return r


def cli(file, commands, name):
    """פקודות ב־wordcraft-cli, ושמירה ל־docx; הקריאה – מה־docx שנשמר, כמו שהגשר פותח אותו."""
    script = tmp / f'{name}.script.json'
    script.write_text(json.dumps({'file': str(file), 'commands': commands, 'save': [str(tmp / f'{name}.docx')]}, ensure_ascii=False), encoding='utf-8')
    r = subprocess.run([str(CLI), 'run', '--script', str(script), '--print'], capture_output=True)
    if r.returncode:
        raise RuntimeError(r.stderr.decode()[:800])
    subprocess.run([str(CLI), 'convert', str(tmp / f'{name}.docx'), str(tmp / f'{name}.json')], check=True, capture_output=True)
    return read(tmp / f'{name}.json'), r.stdout.decode()


def end_of(r, n):
    """המקום בסוף ההערה n (בבתים של UTF-8, כמו ב־WordCraft)."""
    last = len(r.doc['parts'][str(n)]['blocks']) - 1
    return {'story': {'part': n}, 'path': [last], 'off': len(r.doc['parts'][str(n)]['blocks'][last]['text'].encode('utf-8'))}


def caret(at):
    return {'command': 'select.range', 'params': {'anchor': at, 'focus': at}}


def inner_of(r, n):
    """הטקסט של כל הערה פנימית בהערה n, עם המערכת שלה."""
    return [(x['t'], x['l']['n']) for x in r.note_runs(n) if 't' in x and x['l'].get('n')]


def marks(r):
    """ההערות לפי סדר הציונים בגוף – הסדר שבו הן ממוספרות."""
    out = []

    def walk(x):
        if isinstance(x, dict):
            if 'note' in x and 'sys' in x:
                out.append(x['note'])
                return
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    for item in r.items:
        walk(item[2])
    return out


# מסמך עם מערכת "ביאורים" (וסגנונות ההערה הפנימית שלה ושל הערות השוליים), והערה אחת שלה
src = wordxml.write(CLI, tmp / 'src.docx', para(run(words(4) + ' ') + ref(1) + run(' ' + words(3, 4))), {1: note('NoteB', [(' ' + words(3, 8) + ' ', '')])})
r = read(src.with_suffix('.json'))
body_end = {'story': 'body', 'path': [0], 'off': len(r.doc['body'][0]['text'].encode('utf-8'))}
B, M = words(2, 12), words(2, 14)
SRC_INNER, PLAIN = words(2, 16), words(1, 18)
steps = [
    # הערה פנימית של "ביאורים" בהערה של "ביאורים": הסגנון שכבר במסמך
    caret(end_of(r, 1)), {'command': 'references.innerNote', 'params': {'system': 'ביאורים', 'text': B}},
    # מערכת חדשה, "מקורות", בלי סגנון של הערה פנימית: הפקודה יוצרת אותו
    caret(body_end), {'command': 'styles.create', 'params': {'name': 'רושם – מקורות', 'basedOn': 'FootnoteText', 'fromSelection': False}},
    {'command': 'para.style', 'params': {'style': 'Normal'}},
    {'command': 'references.footnote', 'params': {'style': 'רושם – מקורות', 'text': words(3, 20) + ' '}},
    {'command': 'references.innerNote', 'params': {'system': 'מקורות', 'text': SRC_INNER}},
    # ושל הערות השוליים הרגילות, באותה הערה, מיד אחריה
    {'command': 'references.innerNote', 'params': {'system': 'main', 'text': PLAIN}},
]
e, out = cli(src, steps, 'inner')
ours = {s['name']: s['id'] for s in e.systems()}
check('the new system is a system the bridge knows', 'רושם – מקורות' in ours, ours)
new = next((n for n in e.note_block if n != 1), None)
check('a note inside a note of the same system', inner_of(e, 1) == [(B, 'w-NoteB')], inner_of(e, 1))
check('and the outer note keeps its system and its text', e.system_of(1) == 'w-NoteB' and words(3, 8) in ''.join(x.get('t', '') for x in e.note_runs(1)))
check('inner notes of a new system and of the plain footnotes, in a note of that new system',
      new is not None and e.system_of(new) == ours.get('רושם – מקורות') and inner_of(e, new) == [(SRC_INNER, ours.get('רושם – מקורות')), (PLAIN, 'main')],
      new is not None and inner_of(e, new))
check('the order of the marks', marks(e) == ['n1', f'n{new}'], marks(e))

# בגוף אי אפשר: הודעה ברורה, ולא הצלחה מדומה
script = tmp / 'refused.script.json'
script.write_text(json.dumps({'file': str(src), 'commands': [caret(body_end), {'command': 'references.innerNote', 'params': {'system': 'ביאורים', 'text': 'x'}}]}, ensure_ascii=False), encoding='utf-8')
no = subprocess.run([str(CLI), 'run', '--script', str(script)], capture_output=True)
check('an inner note outside a note is refused', no.returncode != 0 and b'inside a note' in no.stdout + no.stderr, (no.returncode, (no.stdout + no.stderr)[-300:]))

# הזזת הציון של ההערה החדשה לתחילת הטקסט: עכשיו היא הראשונה, והיא אותה הערה – הטקסט, המערכת וההערות הפנימיות שבה.
# בשמירה ההערות ממוספרות מחדש לפי סדר הציונים, ולכן משווים לפי הסדר ולא לפי המספר
was = [(e.system_of(int(n[1:])), e.note_runs(int(n[1:]))) for n in marks(e)]
f, _ = cli(tmp / 'inner.docx', [{'command': 'references.moveNote', 'params': {'id': new, 'to': {'story': 'body', 'path': [0], 'off': 0}}}], 'moved')
now = [(f.system_of(int(n[1:])), f.note_runs(int(n[1:]))) for n in marks(f)]
check('the moved mark is numbered first now, and each note keeps its text, its system and its inner notes', now == was[::-1], [x[0] for x in now])
text = lambda r: ''.join(x['t'] for x in r.items[0][2][0]['runs'] if 't' in x) if r.items[0][2] and 'runs' in r.items[0][2][0] else None
check('and the text around the marks is as it was', text(f) == text(e), (text(e), text(f)))

print('FAILED: ' + ', '.join(bad) if bad else 'all good')
sys.exit(bool(bad))
