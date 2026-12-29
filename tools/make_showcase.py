"""מסמך ההדגמה: python3 tools/make_showcase.py [wordcraft-cli]  ← samples/הדגמה.docx

מסמך אחד שמראה את מה שרושם בתוך WordCraft עושה: שלוש מערכות הערות ועוד הערות השוליים הרגילות, הערה בתוך הערה,
קו הפרדה מימין, טבלה מעוצבת עם תא ממוזג לגובה, כותרות פרקים, מראי מקומות, הערות שהוקלדו ביד, תמונה וצורה,
ופרק בשני טורים שהערותיו בשני טורים. כל הטקסט – מילים אקראיות, ומראי המקומות הם רק ציון של מקום.
"""
import json
import random
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tests'))
import wordxml  # noqa: E402

CLI = Path(sys.argv[1]) if len(sys.argv) > 1 else next((ROOT / 'app').glob('*/wordcraft-cli.exe'))
OUT = ROOT / 'samples' / 'הדגמה.docx'
rnd = random.Random(5787)
POOL = ('שלחן ספר בית דרך מים עיר שמש חלון גשר נהר ענן אילן פרי שדה כרם אבן קיר דלת מפתח נייר עט מכתב תיבה סולם מגדל חצר גינה '
        'שביל עמוד שורה דף אות מילה פסוק לשון ענין דבר טעם סברא ראיה קושיא תירוץ כלל פרט חלק צד אופן מקום זמן שעה יום לילה בוקר ערב').split()


def words(n):
    return ' '.join(rnd.choice(POOL) for _ in range(n))


def sentence(n):
    return words(n) + '.'


