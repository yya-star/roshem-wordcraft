"""מה שהקורא מוסר לחלונית מתוך המסמך: הדף, התמונות והטבלאות. python reader_check.py

המסמכים נבנים כאן (XML של Word), עוברים ב־wordcraft-cli convert ונקראים ב־Reader. אם יש node ו־pane\\ בנוי,
ההודעה עוברת גם ב־Book וב־buildMeta של החלונית (pane_node.mjs), כדי לראות מה מגיע באמת למנוע.
"""
import base64
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import zipfile
import zlib
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'bridge'))
from reader import Reader

CLI = os.environ.get('WORDCRAFT_CLI') or next((ROOT / 'app').glob('*/wordcraft-cli.exe'))
PANE = ROOT / 'pane' / 'pane'
NODE = shutil.which('node')
tmp = Path(tempfile.mkdtemp())
bad = []
WORDS = 'שלחן ספר בית דרך מים עיר שמש חלון גשר נהר ענן אילן פרי שדה כרם אבן קיר דלת מפתח נייר'.split()
NS = ('xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
      'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
      'xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"')
REL = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
TWIP = 25.4 / 1440  # מ״מ


def check(what, ok, more=''):
    print('ok  ' if ok else 'FAIL', what, more if not ok else '')
    if not ok:
        bad.append(what)


def near(a, b, by=0.2):
    return a is not None and abs(a - b) <= by


def png(w, h, rgb):
    raw = b''.join(b'\x00' + bytes(rgb) * w for _ in range(h))
    chunk = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d))
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b'')


def run(text):
    return f'<w:r><w:rPr><w:rtl/></w:rPr><w:t xml:space="preserve">{escape(text)}</w:t></w:r>'


def para(inner, props=''):
    return f'<w:p><w:pPr>{props}<w:bidi/></w:pPr>{inner}</w:p>'


