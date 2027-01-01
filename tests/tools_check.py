"""כלי הטקסט מקצה לקצה, בלי דפדפן: python tools_check.py [docx...]

הכלים עצמם (tools.js, checks.js) רצים ב־node על מה שהגשר שולח (tools_node.mjs), השינויים שלהם עוברים ב־Edits
וב־wordcraft-cli, והמסמך שיוצא נקרא שוב ומושווה למה שהכלי התכוון אליו: ניקוי (כל הכללים, גם בהערות),
התיקונים של הבדיקה לפני הדפסה (גרש וגרשיים בשתי צורות), ומילים ראשונות מודגשות. כל אות שהכלי לא נגע בה נשארת.
שינוי שנמשך לפסקה אחרת, על מסמך שהשתנה אחרי שהחלונית קראה אותו: נעצר, ולא מוחק את מה שנכתב בינתיים.
בלי ארגומנטים: מסמך מלוכלך שנבנה כאן (גוף, טבלה, הערות, הערה בתוך הערה), הדוגמה ומסמך העומס.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'bridge'))
from edits import Changed, Edits, Refused, shown
from reader import Reader
import wordxml
from wordxml import cell, note, para, ref, run, table, words

CLI = os.environ.get('WORDCRAFT_CLI') or next((ROOT / 'app').glob('*/wordcraft-cli.exe'))
PANE = ROOT / 'pane'
NODE = shutil.which('node')
tmp = Path(tempfile.mkdtemp())
bad = []
NIKUD = 'ב\u05b0\u05bc\u05b8\u0591ר\u05b5\u05bc\u05aaא\u05b4'  # אותיות עם ניקוד וטעמים


def check(what, ok, more=''):
    print('ok  ' if ok else 'FAIL', what, more if not ok else '')
    if not ok:
        bad.append(what)


def tools(r, name):
    msg = tmp / f'{name}.msg.json'
    msg.write_text(json.dumps(r.everything(), ensure_ascii=False), encoding='utf-8')
    out = subprocess.run([NODE, str(ROOT / 'tests' / 'tools_node.mjs'), str(PANE), str(msg)], capture_output=True)
    if out.returncode:
        raise RuntimeError(out.stderr.decode()[:800])
    return json.loads(out.stdout)


def apply(src, r, edits, name):
    """השינויים ← הפקודות של WordCraft ← המסמך שיצא, כמו שהקורא מוסר אותו."""
    script = tmp / f'{name}.script.json'
    script.write_text(json.dumps({'file': str(src), 'commands': Edits(r).change(edits), 'save': [str(tmp / f'{name}.json')]}, ensure_ascii=False), encoding='utf-8')
    done = subprocess.run([str(CLI), 'run', '--script', str(script)], capture_output=True)
    if done.returncode:
        raise RuntimeError(done.stderr.decode()[:500])
    out = Reader()
    out.whole(json.loads((tmp / f'{name}.json').read_text(encoding='utf-8')))
    return out


def plain(texts):
    return [{'sys': t['sys'], 'text': t['text']} for t in texts]


def first_diff(a, b):
    return next(((i, x, y) for i, (x, y) in enumerate(zip(a, b)) if x != y), (min(len(a), len(b)), len(a), len(b)))


def dirty():
    """כל מה שהניקוי מתקן – בגוף, בתא, בהערה ובהערה הפנימית – ופסקאות ריקות ברצף, גם בתא."""
    w = words
    body = (para(run(f'{w(2)}  {w(2, 2)} ,{w(1, 4)} מ"ש {w(1, 5)}-{w(1, 6)} ') + ref(1) + run(f' {w(2, 7)} .'))
            + para(run(f'  {w(3, 9)}  '))
            + para('') + para('') + para('')
            + para(run(f"{w(1, 12)} ר' {w(1, 13)} {NIKUD} {w(1, 14)} ש״ס ת״ל ") + ref(2))
            + table([cell(para(run(f'{w(2, 15)}  {w(1, 17)} ,סוף')), para(''), para(''), para(run(w(2, 18)))),
                     cell(para(run(f'{w(1, 20)}-{w(1, 21)} ') + ref(3)))])
            + para(run(f'{w(4, 22)} ש"ס.')))
    notes = {1: note('FootnoteText', [(f' {w(2, 3)}  {w(1, 6)} ,', ''), (f'{w(1, 8)}-{w(1, 9)}', 'InB'), (' סוף ', '')]),
             2: note('NoteB', [(f' {NIKUD} מ"מ  {w(1, 11)}', '')]),
             3: note('FootnoteText', [(f' {w(2, 13)} .', '')])}
    return wordxml.write(CLI, tmp / 'dirty.docx', body, notes)


if not NODE or not (PANE / 'tools.js').is_file():
    print('SKIP: no node, or pane\\ was not built (python build-pane.py)')
    sys.exit(0)
docs = [Path(a).resolve() for a in sys.argv[1:]] or [dirty(), ROOT / 'samples/דוגמה.docx', ROOT / 'samples/מילים-ארוכות.docx']
for src in docs:
    name = src.stem
    subprocess.run([str(CLI), 'convert', str(src), str(tmp / f'{name}.json')], check=True, capture_output=True)
    r = Reader()
    r.whole(json.loads((tmp / f'{name}.json').read_text(encoding='utf-8')))
    got = tools(r, name)
    before = plain(got['texts'])
    for tool in ('clean', 'checks', 'lead'):
        edits, want = got[tool]['edits'], got[tool]['want']
        if not edits:
            print(f'---  {name}: {tool} has nothing to change')
            continue
        after = tools(apply(src, r, edits, f'{name}-{tool}'), f'{name}-{tool}-after')
        now = plain(after['texts'])
        check(f'{name}: {tool}, {len(edits)} changes, and nothing else changed', now == want, first_diff(now, want))
        if tool == 'lead':
            # כל קטע בתחום שהכלי עיצב – מודגש עכשיו
            at = {t['id']: i for i, t in enumerate(got['texts'])}
            weak = [e for e in edits for start, look in after['texts'][at[e['id']]]['looks'] if start < e['to'] and not look['b']
                    and next((s for s, _ in after['texts'][at[e['id']]]['looks'] if s > start), 10 ** 9) > e['from']]
            check(f'{name}: lead, the first words are bold', not weak, weak[:2])
    if src.name == 'dirty.docx':
        kinds = {e['text'] for e in got['clean']['edits']}
        check('the dirty document has something for every rule', {'', ' ', '״', '׳', '־'} <= kinds and any('last' in e for e in got['clean']['edits']), kinds)
        check('and something for the print check', len(got['checks']['edits']) > 0)


# ---- שינוי שנמשך לפסקה אחרת: הכלי מחשב על מסמך אחד, ועד שהשינוי מגיע לגשר המסמך כבר אחר
TOC = '<w:style w:type="paragraph" w:styleId="TOC1"><w:name w:val="toc 1"/><w:basedOn w:val="Normal"/></w:style>'
BOLD = '<w:style w:type="paragraph" w:customStyle="1" w:styleId="Strong"><w:name w:val="מודגש"/><w:basedOn w:val="FootnoteText"/><w:rPr><w:b/><w:bCs/></w:rPr></w:style>'


def across(name, first='', second='', between=(), notes=(words(2, 3), words(2, 8))):
    """שתי פסקאות עם הערה, שתי פסקאות ריקות ופסקה. המקומות שהמשתמש יכול לכתוב בהם בינתיים – לפי הארגומנטים."""
    body = (para(run(words(3) + first)) + ''.join(between) + para(run(second + words(3, 5)) + ref(1)) + para(run(words(2, 9)))
            + para('') + para('') + para(run(words(3, 12))))
    wordxml.write(CLI, tmp / f'{name}.docx', body, {1: note('Strong', *[[(t, '')] for t in notes])}, TOC + BOLD)
    return json.loads((tmp / f'{name}.json').read_text(encoding='utf-8'))


def late(what, edits, doc):
    """אותו קורא קרא את המסמך המקורי, ואז את זה שהשתנה, כמו בגשר: refresh ואחריו Edits."""
    r = Reader()
    r.whole(across('start'))
    r.whole(doc)
    try:
        steps = Edits(r).change(edits)
    except Changed:
        steps = None
    check(f'{what}: the change is stopped', steps is None, steps)


r = Reader()
r.whole(across('start'))
got = tools(r, 'start')
for tool in ('joined', 'styled', 'clean'):
    edits, want = got[tool]['edits'], got[tool]['want']
    check(f'{tool}: there is something to change', len(edits) == 1, edits)
    now = plain(tools(apply(tmp / 'start.docx', r, edits, f'start-{tool}'), f'start-{tool}-after')['texts'])
    check(f'{tool}: on the same document it is made, and nothing else changed', now == want, first_diff(now, want))
# הטווח של joined הוא רק המעבר בין שתי הפסקאות, ולכן כתיבה צמודה אליו, לפניו או בתוכו משנה את מה שהיה נמחק
words_on = got['joined']['edits'][0] | {'from': 2, 'to': 3, 'was': f'{words(3)[2:]}\r{words(3, 5)[:3]}'}
check('joined: the pane sends what was there', got['joined']['edits'][0].get('was') == '\r', got['joined']['edits'])
late('a word added at the end of the first paragraph', got['joined']['edits'], across('a', first=' ' + words(1, 20)))
late('a paragraph added between them', got['joined']['edits'], across('b', between=[para(run(words(2, 20)))]))
late('a word changed in the last paragraph', [words_on], across('c', second='קק'))
late('a word added in a note of two paragraphs', got['styled']['edits'], across('d', notes=(words(3, 3), words(2, 8))))
# מה שלא נגע בטווח לא עוצר אותו
r.whole(across('e', notes=(words(3, 3), words(2, 8))))
try:
    steps = Edits(r).change(got['joined']['edits'])
except Changed:
    steps = []
check('a change elsewhere in the document does not stop it', bool(steps))
# תוכן העניינים לא מגיע לכלים כטקסט, ולכן שתי פסקאות שהוא עומד ביניהן נראות להם צמודות
r = Reader()
r.whole(across('toc', between=[para(run(words(2, 20)), 'TOC1')]))
try:
    why = Edits(r).change(tools(r, 'toc')['joined']['edits'])
except Refused as e:
    why = str(e)
check('a table of contents between them stops it with a message', 'תוכן העניינים' in why, why)

# ---- פסקה שיש בה רק מעבר עמוד לא מגיעה לכלים, וניקוי הפסקאות הריקות שסביבה משאיר אותה
BREAK, GAP = para('<w:r><w:br w:type="page"/></w:r>'), para('')


def breaks(r):
    """הפסקאות שבגוף: '' ריקה, '/' מעבר עמוד, 'א' טקסט"""
    return ' '.join({'': '-', '\f': '/'}.get(shown(b), 'א') for b in r.doc['body'])


for name, middle, left in (('one', [GAP, BREAK, GAP], 'א / - א'), ('many', [GAP, GAP, GAP, BREAK, GAP, GAP], 'א / - א'),
                           ('two', [GAP, BREAK, BREAK, GAP], 'א / / א'), ('before', [GAP, GAP, BREAK], 'א - / א'), ('after', [BREAK, GAP, GAP], 'א / - א')):
    src = wordxml.write(CLI, tmp / f'break-{name}.docx', para(run(words(3))) + ''.join(middle) + para(run(words(3, 5))), {})
    r = Reader()
    r.whole(json.loads((tmp / f'break-{name}.json').read_text(encoding='utf-8')))
    got = tools(r, f'break-{name}')['clean']
    out = apply(src, r, got['edits'], f'break-{name}-clean')
    check(f'a page break between empty paragraphs stays ({name})', breaks(out) == left, [breaks(r), breaks(out)])
    now = plain(tools(out, f'break-{name}-after')['texts'])
    check(f'and the tools see what they meant ({name})', now == got['want'], first_diff(now, got['want']))

print('FAILED: ' + ', '.join(bad) if bad else 'all good')
sys.exit(bool(bad))
