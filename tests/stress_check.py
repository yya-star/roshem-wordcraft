"""מסמך העומס (מילים ארוכות מאוד, מיושר, מימין לשמאל, עם הערות) עובר בלי לקרוס ובלי לאבד אות:
python stress_check.py [docx] [--cols N]   (ברירת המחדל: samples/מילים-ארוכות.docx; --cols – אותו מסמך ב־N טורים)

1. wordcraft-cli convert ל־JSON: הטקסט של הגוף ושל כל הערה – כמו במקור.
2. הגשר (bridge/reader.py): מה שהחלונית מקבלת – אותו טקסט, וכל הערה במקום שלה.
3. שמירה ל־docx ופתיחה מחדש: אותו טקסט ואותן הערות, והקובץ עובר validate.
4. PDF (אם יש pdftotext): כל אות עברית מודפסת, שום מילה לא יוצאת מהשוליים, וכל הערה מתחילה בעמוד של הציון שלה.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'bridge'))
from reader import Reader

CLI = os.environ.get('WORDCRAFT_CLI')
if not CLI:
    print('SKIP: WORDCRAFT_CLI not set')
    sys.exit(77)
args = sys.argv[1:]
cols = int(args.pop(args.index('--cols') + 1)) if '--cols' in args else 1
args = [a for a in args if a != '--cols']
src = Path(args[0] if args else ROOT / 'samples/מילים-ארוכות.docx').resolve()
tmp = Path(tempfile.mkdtemp())
if cols > 1:
    # אותו מסמך בכמה טורים: כאן הערות עברו לעמוד שאחרי הציון (WORDCRAFT-TRY.md, ליקויים)
    many = tmp / f'cols{cols}-{src.name}'
    with zipfile.ZipFile(src) as a, zipfile.ZipFile(many, 'w', zipfile.ZIP_DEFLATED) as b:
        for n in a.namelist():
            data = a.read(n)
            if n == 'word/document.xml':
                # במקום שהתקן קובע לו: לפני bidi וחבריו, או בסוף
                xml = re.sub(r'<w:cols [^>]*/>', '', data.decode('utf-8'))
                data = re.sub(r'(?=(?:<w:(?:formProt|vAlign|noEndnote|titlePg|textDirection|bidi|rtlGutter|docGrid)\b[^>]*>)*</w:sectPr>)', f'<w:cols w:num="{cols}" w:space="400"/>', xml, count=1).encode('utf-8')
            b.writestr(n, data)
    src = many
MARK = '\ufffc'
HEB = re.compile('[\u05d0-\u05ea]')
bad = []


def check(what, ok, more=''):
    print('ok  ' if ok else 'FAIL', what, '' if ok else more)
    if not ok:
        bad.append(what)


def cli(*args):
    r = subprocess.run([CLI, *map(str, args)], capture_output=True)
    if r.returncode:
        raise RuntimeError(f'wordcraft-cli {args[0]}: exit {r.returncode}: {r.stderr.decode(errors="replace")[:300]}')
    return r.stdout.decode(errors='replace')


def docx_text(path):
    """המקור, ישר מה־XML: הטקסט של הגוף, והערה ← הטקסט שלה."""
    z = zipfile.ZipFile(path)
    text = lambda xml: ''.join(re.findall(r'<w:t(?: [^>]*)?>([^<]*)</w:t>', xml))
    un = lambda s: s.replace('&lt;', '<').replace('&gt;', '>').replace('&quot;', '"').replace('&amp;', '&')
    body = un(text(z.read('word/document.xml').decode('utf-8')))
    notes = {}
    for id, inner in re.findall(r'<w:footnote (?:[^>]*\s)?w:id="(\d+)"[^>]*>(.*?)</w:footnote>', z.read('word/footnotes.xml').decode('utf-8'), re.S):
        if int(id) > 0:
            notes[id] = un(text(inner))
    return body, notes


def json_text(path):
    """העותק של WordCraft: אותו דבר, בלי תו העצם של הציון."""
    d = json.loads(path.read_text(encoding='utf-8'))
    body = ''.join(b['text'].replace(MARK, '') for b in d['body'] if b['kind'] == 'para')
    notes = {k: ''.join(b['text'].replace(MARK, '') for b in p['blocks'] if b['kind'] == 'para') for k, p in d['parts'].items() if p['kind'] == 'footnote'}
    return d, body, notes


def by_label(notes):
    """הערה ← הטקסט, לפי הסימן #n שבתחילתה; כך אין תלות במספור הפנימי."""
    out = {}
    for t in notes.values():
        m = re.match(r'\s*#(\d+) ', t)
        out[m[1] if m else '?'] = t.strip()
    return out


body, notes = docx_text(src)
want = by_label(notes)
print(f'{src.name}: {len(body)} characters in the body, {len(notes)} notes, {sum(map(len, notes.values()))} characters in the notes, '
      f'longest word {max(len(w) for w in (body + " " + " ".join(notes.values())).split())}')

# 1. JSON
a = tmp / 'a.json'
cli('convert', src, a)
d, jbody, jnotes = json_text(a)
check('json: body text kept', jbody == body, f'{len(body)} -> {len(jbody)}')
check('json: every note kept, same text', by_label(jnotes) == want, f'{len(want)} -> {len(jnotes)}')

