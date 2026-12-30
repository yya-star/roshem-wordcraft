"""השינויים של כלי הטקסט, בלי חלון: python edits_check.py <docx> – הפקודות רצות ב־wordcraft-cli, והתוצאה מושווית לצפוי."""
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'bridge'))
from edits import Edits, shown
from reader import Reader

CLI = os.environ.get('WORDCRAFT_CLI') or next((ROOT / 'app').glob('*/wordcraft-cli.exe'))
tmp = Path(tempfile.mkdtemp())
src = Path(sys.argv[1]).resolve()
bad = []


def run(file, commands, name):
    script = tmp / 's.json'
    script.write_text(json.dumps({'file': str(file), 'commands': commands, 'save': [str(tmp / f'{name}.json'), str(tmp / f'{name}.docx')]}, ensure_ascii=False), encoding='utf-8')
    r = subprocess.run([str(CLI), 'run', '--script', str(script)], capture_output=True)
    if r.returncode:
        raise RuntimeError(r.stderr.decode()[:500])
    return read(tmp / f'{name}.json')


def read(path):
    r = Reader()
    r.whole(json.loads(path.read_text(encoding='utf-8')))
    return r


def all_text(r):
    """מזהה ← הטקסט שהחלונית רואה, לפי הסדר."""
    out = {}
    for i, b in enumerate(r.doc['body']):
        for path, p in r.paras_in([b]):
            id = r.items[i][0] + ''.join(f'-{k}' for k in path[1:])
            out[id] = shown(p)
    for n in r.note_block:
        out[f'n{n}'] = '\r'.join(shown(p, n) for p in r.note_paras(n))[r.skips.get(n, 0):]
    return out


def check(what, ok, more=''):
    print('ok  ' if ok else 'FAIL', what, more if not ok else '')
    if not ok:
        bad.append(what)


subprocess.run([str(CLI), 'convert', str(src), str(tmp / 'a.json')], check=True, capture_output=True)
a = read(tmp / 'a.json')
was = all_text(a)

# החלפה בכל מקום: מילה של שלוש אותיות ומעלה, בגוף ובהערות, באורך אחר
edits, want = [], {}
forms = {a.items[i][0] for i, b in enumerate(a.doc['body']) if any((o.get('control') or {}).get('showingPlaceholder') for _, p in a.paras_in([b]) for o in p.get('objects') or [])}
for id, text in was.items():
    found = [m for m in re.finditer(r'[א-ת]{3,}', text)][::3]
    out = text
    for m in found:
        edits.append({'id': id, 'from': m.start(), 'to': m.end(), 'text': 'חדש״ה', 'was': m[0]})
    for m in reversed(found):
        out = out[:m.start()] + 'חדש״ה' + out[m.end():]
    want[id] = out
b = run(src, Edits(a).change(edits), 'b')
now = all_text(b)
diff = [(k, want[k][:80], now.get(k, '')[:80]) for k in want if want[k] != now.get(k) and k not in forms]
if forms:
    prompts = [r['t'] for f in forms for p in b.items[b.index[f]][2] for r in p.get('runs', []) if (r.get('l') or {}).get('cs', '').lower() == 'placeholder text']
    check('form prompts stay', bool(prompts) and not any('חדש״ה' in t for t in prompts), prompts)
check(f'replace {len(edits)} words', not diff, diff[:2])
kept = lambda r: [(o['type'], o.get('name') or o.get('id')) for x in r.doc['body'] for _, p in r.paras_in([x]) for o in p.get('objects') or []]
check('objects kept', kept(a) == kept(b))

# מחיקת תו, ועיצוב של מילה
body = [id for id in was if not id.startswith('n') and len(was[id]) > 60 and '\x02' in was[id]]
if len(body) < 2:
    print('no long paragraphs with notes, only the first checks')
    sys.exit(bool(bad))
