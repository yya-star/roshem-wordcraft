"""שפת ההגהה של עברית – במסמך חדש ובבחירת שפה. WORDCRAFT_CLI=... python3 tests/proof_lang_check.py

התוסף (addons/hebrew-spelling) מותקן לתיקייה זמנית, ו־wordcraft-cli (שלנו) בודק דרכו:
1. מסמך חדש כשעברית היא שפת העריכה (ברירת המחדל השמורה – אין ל־CLI שפת ממשק): כמו ש־Word עברי כותב,
   w:lang="en-US" ו־w:bidi="he-IL"; העברית נבדקת בעברית, ומילה באנגלית נשארת באנגלית.
   (שפת הממשק העברית עצמה נבדקת בבדיקות Rust: ui-egui ו־engine.)
2. בחירת אנגלית על טקסט עברי ממסמך Word מפסיקה את בדיקת העברית שם (נקבעת שפת הכתב המורכב, w:bidi).
מדפיס "all good" כשהכול עבר. המילים – מילים רגילות ואקראיות, לא תוכן תורני.
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ADDON = ROOT / 'addons/hebrew-spelling'
CLI = os.environ.get('WORDCRAFT_CLI')
failed = []


def check(ok, what):
    print(('ok   ' if ok else 'FAIL ') + what, flush=True)
    if not ok:
        failed.append(what)


def env_for(tmp, dicts):
    """סביבה מבודדת: בלי ההגדרות והמילונים של המשתמש, רק התיקייה שהתוסף הותקן אליה."""
    home = tmp / 'home'
    home.mkdir(exist_ok=True)
    return dict(os.environ, HOME=str(home), USERPROFILE=str(home), XDG_DATA_HOME=str(home / 'data'), XDG_CONFIG_HOME=str(home / 'config'),
                LOCALAPPDATA=str(home / 'local'), APPDATA=str(home / 'roaming'), WORDCRAFT_DICTIONARIES=str(dicts))


def run(env, commands, file=None, save=None):
    """פקודות ב־wordcraft-cli; מחזיר את שגיאות האיות [(מילה, שפה)] של review.issues בסוף."""
    cmd = [CLI, 'run']
    if file:
        cmd += ['--file', str(file)]
    for c, params in commands:
        cmd += ['--cmd', c + ('=' + json.dumps(params, ensure_ascii=False) if params is not None else '')]
    cmd += ['--cmd', 'review.issues', '--print']
    if save:
        cmd += ['--save', str(save)]
    out = subprocess.run(cmd, env=env, capture_output=True, text=True, encoding='utf-8', check=True).stdout
    line = next(l for l in out.splitlines() if l.startswith('review.issues: '))
    return [(i['text'], i['lang']) for i in json.loads(line[len('review.issues: '):]) if i['kind'] == 'spelling']


def default_langs(docx):
    """w:lang של ברירת המחדל במסמך שנשמר (w:docDefaults): {val, bidi}."""
    with zipfile.ZipFile(docx) as z:
        styles = z.read('word/styles.xml').decode('utf-8')
    defaults = re.search(r'<w:docDefaults>.*?</w:docDefaults>', styles, re.S)
    lang = re.search(r'<w:lang\b[^>]*>', defaults.group(0)) if defaults else None
    return dict(re.findall(r'w:(val|bidi)="([^"]*)"', lang.group(0))) if lang else {}


def word_doc(path, text):
    """מסמך Word קטן כמו ש־Word שומר עברית: ברירת המחדל w:lang="en-US" w:bidi="he-IL"."""
    sys.path.insert(0, str(ADDON))
    from test_install import word_doc as make  # אותו מסמך כמו בבדיקת התוסף
    make(path, text)


def main():
    if not CLI or not Path(CLI).is_file():
        print('FAIL WORDCRAFT_CLI not set or missing')
        return 1
    tmp = Path(tempfile.mkdtemp(prefix='proof-lang-'))
    dicts = tmp / 'dicts'
    r = subprocess.run([sys.executable, '-X', 'utf8', str(ADDON / 'install.py'), '--target', str(dicts)], capture_output=True, text=True, encoding='utf-8')
    check(r.returncode == 0 and (dicts / 'he_IL.dic').is_file(), 'the add-on installs to a temporary folder')
    env = env_for(tmp, dicts)
    garbage = 'ךכלגדח'
    text = f'שלום ספרים {garbage} spellng'

    # 1. מסמך חדש, ועברית היא שפת העריכה השמורה
    saved = tmp / 'new.docx'
    got = run(env, [('review.language.preferred', {'lang': 'he-IL'}), ('file.new', {}), ('text.insert', {'text': text})], save=saved)
    check(got == [(garbage, 'he-il'), ('spellng', 'en')], f'a new document: the misspelled Hebrew word in Hebrew, the English one in English: {got}')
    langs = default_langs(saved)
    check(langs.get('bidi') == 'he-IL' and langs.get('val', 'en-US') == 'en-US', f'its defaults are w:lang="en-US" w:bidi="he-IL", as Word writes them: {langs}')

    # 2. אנגלית על טקסט עברי ממסמך Word – העברית לא נבדקת שם יותר; ועברית מחזירה אותה
    doc = tmp / 'word.docx'
    word_doc(doc, f'שלום ספרים {garbage}')
    got = run(env, [], file=doc)
    check(got == [(garbage, 'he-il')], f'a Word document: its Hebrew is checked: {got}')
    got = run(env, [('select.all', None), ('review.language', {'lang': 'en-US'})], file=doc)
    check(got == [], f'English chosen on its Hebrew text: not checked as Hebrew: {got}')
    got = run(env, [('select.all', None), ('review.language', {'lang': 'en-US'}), ('review.language', {'lang': 'he-IL'})], file=doc)
    check(got == [(garbage, 'he-il')], f'Hebrew chosen again: checked again: {got}')

    print('all good' if not failed else f'failed: {len(failed)}')
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
