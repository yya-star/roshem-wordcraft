"""צורות, תיבות טקסט, קבוצות, תרשימים ותמונות בכותרות, מהמסמך עד החלונית. python shapes_check.py [קובץ יציאה ל־shapes_pane.cjs]

כל פריט חייב להיראות בעימוד: כתמונה ש־WordCraft מצייר (object.png), או כסימן גלוי במקומו. שום דבר לא נעלם בשקט, והמקומות
בפסקה (הסמן, השינויים) נשארים מכוונים גם אחרי הפריט. המסמכים נבנים כאן, ובהם מילים אקראיות בלבד.
"""
import base64
import ctypes
import http.client
import json
import os
import re
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import types
import zipfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'bridge'))
try:
    import windows  # noqa: F401
except (AttributeError, OSError):
    sys.modules['windows'] = types.ModuleType('windows')  # רק ב־Windows יש חלונות להזיז
import main
from edits import Edits, Refused
from reader import Reader
from wordxml import REL, X, para, run, words

CLI = os.environ.get('WORDCRAFT_CLI') or next((ROOT / 'app').glob('*/wordcraft-cli.exe'))
PANE = ROOT / 'pane' / 'pane'
NODE = shutil.which('node')
tmp = Path(tempfile.mkdtemp())
bad = []
MARK = '\ufffc'
NS = ('xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
      'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
      'xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture" xmlns:wps="http://schemas.microsoft.com/office/word/2010/wordprocessingShape" '
      'xmlns:wpg="http://schemas.microsoft.com/office/word/2010/wordprocessingGroup" xmlns:v="urn:schemas-microsoft-com:vml" xmlns:o="urn:schemas-microsoft-com:office:office"')
A = 'http://schemas.openxmlformats.org/drawingml/2006/picture'
SHAPE, GROUP = 'http://schemas.microsoft.com/office/word/2010/wordprocessingShape', 'http://schemas.microsoft.com/office/word/2010/wordprocessingGroup'


def check(what, ok, more=''):
    print('ok  ' if ok else 'FAIL', what, more if not ok else '', flush=True)
    if not ok:
        bad.append(what)


# ---- מסמכים
def png(w, h, rgb):
    raw = b''.join(b'\x00' + bytes(rgb) * w for _ in range(h))
    chunk = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d))
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b'')


def emu(mm):
    return round(mm * 36000)


COUNT = iter(range(1, 1000))


def drawing(uri, inner, w, h, at=None, behind=False, hidden=False):
    """בתוך השורה, או (at) צף: המקום בעמוד במ״מ."""
    n = next(COUNT)
    body = (f'<wp:extent cx="{emu(w)}" cy="{emu(h)}"/>{"" if at is None else "<wp:wrapNone/>"}<wp:docPr id="{n}" name="d{n}"{" hidden=" + chr(34) + "1" + chr(34) if hidden else ""}/>'
            f'<a:graphic><a:graphicData uri="{uri}">{inner}</a:graphicData></a:graphic>')
    if at is None:
        return f'<w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0">{body}</wp:inline></w:drawing></w:r>'
    return (f'<w:r><w:drawing><wp:anchor distT="0" distB="0" distL="0" distR="0" simplePos="0" relativeHeight="{n}" behindDoc="{int(behind)}" locked="0" layoutInCell="1" allowOverlap="1">'
            f'<wp:simplePos x="0" y="0"/><wp:positionH relativeFrom="page"><wp:posOffset>{emu(at[0])}</wp:posOffset></wp:positionH>'
            f'<wp:positionV relativeFrom="page"><wp:posOffset>{emu(at[1])}</wp:posOffset></wp:positionV>{body}</wp:anchor></w:drawing></w:r>')


def wsp(w, h, x=0, y=0, kind='rect', fill='C00000', text='', rot=0):
    look = f'<a:solidFill><a:srgbClr val="{fill}"/></a:solidFill>' if fill else '<a:noFill/>'
    turn = f' rot="{rot * 60000}"' if rot else ''
    box = f'<wps:txbx><w:txbxContent>{text}</w:txbxContent></wps:txbx>' if text else ''
    return (f'<wps:wsp><wps:cNvSpPr/><wps:spPr><a:xfrm{turn}><a:off x="{emu(x)}" y="{emu(y)}"/><a:ext cx="{emu(w)}" cy="{emu(h)}"/></a:xfrm><a:prstGeom prst="{kind}"><a:avLst/></a:prstGeom>{look}'
            f'<a:ln w="12700"><a:solidFill><a:srgbClr val="203040"/></a:solidFill></a:ln></wps:spPr>{box}<wps:bodyPr/></wps:wsp>')