# 2. הגשר
r = Reader()
msg = r.whole(d)
seen_body, seen_notes, order = [], {}, []


def walk(runs, into):
    for x in runs:
        if 't' in x:
            into.append(x['t'])
        if 'note' in x:
            order.append(x['note'])
            seen_notes[x['note']] = ''.join(y.get('t', '') for y in x['runs'])


for id in msg['order']:
    for b in msg['blocks'][id]:
        walk(b.get('runs') or [], seen_body)
check('bridge: body text kept', ''.join(seen_body) == body, f'{len(body)} -> {len("".join(seen_body))}')
check('bridge: every note kept, same text', by_label(seen_notes) == want, f'{len(want)} -> {len(seen_notes)}')
check('bridge: notes in reading order', [re.match(r'#(\d+)', seen_notes[n])[1] for n in order] == sorted(want, key=int), order)

# 3. שמירה ופתיחה מחדש
b = tmp / 'b.docx'
cli('convert', src, b)
cli('convert', b, tmp / 'b.json')
_, bbody, bnotes = json_text(tmp / 'b.json')
check('saved again: body text kept', bbody == body, f'{len(body)} -> {len(bbody)}')
check('saved again: every note kept', by_label(bnotes) == want, f'{len(want)} -> {len(bnotes)}')
verdict = subprocess.run([CLI, 'validate', str(b)], capture_output=True, text=True)
check('saved again: validate', verdict.returncode == 0, verdict.stdout[-300:])

# 4. PDF
pdf = tmp / 'a.pdf'
cli('convert', src, pdf)
check('pdf written', pdf.stat().st_size > 1000)
if not shutil.which('pdftotext'):
    print('skip pdf text checks: no pdftotext')
else:
    CTRL = re.compile('[\u200e\u200f\u202a-\u202e\u2066-\u2069]')
    t = CTRL.sub('', subprocess.run(['pdftotext', '-layout', '-enc', 'UTF-8', str(pdf), '-'], capture_output=True).stdout.decode('utf-8'))
    letters = len(HEB.findall(body)) + sum(len(HEB.findall(n)) for n in notes.values())
    check('pdf: every Hebrew letter printed', len(HEB.findall(t)) == letters, f'{letters} -> {len(HEB.findall(t))}')
    ref, note, part = {}, {}, {}
    for p, s in enumerate(t.split('\f')[:-1], 1):
        # בסוף שורה pdftotext מוציא לפעמים את שני הסוגריים יחד: <>252
        for m in re.findall(r'[<>]\s*(\d+)\s*[<>]|[<>]{2}(\d+)|(\d+)[<>]{2}', s):
            ref.setdefault(''.join(m), p)
        # מילה ארוכה מרוחב הטור נשברת באמצע, ולפעמים בתוך התווית עצמה: <12 בסוף שורה ו־> בתחילת הבאה.
        # רק כשהתווית השלמה לא נמצאה בשום עמוד – הדף שבו נמצאות הספרות
        for m in re.findall(r'[<>][ \t]*(\d+)[ \t]*$|^[ \t]*(\d+)[ \t]*[<>]', s, re.M):
            part.setdefault(''.join(m), p)
        # או שנשאר רק חצי סוגר, והציון העילי (אותו מספר) צמוד אליו: 4<4
        for m in re.findall(r'(?<!\d)(\d+)[ \t]*[<>][ \t]*\1(?!\d)', s):
            part.setdefault(m, p)
        # קודם #n, ורק במה שנשאר n# (בסדר הפוך): אחרת הספרה של ציון שבסוף שורה נבלעת עם ה־# של ההערה
        for m in re.findall(r'#[ \t]*(\d+)', s):
            note.setdefault(m, p)
        for m in re.findall(r'(\d+)[ \t]*#', re.sub(r'#[ \t]*\d+', ' ', s)):
            note.setdefault(m, p)
    for n, p in part.items():
        ref.setdefault(n, p)
    off = [(n, ref.get(n), note.get(n)) for n in want if ref.get(n) is None or ref.get(n) != note.get(n)]
    check('pdf: each note starts on the page of its mark', not off, f'{len(off)} of {len(want)}: {off[:5]}')
    # שוליים: כל מילה בתוך מסגרת הטקסט של הדף
    box = subprocess.run(['pdftotext', '-bbox', str(pdf), '-'], capture_output=True).stdout.decode('utf-8')
    sec = d['lastSection']
    left, right = sec['marginLeft'], sec['pageW'] - sec['marginRight']
    top, bottom = sec['marginTop'], sec['pageH'] - sec['marginBottom']
    out = []
    for p, page in enumerate(box.split('<page ')[1:], 1):
        for x0, y0, x1, y1, w in re.findall(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">([^<]*)</word>', page):
            if float(x0) < left - 1 or float(x1) > right + 1 or float(y0) < top - 1 or float(y1) > bottom + 1:
                out.append((p, w[:12], *(round(float(v)) for v in (x0, y0, x1, y1))))
    check('pdf: no word outside the margins', not out, out[:5])

shutil.rmtree(tmp, ignore_errors=True)
print('FAILED: ' + ', '.join(bad) if bad else 'all good')
sys.exit(bool(bad))
