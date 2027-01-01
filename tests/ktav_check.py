"""מסמך של "רושם" (‎.ktav) נפתח כמסמך חדש: python ktav_check.py [תיקייה עם קובצי ‎.ktav אמיתיים]

בונה חיבור שיש בו כל מה שרושם יודע לשמור (מילים אקראיות), ובודק:
- ktav.py: כל אות נשמרת, כל הערה במערכת שלה, ומה שלא עובר נאמר; קובץ פגום מקבל הסבר; הקובץ המקורי לא משתנה.
- wordcraft-cli: המסמך נקרא, והוא מסמך חדש בלי קשר לקובץ הזמני.
- החלונית (pane_node.mjs, כשיש node): העימוד – המידות, המדורים, הציונים והכותרות – הוא כמו בקובץ של רושם.
- הגשר (ערוץ מדומה): הנתיב של ה־‎.ktav לא מגיע ל־WordCraft."""
import base64
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import types
import zipfile
import zlib
from pathlib import Path
from unittest import mock
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'bridge'))
try:
    import windows  # noqa: F401
except (AttributeError, OSError):
    sys.modules['windows'] = types.ModuleType('windows')  # רק ב־Windows יש חלונות להזיז
import ktav
import main
from channel import CommandError
from reader import Reader
from wordxml import words

CLI = os.environ.get('WORDCRAFT_CLI') or next((ROOT / 'app').glob('*/wordcraft-cli.exe'), None)
NODE, PANE = shutil.which('node'), ROOT / 'pane/pane'
if not CLI or not (NODE and PANE.is_dir()):
    print('NOTE: without wordcraft-cli, or node and the built pane, a part of this is not checked')
tmp = Path(tempfile.mkdtemp())
bad = []


def check(what, ok, more=''):
    print('ok  ' if ok else 'FAIL', what, '' if ok else str(more)[:600], flush=True)
    if not ok:
        bad.append(what)


# ---------- חיבור לבדיקה
def png(w, h):
    part = lambda k, d: len(d).to_bytes(4, 'big') + k + d + zlib.crc32(k + d).to_bytes(4, 'big')
    data = b'\x89PNG\r\n\x1a\n' + part(b'IHDR', w.to_bytes(4, 'big') + h.to_bytes(4, 'big') + b'\x08\x02\0\0\0') + part(b'IDAT', zlib.compress((b'\0' + b'\x20\x60\xa0' * w) * h)) + part(b'IEND', b'')
    return 'data:image/png;base64,' + base64.b64encode(data).decode()


def t(text, *marks):
    return {'type': 'text', 'text': text} | ({'marks': [m if isinstance(m, dict) else {'type': m} for m in marks]} if marks else {})


def mark(type_, /, **attrs):
    return {'type': type_, 'attrs': attrs}


def p(*inside, **attrs):
    return {'type': 'paragraph', 'attrs': attrs, 'content': [t(x) if isinstance(x, str) else x for x in inside]}


def h(level, text, **attrs):
    return {'type': 'heading', 'attrs': {'level': level, 'numbered': True} | attrs, 'content': [t(text)]}


def note(sys_, *inside, **attrs):
    return {'type': 'note', 'attrs': {'id': f'n{next(ids)}', 'sys': sys_} | attrs, 'content': [t(x) if isinstance(x, str) else x for x in inside]}


def node(type_, /, *inside, **attrs):
    return {'type': type_, 'attrs': attrs} | ({'content': list(inside)} if inside else {})


ids = iter(range(10 ** 6))
serial = iter(range(10 ** 6))
W = lambda n=3: words(n, next(serial) * 3)
SYSTEMS = [{'id': 's4', 'name': 'הערות שוליים', 'role': 'foot', 'markFmt': 'num', 'labelFmt': 'num', 'color': '#6a3d8f'},
           {'id': 's6', 'name': 'צד', 'role': 'side', 'markFmt': 'none', 'labelFmt': 'none', 'color': '#2d6b5e'},
           {'id': 's3', 'name': 'ציונים', 'role': 'source', 'markFmt': 'bracket-heb', 'labelFmt': 'bracket-heb', 'color': '#5b6b2a', 'reset': 'h2'},
           {'id': 's1', 'name': 'ביאור', 'role': 'main', 'markFmt': 'paren-heb', 'labelFmt': 'heb', 'color': '#7a4b12', 'reset': 'none'},
           {'id': 's2', 'name': 'הרחבה', 'role': 'ext', 'markFmt': 'star', 'labelFmt': 'star', 'color': '#1d5e8c'},
           {'id': 's7', 'name': 'הרחבה', 'role': 'other', 'markFmt': 'dagger', 'labelFmt': 'dagger', 'color': '#123456'},
           {'id': 's8', 'name': 'לעצמי', 'role': 'review', 'markFmt': 'num', 'labelFmt': 'num', 'color': '#ff0000'},
           {'id': 's5', 'name': 'הערות סוף', 'role': 'end', 'markFmt': 'num', 'labelFmt': 'num', 'color': '#8f3d3d'}]
section = lambda id, title, systems, position='bottom', **more: {'id': id, 'title': title, 'systems': systems, 'position': position, 'columns': 1, 'runIn': True, 'showTitle': True, 'fontSize': 10, 'lh': 1.3,
                                                                 'font': 'Frank Ruhl Libre', 'lead': 'none', 'leadN': 2, 'rule': True} | more