def shape(w, h, at=None, behind=False, hidden=False, **look):
    return drawing(SHAPE, wsp(w, h, **look), w, h, at, behind, hidden)


def group(w, h, *members):
    return drawing(GROUP, f'<wpg:wgp><wpg:cNvGrpSpPr/><wpg:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{emu(w)}" cy="{emu(h)}"/><a:chOff x="0" y="0"/><a:chExt cx="{emu(w)}" cy="{emu(h)}"/></a:xfrm></wpg:grpSpPr>'
                   + ''.join(members) + '</wpg:wgp>', w, h)


def picture(rid, w, h, at=None, behind=False):
    return drawing(A, f'<pic:pic><pic:nvPicPr><pic:cNvPr id="1" name="p.png"/><pic:cNvPicPr/></pic:nvPicPr><pic:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
                   f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{emu(w)}" cy="{emu(h)}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic>', w, h, at, behind)


def vml(inner):
    return f'<w:r><w:pict>{inner}</w:pict></w:r>'


TAB = '<w:r><w:tab/></w:r>'
FIELD = '<w:fldSimple w:instr=" PAGE "><w:r><w:t>1</w:t></w:r></w:fldSimple>'
SECT = '<w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="{top}" w:right="1440" w:bottom="1440" w:left="1440" w:header="708" w:footer="708" w:gutter="0"/><w:bidi/>'


def write(name, body, header='', footer='', top=1440):
    path, image = tmp / f'{name}.docx', f'<Relationship Id="rId8" Type="{REL}image" Target="media/image1.png"/>'
    heads = [(k, f'{k}1.xml', rid, x) for k, rid, x in (('header', 'rId20', header), ('footer', 'rId21', footer)) if x]
    rels = lambda more='': f'{X}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">{image}{more}</Relationships>'
    ct = 'application/vnd.openxmlformats-officedocument.wordprocessingml.'
    files = {
        '[Content_Types].xml': f'{X}<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                               f'<Default Extension="xml" ContentType="application/xml"/><Default Extension="png" ContentType="image/png"/><Override PartName="/word/document.xml" ContentType="{ct}document.main+xml"/>'
                               + ''.join(f'<Override PartName="/word/{f}" ContentType="{ct}{k}+xml"/>' for k, f, _, _ in heads) + '</Types>',
        '_rels/.rels': f'{X}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="{REL}officeDocument" Target="word/document.xml"/></Relationships>',
        'word/_rels/document.xml.rels': rels(''.join(f'<Relationship Id="{rid}" Type="{REL}{k}" Target="{f}"/>' for k, f, rid, _ in heads)),
        'word/document.xml': f'{X}<w:document {NS}><w:body>{body}<w:sectPr>' + ''.join(f'<w:{k}Reference w:type="default" r:id="{rid}"/>' for k, _, rid, _ in heads)
                             + SECT.format(top=top) + '</w:sectPr></w:body></w:document>',
    }
    for k, f, _, x in heads:
        files[f'word/{f}'] = f'{X}<w:{"hdr" if k == "header" else "ftr"} {NS}>{x}</w:{"hdr" if k == "header" else "ftr"}>'
        files[f'word/_rels/{f}.rels'] = rels()
    with zipfile.ZipFile(path, 'w') as z:
        for k, v in files.items():
            z.writestr(k, v)
        z.writestr('word/media/image1.png', png(8, 4, (30, 90, 160)))
    return path


def cli(file, commands, save=None):
    """מריץ פקודות ומחזיר את התשובות שלהן."""
    script, out = tmp / 'script.json', []
    script.write_text(json.dumps({'file': str(file), 'commands': commands} | ({'save': [str(save)]} if save else {}), ensure_ascii=False), encoding='utf-8')
    r = subprocess.run([str(CLI), 'run', '--script', str(script), '--print'], capture_output=True)
    if r.returncode:
        raise RuntimeError(r.stderr.decode()[:800])
    return r.stdout.decode()


def doc_of(path):
    out = path.with_suffix('.json')
    subprocess.run([str(CLI), 'convert', str(path), str(out)], check=True, capture_output=True)
    return json.loads(out.read_text(encoding='utf-8'))


def read(path, drawn=True):
    r = Reader()
    r.drawn = drawn
    r.whole(doc_of(path))
    return r


def runs_of(r):
    """כל הרצפים של פריטים במה שנשלח לחלונית, לפי הסדר, גם בתאים ובהערות."""
    out = []

    def walk(x):
        if isinstance(x, dict):
            if 'img' in x or 'missing' in x:
                out.append(x)
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk([i[2] for i in r.items])
    return out


def replies(printed):
    """התשובות של object.png מתוך הפלט של wordcraft-cli run --print, לפי הסדר."""
    out, decoder, at = [], json.JSONDecoder(), 0

    def walk(x):
        if isinstance(x, dict):
            if 'png' in x and 'pixelWidth' in x:
                out.append(x)
            else:
                for v in x.values():
                    walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    while (at := min((k for k in (printed.find('{', at), printed.find('[', at)) if k >= 0), default=-1)) >= 0:
        try:
            x, at = decoder.raw_decode(printed, at)
            walk(x)
        except ValueError:
            at += 1
    return out


def pixels(data):
    """PNG של RGBA ← (רוחב, גובה, שורות של ארבעה בתים לפיקסל)."""
    w, h, depth, kind = struct.unpack('>IIBB', data[16:26])
    assert (depth, kind) == (8, 6), (depth, kind)
    raw, at = b'', 8
    while at < len(data):
        n, name = struct.unpack('>I4s', data[at:at + 8])
        raw += data[at + 8:at + 8 + n] if name == b'IDAT' else b''
        at += 12 + n
    raw, rows, last, step = zlib.decompress(raw), [], bytearray(w * 4), w * 4 + 1
    for y in range(h):
        how, line = raw[y * step], bytearray(raw[y * step + 1:(y + 1) * step])
        for i in range(w * 4):
            a, b, c = line[i - 4] if i > 3 else 0, last[i], last[i - 4] if i > 3 else 0
            p = a + b - c
            near = min((abs(p - a), 0, a), (abs(p - b), 1, b), (abs(p - c), 2, c))[2]
            line[i] = (line[i] + (0, a, b, (a + b) // 2, near)[how]) & 255
        rows.append(line)
        last = line
    return w, h, rows


def dark(rows, x0, x1):
    """כמה פיקסלים כהים ואטומים בין שני חלקים מהרוחב, בלי המסגרת."""
    w = len(rows[0]) // 4
    return sum(row[4 * x + 3] > 128 and max(row[4 * x:4 * x + 3]) < 90 for row in rows[6:-6] for x in range(round(w * x0) + 6, round(w * x1) - 6))


def pictures(r, path, keys):
    got = replies(cli(path, [{'command': 'object.png', 'params': {'at': r.drawing(k), 'scale': 2}} for k in keys]))
    return dict(zip(keys, got)) if len(got) == len(keys) else {}


def key_of(x):
    return x.get('img', '')[7:] if x.get('img', '').startswith('object/') else None


# ---- כל סוג של פריט, ואחרי כל אחד מילים
box = para(run(words(3, 4)))
CASES = [
    ('a shape', shape(60, 20)),
    ('a floating shape', shape(20, 20, at=(60, 60), kind='ellipse')),
    ('a text box', shape(60, 20, fill='', text=box)),
    ('an old (VML) text box', vml(f'<v:rect style="width:120pt;height:40pt" strokecolor="#203040"><v:textbox><w:txbxContent>{box}</w:txbxContent></v:textbox></v:rect>')),
    ('a group with a text box', group(80, 20, wsp(40, 20), wsp(40, 20, x=40, fill='', text=box))),
    ('an old (VML) group', vml('<v:group style="width:100pt;height:40pt" coordorigin="0,0" coordsize="1000,400"><v:rect style="position:absolute;left:0;top:0;width:500;height:400" fillcolor="#c00000"/>'
                               '<v:oval style="position:absolute;left:500;top:0;width:500;height:400" fillcolor="#00c000"/></v:group>')),
    ('a rule', vml('<v:rect style="width:0;height:3pt" o:hralign="center" o:hrstd="t" o:hr="t" fillcolor="#a0a0a0" stroked="f"/>')),
    ('a level line', drawing(SHAPE, wsp(50, 0, kind='line', fill=''), 50, 0)),
    ('an upright arrow', drawing(SHAPE, wsp(0, 30, kind='line', fill='').replace('</a:solidFill></a:ln>', '</a:solidFill><a:tailEnd type="triangle"/></a:ln>'), 0, 30)),
]
body = ''.join(para(run(words(3, i)) + x + run(' ' + words(4, i + 5))) for i, (_, x) in enumerate(CASES))
body += f'<w:tbl><w:tblPr/><w:tblGrid><w:gridCol w:w="4000"/></w:tblGrid><w:tr><w:tc><w:tcPr><w:tcW w:w="4000" w:type="dxa"/></w:tcPr>{para(run(words(2)) + shape(15, 10) + run(words(2, 3)))}</w:tc></w:tr></w:tbl>'
NAMES = [n for n, _ in CASES] + ['a shape in a table cell', 'a chart', 'a diagram']
last = {'story': 'body', 'path': [len(CASES) + 1], 'off': 0}
base, path = write('kinds', body + para(run(words(2, 9))) + para(run(words(2, 11)))), tmp / 'all.docx'
end = lambda i: {'story': 'body', 'path': [len(CASES) + 1 + i], 'off': len(words(2, 9 + 2 * i).encode())}
at_end = lambda i: {'command': 'select.range', 'params': {'anchor': end(i), 'focus': end(i)}}
cli(base, [at_end(0), {'command': 'insert.chart', 'params': {'type': 'column', 'width': 200, 'height': 120}},
           at_end(1), {'command': 'insert.smartArt', 'params': {'layout': 'process', 'width': 200, 'height': 120}}], path)
r = read(path)
found = runs_of(r)
check('every object is one run', len(found) == len(NAMES), [x.get('img') or x for x in found])
for name, x in zip(NAMES, found):
    check(f'{name} is asked for as a picture', bool(key_of(x)) and x['w'] > 0, x)
paras = [(p, b) for p, b in r.paras_in(r.doc['body']) if MARK in b['text']]
check('every object is one place in its paragraph', len(paras) == len(NAMES) and all(
    (a := r.spot({'story': 'body', 'path': list(p), 'off': b['text'].encode().index(MARK.encode())})) and (z := r.spot({'story': 'body', 'path': list(p), 'off': b['text'].encode().index(MARK.encode()) + 3}))
    and z['unit'] == a['unit'] + 1 for p, b in paras))
wrong = []
for p, b in paras:
    for off in [len(b['text'][:k].encode()) for k in range(len(b['text']) + 1)]:
        here = {'story': 'body', 'path': list(p), 'off': off}
        if r.place(r.spot(here)) != here:
            wrong.append((here, r.spot(here), r.place(r.spot(here))))
check('the caret comes back to every place in those paragraphs', not wrong, wrong[:3])
keys = [k for x in found if (k := key_of(x))]
check('each key leads back to its own object', all((at := r.drawing(k)) and r.stored(at['story'], at['path'])['text'].encode()[at['off']:at['off'] + 3].decode() == MARK for k in keys))
got = pictures(r, path, keys)
check('WordCraft draws every one of them', len(got) == len(keys))
for name, x in zip(NAMES, found):
    g = got.get(key_of(x))
    if g:
        _, _, rows = pixels(base64.b64decode(g['png']))
        check(f'{name}: something is drawn', sum(row[3::4].count(0) for row in rows) < sum(len(row) for row in rows) // 4)
        check(f'{name}: and the size sent is the size drawn', abs(x['mm'] - g['width'] * 25.4 / 72) < 0.8, (x['mm'], g['width'] * 25.4 / 72))
g = got.get(key_of(found[4])) if len(found) > 4 else None
check('the text inside a group is drawn', bool(g) and dark(pixels(base64.b64decode(g['png']))[2], 0.5, 1) > 30)

# ---- מה שמגיע לחלונית עצמה: כל פריט נראה, והמקומות שאחריו מכוונים
if NODE and (PANE / 'pane/book.js').is_file():
    msg, spots = tmp / 'msg.json', tmp / 'spots.json'
    msg.write_text(json.dumps(r.everything(), ensure_ascii=False), encoding='utf-8')
    ask = [r.spot({'story': 'body', 'path': list(p), 'off': len(b['text'].encode()) - 2}) for p, b in paras if len(p) == 1 and not b['text'].endswith(MARK)]
    spots.write_text(json.dumps(ask), encoding='utf-8')
    out = subprocess.run([NODE, str(ROOT / 'tests/pane_node.mjs'), str(PANE), str(msg), str(spots)], capture_output=True)
    pane = json.loads(out.stdout) if not out.returncode else {}
    shown = [n for n in pane.get('nodes', []) if n['type'] in ('image', 'word_object') and n['attrs']['src']]
    check('the pane shows a picture for each', len(shown) == len(NAMES), out.stderr.decode()[:300] or len(shown))
    check('and its places after an object stay in step', [x['back'] for x in pane.get('round') or []] == ask and bool(ask))
else:
    print('---  not checked in the pane (no node, or pane\\ was not built)')

# ---- שינוי גודל: תמונה בלבד
try:
    Edits(r).resize_image(r.spot({'story': 'body', 'path': list(paras[0][0]), 'off': paras[0][1]['text'].encode().index(MARK.encode())}), 1.5)
    check('dragging a handle of a shape is refused with a reason', False)
except Refused as e:
    check('dragging a handle of a shape is refused with a reason', 'WordCraft' in str(e), e)

# ---- המפתח: קבוע כשרק המקום השתנה, ואחר כשהטקסט שבתיבה או בקבוצה השתנה
doc = doc_of(path)
r = read(path)
before = [key_of(x) for x in runs_of(r)]
moved = json.loads(json.dumps(doc))
for i in range(len(CASES)):
    b = moved['body'][i]
    b['text'] = 'אב ' + b['text']
    b['runs'][0]['len'] += len('אב '.encode())
r.whole(moved)
check('words before an object do not ask for its picture again', [key_of(x) for x in runs_of(r)] == before and all(before), [before, [key_of(x) for x in runs_of(r)]])
check('and its place is the new one', all((at := r.drawing(k)) and r.stored(at['story'], at['path'])['text'].encode()[at['off']:at['off'] + 3].decode() == MARK for k in before if k))
check('nothing is kept of the places before', sum(len(p) if isinstance(p, dict) else 1 for p in r.drawings.values()) == len(before), len(r.drawings))
typed = json.loads(json.dumps(moved['body'][0]))
typed['text'] = 'גד ' + typed['text']
typed['runs'][0]['len'] += len('גד '.encode())
r.one('body', [0], typed)
at = r.drawing(before[0]) if before[0] else None
check('typing before an object moves its place too', at and typed['text'].encode()[at['off']:at['off'] + 3].decode() == MARK and key_of(runs_of(r)[0]) == before[0], at)
for which, name in ((2, 'a text box'), (4, 'a group with a text box')):
    edited = json.loads(json.dumps(doc))
    o = edited['body'][which]['objects'][0]
    story = o.get('story') or next((c['obj']['story'] for c in o.get('children') or [] if c['obj'].get('story')), None)
    p = edited['parts'][str(story)]['blocks'][0]
    p['text'] = 'אב ' + p['text']
    p['runs'][0]['len'] += len('אב '.encode())
    r = read(path)
    changed = r.whole(edited)
    after = [key_of(x) for x in runs_of(r)]
    check(f'a change of the text in {name} asks for a new picture, of it alone', changed and [i for i in range(len(before)) if after[i] != before[i]] == [which], [before[which], after[which]])

# ---- פריט מסובב, פריט מוסתר, ושני פריטים זהים
path = write('turned', para(run(words(2)) + shape(60, 10, at=(30, 60), rot=90) + run(words(2, 3))) + para(run(words(2)) + shape(20, 20, at=(30, 90), hidden=True) + run(words(2, 3)))
             + para(run(words(2)) + shape(9, 9) + run(words(1)) + shape(9, 9)))
r = read(path)
turned, hidden, *twins = runs_of(r)
check('a bar turned a quarter is as wide as it stands', abs(turned.get('mm', 0) - 10) < 0.5, turned)
check('a hidden object is not asked for, and not counted as missing', not key_of(hidden) and not hidden.get('missing') and not hidden.get('img', '').startswith('lost/'), hidden)
p = r.doc['body'][1]
check('and it is still one place', 'img' in hidden and r.spot({'story': 'body', 'path': [1], 'off': len(p['text'].encode())})['unit'] == len(p['text']))
check('two objects both get a picture', len(twins) == 2 and all(r.drawing(key_of(x)) for x in twins if key_of(x)) and all(map(key_of, twins)), twins)
ALONE = write('hidden', para(run(words(3))) + para(shape(20, 20, at=(30, 90), hidden=True)) + para(run(words(3, 3))))
r = read(ALONE)
alone, ends = r.items[1][2][0]['runs'], [{'story': 'body', 'path': [1], 'off': n} for n in (0, 3)]
# החלונית משמיטה פסקה שכל כולה תמונה שלא הגיעה
check('a paragraph of a hidden object alone is sent as a line that stays', len(alone) == 1 and not alone[0].get('img') and not alone[0].get('missing') and alone[0].get('hidden'), alone)
check('and its places stay in step', [r.spot(e)['unit'] for e in ends] == [0, 1] and [r.place(r.spot(e)) for e in ends] == ends)

# ---- מה שאי אפשר לצייר (WordCraft הרשמי): סימן במקומו, בגודל שלו, ונספר
r = read(tmp / 'all.docx', drawn=False)
marks = runs_of(r)
check('without object.png there is a mark in place of every object', len(marks) == len(NAMES) and all(re.fullmatch(r'lost/[^/]+/\d+x\d+', x.get('img', '')) and x['missing'] and x['w'] > 0 for x in marks), marks)

# ---- כותרות: סימן שלא נעלם, ומה שהחלונית צריכה כדי להציג במקומו את התמונה עצמה
INNER = para(run(words(2)) + picture('rId8', 20, 8) + run(' ' + words(1, 5)))
path = write('header', ''.join(para(run(words(40, i))) for i in range(30)), INNER + para(shape(30, 12, at=(150, 8), kind='ellipse')), para(shape(20, 8, fill='', text=para(FIELD))))
r = read(path)
top, bottom, pics = r.page['odd']['top'], r.page['odd']['bottom'], r.page.get('pics') or []
check('a picture in a header leaves a mark among its words', top and any(words(2) in z and '[לא מוצג: תמונה]' in z for z in top['zones']), top)
check('a footer that holds only a shape is not lost', bottom and any('[לא מוצג: תיבת טקסט]' in z for z in bottom['zones']), bottom)
check('the pane is told what to show there', len(pics) == 3 and all(p and p['img'].startswith('object/') for p in pics[:2]) and pics[0]['inline'] and not pics[1]['inline'], pics)
check('a page number inside a shape stays a mark: one picture would show one number on every page', len(pics) == 3 and pics[2] is None, pics)
head_keys = [p['img'][7:] for p in pics if p]
heads = pictures(r, path, head_keys) if head_keys else {}
check('and WordCraft draws it and says where', len(heads) == 2 and all(isinstance(g.get('x'), (int, float)) and g.get('pageWidth') for g in heads.values()), [{k: v for k, v in g.items() if k != 'png'} for g in heads.values()])
if len(heads) == 2:
    g = heads[head_keys[1]]
    check('in the place it has on the page', 'x' in g and abs(g['x'] * 25.4 / 72 - 150) < 0.5 and abs(g['y'] * 25.4 / 72 - 8) < 0.5, (g.get('x'), g.get('y')))
check('a document without such objects gets nothing new', 'pics' not in read(write('plain', para(run(words(5))), para(run(words(3)) + FIELD))).page)
header_doc = (r, path, head_keys)
BODY = ''.join(para(run(words(40, i))) for i in range(12))
TITLE = '<w:r><w:rPr><w:rFonts w:ascii="David" w:hAnsi="David" w:cs="David"/><w:sz w:val="36"/><w:szCs w:val="36"/></w:rPr><w:t xml:space="preserve">%s</w:t></w:r>' % words(2)
bare = read(write('title', BODY, para(TITLE))).page['odd']['top']['look']
looks = [read(write('title-picture', BODY, x)).page['odd']['top']['look'] for x in (para(picture('rId8', 20, 8) + TITLE), para(picture('rId8', 20, 8)) + para(TITLE))]
check('a picture before the words of a header does not change their font and size', bare['size'] == 18 and looks == [bare, bare], [bare, looks])
WATER = vml('<v:shapetype id="_x0000_t136" coordsize="21600,21600" o:spt="136" path="m@7,l@8,m@5,21600l@6,21600e"/><v:shape id="PowerPlusWaterMarkObject1" type="#_x0000_t136" '
            'style="position:absolute;margin-left:0;margin-top:0;width:400pt;height:100pt;rotation:315;mso-position-horizontal:center;mso-position-horizontal-relative:margin;'
            f'mso-position-vertical:center;mso-position-vertical-relative:margin" fillcolor="silver" stroked="f"><v:textpath style="font-family:&quot;David&quot;;font-size:1pt" string="{words(1)}"/></v:shape>')
water = write('water', BODY, para(run(words(2)) + WATER))
r = read(water)
check('a watermark is not lost: the pane is told to say it is not shown', bool(r.doc['settings'].get('watermark')) and r.page.get('lost') == ['סימן מים'], [r.doc['settings'].get('watermark'), r.page.get('lost')])
check('and only then', 'lost' not in read(tmp / 'plain.docx').page)


def live(x):
    """המספרים כמו שהחלון מחזיר אותם: בקובץ כתוב 170.07874, ובתשובה של document.paragraph אותה מידה היא 170.0787353515625."""
    if isinstance(x, dict):
        return {k: live(v) for k, v in x.items()}
    return [live(v) for v in x] if isinstance(x, list) else ctypes.c_float(x).value if isinstance(x, float) else x


r = read(tmp / 'all.docx')
spots = [i for i, b in enumerate(r.doc['body']) if b['kind'] == 'para' and b.get('objects')]
check('the same paragraph from the window and from the file is one paragraph', all(r.same(r.doc['body'][i], live(r.doc['body'][i])) for i in spots), spots)
keys = [key_of(x) for x in runs_of(r)]
for i in spots:
    r.one('body', [i], live(json.loads(json.dumps(r.doc['body'][i]))))
check('and a change near an object does not make it a new picture', [key_of(x) for x in runs_of(r)] == keys)
moved = live(json.loads(json.dumps(r.doc['body'][spots[0]])))
moved['objects'][0]['w'] += 0.1
check('an object that did change is seen', not r.same(r.doc['body'][spots[0]], moved))
# מרווחים שהדיוק משנה בהם: מה שנשלח בזמן ההקלדה הוא מה שהקריאה המלאה אחריה תשלח
r = read(write('spacing', BODY))
for props in ({'lineSpacing': {'rule': 'multiple', 'value': 1.3}}, {'spaceAfter': 2.85}, {'spaceAfter': 14.15}):
    spaced = json.loads(json.dumps(r.doc))
    spaced['body'][0].setdefault('props', {}).update(props)
    r.whole(json.loads(json.dumps(spaced)))
    spaced['body'][0]['text'] += 'א'
    spaced['body'][0]['runs'][-1]['len'] += 2
    sent = r.one('body', [0], live(json.loads(json.dumps(spaced['body'][0]))))
    check(f'after typing, the full reading has nothing to add ({props})', sent and r.whole(json.loads(json.dumps(spaced))) is None)


# ---- הגשר: ציור ארוך לא עוצר את ההקלדה, ופריט שזז בינתיים לא מתחלף באחר
class Slow:
    """ערוץ מדומה: עונה על document.paragraph ועל object.png כש־go נפתח. moved – הפסקה כמו שהיא עכשיו ב־WordCraft."""

    def __init__(self):
        self.token, self.go, self.asked, self.now, self.fail = 'k' * 64, threading.Event(), threading.Event(), None, None
        self.listener, self.calls = socket.create_server(('127.0.0.1', 0)), 0
        self.port = self.listener.getsockname()[1]
        threading.Thread(target=self.accept, daemon=True).start()

    def accept(self):
        while True:
            s, _ = self.listener.accept()
            threading.Thread(target=self.serve, args=(s,), daemon=True).start()

    def serve(self, s):
        for line in s.makefile('rb'):
            m = json.loads(line)
            command, answer = (m.get('params') or {}).get('command'), {'ok': True, 'result': {}}
            if command == 'document.paragraph':
                answer['result'] = {'paragraph': self.now()}
            elif command == 'object.png':
                self.calls += 1
                self.asked.set()
                self.go.wait(20)
                answer = {'ok': False, 'error': self.fail} if self.fail else {'ok': True, 'result': {'png': base64.b64encode(png(2, 2, (1, 2, 3))).decode(), 'width': 2, 'height': 2, 'x': 5, 'y': 6, 'pageWidth': 100, 'pageHeight': 200, 'page': 1}}
            s.sendall((json.dumps({'id': m['id']} | answer) + '\n').encode())


wc, bridge = Slow(), main.Bridge(None)
bridge.reader.drawn, bridge.token, bridge.port = True, wc.token, wc.port
try:
    bridge.channel = main.Channel(wc.port, wc.token)
    bridge.reader.whole(json.loads(json.dumps(doc)))
    wc.now = lambda: live(json.loads(json.dumps(bridge.reader.doc['body'][0])))
    server = main.Server(('127.0.0.1', 0), main.handler(bridge, 'key'))
    threading.Thread(target=server.serve_forever, daemon=True).start()

    def fetch(key, into):
        c = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=30)
        c.request('GET', f'/key/object/{key}')
        a = c.getresponse()
        into.append((a.status, a.read(), a.headers.get('X-Place')))

    first, answers = key_of(runs_of(bridge.reader)[0]), []
    t = threading.Thread(target=fetch, args=(first, answers))
    t.start()
    wc.asked.wait(10)
    free = bridge.lock.acquire(timeout=2)
    if free:
        bridge.lock.release()
    check('while a picture is drawn the bridge goes on with everything else', free)
    wc.go.set()
    t.join(20)
    check('the picture comes with its place on the page', answers and answers[0][0] == 200 and json.loads(answers[0][2] or 'null') == {'x': 5, 'y': 6, 'width': 2, 'height': 2, 'pageWidth': 100, 'pageHeight': 200, 'page': 1}, answers)
    # המשתמש כתב לפני הצורה, והגשר עוד לא קרא: באותו מקום יש כבר דבר אחר
    now = json.loads(json.dumps(doc['body'][0]))
    now['text'] = 'אב ' + now['text']
    now['runs'][0]['len'] += len('אב '.encode())
    wc.now, wc.calls, answers = lambda: json.loads(json.dumps(now)), 0, []
    t = threading.Thread(target=fetch, args=(first, answers))
    t.start()
    t.join(0.6)
    early = list(answers)
    with bridge.lock:
        bridge.reader.one('body', [0], json.loads(json.dumps(now)))
    t.join(20)
    check('a picture of a place that has moved is not taken: it is asked for again', not early and answers and answers[0][0] == 200 and wc.calls > 1, (early, answers, wc.calls))
    answers = []
    fetch('0' * 16, answers)
    check('an object that is gone is told apart from one that failed', answers[0][0] == 410, answers[0][0])
    wc.fail, answers = 'the picture is too large', []
    fetch(first, answers)
    check('and one that cannot be drawn fails at once', answers[0][0] == 404, answers[0][0])
except AttributeError as e:
    check('the bridge draws without holding its lock', False, e)

# ---- לבדיקה בדפדפן: ההודעה, והתמונות כמו ש־WordCraft מצייר אותן
if len(sys.argv) > 1:
    out = {}
    for name, (r, file, keys) in {'kinds': (read(tmp / 'all.docx'), tmp / 'all.docx', None), 'header': header_doc,
                                  'high': (lambda f: (read(f), f, None))(write('high', ''.join(para(run(words(40, i))) for i in range(12)), para(run(words(2)) + picture('rId8', 60, 200)) + para(picture('rId8', 40, 20) + run(words(1))))),
                                  **{name: (read(f), f, None) for name, f in {
                                      # רחבה מחצי השורה: לבדה, ליד מילים, ליד שני אזורים אחרים, ובשורה שאין לה מקום בה
                                      'wide': write('wide', BODY, para(picture('rId8', 140, 8))),
                                      'wide-words': write('wide-words', BODY, para(run(words(4) + ' ') + picture('rId8', 100, 10))),
                                      'wide-three': write('wide-three', BODY, para(run(words(2)) + TAB + run(words(1, 4)) + TAB + picture('rId8', 90, 10))),
                                      'wide-full': write('wide-full', BODY, para(run(words(16) + ' ') + picture('rId8', 150, 10))),
                                      # מילים שארוכות מהשורה: הסימן שבסופן נחתך יחד איתן
                                      'long': write('long', BODY, para(run(words(40) + ' ') + picture('rId8', 40, 10))),
                                      'float-over': write('float-over', BODY, para(run(words(2)) + picture('rId8', 40, 20, at=(30, 60)))),
                                      'float-touch': write('float-touch', BODY, para(run(words(2)) + picture('rId8', 40, 20, at=(30, 8)))),
                                      'water': water, 'no-water': write('no-water', BODY, para(run(words(2)))), 'hidden': ALONE}.items()},
                                  'plain': (lambda f: (read(f), f, []))(write('plain', ''.join(para(run(words(40, i))) for i in range(12)), para(run(words(3)) + FIELD)))}.items():
        keys = [k for x in runs_of(r) + [p for p in r.page.get('pics') or [] if p] if (k := key_of(x))] if keys is None else keys
        out[name] = {'data': r.everything(), 'media': r.doc.get('media') or {}, 'objects': pictures(r, file, keys) if keys else {}}
    Path(sys.argv[1]).write_text(json.dumps(out, ensure_ascii=False), encoding='utf-8')

print('FAILED: ' + ', '.join(bad) if bad else 'all good')
sys.exit(bool(bad))