# ---- סגנונות: כותרות, שלוש מערכות של רושם, והערה בתוך הערה של מערכת הביאורים ושל הערות השוליים
STYLES = (
    '<w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/><w:basedOn w:val="Normal"/><w:pPr><w:jc w:val="center"/><w:spacing w:after="240"/></w:pPr>'
    '<w:rPr><w:b/><w:bCs/><w:sz w:val="44"/><w:szCs w:val="44"/></w:rPr></w:style>'
    '<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/>'
    '<w:pPr><w:keepNext/><w:spacing w:before="360" w:after="120"/><w:jc w:val="center"/><w:outlineLvl w:val="0"/></w:pPr><w:rPr><w:b/><w:bCs/><w:sz w:val="32"/><w:szCs w:val="32"/></w:rPr></w:style>'
    '<w:style w:type="paragraph" w:styleId="Heading2"><w:name w:val="heading 2"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/>'
    '<w:pPr><w:keepNext/><w:spacing w:before="240" w:after="80"/><w:outlineLvl w:val="1"/></w:pPr><w:rPr><w:b/><w:bCs/><w:sz w:val="26"/><w:szCs w:val="26"/></w:rPr></w:style>'
    '<w:style w:type="paragraph" w:customStyle="1" w:styleId="NoteA"><w:name w:val="רושם – מקורות"/><w:basedOn w:val="FootnoteText"/><w:rPr><w:color w:val="1F4E9E"/></w:rPr></w:style>'
    '<w:style w:type="paragraph" w:customStyle="1" w:styleId="NoteC"><w:name w:val="רושם – הערות"/><w:basedOn w:val="FootnoteText"/><w:rPr><w:color w:val="2A7A3A"/></w:rPr></w:style>'
    '<w:style w:type="table" w:styleId="TableGrid"><w:name w:val="Table Grid"/><w:tblPr><w:tblBorders>'
    + ''.join(f'<w:{s} w:val="single" w:sz="4" w:space="0" w:color="555555"/>' for s in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV'))
    + '</w:tblBorders></w:tblPr></w:style>')

notes, body, n = {}, [], [0]


def note(style, text, inner=None):
    """הערה חדשה; inner – (מילים, סגנון של הערה בתוך הערה) שנכנסות באמצע שלה."""
    n[0] += 1
    runs = [(' ' + text, '')]
    if inner:
        runs = [(' ' + text + ' ', ''), inner, (' ' + words(3) + '.', '')]
    notes[n[0]] = wordxml.note(style, runs)
    return wordxml.ref(n[0])


def run(text):
    return wordxml.run(text)


def para(inner, style=''):
    body.append(wordxml.para(inner, style))


def heading(text, level=1):
    para(run(text), f'Heading{level}')


def plain_paras(count, notes_each=2, systems=('FootnoteText', 'NoteB', 'NoteA', 'NoteC')):
    for _ in range(count):
        parts = []
        for k in range(notes_each):
            parts.append(run(sentence(rnd.randint(9, 16)) + ' ' + words(rnd.randint(3, 6))))
            parts.append(note(rnd.choice(systems), sentence(rnd.randint(6, 20))))
        parts.append(run(' ' + sentence(rnd.randint(8, 14))))
        para(''.join(parts))


# ---- פתיחה
para(run('מסמך הדגמה: רושם בתוך WordCraft'), 'Title')
para(run('כל הטקסט כאן הוא מילים אקראיות. המסמך נועד להראות איך החלונית של רושם מעמדת אותו לצד WordCraft.'))

# ---- פרק ראשון: מערכות הערות, הערה בתוך הערה, מראי מקומות
heading('פרק ראשון: ארבע מערכות של הערות')
para(run(sentence(12) + ' ' + words(4)) + note('FootnoteText', sentence(10)) + run(' ' + sentence(9) + ' ' + words(3))
     + note('NoteB', sentence(14), (words(4), 'InB')) + run(' ' + sentence(11) + ' ' + words(2))
     + note('NoteA', sentence(8)) + run(' ' + sentence(10) + ' ' + words(3)) + note('NoteC', sentence(12)) + run(' ' + sentence(7)))
para(run(f'{words(5)} (בראשית א, ב) {words(6)} ובתהלים קיט, א-ח {words(4)}.') + note('NoteA', f'{words(4)} ברכות ב ע"א {words(3)}.')
     + run(f' {words(7)} שבת דף ל, ב {words(5)}. {sentence(9)}') + note('FootnoteText', sentence(9), (words(3), 'InMain')))
heading('מילים ארוכות במיוחד', 2)
para(run(sentence(6) + ' ' + 'שבשלחנותיהםוכשבמגדלותיהםולכשיתבוננובדברים ' + sentence(5) + ' '
         + 'והמסתעפיםוהמתפרטיםבכללותםובפרטותיהםשלעניניםאלו ' + sentence(8)) + note('NoteB', sentence(10)))
plain_paras(6)

# ---- הערות שהוקלדו ביד: (א) בטקסט ורשימה אחריו – הכלי "הערות שהוקלדו ביד" הופך אותן להערות אמיתיות
heading('הערות שהוקלדו ביד', 2)
para(run(f'{sentence(10)} {words(3)} (א) {sentence(9)} {words(4)} (ב) {sentence(8)}'))
para(run(f'(א) {sentence(7)}'))
para(run(f'(ב) {sentence(6)}'))

# ---- טבלה: שורת כותרת צבועה, תא ממוזג לגובה, רוחב שונה לכל עמודה
heading('פרק שני: טבלה')
SHADE = '<w:shd w:val="clear" w:color="auto" w:fill="DCE6F2"/>'


def cell(text, width, extra='', head=False):
    look = '<w:b/><w:bCs/>' if head else ''
    return (f'<w:tc><w:tcPr><w:tcW w:w="{width}" w:type="dxa"/>{extra}</w:tcPr>'
            f'<w:p><w:pPr><w:bidi/><w:jc w:val="center"/></w:pPr><w:r><w:rPr>{look}<w:rtl/></w:rPr><w:t xml:space="preserve">{escape(text)}</w:t></w:r></w:p></w:tc>')


grid = (1800, 3400, 3800)
rows = ['<w:tr><w:trPr><w:tblHeader/></w:trPr>' + ''.join(cell(t, g, SHADE, True) for t, g in zip(('נושא', 'ענין', 'פרטים'), grid)) + '</w:tr>']
rows.append('<w:tr>' + cell(words(1), grid[0], '<w:vMerge w:val="restart"/><w:vAlign w:val="center"/>') + cell(words(3), grid[1]) + cell(words(5), grid[2]) + '</w:tr>')
rows.append('<w:tr>' + cell('', grid[0], '<w:vMerge/>') + cell(words(3), grid[1]) + cell(words(4), grid[2], '<w:shd w:val="clear" w:color="auto" w:fill="FFF2CC"/>') + '</w:tr>')
rows.append('<w:tr>' + cell(words(1), grid[0]) + cell(words(2), grid[1]) + cell(words(6), grid[2]) + '</w:tr>')
body.append('<w:tbl><w:tblPr><w:tblStyle w:val="TableGrid"/><w:bidiVisual/><w:tblW w:w="0" w:type="auto"/><w:jc w:val="center"/></w:tblPr><w:tblGrid>'
            + ''.join(f'<w:gridCol w:w="{g}"/>' for g in grid) + '</w:tblGrid>' + ''.join(rows) + '</w:tbl>')
para(run(sentence(12)) + note('FootnoteText', sentence(8)))

# ---- תמונה וצורה נכנסות אחר כך ב־WordCraft, בפסקה הזאת
heading('תמונה וצורה', 2)
para(run('תמונה: '))
picture_para = len(body) - 1
para(run('צורה: '))
shape_para = len(body) - 1
plain_paras(5)

# ---- פרק שלישי: מקטע חדש, בשני טורים, והערותיו בשני טורים
heading('פרק שלישי: שני טורים')
first_of_two = len(body) - 1
plain_paras(18, notes_each=3, systems=('FootnoteText', 'NoteB'))
para(run(sentence(10)))

SECT = ('<w:sectPr><w:type w:val="nextPage"/><w:pgSz w:w="11906" w:h="16838"/>'
        '<w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440" w:header="708" w:footer="708" w:gutter="0"/><w:bidi/></w:sectPr>')
# המקטע הראשון נגמר בפסקה שלפני הפרק השלישי
body[first_of_two - 1] = body[first_of_two - 1].replace('<w:bidi/></w:pPr>', '<w:bidi/>' + SECT + '</w:pPr>', 1)

tmp = Path(tempfile.mkdtemp())
base = wordxml.write(CLI, tmp / 'base.docx', ''.join(body), notes, STYLES)
png = (lambda w, h: b'\x89PNG\r\n\x1a\n' + b''.join(
    struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d)) for t, d in (
        (b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)),
        (b'IDAT', zlib.compress(b''.join(b'\x00' + b''.join(bytes((40 + 200 * x // w, 90, 200 - 150 * y // h)) for x in range(w)) for y in range(h)))),
        (b'IEND', b''))))(160, 90)
(tmp / 'picture.png').write_bytes(png)
doc = json.loads(base.with_suffix('.json').read_text(encoding='utf-8'))
end_of = lambda i: {'story': 'body', 'path': [i], 'off': len(doc['body'][i]['text'].encode())}
here = lambda at: {'command': 'select.range', 'params': {'anchor': at, 'focus': at}}
last = len(doc['body']) - 1
script = {'file': str(base), 'save': [str(OUT)], 'commands': [
    here(end_of(picture_para)), {'command': 'insert.picture', 'params': {'path': str(tmp / 'picture.png'), 'width': 140}},
    here(end_of(shape_para)), {'command': 'insert.shape', 'params': {'kind': 'star', 'width': 60, 'height': 60, 'fill': 'C0504D'}},
    # המקטע האחרון: שני טורים בגוף, והערות השוליים בשני טורים
    here(end_of(last)), {'command': 'layout.columns', 'params': {'count': 2, 'space': 18, 'apply': 'section'}},
    {'command': 'references.footnoteColumns', 'params': {'columns': 2}},
    here({'story': 'body', 'path': [0], 'off': 0}),
]}
(tmp / 'script.json').write_text(json.dumps(script, ensure_ascii=False), encoding='utf-8')
r = subprocess.run([str(CLI), 'run', '--script', str(tmp / 'script.json')], capture_output=True)
if r.returncode:
    sys.exit(r.stderr.decode()[:1500])
print(f'wrote {OUT} ({n[0]} notes)')
