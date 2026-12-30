"""בודק את tools/he_coverage.py עצמו: שורה פגומה ב־he-*.txt נתפסת, שורה תקינה עוברת, ומיזוג לקטלוג לא משכפל.

python3 tests/he_lint_check.py   → "all good" או FAIL לכל מקרה שלא התנהג כצפוי
"""
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
import he_coverage as hc  # noqa: E402

failed = []


def check(name, ok):
    print(('ok    ' if ok else 'FAIL  ') + name)
    if not ok:
        failed.append(name)


def project(app='', plural='', extra='א\n', lib='1|א\n'):
    """תיקייה זמנית עם ארבעת הקבצים, כדי לבדוק את הקריאה בלי לגעת בקבצים האמיתיים."""
    d = Path(tempfile.mkdtemp(prefix='he-lint-'))
    for name, text in (('he-app.txt', app), ('he-plural.txt', plural), ('he-extra.txt', extra), ('he-lib.txt', lib)):
        (d / name).write_text(text, encoding='utf-8')
    try:
        return hc.read_project(d)
    finally:
        shutil.rmtree(d, ignore_errors=True)


def problems(**kw):
    return project(**kw)[2]


# שורות תקינות: מציין מקום בסדר אחר, מעבר שורה, "…" בשני הצדדים
rows, _, bad, _ = project(app='Open {name} in {app}⇒פתיחת {app} עם {name}\nPlain\\nFootnote⇒הערת\\nשוליים\nMore…⇒עוד…\n',
                          plural='{n} file⇒{n} files⇒קובץ {n}⇒{n} קבצים\n')
check('good rows pass', not bad)
check('escaped line break is read as a line break', rows.get(('', 'Plain\nFootnote')) == 'הערת\nשוליים')
check('a two-form plural gets the three Hebrew forms', rows.get(('@plural', '{n} file|{n} files')) == 'קובץ {n}|{n} קבצים|{n} קבצים')

# שורות פגומות: כל אחת חייבת להיתפס
check('placeholder missing in Hebrew', problems(app='Saved {path}⇒נשמר\n'))
check('placeholder renamed in Hebrew', problems(app='Saved {path}⇒נשמר: {file}\n'))
check('empty Hebrew', problems(app='Save⇒\n'))
check('trailing … only in English', problems(app='Open…⇒פתיחה\n'))
check('same English twice with other Hebrew', problems(app='Save⇒שמירה\nSave⇒שמור\n'))
check('same English twice with the same Hebrew is only a note', not problems(app='Save⇒שמירה\nSave⇒שמירה\n'))
check('no arrow', problems(app='Save שמירה\n'))
check('two arrows', problems(app='A⇒B⇒C\n'))
check('unknown escape', problems(app='Path\\x⇒נתיב\\x\n'))
check('tab inside a row', problems(app='Save\t⇒שמירה\n'))
check('plural placeholder missing', problems(plural='{n} file⇒{n} files⇒קובץ⇒{n} קבצים\n'))
check('plural with a missing column', problems(plural='{n} file⇒{n} files⇒קבצים\n'))
check('empty he-extra line', problems(extra='א\n\nב\n'))
check('he-lib line without a number', problems(lib='א\n'))
check('he-lib number twice with other Hebrew', problems(lib='3|א\n3|ב\n'))

# מיזוג לעותק של קטלוג: שורה קיימת מוחלפת במקומה, השאר נוספות, והרצה שנייה לא משנה כלום
d = Path(tempfile.mkdtemp(prefix='he-merge-'))
try:
    he = d / 'locales/he'
    he.mkdir(parents=True)
    (he / 'wordcraft.tsv').write_text('# header\n\tSave\tשמור\n\tOpen\tפתיחה\n', encoding='utf-8')
    ours = {('', 'Save'): 'שמירה', ('', 'Two\nLines'): 'שתי\nשורות', ('@plural', '{n} file|{n} files'): 'קובץ {n}|{n} קבצים|{n} קבצים'}
    hc.merge_into(d, ours)
    first = (he / 'wordcraft.tsv').read_text(encoding='utf-8')
    hc.merge_into(d, ours)
    second = (he / 'wordcraft.tsv').read_text(encoding='utf-8')
    merged, probs = hc.read_catalog(he / 'wordcraft.tsv')
    kept = merged.get(('', 'Save'))
    check('merge keeps Hebrew that is already there', kept and kept != 'שמירה' and first.count('\tSave\t') == 1)
    check('merge keeps the other rows', merged.get(('', 'Open')) == 'פתיחה')
    check('merge adds new rows, escaped', merged.get(('', 'Two\nLines')) == 'שתי\nשורות' and merged.get(('@plural', '{n} file|{n} files')))
    check('merge twice changes nothing', first == second)
    check('merged catalog has no problems', not probs)
finally:
    shutil.rmtree(d, ignore_errors=True)

# הקורא של קוד Rust: מחרוזת גולמית, תו בודד והערה לא מבלבלים את המיקומים
lits, code = hc.lex('let a = tl!(r#"Raw "x" text"#); let c = \'"\'; // tl!("Not this")\nlet b = tl!("Plain\\nText");')
values = [v for v, _, _ in lits]
check('raw string, char literal and comment are lexed', values == ['Raw "x" text', 'Plain\nText'] and len(code) == len('let a = tl!(r#"Raw "x" text"#); let c = \'"\'; // tl!("Not this")\nlet b = tl!("Plain\\nText");'))

print('\nall good' if not failed else f'\nFAIL: {len(failed)} cases')
sys.exit(1 if failed else 0)