STYLE = {'para': {'body': {'name': 'גוף', 'font': 'David Libre', 'size': 12, 'lh': 1.4, 'align': 'justify', 'spaceAfter': 3},
                  'dibur': {'name': 'פותח, מודגש', 'font': 'David Libre', 'size': 12, 'lh': 1.4, 'align': 'justify', 'lead': 2, 'spaceAfter': 3},
                  'source': {'name': 'מקור / ציטוט', 'font': 'Noto Rashi Hebrew', 'size': 11, 'lh': 2.1, 'align': 'justify', 'indent': 1.5, 'spaceAfter': 3},
                  'note': {'name': 'הערה', 'font': 'Frank Ruhl Libre', 'size': 10.5, 'lh': 1.32}},
         'heading': {'1': {'font': 'Frank Ruhl Libre', 'size': 22, 'deco': 'frame', 'num': 'none', 'align': 'center'}, '2': {'font': 'Frank Ruhl Libre', 'size': 17, 'deco': 'lines', 'num': 'siman', 'align': 'center'},
                     '3': {'font': 'David Libre', 'size': 14, 'deco': 'plain', 'num': 'seif', 'align': 'right'}},
         'chars': {'dibur': {'name': 'דיבור', 'bold': True, 'scale': 1}, 'source': {'name': 'מקור', 'scale': 0.8}, 'quote': {'name': 'ציטוט', 'font': 'Noto Rashi Hebrew', 'scale': 0.95}},
         'wchars': {'t1': {'name': 'כחול', 'color': '#0000ff', 'bold': True, 'size': 15}}}


def meta(template='mb'):
    beside = {'sa': ('inner', 'outer'), 'gemara': ('inner', 'outer')}.get(template, ('bottom', 'bottom'))
    return {'title': 'חיבור לבדיקה', 'systems': SYSTEMS, 'styles': STYLE, 'settings': {'comments': [{'id': 'c1', 'author': 'קורא', 'date': '2026-01-02T03:04:05.678Z', 'text': 'לבדוק\nשוב'}, {'id': 'c2', 'author': 'קורא', 'text': 'בהערה'}],
                                                                                              'sideHead': {'side': 'left', 'look': 'box'}},
            'layout': {'template': template, 'page': {'size': 'custom', 'w': 170, 'h': 240, 'top': 17, 'bottom': 19, 'inner': 21, 'outer': 15, 'mirror': True, 'header': True, 'pageNum': 'top-outer', 'pageNumFmt': 'num', 'firstPage': 5},
                       'body': {'columns': 2, 'colGap': 6, 'colRule': True, 'sideWidth': 0.3}, 'notesGap': 4,
                       'sections': [section('x1', 'משנה', ['s1'], beside[0], columns=2, lead='until', fontSize=9.5), section('x2', 'הלכה', ['s2'], beside[1], columns=2, runIn=False, font='Noto Rashi Hebrew'),
                                    section('x3', 'ציונים', ['s3'], columns=3, fontSize=8.5, lead='words', leadN=2), section('x4', 'הערות', ['s4', 's7'], showTitle=False, fontSize=9),
                                    section('x5', 'סוף', ['s5'], 'end'), section('x6', 'צד', ['s6'], 'margin', fontSize=8.5, showTitle=False), section('review', 'פרטי', ['s8'], 'hidden')]}}


