"""בודק את tools/he_coverage.py עצמו: שורה פגומה ב־he-*.txt נתפסת, שורה תקינה עוברת, מיזוג לקטלוג לא משכפל,
ו־--strict לא מפספס מחרוזת שאין לה עברית.

python3 tests/he_lint_check.py   → "all good" או FAIL לכל מקרה שלא התנהג כצפוי
"""
import os
import shutil
import subprocess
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

# --strict על מקור קטן שכתוב כאן: כל סוג של מחרוזת שמוצגת וחסרה לה עברית חייב להופיע בפלט ולהכשיל
UI = '''
pub const SUBSETS: &[(&str, u32)] = &[("Zorbel Marks", 1)];
pub(crate) const SEPARATORS: [(&str, &str); 1] = [("-", "- (zorbel)")];
fn panel() { tl!("Shown Plainly"); }
'''
ENGINE = '''
const WHY: &str = "the grobel is closed";
fn grobel(s: &Session) -> Option<&'static str> { if s.open { None } else { Some(WHY) } }
fn fleem(s: &Session) -> Option<&'static str> { match s.kind { "two words" => None, _ => Some("not in a fleem") } }
fn told(s: &mut Session) { const KEPT: &str = "the zibber was kept"; s.status = KEPT.into(); }
fn done(s: &mut Session) { s.status = match s.n { 0 => "Nothing to zibber".into(), n => format!("Zibbered {n}") }; }
fn all() { CommandSpec::new("a.b", "Do Fleem", "Home › Fleem").when(|s| (!s.ok).then_some("select a snark first")); }
'''
LIBS = '''
craft_ui::words! {
    pub struct TestWords {
        one: "test.one" = "Keyed Snark";
        files: count "test.files" = "{n} snark" | "{n} snarks";
        kinds: array ["test.kindA" = "First Snark", "test.kindB" = "Second Snark"];
        verb: context "snark verb" = "Snark";
        wide: template "test.wide" = "Snark {a} of {b}";
    }
}
#[derive(CommandSet)]
#[command(prefix = "snark")]
pub enum SnarkCommand {
    /// Runs.
    #[command(label = "Run Snark", kind = "toggle")]
    RunIt,
}
fn later() { Word::keyed("test.late", "Late Snark"); }
pub const SNARK_BAD: PlatformText = PlatformText { id: "test.bad", english: "The snark failed" };
'''
SHOWN = {  # אנגלית: השורה הנכונה בקטלוג
    'Shown Plainly': '\tShown Plainly\tא', 'Zorbel Marks': '\tZorbel Marks\tא', '- (zorbel)': '\t- (zorbel)\tא', 'the grobel is closed': '\tthe grobel is closed\tא',
    'not in a fleem': '\tnot in a fleem\tא', 'select a snark first': '\tselect a snark first\tא', 'the zibber was kept': '\tthe zibber was kept\tא', 'Nothing to zibber': '\tNothing to zibber\tא',
    'Do Fleem': '\tDo Fleem\tא',
    'Keyed Snark': '@id\ttest.one\tא', '{n} snark|{n} snarks': '@plural\t{n} snark|{n} snarks\t{n} א|{n} א|{n} א',
    'First Snark': '\tFirst Snark\tא', 'Second Snark': '\tSecond Snark\tא', 'Snark': 'snark verb\tSnark\tא',
    'Snark {a} of {b}': '\tSnark {a} of {b}\t{b} א {a}', 'Run Snark': '@id\tsnark.run_it\tא', 'Late Snark': '\tLate Snark\tא',
    'The snark failed': '\tThe snark failed\tא',
}


