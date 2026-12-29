"""מסמכים לבדיקת ליקויים: רשימות באותיות עבריות, טבלה מימין לשמאל, טורים, הערות ארוכות."""
import re, zipfile, json
from pathlib import Path
from docx import Document
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn, nsdecls
here = Path(__file__).resolve().parent; out = here / 'out/bugs'
d = Document()
def rtl(p):
    e = OxmlElement('w:bidi'); p._p.get_or_add_pPr().insert(0, e)
    for r in p.runs: r._r.get_or_add_rPr().append(OxmlElement('w:rtl'))
    return p
num = d.part.numbering_part.element
for i, (fmt, text) in enumerate([('hebrew1', '%1.'), ('hebrew2', '(%1)'), ('decimal', '%1)')]):
    a = parse_xml(f'<w:abstractNum {nsdecls("w")} w:abstractNumId="{90+i}"><w:lvl w:ilvl="0"><w:start w:val="{[1,1,1][i]}"/><w:numFmt w:val="{fmt}"/><w:lvlText w:val="{text}"/><w:lvlJc w:val="left"/><w:pPr><w:ind w:left="720" w:hanging="360"/></w:pPr></w:lvl></w:abstractNum>')
    num.insert(0, a); num.append(parse_xml(f'<w:num {nsdecls("w")} w:numId="{90+i}"><w:abstractNumId w:val="{90+i}"/></w:num>'))
    for k in range(16 if i == 0 else 3):
        p = rtl(d.add_paragraph(f'פריט {k+1} ברשימה')); pr = p._p.get_or_add_pPr()
        pr.append(parse_xml(f'<w:numPr {nsdecls("w")}><w:ilvl w:val="0"/><w:numId w:val="{90+i}"/></w:numPr>'))
t = d.add_table(3, 3); t.style = 'Table Grid'; t._tbl.tblPr.append(OxmlElement('w:bidiVisual'))
for r in range(3):
    for c in range(3):
        cell = t.cell(r, c); cell.text = f'שורה {r+1} תא {c+1}'; rtl(cell.paragraphs[0])
d.save(out / 'lists.docx')

def patch(src, dst, notes=None, doc=None, settings=None):
    with zipfile.ZipFile(src) as a, zipfile.ZipFile(dst, 'w', zipfile.ZIP_DEFLATED) as b:
        for n in a.namelist():
            s = a.read(n)
            f = {'word/footnotes.xml': notes, 'word/document.xml': doc, 'word/settings.xml': settings}.get(n)
            b.writestr(n, f(s.decode('utf-8')).encode('utf-8') if f else s)
src = here / 'docs/notes.docx'; k = [0]
def longer(s):
    def one(m):
        k[0] += 1
        return m[1] + ' '.join([m[2]] * (9 if k[0] % 6 == 0 else 1)) + m[3]
    return re.sub(r'(<w:t[^>]*>)([^<]{30,})(</w:t>)', one, s)
heb = lambda s: s.replace('<w:footnotePr/>', '<w:footnotePr><w:numFmt w:val="hebrew1"/></w:footnotePr>')
patch(src, out / 'long.docx', longer)
patch(src, out / 'heb.docx', None, heb)
patch(src, out / 'cols.docx', None, lambda s: re.sub(r'<w:cols[^>]*/>|(?=</w:sectPr>)', '<w:cols w:num="2" w:space="400"/>', s.replace('<w:bidi/></w:sectPr>', '</w:sectPr>'), count=1).replace('</w:sectPr>', '<w:bidi/></w:sectPr>'))
z = zipfile.ZipFile(src); print(re.findall(r'<w:sectPr.*?</w:sectPr>', z.read('word/document.xml').decode())[:2]); print('long notes', k[0] // 6)
type_ = lambda t: [{'command': 'text.insert', 'params': {'text': c}} for c in t]
json.dump({'template': 'blank', 'commands': [{'command': 'para.rtl'}, *type_('אמר "שלום" לרש"י, ובשו"ע סי\' ד\' (עמ\' 12). וגו\' - סוף 1/2 ועוד... '), {'command': 'text.newParagraph'}, *type_('1. פריט ראשון'), {'command': 'text.newParagraph'}, *type_('פריט שני')], 'save': [str(out / 'typed.docx'), str(out / 'typed.png'), str(out / 'typed.txt')]}, open(out / 'typed.json', 'w', encoding='utf-8'), ensure_ascii=False)