INSIDE = {n: W() for n in ('main', 'ext', 'source', 'foot', 'other', 'review', 'end', 'side', 'nested', 'deeper', 'again', 'tail')}
CELLS = [W(1) for _ in range(8)]
body = [
    node('title_page', p(W(), style='body'), look='frame'),
    node('toc', depth=2, title='תוכן'),
    h(1, W(2)),
    h(2, W(2)),
    p('פתיחה ', note('s1', INSIDE['main'] + ' ', note('s3', INSIDE['nested'], note('s2', INSIDE['deeper'])), note('s3', INSIDE['again']), ' ' + INSIDE['tail']), ' אחרי ', note('s2', INSIDE['ext']), note('s3', INSIDE['source']), t(' סוף'), style='dibur'),
    p(W(), note('s4', INSIDE['foot']), W(), note('s7', INSIDE['other']), W(), note('s8', INSIDE['review']), note('s5', INSIDE['end']), note('s6', INSIDE['side'])),
    p(t('עבה', 'bold'), t('נטוי', 'italic'), t('קו', mark('underline', kind='double', color='#ff0000')), t('מחוק', mark('strike', double=True)), t('עליון', 'sup'), t('תחתון', 'sub'), t('נסתר', 'hidden'), t('מורם', mark('raise', pt=3)),
      t('מרווח', mark('letterspace', pt=2)), t('אדום', mark('color', color='#ff0000')), t('מרקר', mark('highlight', color='#fff2a8')), t('גופן', mark('font', family='"David Libre", serif')), t('גדול', mark('size', pt=20)), t('קטן', mark('scale', pct=50)),
      t('דיבור', 'dibur'), t('ציון', 'source'), t('כחול', mark('wchar', id='t1')), t('אתר', mark('link', href='https://example.com/?a=1&b=2')), t('פנימי', mark('link', to='b1'))),
    p('עברית עם ', t('Word 2024 (x)'), ' ועוד 12-15 & <תג> "מרכאות"', node('hard_break'), 'שורה\tטאב'),
    p(W(), align='center', firstIndent=2, indent=1, spaceBefore=7, spaceAfter=9, lineExact=20, keepNext=True, shade='#eeeeee', border='box', tabs='30:end:dot'),
    p(W(), breakBefore='page', nudge=2, track=-15, keepTogether=True, dropcap=True, ending='goblet', cols=2),
    p('english only text', dir='ltr'),
    p(W(), style='source', wordSpace=120),
    p('בלי הערה ', t(W(1), mark('comment', id='c1')), t(' ועוד ', mark('comment', id='c1')), note('s1', t(W(1), mark('comment', id='c2')))),
    p('ערך', node('index_entry', term='בית:מדרש', sub='ישן', see='ספר'), ' ראו ', node('xref', to='b1', cache='פרק שני')),
    node('ordered_list', node('list_item', p(W()), node('bullet_list', node('list_item', p(W())))), node('list_item', p(W()), p(W())), kind='heb', order=3),
    node('ordered_list', node('list_item', p(W())), kind='heb', cont=True),
    node('blockquote', p(W())),
    node('divider', kind='stars', caption=''), node('divider', kind='diamond', caption='סוף הפרק'), node('divider', kind='line'),
    node('page_break'),
    node('table', node('table_row', node('table_header', p(CELLS[0]), colspan=2, colwidth=[100, 200]), node('table_header', p(CELLS[1]), colwidth=[300])),
         node('table_row', node('table_cell', p(CELLS[2]), rowspan=2, background='#ffeecc'), node('table_cell', p(CELLS[3])), node('table_cell', p(CELLS[4]), valign='middle')),
         node('table_row', node('table_cell', p(CELLS[5], note('s1', W()))), node('table_cell', p(CELLS[6]), p(CELLS[7]))), borders='outer', align='center'),
    node('section_break', start='continuous', cols=3, colGap=5, colRule=True, top=30),
    p(W()),
    node('column_break'),
    p(W()),
    node('image', src=png(40, 20), width=50, align='left', caption='כיתוב לתמונה'),
    node('image', src='https://example.com/x.png', width=50),
    p('סמל ', node('word_object', src=png(10, 10), w=5, h=5, label='סמל'), ' תיבה ', node('word_object', key='k', label='תיבה', boxParts=[['טקסט ', 'שבתיבה'], ['ועוד']])),
    h(3, W(2)), h(3, W(2), numbered=False),
    node('index_block', title='מפתח'),
]
file = lambda name, m, d, **more: (lambda f: (f.write_text(json.dumps({'format': 'ktav-yad', 'version': 1, 'docId': 'd1', 'saved': '', 'meta': m, 'doc': {'type': 'doc', 'content': d}, 'orphans': []} | more), encoding='utf-8'), f)[1])(tmp / name)


def letters(n):
    """כל הטקסט של חיבור, גם של ההערות, ושל מה שיש בו טקסט ואינו פסקה."""
    a = n.get('attrs') or {}
    own = {'text': n.get('text', ''), 'index_entry': '', 'xref': a.get('cache', ''), 'image': a.get('caption', ''), 'toc': a.get('title', ''), 'divider': a.get('caption', ''),
           'word_object': '' if (a.get('src') or '').startswith('data:') else ''.join(map(''.join, a.get('boxParts') or [])) or a.get('label', '')}.get(n['type'], '')
    return own + ''.join(letters(c) for c in n.get('content') or [])


def text_of(blocks):
    return ''.join(b.get('text', '') if b['kind'] == 'para' else ''.join(text_of(c['blocks']) for row in b['rows'] for c in row['cells']) if b['kind'] == 'table' else '' for b in blocks)


sorted_ = lambda s: sorted(re.sub(r'[^\u05d0-\u05eaA-Za-z0-9]', '', s))


def read(docx, more=()):
    """מה ש־WordCraft קורא מהקובץ."""
    out = docx.with_suffix('.json')
    r = subprocess.run([str(CLI), 'convert', str(docx), str(out)], capture_output=True, text=True, encoding='utf-8')
    if r.returncode:
        raise RuntimeError(r.stderr[:300])
    return json.loads(out.read_text(encoding='utf-8'))


def pane(reader, data):
    msg, want = tmp / 'msg.json', tmp / 'want.json'
    msg.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
    want.write_text(json.dumps({'_open': reader.settings()}, ensure_ascii=False), encoding='utf-8')
    r = subprocess.run([NODE, str(ROOT / 'tests/pane_node.mjs'), str(PANE), str(msg), '-', '-', str(want)], capture_output=True)
    return json.loads(r.stdout) if r.returncode == 0 else {'error': r.stderr.decode()[-600:]}


