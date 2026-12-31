"""היכולות מרושם אופיס 0.13 שבסרגל הצד, מקצה לקצה, בלי דפדפן: python features_check.py

הקוד של הכלים רץ ב־node על מה שהגשר שולח (features_node.mjs). מה שהוא מבקש לשנות עובר ב־Edits וב־wordcraft-cli,
והמסמך שיוצא נקרא שוב בגשר ומושווה:
- נתוני החיבור: מילים, אותיות והערות, בגוף, בכל מערכת ובכל פרק, מול ספירה עצמאית כאן.
- מראי מקומות: לפי סדר הספרים, גם מההערות, וכל מקום מוביל ב־WordCraft בדיוק למה שכתוב שם.
- הערות שהוקלדו ביד: (א) בטקסט ורשימה אחריו, וגם ספרות עיליות – הופכים להערות במקום הסימן, במערכת שנבחרה,
  והרשימה יורדת. שום מילה אחרת לא זזה.
- הפרדת הערות: מסמך Word רגיל שבו חלק מההערות בצבע אחר מתחלק למערכת חדשה (סגנון "רושם – ..." בצבע שלה) או לקיימת.
מסמכי הבדיקה – מילים אקראיות; מראי המקומות הם רק ציון של מקום, בלי שום טקסט שלהם.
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
sys.path.insert(0, str(ROOT / 'tests'))
from edits import Edits
from reader import Reader
from text import MARK
import wordxml
from wordxml import note, para, ref, run, words

CLI = os.environ.get('WORDCRAFT_CLI') or next((ROOT / 'app').glob('*/wordcraft-cli.exe'))
PANE = ROOT / 'pane'
NODE = shutil.which('node')
tmp = Path(tempfile.mkdtemp())
bad = []
HEAD = ('<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:basedOn w:val="Normal"/>'
        '<w:pPr><w:outlineLvl w:val="0"/></w:pPr><w:rPr><w:b/><w:bCs/></w:rPr></w:style>')


def check(what, ok, more=''):
    print('ok  ' if ok else 'FAIL', what, '' if ok else more)
    if not ok:
        bad.append(what)


def read(path):
    r = Reader()
    r.whole(json.loads(Path(path).read_text(encoding='utf-8')))
    return r


def tools(r, name, sys_='main'):
    msg = tmp / f'{name}.msg.json'
    msg.write_text(json.dumps(r.everything(), ensure_ascii=False), encoding='utf-8')
    out = subprocess.run([NODE, str(ROOT / 'tests/features_node.mjs'), str(PANE), str(msg), sys_], capture_output=True)
    if out.returncode:
        err = out.stderr.decode()
        raise RuntimeError(next((l for l in err.splitlines() if 'Error' in l), err[:600]))
    return json.loads(out.stdout)


def run_steps(src, steps, name):
    """הפקודות של WordCraft על הקובץ, והמסמך שיצא כמו שהגשר קורא אותו."""
    script = tmp / f'{name}.script.json'
    script.write_text(json.dumps({'file': str(src), 'commands': steps, 'save': [str(tmp / f'{name}.json')]}, ensure_ascii=False), encoding='utf-8')
    done = subprocess.run([str(CLI), 'run', '--script', str(script)], capture_output=True)
    if done.returncode:
        raise RuntimeError(done.stderr.decode()[:800])
    return read(tmp / f'{name}.json')


def text_at(r, anchor, head):
    """מה שכתוב ב־WordCraft בין שני מקומות של העימוד, באותה פסקה."""
    a, b = r.place(anchor), r.place(head)
    if not a or not b or a['path'] != b['path'] or a['story'] != b['story']:
        return None
    return r.stored(a['story'], a['path'])['text'].encode()[a['off']:b['off']].decode(errors='ignore').replace(MARK, '')


def counted(text):
    t = re.sub(r'[\u0002\ufffc\r\n\f\v\t]', ' ', text)
    return len([w for w in t.split() if re.search(r'\w', w)]), len(re.findall(r'[א-ת]', text))


# ---------- נתוני החיבור ומראי מקומות ----------
def data():
    body = (para(run(words(2)), 'Heading1')
            + para(run(f'{words(3)} (בראשית א, ב) {words(2, 3)}') + ref(1) + run(f' ובתהלים קיט, א-ח {words(2, 5)}'))
            + para(run(f'{words(4, 7)} ברכות ב ע"א {words(1, 11)}') + ref(2))
            + para(run(words(2, 12)), 'Heading1')
            + para(run(f'{words(3, 14)} או״ח סימן שכח סעיף ב {words(2, 17)}')))
    notes = {1: note('FootnoteText', [(f'{words(2, 19)} בראשית א, ב {words(1, 21)}', '')]),
             2: note('NoteB', [(f'{words(3, 22)} שבת דף ל, ב', '')])}
    src = wordxml.write(CLI, tmp / 'data.docx', body, notes, HEAD)
    r = read(src.with_suffix('.json'))
    got = tools(r, 'data')
    texts = got['texts']
    st = got['stats']
    body_texts = [t for t in texts if not t['sys']]
    want = [sum(x) for x in zip(*(counted(t['text']) for t in body_texts))]
    check('stats: words and letters of the text, as counted here', [st['all']['words'], st['all']['letters']] == want, (st['all'], want))
    for sys_ in ('main', 'w-NoteB'):
        mine = [t for t in texts if t['sys'] == sys_]
        w = [sum(x) for x in zip(*(counted(t['text']) for t in mine))]
        s = st['systems'].get(sys_) or {}
        check(f'stats: {sys_} – notes, words and letters', [s.get('notes'), s.get('words'), s.get('letters')] == [len(mine), *w], (s, len(mine), w))
    ch = st['chapters']
    check('stats: two chapters, by their headings', [c['name'] for c in ch] == [t['text'] for t in texts if t.get('level') == 1], ch)
    check('stats: the notes of each chapter', [c['notes'] for c in ch] == [2, 0], ch)
    check('stats: the chapters together are the whole text', sum(c['words'] for c in ch) == st['all']['words'], ch)

    books = got['sources']
    check('sources: in the order of the books, from the notes too', [(b['name'], [p['place'] for p in b['places']]) for b in books]
          == [('בראשית', ['א, ב']), ('תהלים', ['קיט, א–ח']), ('ברכות', ['ב ע״א']), ('שבת', ['ל ע״ב']), ('אורח חיים', ['סימן שכח סעיף ב'])], books)
    first = books[0]['places'][0]['at'] if books else []
    check('sources: a place written twice, in the text and in a note, is listed once with both', sorted(a['note'] for a in first) == [False, True], first)
    # המעבר: המקום שהחלונית שולחת (מזהה ותו) מוביל ב־WordCraft לטקסט של המקור עצמו
    wrong = []
    for b in books:
        for p in b['places']:
            for a in p['at']:
                at = text_at(r, {'id': a['id'], 'unit': a['from']}, {'id': a['id'], 'unit': a['to']})
                name = b['name'] if b['name'] != 'אורח חיים' else 'או״ח'
                if at is None or name not in at:
                    wrong.append((b['name'], p['place'], at))
    check('sources: each jump selects the place itself in WordCraft', not wrong and books, wrong)
    # מפתח המקורות בסוף העימוד (features/sources/pane/sourceindex.js): כשהוא מסומן בטופס, Book מוסיף אחרי הכול
    # מעבר עמוד, כותרת, ושורה לכל ספר לפי אותו סדר. מספרי העמודים נכנסים רק אחרי העימוד, ועד אז "…"
    msg, want = tmp / 'index.msg.json', tmp / 'index.want.json'
    msg.write_text(json.dumps(r.everything(), ensure_ascii=False), encoding='utf-8')
    want.write_text('{"sources": true}', encoding='utf-8')
    out = subprocess.run([NODE, str(ROOT / 'tests/pane_node.mjs'), str(PANE / 'pane'), str(msg), '-', '-', str(want)], capture_output=True)
    if out.returncode:
        raise RuntimeError(out.stderr.decode()[:600])
    extra = json.loads(out.stdout)['extra']
    lines = [x['text'] for x in extra if x['id'].startswith('sources/b')]
    check('index: a page of its own at the end, with a title', extra[:2] and extra[0]['type'] == 'page_break' and extra[1]['text'] == 'מפתח מקורות', extra[:2])
    check('index: a line for each book, in the same order', [l.split(':')[0] for l in lines] == [b['name'] for b in books], lines)
    check('index: each place on its line, its page still unknown', all(f"{p['place']} (…)" in l for b, l in zip(books, lines) for p in b['places']), lines)
    # אחרי העימוד: כל מקום מקבל את מספר העמוד של הפסקה או ההערה שהוא בה, ומקום שכתוב בשני עמודים – את שניהם
    ids = list(dict.fromkeys(a['id'] for b in books for p in b['places'] for a in p['at']))
    pages = {id_: str(10 + i) for i, id_ in enumerate(ids)}
    want.write_text(json.dumps({'sources': True, '_pages': pages}), encoding='utf-8')
    out = subprocess.run([NODE, str(ROOT / 'tests/pane_node.mjs'), str(PANE / 'pane'), str(msg), '-', '-', str(want)], capture_output=True)
    num = json.loads(out.stdout)['numbered'] if not out.returncode else None
    lines = [x['text'] for x in (num or {}).get('extra', []) if x['id'].startswith('sources/b')]
    shown = lambda l, place: set(re.search(re.escape(place) + r' \(([^)]*)\)', l)[1].split(', ')) if re.search(re.escape(place) + r' \(', l) else None
    check('index: the page numbers come in after the pages are made', num and num['changed'] and len(lines) == len(books) and all(
        shown(l, p['place']) == {pages[a['id']] for a in p['at']} for b, l in zip(books, lines) for p in b['places']), (lines, pages))
    out = subprocess.run([NODE, str(ROOT / 'tests/pane_node.mjs'), str(PANE / 'pane'), str(msg)], capture_output=True)
    check('index: not there unless asked for', out.returncode == 0 and json.loads(out.stdout)['extra'] == [], out.stdout[:200])
    # החלונית עצמה (על דף מדומה): השורות שלה, הכפתורים של המקומות, ולחיצה שולחת את המקום לגשר
    pan = got['panels']
    check('panel: a row for the text, each system and the sum, and one for each chapter', len(pan['rows']) == 1 + 1 + 2 + 1 + 1 + len(ch)
          and pan['rows'][1].startswith('טקסט|') and any(r.startswith('הכול|') for r in pan['rows']) and all(any(r.startswith(c['name'] + '|') for r in pan['rows']) for c in ch), pan['rows'])
    check('panel: a button for every place', len(pan['places']) == sum(len(b['places']) for b in books), pan['places'])
    at = books[0]['places'][0]['at'][0] if books else {}
    check('panel: a click on a place sends it to WordCraft', pan['jump'] == {'type': 'place', 'anchor': {'id': at.get('id'), 'unit': at.get('from')}, 'head': {'id': at.get('id'), 'unit': at.get('to')}}, pan['jump'])


# ---------- הערות שהוקלדו ביד ----------
def typed():
    sup = lambda t: f'<w:r><w:rPr><w:vertAlign w:val="superscript"/><w:rtl/></w:rPr><w:t>{t}</w:t></w:r>'
    cases = {
        'parens': (para(run(f'{words(3)} (א) {words(2, 3)} (ב).')) + para(run(f'{words(4, 5)} (ג) {words(2, 9)}')) + para(run(words(3, 11)))
                   + para(run(f'(א) {words(3, 14)}')) + para(run(f'(ב) {words(4, 17)}')) + para(run(f'(ג) {words(2, 21)}')), 'w-NoteB'),
        'superscript': (para(run(words(3)) + sup('1') + run(f' {words(2, 3)}') + sup('2') + run(f' {words(2, 6)}')) + para(run(words(2, 9)))
                        + para(run(f'1. {words(3, 14)}')) + para(run(f'2. {words(4, 17)}')), 'main'),
    }
    for name, (body, sys_) in cases.items():
        src = wordxml.write(CLI, tmp / f'typed-{name}.docx', body, {})
        r = read(src.with_suffix('.json'))
        got = tools(r, f'typed-{name}', sys_)
        t = got['typed']
        if not t or not t['message']:
            check(f'typed {name}: found the marks and the list', False, t)
            continue
        n = t['pairs']
        check(f'typed {name}: every mark has its note', n == t['list'] == t['marks'], t)
        # בחלון המערכת שמוצעת היא הערות השוליים; כל השאר כמו בקריאה הישירה
        plain_sys = lambda m: m and [e | ({'note': 'main'} if 'note' in e else {}) for e in m['edits']]
        check(f'typed {name}: the window has no stray words', got['panels']['typed'] and not got['panels']['typedStray'], got['panels']['typedStray'])
        check(f'typed {name}: the window sends the same, and says how many', plain_sys(got['panels']['typed']) == plain_sys(t['message']) and str(n) in got['panels']['typedToast'], got['panels'])
        before = [x for x in got['texts'] if not x['sys']]
        heads = re.compile(r'^\s*\(?[א-ת\d]{1,3}[).]{1,2}\s*')
        items = [heads.sub('', x['text']) for x in before if heads.match(x['text'])]
        out = run_steps(src, Edits(r).change(t['message']['edits']), f'typed-{name}-out')
        after = tools(out, f'typed-{name}-after')['texts']
        body_after = [x for x in after if not x['sys']]
        notes = [x for x in after if x['sys']]
        check(f'typed {name}: the notes, in order, with the text of the list', [x['text'].strip() for x in notes] == [i.strip() for i in items], ([x['text'] for x in notes], items))
        check(f'typed {name}: in the system chosen', {x['sys'] for x in notes} == {sys_}, {x['sys'] for x in notes})
        check(f'typed {name}: the list is gone, and the other paragraphs stayed', len(body_after) == len(before) - len(items), [x['text'] for x in body_after])
        # הסימן (והרווח שלפניו, כשאחריו רווח או פיסוק) מתחלף בציון של ההערה, וכל השאר נשאר אות באות
        mark = r' ?\([א-ג]\)(?=[\s.]|$)' if name == 'parens' else r'[12]'
        want = [re.sub(mark, '\u0002', x['text']) for x in before[:len(before) - len(items)]]
        check(f'typed {name}: the same text, with a note where each mark was', [x['text'] for x in body_after] == want, ([x['text'] for x in body_after], want))


# ---------- הפרדת הערות למערכות ----------
def split():
    blue = lambda t: f'<w:p><w:pPr><w:pStyle w:val="FootnoteText"/><w:bidi/></w:pPr><w:r><w:rPr><w:rStyle w:val="FootnoteReference"/></w:rPr><w:footnoteRef/></w:r><w:r><w:rPr><w:color w:val="1F3FBF"/><w:rtl/></w:rPr><w:t xml:space="preserve"> {t}</w:t></w:r></w:p>'
    body = para(run(words(3)) + ref(1) + run(words(2, 3)) + ref(2) + run(words(2, 5)) + ref(3) + run(words(1, 7)) + ref(4))
    notes = {1: note('FootnoteText', [(words(3, 8), '')]), 2: blue(words(2, 11)), 3: note('FootnoteText', [(words(4, 13), '')]), 4: blue(words(3, 17))}
    src = wordxml.write(CLI, tmp / 'split.docx', body, notes)
    for target in ('main', 'w-NoteB'):
        r = read(src.with_suffix('.json'))
        got = tools(r, f'split-{target}', target)
        color = next((s for s in got['signs'] if s['key'] == 'color'), None)
        groups = sorted(sorted(g['notes']) for g in color['groups']) if color else None
        check(f'split: the colour of the notes tells two systems ({target})', groups == [['n1', 'n3'], ['n2', 'n4']], got['signs'])
        if not got.get('split') or not got['split']['message']:
            check(f'split: something is sent ({target})', False, got.get('split'))
            continue
        plan = got['split']['plan']
        if target == 'main':
            check('split: the window offers the same and sends it', got['panels']['split'] == got['split']['message'] and str(got['split']['n']) in got['panels']['splitToast'], got['panels'])
        moved = next(p for p in plan if p['to'] != 'main')
        out = run_steps(src, Edits(r).split(got['split']['message']['jobs']), f'split-{target}-out')
        after = tools(out, f'split-{target}-after')
        sys_of = {x['id']: x['sys'] for x in after['texts'] if x['sys']}
        if target == 'main':
            made = [s for s in after['systems'] if s['name'] == 'רושם – ' + moved['name']]
            check('split: a new system, with its colour', len(made) == 1 and (made[0]['color'] or '').lower() == moved['color'].lower(), after['systems'])
            want = made[0]['id'] if made else '?'
        else:
            want = 'w-NoteB'
        check(f'split: the notes of the group are in their system now ({target})', [sys_of.get(n) for n in moved['notes']] == [want] * len(moved['notes']), sys_of)
        rest = [n for n in sys_of if n not in moved['notes']]
        check(f'split: the others stayed plain footnotes ({target})', rest and all(sys_of[n] == 'main' for n in rest), sys_of)
        check(f'split: no letter changed ({target})', [x['text'] for x in after['texts']] == [x['text'] for x in got['texts']], (after['texts'], got['texts']))
        check(f'split: the count sent is the notes that change ({target})', got['split']['n'] == len(moved['notes']), got['split']['n'])


# ---------- המדריך ----------
def guide():
    got = tools(read(tmp / 'data.json'), 'help')
    h = got['help']
    check('help: a search finds topics, the same with nikud, and nothing for nonsense', h['some'] > 0 and h['pointed'] and h['none'] == 0, h)
    check('help: with two words, only topics that have both', h['both'] and len(h['both']) < h['one'] and all('הערה' in t and 'מערכת' in t for t in h['both']), h['both'])
    check('help panel: every topic at first, and only the ones found after a search', h['shown'] == sum(len(t) for _, t in h['topics']) and h['searched'] == len(h['both']), (h['shown'], h['searched']))
    # כל שם של כפתור שבמרכאות קיים באמת: בסרגל הצד ובחלונות שלו, או בממשק העברי של WordCraft
    shell = ' '.join(p.read_text(encoding='utf-8') for p in (ROOT / 'shell-src').glob('*.js'))
    he = ' '.join(l.split('⇒', 1)[1].replace('\\n', ' ') for p in (ROOT / 'wordcraft').glob('he-*.txt') for l in p.read_text(encoding='utf-8').splitlines() if '⇒' in l)
    names = {n for _, topics in h['topics'] for t in topics for n in re.findall(r'"([^"]+)"', t[1])}
    missing = sorted(n for n in names if n not in shell and n not in he)
    check(f'help: the {len(names)} buttons it names exist', names and not missing, missing)
    # כל מקש שהמדריך מזכיר: בסרגל הצד, או מקש של פקודה ב־WordCraft
    listed = subprocess.run([str(CLI), 'commands'], capture_output=True, text=True).stdout
    def known(key):
        last = key.split('+')[-1]
        code = last if re.fullmatch(r'F\d+', last) else 'Key' + last
        return f"'{code}'" in shell or re.search(r'(?<![\w+])' + re.escape(key.replace('Ctrl', 'Mod')) + r'(?![\w+])', listed)
    keys = sorted({t[2] for _, topics in h['topics'] for t in topics if t[2]})
    check(f'help: the keys it names do what it says ({", ".join(keys)})', keys and all(known(k) for k in keys), [k for k in keys if not known(k)])


# ---------- שולחן ההערות ----------
def desk():
    body = (para(run(words(2)), 'Heading1') + para(run(f'{words(3)} ') + ref(1) + run(f' {words(2, 3)}') + ref(2) + run(f' {words(2, 5)}'))
            + para(run(f'{words(3, 7)} {words(2, 10)}') + ref(3) + run(f' {words(1, 12)}')))
    notes = {1: note('FootnoteText', [(words(2, 13), '')]), 2: note('FootnoteText', [(words(3, 15), '')]), 3: note('NoteB', [(words(2, 18), '')])}
    src = wordxml.write(CLI, tmp / 'desk.docx', body, notes, HEAD)
    r = read(src.with_suffix('.json'))
    got = tools(r, 'desk')
    d, texts = got['desk'], got['texts']
    rows = d['rows']
    check('desk: every note in order, numbered in its own system', [(x['id'], x['sys'], x['n']) for x in rows] == [('n1', 'main', 1), ('n2', 'main', 2), ('n3', 'w-NoteB', 1)], rows)
    head = next(t['text'] for t in texts if t.get('level') == 1)
    check('desk: the chapter, and the words before and after each mark', all(x['chapter'] == head for x in rows)
          and rows[0]['before'].strip() == words(3) and rows[0]['after'].strip().startswith(words(2, 3)) and rows[2]['before'].strip().endswith(words(2, 10)), rows)
    if 'edit' not in d:
        return check('desk: something to do', False, d)

    def body_of(x):
        return [t['text'] for t in x['texts'] if not t['sys']]

    def note_of(x):
        return {t['id']: (t['sys'], t['text']) for t in x['texts'] if t['sys']}

    out = tools(run_steps(src, Edits(r).change(d['edit']['message']['edits']), 'desk-edit'), 'desk-edit-after')
    want = note_of(got) | {'n2': ('main', rows[1]['text'] + ' סוף')}
    check('desk: a note edited in place, and nothing else changed', note_of(out) == want and body_of(out) == body_of(got), (note_of(out), want))

    w = d.get('window') or {}
    check('desk window: a row for every note; what is written goes to WordCraft, and so does a word clicked to move a mark',
          w.get('rows') == len(rows) and w.get('edit') == d['edit']['message'] and w.get('move') == d['move']['message'], (w, d['edit']['message'], d['move']['message']))
    m = d['move']['message']
    out = tools(run_steps(src, Edits(r).move_note(m['note'], m['to']), 'desk-move'), 'desk-move-after')
    before = body_of(got)
    first = before[1].replace('\u0002', '', 1)
    at = before[2].index(' ')
    want = [before[0], first, before[2][:at] + '\u0002' + before[2][at:]]
    check('desk: a mark moved after the word chosen, its note kept its text and system', body_of(out) == want and note_of(out) == note_of(got)
          and [t['id'] for t in out['texts'] if t['sys']] == ['n2', 'n1', 'n3'], (body_of(out), want, [t['id'] for t in out['texts']]))

    s = d['system']
    out = tools(run_steps(src, Edits(r).split(s['message']['jobs']), 'desk-system'), 'desk-system-after')
    check('desk: marked notes moved together to another system', {k: v[0] for k, v in note_of(out).items()} == {'n1': 'w-NoteB', 'n2': 'w-NoteB', 'n3': 'w-NoteB'}
          and s['n'] == 2 and [v[1] for v in note_of(out).values()] == [v[1] for v in note_of(got).values()], (note_of(out), s['n']))


if not NODE or not (PANE / 'editor.js').is_file():
    print('SKIP: no node, or pane/ was not built (python build-pane.py)')
    sys.exit(0)
for part in (data, typed, split, guide, desk):
    try:
        part()
    except Exception as e:  # כלי חסר או שבור – כישלון של החלק הזה, והשאר ממשיכים
        check(f'{part.__name__}: runs', False, repr(e)[:1500])
shutil.rmtree(tmp, ignore_errors=True)
print('FAILED: ' + ', '.join(bad) if bad else 'all good')
sys.exit(bool(bad))