def strict(catalog, *more, ui=UI):
    """מריץ את הכלי על המקור שלמעלה עם השורות האלה בקטלוג. מחזיר (קוד יציאה, פלט)."""
    d = Path(tempfile.mkdtemp(prefix='he-strict-'))
    try:
        for name, text in (('src/crates/ui-egui/src/dialogs/symbol.rs', ui), ('src/crates/engine/src/cmd/fleem.rs', ENGINE), ('libs/crates/test/src/lib.rs', LIBS),
                           ('src/Cargo.lock', 'name = "craft-test"\nversion = "1"\nsource = "git+https://github.com/storytold/craft-libs?rev=1#1"\n'),
                           ('i18n/locales/he/common.tsv', ''), ('i18n/locales/he/wordcraft.tsv', '# header\n' + '\n'.join(catalog) + '\n')):
            (d / name).parent.mkdir(parents=True, exist_ok=True)
            (d / name).write_text(text, encoding='utf-8')
        r = subprocess.run([sys.executable, str(ROOT / 'tools/he_coverage.py'), '--src', str(d / 'src'), '--i18n', str(d / 'i18n'), '--craft-libs', str(d / 'libs'), *more],
                           capture_output=True, text=True, encoding='utf-8', env={**os.environ, 'PYTHONIOENCODING': 'utf-8'})
        return r.returncode, r.stdout + r.stderr
    finally:
        shutil.rmtree(d, ignore_errors=True)


# "Home" ו־"Fleem" הן המיקום של הפקודה; השאר הן מחרוזות שהכלי מוסיף בעצמו (audit.rs)
place = [f'\t{text}\tא' for text in ('Home', 'Fleem', 'Table Design', 'Table Layout', 'Good morning', 'Good afternoon', 'Good evening')]
code, out = strict(place, '--strict')
for english in SHOWN:
    check(f'--strict reports a missing {english!r}', repr(english) in out or f'"{english}"' in out)
check('--strict fails when Hebrew is missing', code == 1 and 'interface strings without Hebrew' in out)
check('a match pattern is not a reason', "'two words'" not in out)
code, out = strict(place + list(SHOWN.values()), '--strict')
check('--strict passes when every string has its row', code == 0 and 'all good' in out)
if code:
    print(out)
code, out = strict([*place, *SHOWN.values(), '\t{} snarks here\tא'], '--strict', ui=UI + 'fn count(n: usize) { Text::new(format!("{} snarks here", n)).show(ui); }\n')
check('a sentence that is shown without going through the catalog is missing, even with a row', code == 1 and "'{} snarks here'" in out)
wrong = {**SHOWN, '{n} snark|{n} snarks': '\t{n} snarks\t{n} א', 'Snark': '\tSnark\tא', 'Snark {a} of {b}': '\tSnark {a} of {b}\t{a} א'}
code, out = strict(place + list(wrong.values()), '--strict')
check('a plain row is not enough for a count, nor for a word with a context', "'{n} snark|{n} snarks'" in out and "context: 'Snark'" in out)
check('a row that lost a placeholder does not count', code == 1 and "'Snark {a} of {b}'" in out)
r = subprocess.run([sys.executable, str(ROOT / 'tools/he_coverage.py'), '--strict', '--src', 'no-such-folder'], capture_output=True, text=True, encoding='utf-8',
                   env={**os.environ, 'PYTHONIOENCODING': 'utf-8'})
check('--strict fails when it cannot check', r.returncode == 1)

# רשימת "לא מוצגות" מול תוכנה בנויה: סדרה שכל המזהים שלה בתוכנה נתפסת, ומזהה בודד במקרה – לא
if hasattr(hc, 'check_program'):
    crate, name = next(iter(hc.NOT_SHOWN))
    words = [(name, crate, 'id', 'zorb.one', 'One Zorb'), (name, crate, 'id', 'zorb.two', 'Two Zorbs')]
    f = Path(tempfile.mkdtemp(prefix='he-program-')) / 'program'
    f.write_bytes(b'\0\xffabzorb.onezorb.twocd\0')
    check('a set that is in the program is caught', hc.check_program(words, f) == [(crate, name)])
    f.write_bytes(b'\0\xffzorb.one\0other.two\0')
    check('a chance id is not a set', hc.check_program(words, f) == [])
    shutil.rmtree(f.parent, ignore_errors=True)
else:
    check('NOT_SHOWN can be checked against a program', False)

print('\nall good' if not failed else f'\nFAIL: {len(failed)} cases')
sys.exit(1 if failed else 0)