def same_layout(name, m, got, reader):
    """המידות, המדורים והציונים שהמנוע מקבל – מול אלה שבקובץ של רושם."""
    L = m['layout']
    if 'error' in got:
        return check(f'{name}: the pane builds it', False, got['error'])
    check(f'{name}: the template and the page', got['template'] == L['template'] and all(got['page'].get(k) == L['page'].get(k) for k in ('w', 'h', 'top', 'bottom', 'inner', 'outer', 'mirror', 'pageNum', 'pageNumFmt')),
          {k: (got['page'].get(k), L['page'].get(k)) for k in L['page'] if got['page'].get(k) != L['page'].get(k)})
    names, by_id = {s['id']: s['name'].removeprefix('רושם – ') for s in reader.systems()}, {s['id']: s for s in m['systems']}
    wrong = []
    for sec in L['sections']:
        for id in sec['systems']:
            s = by_id[id]
            if s['role'] in ('end',):
                continue
            found = [g for g in got['sections'] if g['systems'] and g['systems'][0] in names and (names[g['systems'][0]] == place_of(reader, s, m))]
            if not found:
                if s['role'] != 'review':
                    wrong.append((s['name'], 'no section'))
                continue
            g, mine = found[0], next(x for x in got['systems'] if x['id'] == found[0]['systems'][0])
            wrong += [(s['name'], k, g.get(k), sec.get(k)) for k in ('position', 'columns', 'runIn', 'showTitle', 'fontSize', 'font') if g.get(k) != sec.get(k)]
            wrong += [(s['name'], 'mark', mine['markFmt'], s['markFmt'])] if mine['markFmt'] != s['markFmt'] else []
            wrong += [(s['name'], 'label', mine['labelFmt'], s['labelFmt'])] if mine['labelFmt'] != s['labelFmt'] else []
            if sec['showTitle'] and sec['position'] != 'hidden' and len(sec['systems']) == 1 and g['title'] != sec['title']:
                wrong.append((s['name'], 'title', g['title'], sec['title']))
    check(f'{name}: every system in its section, with its marks', not wrong, wrong)
    for level, h_ in m['styles']['heading'].items():
        mine = got['styles']['heading'][level]
        check(f'{name}: heading {level}', all(mine.get(k) == h_[k] for k in ('font', 'size', 'align', 'deco') if h_.get(k)), (mine, h_))
    b = m['styles']['para']['body']
    check(f'{name}: the body text', all(got['styles']['para']['body'][k] == b[k] for k in ('font', 'size', 'lh', 'spaceAfter')), (got['styles']['para']['body'], b))


def place_of(reader, s, m):
    """השם שהמערכת קיבלה כאן, לפי ההמרה עצמה."""
    if s['role'] == 'foot':
        return 'הערת שוליים'
    return converted[id(m)][s['id']].name


converted = {}


def through(name, path):
    """קובץ ← ההמרה ← WordCraft ← הגשר."""
    data = ktav.read(path)
    w = ktav.Writer(data)
    out = tmp / f'{name}.docx'
    out.write_bytes(w.package())
    converted[id(data['meta'])] = w.systems
    with zipfile.ZipFile(out) as z:
        broken = []
        for part in z.namelist():
            if part.endswith(('.xml', '.rels')):
                try:
                    ElementTree.fromstring(z.read(part))
                except ElementTree.ParseError as e:
                    broken.append((part, str(e)))
    check(f'{name}: every part is sound XML', not broken, broken)
    return data, w, out


# ---------- הקובץ עצמו
path = file('הכול.ktav', meta(), body)
before = path.read_bytes(), path.stat().st_mtime_ns
data, writer, docx = through('all', path)
check('the file of Roshem is only read', (path.read_bytes(), path.stat().st_mtime_ns) == before)
lost = dict(writer.lost)
said = ' '.join(lost)
for what in ('תמונה', 'הפניה צולבת', 'קישור', 'תיבת טקסט', 'ריווח בין המילים', 'כותרת בלי מספר'):
    check(f'what does not pass is told: {what}', what in said, lost)