id = body[0]
word = next(m for m in re.finditer(r'[א-ת]{4,}', was[id]) if m.start() > 5)
c = run(src, Edits(a).change([{'id': id, 'from': word.start(), 'to': word.start() + 1, 'text': '', 'was': word[0][0]}]), 'c')
check('delete a letter', all_text(c)[id] == was[id][:word.start()] + was[id][word.start() + 1:])
d = run(src, Edits(a).change([{'id': id, 'from': word.start(), 'to': word.end(), 'look': {'b': True, 'z': 17, 'f': 'Arial'}}]), 'd')
runs = [r for r in d.items[d.index[id]][2][0]['runs'] if r.get('l', {}).get('z') == 17]
check('format a word', ''.join(r['t'] for r in runs) == word[0] and all(r['l'].get('b') and r['l'].get('f') == 'Arial' for r in runs) and all_text(d)[id] == was[id], runs)

# סוגריים להערה עם מודגש, ובחזרה
system = next((s['id'] for s in a.systems() if not s['main']), 'main')
e = run(src, Edits(a).change([{'id': id, 'from': word.start(), 'to': word.end(), 'note': system, 'parts': [{'t': 'טקסט ', 'l': {}}, {'t': 'מודגש', 'l': {'b': True}}, {'t': ' וסוף', 'l': {}}]}]), 'e')
text = all_text(e)
new = [n for n in e.note_block if text[f'n{n}'] == 'טקסט מודגש וסוף']
check('text to a note', len(new) == 1 and text[id] == was[id][:word.start()] + '\x02' + was[id][word.end():], [text[id][:60], len(new)])
if new:
    look = [(r['t'], bool(r['l'].get('b'))) for r in e.note_runs(new[0])]
    check('its system and bold', e.system_of(new[0]) == system and look == [('טקסט ', False), ('מודגש', True), (' וסוף', False)], [e.system_of(new[0]), look])
at = was[id].index('\x02')
f = run(src, Edits(a).change([{'id': id, 'from': at, 'to': at + 1, 'parts': [{'t': ' (', 'l': None}, {'t': 'מתוך', 'l': {'b': True}}, {'t': ')', 'l': None}]}]), 'f')
check('a note to text', all_text(f)[id] == was[id][:at] + ' (מתוך)' + was[id][at + 1:] and len(f.note_block) == len(a.note_block) - 1, all_text(f)[id][at - 5:at + 20])

# ליטוש: נשמר, משתנה ויורד, והטקסט נשאר
g = run(src, Edits(a).polish([{'id': id, 'values': {'n': 2, 't': -6}}]), 'g')
i = a.index[id]
check('polish', g.polished(i)['values'] == {'n': 2, 't': -6} and all_text(g) == was, g.polished(i))
h = run(tmp / 'g.docx', Edits(read(tmp / 'g.json')).polish([{'id': id, 'values': {'n': 0, 'b': 1}}]), 'h')
check('polish after a save', h.polished(i)['values'] == {'t': -6, 'b': 1} and all_text(h) == was, h.polished(i))
k = run(tmp / 'g.docx', Edits(read(tmp / 'g.json')).change([{'id': id, 'from': 0, 'to': 1, 'text': 'צ', 'was': was[id][0]}]), 'k')
check('polish stays when the first letter changes', k.polished(i)['values'] == {'n': 2, 't': -6} and all_text(k)[id][0] == 'צ')

# מפתח
term = {'term': 'ערך: "א"', 'sub': 'משנה', 'see': ''}
m = run(src, Edits(a).add_terms([{'id': id, 'unit': word.start()}, {'id': body[1], 'unit': 3}], term), 'm')
kept_term = term | {'term': 'ערך: ״א״'}
ours = lambda r: [x['xe'] for item in r.items for p in item[2] for x in p.get('runs', []) if x.get('xe') == kept_term]
terms = ours(m)
check('index entries', terms == [kept_term, kept_term] and all_text(m) == was, terms)
o = run(tmp / 'm.docx', Edits(read(tmp / 'm.json')).drop_term(kept_term), 'o')
check('and without them', not ours(o) and all_text(o) == was)
hidden = [r for x in m.doc['body'] for _, p in m.paras_in([x]) for r in p['runs'] if (r.get('props') or {}).get('hidden')]
check('the entries are not hidden', len(hidden) == len([r for x in a.doc['body'] for _, p in a.paras_in([x]) for r in p['runs'] if (r.get('props') or {}).get('hidden')]))
print('FAILED: ' + ', '.join(bad) if bad else 'all good')
sys.exit(bool(bad))
