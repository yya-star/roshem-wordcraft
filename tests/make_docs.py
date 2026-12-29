"""יצירת מסמכי הבדיקה: bidi.docx (עברית ולועזית), notes.docx (300 הערות), big.docx (כ-750 אלף תווים)."""
import random
import sys
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
STYLES = [('NoteA', 'רושם – מקורות', '1F4E9E'), ('NoteB', 'רושם – ביאורים', '9E2A1F'), ('NoteC', 'רושם – הערות', '2A7A3A')]
WORDS = 'שלחן ספר בית דרך מים עיר שמש חלון גשר נהר ענן אילן פרי שדה כרם אבן קיר דלת מפתח נייר עט מכתב תיבה סולם מגדל חצר גינה שביל הר גבעה עמק רוח גשם טל בוקר ערב לילה יום שבוע חודש שנה ראשון שני שלישי גדול קטן ארוך קצר רחב צר חדש ישן'.split()

BIDI = [
    'אני חושב שה-timing לא טוב',
    'הקובץ (README) נמצא כאן',
    'הגרסה ב-Windows 11 (64-bit) עובדת',
    'ראה בעמוד 12-15 (פרק ג) ובהערה 7.',
    'שילוב של שה(timing) ושל high-speed באמצע',
    'סוף משפט בלועזית: Word.',
    'המחיר 1,250.50 ש"ח (כולל 18%)',
    'מקף עברי: בית־ספר, תל־אביב, ולועזית word־מילה',
    'בְּרֵאשִׁית בָּרָא אֱלֹהִים אֵת הַשָּׁמַיִם וְאֵת הָאָרֶץ',
    'סוגריים [מרובעים] ו"מרכאות" ליד ABC, ואחר כך (abc) סוף',
]


def run(text, extra=''):
    return f'<w:r><w:rPr>{extra}<w:rtl/></w:rPr><w:t xml:space="preserve">{escape(text)}</w:t></w:r>'


def mixed(text):
    """כמו ב-Word: רצף לועזי בלי w:rtl, והשאר עם w:rtl."""
    import re
    out = []
    for part in re.split(r'([A-Za-z][A-Za-z0-9]*(?:[ -][A-Za-z0-9]+)*)', text):
        if not part:
            continue
        if re.match(r'[A-Za-z]', part):
            out.append(f'<w:r><w:t xml:space="preserve">{escape(part)}</w:t></w:r>')
        else:
            out.append(run(part))
    return ''.join(out)


def para(inner):
    return f'<w:p><w:pPr><w:bidi/></w:pPr>{inner}</w:p>'


def sentence(rng, n):
    return ' '.join(rng.choice(WORDS) for _ in range(n))


def write(path, body, notes):
    fn = ''.join(
        f'<w:footnote w:id="{i}"><w:p><w:pPr><w:pStyle w:val="{st}"/><w:bidi/></w:pPr>'
        f'<w:r><w:rPr><w:vertAlign w:val="superscript"/></w:rPr><w:footnoteRef/></w:r>{run(" " + t)}</w:p></w:footnote>'
        for i, st, t in notes)
    seps = ('<w:footnote w:type="separator" w:id="-1"><w:p><w:r><w:separator/></w:r></w:p></w:footnote>'
            '<w:footnote w:type="continuationSeparator" w:id="0"><w:p><w:r><w:continuationSeparator/></w:r></w:p></w:footnote>')
    styles = ''.join(
        f'<w:style w:type="paragraph" w:customStyle="1" w:styleId="{i}"><w:name w:val="{n}"/><w:basedOn w:val="Normal"/>'
        f'<w:rPr><w:color w:val="{c}"/><w:sz w:val="18"/><w:szCs w:val="18"/></w:rPr></w:style>' for i, n, c in STYLES)
    files = {
        '[Content_Types].xml': '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/><Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/><Override PartName="/word/footnotes.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footnotes+xml"/><Override PartName="/word/settings.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.settings+xml"/></Types>',
        '_rels/.rels': '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>',
        'word/_rels/document.xml.rels': '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footnotes" Target="footnotes.xml"/><Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/settings" Target="settings.xml"/></Relationships>',
        'word/settings.xml': f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:settings {W}><w:footnotePr><w:footnote w:id="-1"/><w:footnote w:id="0"/></w:footnotePr><w:compat><w:compatSetting w:name="compatibilityMode" w:uri="http://schemas.microsoft.com/office/word" w:val="15"/></w:compat></w:settings>',
        'word/styles.xml': f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:styles {W}><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="David" w:hAnsi="David" w:cs="David"/><w:sz w:val="24"/><w:szCs w:val="24"/><w:lang w:val="en-US" w:bidi="he-IL"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults><w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>{styles}</w:styles>',
        'word/footnotes.xml': f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:footnotes {W}>{seps}{fn}</w:footnotes>',
        'word/document.xml': f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document {W}><w:body>{body}<w:sectPr><w:footnotePr/><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440" w:header="708" w:footer="708" w:gutter="0"/><w:bidi/></w:sectPr></w:body></w:document>',
    }
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
        for name, data in files.items():
            z.writestr(name, data)


def noted(paras, words, per, seed):
    """per ציונים בכל פסקה; בגוף, צמוד לציון, הסימן <n>, ובהערה #n – כדי להשוות עמודים."""
    rng = random.Random(seed)
    body, notes, n = [], [], 0
    for _ in range(paras):
        inner = ''
        for _ in range(per):
            n += 1
            inner += run(sentence(rng, words // per) + f' <{n}>')
            inner += f'<w:r><w:rPr><w:vertAlign w:val="superscript"/></w:rPr><w:footnoteReference w:id="{n}"/></w:r>' + run(' ')
            notes.append((n, STYLES[n % 3][0], f'#{n} ' + sentence(rng, rng.choice([6, 12, 25, 50]))))
        body.append(para(inner))
    return ''.join(body), notes


out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
rows = []
for i, t in enumerate(BIDI, 1):
    rows.append(para(run(f'{i}א. ') + mixed(t)))
    rows.append(para(run(f'{i}ב. ' + t)))
write(out / 'bidi.docx', ''.join(rows), [])
write(out / 'notes.docx', *noted(100, 90, 3, 7))
write(out / 'big.docx', *noted(1270, 105, 3, 11))
(out / 'bidi.html').write_text(
    '<!doctype html><meta charset="utf-8"><body dir="rtl" style="font:24px David;width:700px;margin:20px">' +
    ''.join(f'<div>{i}. {escape(t)}</div>' for i, t in enumerate(BIDI, 1)), encoding='utf-8')
for p in sorted(out.glob('*.docx')):
    print(p.name, p.stat().st_size)