if CLI:
    doc = read(docx)
    got = text_of(doc['body']) + ''.join(text_of(q['blocks']) for q in doc['parts'].values() if q['kind'] in ('footnote', 'endnote', 'comment'))
    # הכותרות חוזרות בתוכן העניינים, והתמונה שלא עברה השאירה סימן
    twice = ''.join(letters(n) for n in body if n['type'] == 'heading' and n['attrs']['level'] <= 2)
    want = letters({'type': 'doc', 'content': body}) + twice + 'תמונהשלאהועברה' + ''.join(c['text'] for c in meta()['settings']['comments'])
    check('not one letter is lost', sorted_(got.replace('[', '').replace(']', '')) == sorted_(want), (len(sorted_(got)), len(sorted_(want)), ''.join(sorted(set(sorted_(want)) ^ set(sorted_(got))))))
    r = Reader()
    sent = r.whole(doc)
    names = {s['id']: s['name'] for s in sent['systems']}
    where = {}
    for part, q in doc['parts'].items():
        if q['kind'] in ('footnote', 'endnote'):
            where[text_of(q['blocks']).strip('\ufffc ')] = names.get(r.system_of(int(part)), r.system_of(int(part)))
    for key, name in (('ext', 'רושם – הלכה'), ('source', 'רושם – ציונים'), ('foot', 'הערת שוליים'), ('review', 'רושם – לעצמי'), ('side', 'רושם – כותרות צד'), ('end', 'end')):
        check(f'the note is in its system: {name}', where.get(INSIDE[key]) == name, where)
    check('two systems of one name stay two', where.get(INSIDE['other']) not in (None, 'רושם – הלכה') and len(set(names.values())) == len(names), names)
    blocks = [b for bs in sent['blocks'].values() for b in bs]
    first = next(x for b in blocks if b['kind'] == 'p' for x in b['runs'] if x.get('note') and INSIDE['main'] in ''.join(y.get('t', '') for y in x['runs']))
    inner = [(names.get((x.get('l') or {}).get('n')), x.get('t', '')) for x in first['runs']]
    check('notes inside a note are of their own systems, and the note goes on after them',
          [(n, s) for n, s in inner if s.strip()] == [(None, INSIDE['main'] + ' '), ('רושם – ציונים', INSIDE['nested']), ('רושם – הלכה', INSIDE['deeper']), ('רושם – ציונים', INSIDE['again']), (None, ' ' + INSIDE['tail'])]
          or [(n, s.strip()) for n, s in inner if s.strip()] == [(None, INSIDE['main']), ('רושם – ציונים', INSIDE['nested']), ('רושם – הלכה', INSIDE['deeper']), ('רושם – ציונים', INSIDE['again']), (None, INSIDE['tail'])], inner)
    look = {x['t']: x['l'] for b in blocks if b['kind'] == 'p' for x in b['runs'] if x.get('t')}
    for text, key, value in (('עבה', 'b', True), ('נטוי', 'i', True), ('קו', 'u', True), ('מחוק', 's', True), ('עליון', 'v', 'sup'), ('תחתון', 'v', 'sub'), ('אדום', 'c', '#ff0000'), ('מרקר', 'h', '#ffff00'), ('גדול', 'z', 20), ('קטן', 'z', 6),
                             ('ציון', 'z', 9.5), ('דיבור', 'b', True), ('כחול', 'c', '#0000ff')):
        check(f'the look of "{text}"', look.get(text, {}).get(key) == value, look.get(text))
    paras = [b for b in blocks if b['kind'] == 'p']
    one = lambda **k: next((b for b in paras if all(b.get(x) == v for x, v in k.items())), None)
    polished = next((b for b in paras if (b.get('polish') or {}).get('n') == 2), {})
    check('polish of a paragraph is kept', polished.get('polish') == {'n': 2, 't': -15, 'k': 1, 'd': 3, 'g': 1, 'c': 2} and polished.get('page'), polished.get('polish'))
    check('the opening words of a style', next(b for b in paras if any(x.get('note') for x in b['runs']))['polish'] == {'l': 2}, [b.get('polish') for b in paras[:8]])
    shaped = one(align='center', page=False, level=0) and next(b for b in paras if b.get('shape', {}).get('shade') == '#eeeeee')
    check('the shape of a paragraph', shaped and shaped['align'] == 'center' and shaped['shape'].get('before') == 7 and shaped['shape'].get('after') == 9 and abs(shaped['shape'].get('first', 0) - 2 * 12 * 25.4 / 72) < 0.3 and shaped['shape'].get('next'), shaped and shaped['shape'])
    quoted = next(b for b in paras if b['style'] == 'מקור / ציטוט')
    check('a style of a paragraph, by its name', quoted['shape'].get('font') == 'Noto Rashi Hebrew' and abs(quoted['shape'].get('line', 0) - 1.5) < 0.02 and quoted['shape'].get('start', 0) > 4, quoted['shape'])
    check('a left-to-right paragraph', any(not b['rtl'] and 'english' in ''.join(x.get('t', '') for x in b['runs']) for b in paras))
    check('the numbers of lists', [b['label'] for b in paras if b['label']] == ['ג.', '◦', 'ד.', 'ה.'], [b['label'] for b in paras if b['label']])
    check('headings keep their level', [b['level'] for b in paras if b['level']] == [1, 2, 3, 3], [b['level'] for b in paras if b['level']])
    terms = [x['xe'] for b in paras for x in b['runs'] if x.get('xe')]
    check('an index entry', terms == [{'term': 'בית:מדרש', 'sub': 'ישן', 'see': 'ספר'}], terms)
    check('a table of contents', sum(b['kind'] == 'toc' for b in blocks) == 2, [b['kind'] for b in blocks][:6])
    grid = next(b for b in blocks if b['kind'] == 'table')
    check('a table: merged cells, widths, borders', [[(c['span'], c.get('rowspan', 1)) for c in row] for row in grid['rows']] == [[(2, 1), (1, 1)], [(1, 2), (1, 1), (1, 1)], [(1, 1), (1, 1)]] and grid['borders'] == 'outer' and grid['align'] == 'center'
          and grid['rows'][1][0].get('background') == '#ffeecc' and grid['rows'][0][0].get('header') and [round(x / grid['rows'][1][0]['colwidth'][0]) for c in grid['rows'][1] for x in c['colwidth']] == [1, 2, 3], grid)
    check('sections and columns', [(s['start'], s['cols'], s['rule']) for s in sent['page']['sections']][1:] == [('continuous', 3, True)], sent['page']['sections'])
    pictures = [x for b in paras for x in b['runs'] if x.get('img', '').startswith('media/')]
    check('the pictures are in the document, at their size', len(pictures) == 2 and abs(pictures[0]['w'] - 50) < 1.5, pictures)
    remarks = [text_of(q['blocks']) for q in doc['parts'].values() if q['kind'] == 'comment']
    check('remarks of a reader are comments', sorted(x.replace('\n', '') for x in remarks) == sorted(['לבדוקשוב', 'בהערה']) or len(doc.get('comments') or []) == 2, (remarks, doc.get('comments')))
    check('the name of the work is the name of the document', doc['core']['title'] == 'חיבור לבדיקה', doc['core'])
    # נפתח כמסמך חדש, ונשמר בלי זכר לקובץ הזמני
    script, saved = tmp / 's.json', tmp / 'saved.docx'
    script.write_text(json.dumps({'commands': [{'command': 'file.newFromTemplate', 'params': {'path': str(docx), 'replaceBlank': True}}, 'tools.detachTemplate', {'command': 'file.save', 'params': {'path': str(saved), 'copy': True}}]}), encoding='utf-8')
    ran = subprocess.run([str(CLI), 'run', '--script', str(script), str(tmp / 'none.docx')] if False else [str(CLI), 'run', '--script', str(script)], capture_output=True)
    ok = saved.is_file() and all(b'all.docx' not in zipfile.ZipFile(saved).read(n) for n in zipfile.ZipFile(saved).namelist())
    check('it opens as a new document that does not remember the temporary file', ok, ran.stderr.decode()[-300:])
    if NODE and PANE.is_dir():
        for template in ('mb', 'sa', 'gemara', 'regular', 'parallel'):
            d2, _, x = through(template, file(f'{template}.ktav', meta(template), body))
            r = Reader()
            same_layout(template, d2['meta'], pane(r, r.whole(read(x))), r)

