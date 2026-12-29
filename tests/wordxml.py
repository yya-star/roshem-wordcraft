"""מסמכי Word קטנים לבדיקות: גוף, הערות שוליים, טבלאות, ומערכת הערות משלנו עם הערה בתוך הערה. מילים אקראיות בלבד."""
import subprocess
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

WORDS = 'שלחן ספר בית דרך מים עיר שמש חלון גשר נהר ענן אילן פרי שדה כרם אבן קיר דלת מפתח נייר עט מכתב תיבה סולם מגדל חצר גינה שביל'.split()
W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
X = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
REL = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
# מערכת אחת משלנו, ושני סגנונות של הערה בתוך הערה: של המערכת הזאת ושל הערות השוליים הרגילות
STYLES = ('<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>'
          '<w:style w:type="paragraph" w:styleId="FootnoteText"><w:name w:val="footnote text"/><w:basedOn w:val="Normal"/><w:rPr><w:sz w:val="20"/><w:szCs w:val="20"/></w:rPr></w:style>'
          '<w:style w:type="character" w:styleId="FootnoteReference"><w:name w:val="footnote reference"/><w:rPr><w:vertAlign w:val="superscript"/></w:rPr></w:style>'
          '<w:style w:type="paragraph" w:customStyle="1" w:styleId="NoteB"><w:name w:val="רושם – ביאורים"/><w:basedOn w:val="FootnoteText"/><w:rPr><w:color w:val="9E2A1F"/></w:rPr></w:style>'
          '<w:style w:type="character" w:customStyle="1" w:styleId="InB"><w:name w:val="רושם בתוך הערה – ביאורים"/><w:rPr><w:color w:val="9E2A1F"/></w:rPr></w:style>'
          '<w:style w:type="character" w:customStyle="1" w:styleId="InMain"><w:name w:val="רושם בתוך הערה – הערות שוליים"/></w:style>')
SYS = {'InB': 'w-NoteB', 'InMain': 'main'}


def words(n, at=0):
    return ' '.join(WORDS[(at + i) % len(WORDS)] for i in range(n))


def run(text, style=''):
    look = f'<w:rStyle w:val="{style}"/>' if style else ''
    return f'<w:r><w:rPr>{look}<w:rtl/></w:rPr><w:t xml:space="preserve">{escape(text)}</w:t></w:r>'


def ref(n):
    return f'<w:r><w:rPr><w:rStyle w:val="FootnoteReference"/></w:rPr><w:footnoteReference w:id="{n}"/></w:r>'


def para(inner, style=''):
    look = f'<w:pStyle w:val="{style}"/>' if style else ''
    return f'<w:p><w:pPr>{look}<w:bidi/></w:pPr>{inner}</w:p>'


def note(style, *paras):
    """הערה: הציון שלה, ואחריו הפסקאות. כל פסקה – [(טקסט, סגנון תו)]."""
    own = '<w:r><w:rPr><w:rStyle w:val="FootnoteReference"/></w:rPr><w:footnoteRef/></w:r>'
    return ''.join(para((own if not i else '') + ''.join(run(t, s) for t, s in p), style) for i, p in enumerate(paras))


def cell(*blocks, width=3000):
    return f'<w:tc><w:tcPr><w:tcW w:w="{width}" w:type="dxa"/></w:tcPr>{"".join(blocks)}</w:tc>'


def table(*rows, grid=(3000, 3000)):
    cols = ''.join(f'<w:gridCol w:w="{g}"/>' for g in grid)
    return (f'<w:tbl><w:tblPr><w:tblStyle w:val="TableGrid"/><w:bidiVisual/><w:tblW w:w="0" w:type="auto"/></w:tblPr><w:tblGrid>{cols}</w:tblGrid>'
            + ''.join(f'<w:tr>{"".join(r)}</w:tr>' for r in rows) + '</w:tbl>')


def write(cli, path, body, notes, styles=''):
    """כותב את המסמך, וממיר אותו ב־wordcraft-cli גם ל־JSON שליד. styles – סגנונות נוספים, כמו כותרות."""
    path = Path(path)
    seps = ('<w:footnote w:type="separator" w:id="-1"><w:p><w:r><w:separator/></w:r></w:p></w:footnote>'
            '<w:footnote w:type="continuationSeparator" w:id="0"><w:p><w:r><w:continuationSeparator/></w:r></w:p></w:footnote>')
    files = {
        '[Content_Types].xml': f'{X}<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                               '<Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
                               '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
                               '<Override PartName="/word/footnotes.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footnotes+xml"/></Types>',
        '_rels/.rels': f'{X}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="{REL}officeDocument" Target="word/document.xml"/></Relationships>',
        'word/_rels/document.xml.rels': f'{X}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="{REL}styles" Target="styles.xml"/>'
                                        f'<Relationship Id="rId2" Type="{REL}footnotes" Target="footnotes.xml"/></Relationships>',
        'word/styles.xml': f'{X}<w:styles {W}>{STYLES}{styles}</w:styles>',
        'word/footnotes.xml': f'{X}<w:footnotes {W}>{seps}' + ''.join(f'<w:footnote w:id="{n}">{x}</w:footnote>' for n, x in notes.items()) + '</w:footnotes>',
        'word/document.xml': f'{X}<w:document {W}><w:body>{body}<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>'
                             '<w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440" w:header="708" w:footer="708" w:gutter="0"/><w:bidi/></w:sectPr></w:body></w:document>',
    }
    with zipfile.ZipFile(path, 'w') as z:
        for k, v in files.items():
            z.writestr(k, v)
    subprocess.run([str(cli), 'convert', str(path), str(path.with_suffix('.json'))], check=True, capture_output=True)
    return path