def picture(rid, n, w_mm, h_mm, crop='', anchor=False):
    cx, cy = round(w_mm * 36000), round(h_mm * 36000)
    wrap = '<wp:wrapSquare wrapText="bothSides"/>' if anchor else ''
    graphic = (f'<wp:extent cx="{cx}" cy="{cy}"/>{wrap}<wp:docPr id="{n}" name="p{n}"/>'
               f'<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:pic><pic:nvPicPr><pic:cNvPr id="{n}" name="p{n}.png"/><pic:cNvPicPr/></pic:nvPicPr>'
               f'<pic:blipFill><a:blip r:embed="{rid}"/>{crop}<a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
               f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic>')
    if anchor:
        return ('<w:r><w:drawing><wp:anchor distT="0" distB="0" distL="0" distR="0" simplePos="0" relativeHeight="1" behindDoc="0" locked="0" layoutInCell="1" allowOverlap="1">'
                '<wp:simplePos x="0" y="0"/><wp:positionH relativeFrom="column"><wp:posOffset>0</wp:posOffset></wp:positionH>'
                f'<wp:positionV relativeFrom="paragraph"><wp:posOffset>0</wp:posOffset></wp:positionV>{graphic}</wp:anchor></w:drawing></w:r>')
    return f'<w:r><w:drawing><wp:inline>{graphic}</wp:inline></w:drawing></w:r>'


def write(name, body, header='', settings='', media=()):
    """מסמך Word קטן: גוף, כותרת עליונה אחת (rId20), הגדרות ותמונות (rId8, rId9…)."""
    path = tmp / f'{name}.docx'
    rels = ''.join(f'<Relationship Id="rId{8 + i}" Type="{REL}image" Target="media/image{i + 1}.png"/>' for i in range(len(media)))
    rels += f'<Relationship Id="rId20" Type="{REL}header" Target="header1.xml"/>' if header else ''
    rels += f'<Relationship Id="rId30" Type="{REL}settings" Target="settings.xml"/>'
    types = ('<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>'
             '<Default Extension="png" ContentType="image/png"/>'
             '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
             '<Override PartName="/word/settings.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.settings+xml"/>'
             + ('<Override PartName="/word/header1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.header+xml"/>' if header else ''))
    xml = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    with zipfile.ZipFile(path, 'w') as z:
        z.writestr('[Content_Types].xml', f'{xml}<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">{types}</Types>')
        z.writestr('_rels/.rels', f'{xml}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="{REL}officeDocument" Target="word/document.xml"/></Relationships>')
        z.writestr('word/_rels/document.xml.rels', f'{xml}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">{rels}</Relationships>')
        z.writestr('word/document.xml', f'{xml}<w:document {NS}><w:body>{body}</w:body></w:document>')
        z.writestr('word/settings.xml', f'{xml}<w:settings {NS}>{settings}</w:settings>')
        if header:
            z.writestr('word/header1.xml', f'{xml}<w:hdr {NS}>{header}</w:hdr>')
        for i, data in enumerate(media):
            z.writestr(f'word/media/image{i + 1}.png', data)
    return path


def read(path):
    out = path.with_suffix('.json')
    subprocess.run([str(CLI), 'convert', str(path), str(out)], check=True, capture_output=True)
    r = Reader()
    r.whole(json.loads(out.read_text(encoding='utf-8')))
    return r


def in_pane(r, name):
    """ההודעה המלאה של הקורא, אחרי Book ו־buildMeta של החלונית. None כשאין node או חלונית בנויה."""
    if not NODE or not (PANE / 'pane/book.js').is_file():
        return None
    msg = tmp / f'{name}.msg.json'
    msg.write_text(json.dumps(r.everything(), ensure_ascii=False), encoding='utf-8')
    out = subprocess.run([NODE, str(ROOT / 'tests' / 'pane_node.mjs'), str(PANE), str(msg)], capture_output=True)
    if out.returncode:
        raise RuntimeError(out.stderr.decode()[:800])
    return json.loads(out.stdout)


def words(n, at=0):
    return ' '.join(WORDS[(at + i) % len(WORDS)] for i in range(n))


# ---- הדף: מידות, שוליים, טורים ומספור מהמסמך
# 170×240 מ״מ; שוליים 20/30 למעלה ולמטה, 15 משמאל ו־25 מימין; מרווח לכריכה 5; כותרות במרחק 10 ו־8
SIZE, MARGINS = (9638, 13606), {'top': 1134, 'bottom': 1701, 'left': 850, 'right': 1418, 'gutter': 284, 'header': 567, 'footer': 454}
sect = (f'<w:sectPr><w:headerReference w:type="default" r:id="rId20"/><w:pgSz w:w="{SIZE[0]}" w:h="{SIZE[1]}"/>'
        '<w:pgMar ' + ' '.join(f'w:{k}="{v}"' for k, v in MARGINS.items()) + '/>'
        '<w:pgNumType w:fmt="hebrew1" w:start="5"/><w:cols w:num="2" w:space="510" w:sep="1"/><w:titlePg/><w:bidi/></w:sectPr>')
page_header = para('<w:fldSimple w:instr=" PAGE "><w:r><w:t>1</w:t></w:r></w:fldSimple>', '<w:jc w:val="center"/>')
r = read(write('page', ''.join(para(run(words(30, i))) for i in range(4)) + sect, page_header, '<w:mirrorMargins/><w:evenAndOddHeaders/>'))
p = r.page
check('page size from the document', near(p['w'], SIZE[0] * TWIP) and near(p['h'], SIZE[1] * TWIP), [p['w'], p['h']])
check('margins from the document', all(near(p[k], MARGINS[k] * TWIP) for k in ('top', 'bottom', 'left', 'right', 'gutter'))
      and near(p['head'], MARGINS['header'] * TWIP) and near(p['foot'], MARGINS['footer'] * TWIP), p)
check('mirrored margins', p['mirror'] is True)
check('numbering starts and is in letters as in the document', p['start'] == 5 and p['letters'] is True, [p['start'], p['letters']])
check('columns of the section', p['sections'][0]['cols'] == 2 and p['sections'][0]['rule'] is True and near(p['sections'][0]['gap'], 510 * TWIP), p['sections'])
check('first and even page headers are there', p['first'] is not None and p['even'] is not None and '{עמוד}' in p['odd']['top']['zones'])
pane = in_pane(r, 'page')
if pane is None:
    print('---  not checked in the pane (no node, or pane\\ was not built)')
else:
    P, body = pane['page'], pane['body']
    check('the pane gets the page size', near(P['w'], p['w'], 0.01) and near(P['h'], p['h'], 0.01), [P['w'], P['h']])
    # בעמוד אי־זוגי של ספר מימין לשמאל השוליים הפנימיים בימין
    check('and the margins', [P['top'], P['bottom'], P['inner'], P['outer'], P['gutter']] == [p['top'], p['bottom'], p['right'], p['left'], p['gutter']] and P['mirror'] is True, P)
    check('and the numbering', P['firstPage'] == 5 and P['pageNumFmt'] == 'heb', [P['firstPage'], P['pageNumFmt']])
    check('and the columns', body['columns'] == 2 and body['colRule'] is True and near(body['colGap'], p['sections'][0]['gap'], 0.01), body)

# שני מקטעים: הדף מהראשון, הטורים של כל אחד במעבר שלו
two = (para(run(words(20)), '<w:sectPr><w:type w:val="continuous"/>' + f'<w:pgSz w:w="{SIZE[0]}" w:h="{SIZE[1]}"/><w:cols w:num="1"/></w:sectPr>')
       + para(run(words(20, 5))) + f'<w:sectPr><w:pgSz w:w="{SIZE[0]}" w:h="{SIZE[1]}"/><w:cols w:num="3" w:space="300"/></w:sectPr>')
r = read(write('sections', two))
s = r.page['sections']
check('a section break with its own columns', len(s) == 2 and s[0]['cols'] == 1 and s[1]['cols'] == 3 and s[1]['before'] == 1 and s[1]['start'] == 'page', s)
pane = in_pane(r, 'sections')
if pane is not None:
    breaks = [n['attrs'] for n in pane['nodes'] if n['type'] == 'section_break']
    check('the pane breaks the section there', len(breaks) == 1 and breaks[0]['cols'] == 3 and breaks[0]['start'] == 'page', breaks)

# ---- תמונות: הקובץ עצמו, הגודל והחיתוך
CROPS = {'cropL': 'l', 'cropT': 't', 'cropR': 'r', 'cropB': 'b'}
pics = [para(run(words(4)) + picture('rId8', 1, 60, 30))]
for i, (ours, theirs) in enumerate(CROPS.items()):
    pics.append(para(picture('rId9', 10 + i, 80, 40, f'<a:srcRect {theirs}="{(i + 1) * 10000}"/>', anchor=i % 2 == 0)))
pics.append('<w:tbl><w:tblPr><w:tblW w:w="5000" w:type="pct"/></w:tblPr><w:tblGrid><w:gridCol w:w="4000"/></w:tblGrid><w:tr><w:tc><w:tcPr><w:tcW w:w="4000" w:type="dxa"/></w:tcPr>'
            + para(run(words(2)) + picture('rId8', 20, 10, 5)) + '</w:tc></w:tr></w:tbl>')
pics.append(para(run(words(3))) + '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440" w:header="708" w:footer="708" w:gutter="0"/></w:sectPr>')
r = read(write('pictures', ''.join(pics), media=[png(8, 4, (200, 30, 30)), png(6, 6, (30, 30, 200))]))
runs = [x for item in r.items for b in item[2] for q in ([b] if b['kind'] == 'p' else [q for row in b['rows'] for c in row for q in c['paras']]) for x in q['runs'] if 'img' in x or 'missing' in x]
check('every picture is a picture', len(runs) == 6 and all(x.get('img', '').startswith('media/') for x in runs), runs)
check('the picture can be fetched', all(x['img'][6:] in (r.doc.get('media') or {}) for x in runs if 'img' in x))
text_w = (11906 - 2880) / 20
check('its size: millimeters and a share of the text width', near(runs[0]['mm'], 60) and near(runs[0]['w'], 100 * 60 / (text_w * 25.4 / 72), 0.5), runs[0])
# בעימוד: [למעלה, ימין, למטה, שמאל] באחוזים
cuts = [dict(zip(('cropT', 'cropR', 'cropB', 'cropL'), x['crop'] or [0, 0, 0, 0])) for x in runs[1:5]]
check('each side is cut on its own side', all(near(c[k], (i + 1) * 10, 0.01) and sum(c.values()) == c[k] for i, (k, c) in enumerate(zip(CROPS, cuts))), cuts)
pane = in_pane(r, 'pictures')
if pane is not None:
    check('the pane asks for the pictures', sorted(set(pane['asked'])) == ['media/image1.png', 'media/image2.png'], pane['asked'])
    images = [n['attrs'] for n in pane['nodes'] if n['type'] == 'image']
    check('and shows them, cut on the same side', len(images) == 5 and all(near(a[k], (i + 1) * 10, 0.01) for i, (k, a) in enumerate(zip(CROPS, images[1:]))),
          [{k: a[k] for k in CROPS} for a in images])
    check('a picture in a table cell too', any(n['type'] == 'word_object' and n['attrs']['src'] for n in pane['nodes']))

# ---- טבלאות: גבולות, יישור, רוחב עמודות, צבע ויישור אנכי של תא, שורת כותרת ומיזוג לגובה
EDGES = ('top', 'left', 'bottom', 'right', 'insideH', 'insideV')


def table(rows, props='', grid=(2000, 4000)):
    return (f'<w:tbl><w:tblPr>{props}<w:tblW w:w="0" w:type="auto"/></w:tblPr><w:tblGrid>' + ''.join(f'<w:gridCol w:w="{g}"/>' for g in grid) + '</w:tblGrid>'
            + ''.join(f'<w:tr>{"<w:trPr><w:tblHeader/></w:trPr>" if head else ""}' + ''.join(f'<w:tc><w:tcPr>{c}</w:tcPr>{para(run(words(2, k)))}</w:tc>' for k, c in enumerate(cells)) + '</w:tr>'
                      for head, cells in rows) + '</w:tbl>')


def borders(*edges):
    return '<w:tblBorders>' + ''.join(f'<w:{e} w:val="{"single" if e in edges else "nil"}" w:sz="4" w:color="000000"/>' for e in EDGES) + '</w:tblBorders>'


plain = [(False, ['<w:tcW w:w="2000" w:type="dxa"/>', '<w:tcW w:w="4000" w:type="dxa"/>'])] * 2
tables = [
    # בלי סגנון ובלי גבולות, מימין לשמאל ומיושרת לסוף; שורת כותרת
    table([(True, ['<w:tcW w:w="2000" w:type="dxa"/><w:shd w:val="clear" w:color="auto" w:fill="FFCC00"/><w:vAlign w:val="center"/>', '<w:tcW w:w="4000" w:type="dxa"/><w:vAlign w:val="bottom"/>']),
           (False, ['<w:tcW w:w="6000" w:type="dxa"/><w:gridSpan w:val="2"/>'])], '<w:bidiVisual/><w:jc w:val="right"/>'),
    table(plain, '<w:tblStyle w:val="TableGrid"/><w:jc w:val="center"/>'),
    table(plain, borders('top', 'left', 'bottom', 'right')),
    table(plain, borders('insideH', 'insideV')),
    table(plain, borders('top', 'bottom', 'insideH')),
    # מיזוג לגובה: התא שמעל מקבל rowspan, והתא שממשיך לא נשלח
    table([(False, ['<w:tcW w:w="2000" w:type="dxa"/><w:vMerge w:val="restart"/>', '<w:tcW w:w="4000" w:type="dxa"/>']),
           (False, ['<w:tcW w:w="2000" w:type="dxa"/><w:vMerge/>', '<w:tcW w:w="4000" w:type="dxa"/>'])], borders(*EDGES)),
]
r = read(write('tables', ''.join(t + para(run(words(3))) for t in tables) + '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:bidi/></w:sectPr>'))
got = [b for item in r.items for b in item[2] if b['kind'] == 'table']
check('borders of each table', [t.get('borders') for t in got] == ['none', 'all', 'outer', 'inner', 'horiz', 'all'], [t.get('borders') for t in got])
check('table alignment', [t.get('align') for t in got[:3]] == ['end', 'center', None], [t.get('align') for t in got[:3]])
first = got[0]['rows']
check('cell shading and vertical alignment', [first[0][0].get('background'), first[0][0].get('valign'), first[0][1].get('valign'), first[1][0].get('background')] == ['#ffcc00', 'middle', 'bottom', None],
      first)
check('header row', [c.get('header') for row in first for c in row] == [True, True, None])
widths = [c.get('colwidth') for row in first for c in row]
check('column widths, as in the grid', all(widths) and abs(widths[1][0] - 2 * widths[0][0]) <= 1 and widths[2] == widths[0] + widths[1], widths)
merged = got[5]['rows']
check('a cell merged down spans both rows, and the next column stays in place', [len(row) for row in merged] == [2, 1] and merged[0][0].get('rowspan') == 2 and merged[1][0]['paras'][0]['runs'], merged)
pane = in_pane(r, 'tables')
if pane is not None:
    cells = [n['attrs'] for n in pane['nodes'] if n['type'] in ('table_cell', 'table_header')]
    # 4 טבלאות של 2×2 ועוד אחת עם תא ממוזג לגובה (3 תאים), וטבלת הכותרת (3 תאים)
    check('the pane gets every cell', len(cells) == 3 + 4 * 4 + 3, len(cells))
    check('a cell merged down reaches the pane with its rowspan', any(c.get('rowspan') == 2 for c in cells))
    # pane/book.js מעביר לתא את הרקע, היישור האנכי והרוחב, ולטבלה את הגבולות והיישור
    check('cell shading reaches the pane', any(c.get('background') for c in cells))
    check('header cells reach the pane', any(n['type'] == 'table_header' for n in pane['nodes']))
    tables = [n['attrs'] for n in pane['nodes'] if n['type'] == 'table']
    check('table borders reach the pane', any(t.get('borders') for t in tables), tables)
    # הרוחב בחלונית הוא אלפיות מרוחב הטבלה (features/page-edit/pane/columns.js), ולכל רוחב יש כלל עיצוב
    head = [n['attrs'].get('colwidth') for n in pane['nodes'] if n['type'] in ('table_cell', 'table_header')][:3]
    check('column widths reach the pane, in proportion to the grid',
          all(head) and abs(head[1][0] - 2 * head[0][0]) <= 2 and abs(sum(head[2]) - 1000) <= 2 and head[2] == head[0] + head[1], head)
    check('and each width gets its rule', all(any(f'data-colwidth="{",".join(map(str, w))}"' in x for x in pane['rules']) for w in head if w), pane['rules'])

print('FAILED: ' + ', '.join(bad) if bad else 'all good')
sys.exit(bool(bad))