# ---------- מקרים שבהם דבר אחד היה נעלם, נחלק או מתמזג
def small(content, m=None, **more):
    """קובץ קטן ← (הכותב, מה ש־WordCraft קורא, מה שהגשר שולח, הקורא)."""
    data = ktav.read(file('קטן.ktav', m or meta('regular'), content, **more))
    w = ktav.Writer(data)
    x = tmp / 'small.docx'
    x.write_bytes(w.package())
    d = read(x)
    r = Reader()
    return w, d, r.whole(d), r


def notes_in(content):
    n = content.get('type') == 'note'
    return n + sum(notes_in(c) for c in content.get('content') or [])


if CLI and NODE and PANE.is_dir():
    B = node('hard_break')
    for what, inside in (('a line break', [note('s3', 'גג', B, 'דד')]), ('an index entry', [note('s3', 'גג', node('index_entry', term='ערך'), 'דד')]),
                               ('a note of the same system inside it', [note('s3', 'גג', note('s3', 'דד'))]), ('one that ends with another, and then the same', [note('s3', 'גג', note('s2', 'דד')), note('s2', 'הה')]),
                               ('two of one system, side by side', [note('s3', 'גג'), note('s3', 'דד')])):
        one = p('א', note('s1', 'ב', *inside, 'ו'), 'ז')
        w, _, sent, r = small([one])
        made = [n for n in pane(r, sent)['nodes'] if n['type'] == 'note']
        check(f'a note inside a note: {what}', len(made) == notes_in(one) and not any('פנימית' in k for k in w.lost), (len(made), notes_in(one), dict(w.lost)))
    for what, inside, told in (('goes on after its own note', note('s3', 'גג', note('s2', 'דד'), 'הה'), 'נחלקה'), ('empty', note('s3'), 'ריקה')):
        w, *_ = small([p('א', note('s1', 'ב', inside, 'ו'))])
        check(f'a note inside a note, told: {what}', any(told in k for k in w.lost), dict(w.lost))
