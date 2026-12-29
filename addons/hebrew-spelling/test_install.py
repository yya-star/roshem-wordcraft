"""בדיקת התוסף: מתקין לתיקייה זמנית, ובודק דרך wordcraft-cli שעברית נבדקת באיות – ושבלי התוסף היא לא נבדקת.

    WORDCRAFT_CLI=/path/to/wordcraft-cli python3 addons/hebrew-spelling/test_install.py

צריך wordcraft-cli שלנו (עם roshem.patch): ב־WordCraft הרשמי עברית במסמך Word (w:lang="en-US" w:bidi="he-IL") לא נבדקת.
מדפיס "all good" כשהכול עבר. המילים – מילים רגילות ואקראיות, לא תוכן תורני.
"""
import json
import os
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

HERE = Path(__file__).resolve().parent
CLI = os.environ.get('WORDCRAFT_CLI')
failed = []


def check(ok, what):
    print(('ok   ' if ok else 'FAIL ') + what, flush=True)
    if not ok:
        failed.append(what)


def env_for(tmp, dicts):
    """סביבה מבודדת: בלי ההגדרות והמילונים של המשתמש, רק התיקייה שנבחרה."""
    home = tmp / 'home'
    home.mkdir(exist_ok=True)
    e = dict(os.environ, HOME=str(home), USERPROFILE=str(home), XDG_DATA_HOME=str(home / 'data'), XDG_CONFIG_HOME=str(home / 'config'),
             LOCALAPPDATA=str(home / 'local'), APPDATA=str(home / 'roaming'), WORDCRAFT_DICTIONARIES=str(dicts))
    return e


def issues(env, *, text=None, lang=None, file=None):
    """שגיאות האיות ש־WordCraft מוצא: [(מילה, שפה)]."""
    cmd = [CLI, 'run']
    if file:
        cmd += ['--file', str(file)]
    if text is not None:
        cmd += ['--cmd', 'text.insert=' + json.dumps({'text': text}, ensure_ascii=False)]
    if lang:
        cmd += ['--cmd', 'select.all', '--cmd', 'review.language=' + json.dumps({'lang': lang})]
    cmd += ['--cmd', 'review.issues', '--print']
    out = subprocess.run(cmd, env=env, capture_output=True, text=True, encoding='utf-8', check=True).stdout
    line = next(l for l in out.splitlines() if l.startswith('review.issues: '))
    return [(i['text'], i['lang']) for i in json.loads(line[len('review.issues: '):]) if i['kind'] == 'spelling']


def word_doc(path, text):
    """מסמך Word קטן כמו ש־Word שומר עברית: ברירת המחדל w:lang="en-US" w:bidi="he-IL"."""
    W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
    X = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    rel = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
    with zipfile.ZipFile(path, 'w') as z:
        z.writestr('[Content_Types].xml', X + '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                   '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                   '<Default Extension="xml" ContentType="application/xml"/>'
                   '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
                   '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/></Types>')
        z.writestr('_rels/.rels', X + f'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="{rel}officeDocument" Target="word/document.xml"/></Relationships>')
        z.writestr('word/_rels/document.xml.rels', X + f'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="{rel}styles" Target="styles.xml"/></Relationships>')
        z.writestr('word/styles.xml', X + f'<w:styles {W}><w:docDefaults><w:rPrDefault><w:rPr><w:lang w:val="en-US" w:bidi="he-IL"/></w:rPr></w:rPrDefault></w:docDefaults>'
                   '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style></w:styles>')
        z.writestr('word/document.xml', X + f'<w:document {W}><w:body><w:p><w:pPr><w:bidi/></w:pPr><w:r><w:rPr><w:rtl/></w:rPr>'
                   f'<w:t xml:space="preserve">{escape(text)}</w:t></w:r></w:p></w:body></w:document>')


