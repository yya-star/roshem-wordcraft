"""מסמך עומס: טקסט עברי אקראי עם "מילים" ארוכות מאוד, בפסקאות מיושרות לשני הצדדים מימין לשמאל, וחלקן עם הערות.
python stress_make.py samples/מילים-ארוכות.txt samples/מילים-ארוכות.docx [--check]   (בלי ספריות חיצוניות)
--check – לא כותב; נכשל אם הקובץ שבמאגר שונה ממה שהמחולל נותן.

הטקסט הוא מילים אקראיות שהמשתמש שלח. בגוף, צמוד לכל ציון, הסימן <n>, ובהערה #n – כמו ב־make_docs.py, כדי להשוות עמודים.
"""
import sys
import tempfile
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'


def run(text):
    return f'<w:r><w:rPr><w:rtl/></w:rPr><w:t xml:space="preserve">{escape(text)}</w:t></w:r>'


def ref(n):
    return f'<w:r><w:rPr><w:vertAlign w:val="superscript"/></w:rPr><w:footnoteReference w:id="{n}"/></w:r>'


def para(inner):
    # מיושר לשני הצדדים: כאן מילה ארוכה מהשורה הכי קשה לעימוד
    return f'<w:p><w:pPr><w:bidi/><w:jc w:val="both"/></w:pPr>{inner}</w:p>'


def joined(words, size):
    """מחבר מילים בלי רווח עד שכל "מילה" באורך size בערך."""
    out, cur = [], ''
    for w in words:
        cur += w
        if len(cur) >= size:
            out.append(cur)
            cur = ''
    return out + ([cur] if cur else [])


def build(text):
    words = text.split()
    plain = ' '.join(words)
    notes, body = [], []

    def note(t):
        n = len(notes) + 1
        notes.append(f'#{n} {t}')
        return ref(n) + run(f'<{n}> ')

    for round_ in range(2):
        w = words[round_ * 7:] + words[:round_ * 7]  # כל סבב מתחיל במקום אחר, שהשורות לא יחזרו על עצמן
        line = ' '.join(w)
        half = len(line) // 2
        # 1. הטקסט כמו שהוא, הערה באמצע
        a = note(plain[:200])
        body.append(para(run(line[:half]) + a + run(line[half:])))
        # 2. מילים של כ־40 אותיות
        b = note(' '.join(joined(w, 25)))
        body.append(para(run(' '.join(joined(w, 40))) + b))
        # 3. מילים של כ־120 אותיות, והערה שהיא מילה אחת של 300
        c = note(''.join(w)[:300])
        body.append(para(run(' '.join(joined(w, 120))) + c))
        # 4. מילה אחת של כ־700 אותיות, והציון באמצע המילה
        long = ''.join(w)[:700]
        d = note(' '.join(joined(w, 60))[:400])
        body.append(para(run(long[:350]) + d + run(long[350:])))
        # 5. בלי הערה
        body.append(para(run(line)))
        # 6. שלוש הערות, האחרונה ארוכה מאוד – אולי תמשיך בעמוד הבא
        e = note(plain[:60])
        f = note(' '.join(joined(w, 80)))
        g = note(plain + ' ' + ' '.join(joined(w, 200)))
        third = len(line) // 3
        body.append(para(run(line[:third]) + e + run(line[third:2 * third]) + f + run(line[2 * third:]) + g))
    return ''.join(body), notes


def write(path, body, notes):
    fn = ''.join(
        f'<w:footnote w:id="{i}"><w:p><w:pPr><w:pStyle w:val="FootnoteText"/><w:bidi/><w:jc w:val="both"/></w:pPr>'
        f'<w:r><w:rPr><w:vertAlign w:val="superscript"/></w:rPr><w:footnoteRef/></w:r>{run(" " + t)}</w:p></w:footnote>'
        for i, t in enumerate(notes, 1))
    seps = ('<w:footnote w:type="separator" w:id="-1"><w:p><w:r><w:separator/></w:r></w:p></w:footnote>'
            '<w:footnote w:type="continuationSeparator" w:id="0"><w:p><w:r><w:continuationSeparator/></w:r></w:p></w:footnote>')
    files = {
        '[Content_Types].xml': '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/><Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/><Override PartName="/word/footnotes.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footnotes+xml"/><Override PartName="/word/settings.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.settings+xml"/></Types>',
        '_rels/.rels': '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>',
        'word/_rels/document.xml.rels': '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footnotes" Target="footnotes.xml"/><Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/settings" Target="settings.xml"/></Relationships>',
        'word/settings.xml': f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:settings {W}><w:footnotePr><w:footnote w:id="-1"/><w:footnote w:id="0"/></w:footnotePr><w:compat><w:compatSetting w:name="compatibilityMode" w:uri="http://schemas.microsoft.com/office/word" w:val="15"/></w:compat></w:settings>',
        'word/styles.xml': f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:styles {W}><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="David" w:hAnsi="David" w:cs="David"/><w:sz w:val="24"/><w:szCs w:val="24"/><w:lang w:val="en-US" w:bidi="he-IL"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults><w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style><w:style w:type="paragraph" w:styleId="FootnoteText"><w:name w:val="footnote text"/><w:basedOn w:val="Normal"/><w:rPr><w:sz w:val="20"/><w:szCs w:val="20"/></w:rPr></w:style></w:styles>',
        'word/footnotes.xml': f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:footnotes {W}>{seps}{fn}</w:footnotes>',
        'word/document.xml': f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document {W}><w:body>{body}<w:sectPr><w:footnotePr/><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440" w:header="708" w:footer="708" w:gutter="0"/><w:bidi/></w:sectPr></w:body></w:document>',
    }
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
        for name, data in files.items():
            # תאריך קבוע: אותו טקסט נותן אותו קובץ
            z.writestr(zipfile.ZipInfo(name, (2026, 12, 29, 0, 0, 0)), data, zipfile.ZIP_DEFLATED)


if __name__ == '__main__':
    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    body, notes = build(src.read_text(encoding='utf-8'))
    if '--check' in sys.argv:
        fresh = Path(tempfile.mkdtemp()) / dst.name
        write(fresh, body, notes)
        # התוכן ולא הבתים: הדחיסה של ZIP שונה ממחשב למחשב
        parts = lambda f: {n: z.read(n) for z in [zipfile.ZipFile(f)] for n in z.namelist()}
        same = dst.exists() and parts(fresh) == parts(dst)
        print('same' if same else f'FAIL {dst.name} differs from what stress_make.py makes')
        sys.exit(not same)
    write(dst, body, notes)
    print(dst.name, dst.stat().st_size, 'bytes,', len(notes), 'notes')