if CLI:
    remark = mark('comment', id='c1')
    for what, content in (('starts in the text and ends in a note', [p(t('אא', remark), note('s1', t('בב', remark)))]), ('starts in a note', [p(note('s1', t('בב', remark)), t('אא', remark))]), ('goes over paragraphs', [p(t('אא', remark)), p(t('בב', remark))])):
        small(content)
        x = zipfile.ZipFile(tmp / 'small.docx').read('word/document.xml').decode()
        check(f'a remark of a reader that {what}', all(x.count(k) == 1 for k in ('commentRangeStart', 'commentRangeEnd', 'commentReference')), x[-600:])
    dib = [p(W(1), style='dibur') for _ in range(4000)]
    small(dib)
    marks_ = re.findall(r'w:name="(_roshem_[^"]+)"', zipfile.ZipFile(tmp / 'small.docx').read('word/document.xml').decode())
    check('every polish has a name of its own', len(marks_) == 4000 == len(set(marks_)) and max(map(len, marks_)) <= 40, (len(marks_), len(set(marks_))))
    small([p('א', breakBefore='lock', nudge=2, track=-15, keepTogether=True, lastCenter=True, dropcap=9, lead=99, ending='goblet', cols=6)])
    check('and a name that Word takes', all(len(n) <= 40 for n in re.findall(r'w:name="(_roshem_[^"]+)"', zipfile.ZipFile(tmp / 'small.docx').read('word/document.xml').decode())))
    cell_ = lambda s, **a: node('table_cell', p(s), **a)
    w, d, *_ = small([node('table', node('table_row', cell_('א'))), node('table', node('table_row', cell_('ב')))])
    check('two tables side by side stay two', [b['kind'] for b in d['body']][:3] == ['table', 'para', 'table'], [b['kind'] for b in d['body']])
    w, d, sent, _ = small([node('table', node('table_row', cell_('א'), cell_('ב'), cell_('ג', rowspan=3)), node('table_row', cell_('ד')), node('table_row', cell_('ה'), cell_('ו')))])
    grid = next(b for bs in sent['blocks'].values() for b in bs if b['kind'] == 'table')
    check('a tall cell stays tall beside a short row', grid['rows'][0][2].get('rowspan') == 3, grid['rows'])
    # כותרות שהמספר שלהן כתוב ביד: רק הרמה שלהן בלי מספור אוטומטי
    _, _, _, r = small([h(2, 'סימן א', numbered=False)])
    heads_ = json.loads(r.settings())['heads']
    check('automatic numbers of headings stay on where nobody wrote them by hand', heads_['2']['num'] == '' and heads_['3']['num'] == 'seif', heads_)
    swapped = meta('regular')
    swapped['layout']['sections'] = [swapped['layout']['sections'][i] for i in (2, 1, 0, 3, 4, 5, 6)]
    _, _, sent, r = small([p('א', note('s1', 'ב'), note('s2', 'ג'), note('s3', 'ד'))], swapped)
    check('the sections stay in the order the user gave', [s['name'] for s in sent['systems'][1:4]] == ['רושם – ציונים', 'רושם – הלכה', 'רושם – משנה'], sent['systems'])
    if NODE and PANE.is_dir():
        classic = meta('regular')
        classic['layout'] |= {'preset': 'classic'}
        classic['layout']['page'] |= {'footerEdge': 7, 'hfZones': {'top': {'odd': ['ימין', '', 'שמאל'], 'even': ['', 'אמצע', '']}, 'bottom': {'odd': ['', '{עמוד}', ''], 'even': ['', '', '']}}}
        _, _, sent, r = small([p('א')], classic)
        got = pane(r, sent)
        check('the classic book keeps its headers and its own settings', got['page'].get('footerEdge') == 7 and 'שמאל' in json.dumps(got['page'].get('hfZones'), ensure_ascii=False), got.get('error') or got['page'])
        _, _, sent, r = small([p('א', note('s5', 'ב'), note('s6', 'ג'))], {'title': 'א'})
        got = pane(r, sent)
        check('a file without settings opens as Roshem opens it', got['template'] == 'mb' and [n['attrs']['sys'] for n in got['nodes'] if n['type'] == 'note'][0] == 'end' and any(s['position'] == 'margin' for s in got['sections']), got.get('error') or got['sections'])
    word_ = io.BytesIO()
    with zipfile.ZipFile(word_, 'w') as z:
        z.writestr('word/header1.xml', '<w:hdr><w:p><w:r><w:t>כותרת</w:t></w:r></w:p></w:hdr>')
    from_word = file('מוורד.ktav', meta() | {'word': {'x': 1}}, [p('א')], wordPkg={'b64': base64.b64encode(word_.getvalue()).decode()})
    check('page headers that are only in the original Word file are told', any('קובץ ה־Word המקורי' in k for k, _ in ktav.convert(from_word)[2]), ktav.convert(from_word)[2])
    w, _, _, r = small([p('א'), node('index_block', title='מפתח שלי')], meta('regular') | {'leaflet': {'w': 148, 'h': 210, 'frames': [{'type': 'image', 'src': png(4, 4)}]}})
    check('a leaflet: its page, and its pictures are told', w.page['w'] == json.loads(r.settings())['w'] == 148 and any('תמונה' in k for k in w.lost) and any('המפתח' in k for k in w.lost) and any('נמחק' in k for k in w.lost), dict(w.lost))

# ---------- קבצים פגומים וזדוניים
for name, raw, says in (('ריק', b'', 'פגום'), ('קטוע', path.read_bytes()[:5000], 'פגום'), ('אחר', b'{"format": "other"}', 'לא מסמך'), ('חדש', b'{"format": "ktav-yad", "version": 2, "doc": {"type": "doc", "content": []}}', 'חדשה יותר'),
                        ('בלי מסמך', b'{"format": "ktav-yad", "version": 1}', 'פגום'), ('צומת', b'{"format": "ktav-yad", "version": 1, "doc": {"type": "doc", "content": [7]}}', 'פגום'),
                        ('עמוק', b'{"format": "ktav-yad", "version": 1, "doc": ' + b'{"type": "doc", "content": [' * 5000 + b']}' * 5000 + b'}', 'פגום')):
    f = tmp / f'{name}.ktav'
    f.write_bytes(raw)
    try:
        ktav.convert(f)
        check(f'a bad file is refused: {name}', False, 'converted')
    except ktav.Unreadable as e:
        check(f'a bad file is refused: {name}', says in str(e), e)
for what, m in (('half an emoji in a title', {'layout': {'template': 'mb', 'sections': [{'title': 'א\ud83d', 'systems': ['s1']}], 'page': {'hfZones': {'top': {'odd': ['\uffff', '', '']}}}}}),
                ('a number without end', {'layout': {'template': 'mb', 'sections': [], 'body': {'x': 1e999}}}), ('a long color', {'systems': [{'id': 's1', 'color': 'rgb(' + '9' * 5000 + ',1,1)'}]})):
    docx_, *_ = ktav.convert(file('פגום.ktav', m, [p('א', note('s1', 'ב'))]))
    kept = ElementTree.fromstring(zipfile.ZipFile(io.BytesIO(docx_)).read('customXml/item1.xml')).text
    check(f'a strange value does not stop it: {what}', json.loads(kept, parse_constant=lambda c: 1 / 0)['v'] == 4)