def main():
    if not CLI or not Path(CLI).is_file():
        print('FAIL WORDCRAFT_CLI not set or missing')
        return 1
    sys.path.insert(0, str(HERE))
    import install  # התוסף עצמו

    tmp = Path(tempfile.mkdtemp(prefix='he-spell-'))
    dicts, empty = tmp / 'dicts', tmp / 'empty'
    empty.mkdir()

    # ההכנה של המילון: השינויים רשומים, ומספר המילים בשורה הראשונה נכון
    src = install.pristine(False)
    aff, dic, extra = install.prepared(src['he_IL.aff'], src['he_IL.dic'])
    rows = dic.decode('utf-8').split('\n')
    check(int(rows[0]) == len([r for r in rows[1:] if r]), 'the .dic count matches its words')
    check(b'IGNORE ' in aff and b'ICONV 4' in aff and b'# Modified ' in aff, 'the .aff says what was changed')
    check(extra > 0 and 'וכו/a' in rows, f'words ending in an apostrophe are listed without it too ({extra})')

    # התקנה, ובלי לדרוס מילון של מישהו אחר
    r = subprocess.run([sys.executable, '-X', 'utf8', str(HERE / 'install.py'), '--target', str(dicts)], capture_output=True, text=True, encoding='utf-8')
    check(r.returncode == 0 and (dicts / 'he_IL.aff').is_file() and (dicts / 'he_IL.dic').is_file(), 'install.py installs he_IL.aff and he_IL.dic')
    other = tmp / 'other'
    other.mkdir()
    (other / 'he_IL.dic').write_text('1\nx\n', encoding='utf-8')
    r2 = subprocess.run([sys.executable, '-X', 'utf8', str(HERE / 'install.py'), '--target', str(other)], capture_output=True, text=True, encoding='utf-8')
    check(r2.returncode != 0 and (other / 'he_IL.dic').read_text(encoding='utf-8') == '1\nx\n', 'a Hebrew dictionary the add-on did not install is left alone')

    with_addon, without = env_for(tmp, dicts), env_for(tmp, empty)
    garbage = 'ךכלגדח'

    # בלי התוסף: עברית לא נבדקת בכלל – אף מילה לא מסומנת
    got = issues(without, text=f'שלום ספרים {garbage}', lang='he-IL')
    check(got == [], f'without the add-on Hebrew is not checked: {got}')

    # עם התוסף: מילה נכונה – לא מסומנת; מילה משובשת – מסומנת, בעברית. גם זמן הטעינה
    t = time.time()
    got = issues(with_addon, text=f'שלום ספרים {garbage}', lang='he-IL')
    took = time.time() - t
    check(got == [(garbage, 'he-il')], f'with the add-on: only the garbage word is flagged: {got}')
    print(f'info first check with the dictionary (load included): {took:.1f}s', flush=True)

    # תחיליות, ניקוד, ראשי תיבות וגרש – בכל הכתיבים שלהם
    words = ['והספרים', 'כשהלכתי', 'מהבית', 'לספרים', 'שָׁלוֹם', 'סְפָרִים', 'בית־ספר',
             'רש"י', 'חז"ל', 'רמב"ם', 'תנ"ך', 'צה"ל', 'חז״ל', 'צה”ל', 'רמב״ם',
             "וכו'", 'וכו׳', 'וכו’', "עמ'", "ג'ירפה", 'ג׳ירפה', 'ג’ירפה', '"שלום"', '“ספרים”']
    for w in words:
        got = issues(with_addon, text=w, lang='he-IL')
        check(got == [], f'{w} is not flagged: {got}')
    got = issues(with_addon, text='שלום ךכ"לג ספרים', lang='he-IL')
    check(got == [('ךכ"לג', 'he-il')], f'a wrong abbreviation is one mistake, not its pieces: {got}')

    # מסמך כמו ש־Word שומר: אנגלית, ועברית בשפת הכתב המורכב (w:bidi)
    doc = tmp / 'word.docx'
    word_doc(doc, f'שלום ספרים רש"י {garbage} והספרים')
    got = issues(with_addon, file=doc)
    check(got == [(garbage, 'he-il')], f'a Word document (en-US, bidi he-IL): only the garbage word: {got}')
    got = issues(without, file=doc)
    check(got == [], f'the same document without the add-on: nothing flagged: {got}')

    # הסרה
    r = subprocess.run([sys.executable, '-X', 'utf8', str(HERE / 'install.py'), '--target', str(dicts), '--uninstall'], capture_output=True, text=True, encoding='utf-8')
    check(r.returncode == 0 and not (dicts / 'he_IL.dic').exists() and not (dicts / install.MARKER).exists(), 'install.py --uninstall removes it')

    print('all good' if not failed else f'failed: {len(failed)}')
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