for what, content, says in (('rowspans', [node('table', *[node('table_row', node('table_cell', p('א'), rowspan=5000)) for _ in range(3000)])], 'גדולות מדי'), ('tables of contents', [node('toc')] * 3000 + [h(1, 'א')] * 3000, '')):
    began = time.perf_counter()
    try:
        ktav.convert(file('זדוני.ktav', meta(), content))
        said_ = ''
    except ktav.Unreadable as e:
        said_ = str(e)
    check(f'a small file cannot fill the memory: {what}', says in said_ and time.perf_counter() - began < 15, (said_, time.perf_counter() - began))
odd = file('מוזר.ktav', {'title': 5, 'systems': [None, {'id': 7}, {'id': 's1', 'name': '<w:p>&"\x01', 'color': '"/><x', 'markFmt': '<b>'}], 'styles': {'para': {'body': {'size': 'x', 'font': '"><x', 'lh': None}}, 'heading': [], 'chars': 3},
                         'layout': {'template': 'x', 'page': {'w': -5, 'h': 1e9, 'top': None}, 'sections': [None, {'systems': 's1'}]}}, [p('א\x00ב\ud800', note('zz', 'ג'), align='<x>', indent='9', size=1e9, tabs='a:b;5'), h(99, 'ד')])
_, w, out = through('odd', odd)
if CLI:
    check('and a file with strange values still gives a document', sorted_(text_of(read(out)['body'])) == sorted_('אבד'))
big = file('גדול.ktav', meta('regular'), [p(*(x for i in range(20) for x in (t(words(12, k + i) + ' ', *(['bold'] if i % 5 == 0 else [])), note(f's{1 + i % 4}', words(8, i))))) for k in range(500)])
began = time.perf_counter()
ktav.convert(big)
took = time.perf_counter() - began
check(f'a book of {big.stat().st_size >> 20} MB is converted without a long wait', took < 30, f'{took:.1f} s')

# ---------- הגשר
class Fake:
    def __init__(self, busy=0, fails=''):
        self.asked, self.busy, self.fails = [], busy, fails

    def run(self, command, **params):
        if command == 'file.newFromTemplate' and self.busy:
            self.busy -= 1
            raise CommandError('timeout: not run')
        self.asked.append((command, params, Path(params['path']).is_file() if 'path' in params else None))
        if self.fails:
            raise CommandError(self.fails)


def start(path, **fake):
    opened, said, wc = [], [], Fake(**fake)

    class Bridge(main.Bridge):
        def open(self, url=None):
            opened.append(self.doc)
            self.port, self.channel = 0, wc

        def watch(self):
            opened.append(self)

    with mock.patch.object(main, 'Bridge', Bridge), mock.patch.object(sys, 'argv', ['main.py', str(path), '--no-pane']), mock.patch.object(main.windows, 'say', lambda title, text: said.append(text), create=True), mock.patch('builtins.print'):
        main.main()
    return opened, said, wc


opened, said, wc = start(path, busy=2)
check('WordCraft starts without a file', opened and opened[0] is None, opened)
check('the converted document is opened as a new one, once', [c for c, *_ in wc.asked] == ['file.newFromTemplate', 'tools.detachTemplate'] and wc.asked[0][1].get('replaceBlank') and wc.asked[0][2], wc.asked)
check('the path of the .ktav never reaches WordCraft', '.ktav' not in json.dumps(wc.asked) and not Path(wc.asked[0][1]['path']).exists(), wc.asked)
check('and the user is told what did not pass', said == [] and any('תיבת טקסט' in n and 'לא השתנה' in n for n in opened[1].notes), opened[1].notes)
check('the file is still as it was', (path.read_bytes(), path.stat().st_mtime_ns) == before)
opened, said, wc = start(path, fails='boom')
check('a failure in WordCraft is told', len(said) == 1 and 'boom' in said[0], said)

opened, said, wc = start(path, fails='timeout: may still be running')
check('a late answer is not called a failure', len(said) == 1 and 'לא ידוע' in said[0], said)
real, calls = Fake.run, []


def only_detach(self, command, **params):
    if command == 'tools.detachTemplate':
        raise CommandError('boom')
    return real(self, command, **params)


with mock.patch.object(Fake, 'run', only_detach):
    opened, said, wc = start(path)
check('a document that is open is never said not to be', said == [], said)

# ---------- קבצים אמיתיים, אם יש
for f in sorted(Path(sys.argv[1]).glob('*.ktav')) if len(sys.argv) > 1 and CLI else []:
    d, w, x = through(f.stem, f)
    doc = read(x)
    got = text_of(doc['body']) + ''.join(text_of(q['blocks']) for q in doc['parts'].values() if q['kind'] in ('footnote', 'endnote'))
    check(f'{f.stem}: not one letter is lost', sorted_(got) == sorted_(letters(d['doc'])))
    r = Reader()
    same_layout(f.stem, d['meta'], pane(r, r.whole(doc)), r)

shutil.rmtree(tmp, ignore_errors=True)
print('\nall good' if not bad else f'\nFAILED {len(bad)}: ' + ' | '.join(bad))
sys.exit(1 if bad else 0)
