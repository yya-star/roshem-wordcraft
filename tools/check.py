"""בדיקה אחת לפני כל מסירה: python3 tools/check.py [-v] [--dry] [--need | --need-here] [שם...]

מריץ כל בדיקה שאפשר להריץ במחשב הזה, ולכל אחת כותב ok / FAIL / SKIP (עם הסיבה) / KNOWN (פער רשום בקטלוג).
יוצא ב־0 רק אם שום דבר לא נכשל. הפלט המלא של כל בדיקה ב־tests/out/check/<שם>.log; ‏-v מדפיס גם אותו;
--dry – רק מדפיס מה היה רץ; --need – גם בדיקה שדולגה (או שם שאין לו בדיקה) היא כישלון;
--need-here – כמו --need, חוץ ממה שדורש את החלון של Windows או נעשה ביד (כך רץ ב־GitHub, checks.yml).

משתני סביבה:
  WORDCRAFT_CLI   wordcraft-cli (הרשמי או שלנו). בלעדיו – רוב הבדיקות SKIP
  CHROME          הדפדפן לבדיקות node (צריך גם puppeteer-core ב־tests/node_modules)
  WORDCRAFT_SRC   עץ המקור של WordCraft עם wordcraft/roshem.patch – מריץ גם את בדיקות Rust, ועם הקטלוג גם את he-coverage (שאין בממשק מחרוזת בלי עברית)
  CRAFT_I18N_DIR  נתוני השפה (craft-i18n), לבדיקות Rust ול־he-coverage; CARGO_TARGET_DIR – תיקיית הבנייה (כדי לא לבנות מחדש)
  CHECK_WINDOW=1  ב־Windows: גם בדיקות החלון (פותחות חלונות, לא לגעת במחשב בזמן הזה)
  ROSHEM_APP      התוכנה שבדיקות החלון מפעילות, אם היא לא בתיקייה הזאת (tests/program.py)
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tests'))
import program

LOGS = ROOT / 'tests/out/check'
PY = sys.executable
WIN = os.name == 'nt'
SAMPLE = 'samples/דוגמה.docx'
STRESS = 'samples/מילים-ארוכות.docx'
CLI = os.environ.get('WORDCRAFT_CLI')
CHROME = os.environ.get('CHROME')
SRC = os.environ.get('WORDCRAFT_SRC')


# ---- מה צריך כל בדיקה; כל אחת מחזירה סיבה ל־SKIP, או None
def cli():
    if not CLI:
        return 'WORDCRAFT_CLI not set'
    if not Path(CLI).is_file():
        return f'WORDCRAFT_CLI not found: {CLI}'


def pdftotext():
    return cli() or (None if shutil.which('pdftotext') else 'no pdftotext (poppler-utils)')


def node_pane():
    if not shutil.which('node'):
        return 'no node'
    if not (ROOT / 'pane/tools.js').is_file():
        return 'pane/ not built (python3 build-pane.py)'


def node_cli():
    return node_pane() or cli()


def browser():
    if not CHROME:
        return 'CHROME not set'
    if not Path(CHROME).is_file():
        return f'CHROME not found: {CHROME}'
    if not shutil.which('node'):
        return 'no node'
    found = subprocess.run(['node', '-e', f"require.resolve('puppeteer-core', {{paths: [{json.dumps(str(ROOT / 'tests'))}]}})"], capture_output=True)
    if found.returncode:
        return 'no puppeteer-core in tests/node_modules (npm i puppeteer-core in tests/)'


def chrome():
    return browser() or cli()


def window():
    if not WIN:
        return 'not Windows (opens the WordCraft window)'
    where = Path(os.environ.get('ROSHEM_APP') or ROOT)
    if not program.exe(where):
        return f'no app-hebrew/wordcraft.exe or app/*/wordcraft.exe in {where}'
    if os.environ.get('CHECK_WINDOW') != '1':
        return 'opens windows: set CHECK_WINDOW=1 and leave the computer alone'


def window_page():
    return window() or browser()


def rust():
    if not SRC:
        return 'WORDCRAFT_SRC not set'
    if not (Path(SRC) / 'crates/roshem-pane').is_dir():
        return f'WORDCRAFT_SRC has no crates/roshem-pane (patch not applied?): {SRC}'
    if not shutil.which('cargo'):
        return 'no cargo'


def strings():
    """מה שצריך כדי לבדוק שאין מחרוזת בלי עברית: המקור, הקטלוג, והספרייה craft-libs שהורדה עם המקור."""
    if not SRC or not os.environ.get('CRAFT_I18N_DIR'):
        return 'WORDCRAFT_SRC or CRAFT_I18N_DIR not set'
    from he_coverage import craft_libs_dir
    if not (craft_libs_dir(Path(SRC), None) or Path('no-such')).is_dir():
        return 'craft-libs is not downloaded yet (build WordCraft once)'


def cli_has(command):
    """ב־wordcraft-cli הרשמי אין את הפקודות שלנו: אז SKIP, ולא FAIL."""
    def need():
        why = cli()
        if why:
            return why
        listed = subprocess.run([CLI, 'commands'], capture_output=True, text=True, encoding='utf-8', errors='replace').stdout
        if command not in listed:
            return f'this wordcraft-cli has no {command} (build ours from the patched source)'
    return need


def never(reason):
    """בדיקה שלא רצה מכאן אף פעם (ידנית, או בלי פסק דין)."""
    def need():
        return reason
    need.never = True
    return need


# ---- איך יודעים שעבר: קוד היציאה, או שורת סיכום כשהבדיקה לא יוצאת בקוד
def exit_code(r, out):
    return r.returncode == 0


def says(line):
    return lambda r, out: r.returncode == 0 and line in out


def cargo_ok(r, out):
    results = re.findall(r'test result: (\w+)\. (\d+) passed; (\d+) failed', out)
    return r.returncode == 0 and results and all(ok == 'ok' for ok, _, _ in results)


def cargo_count(out):
    results = re.findall(r'test result: \w+\. (\d+) passed; (\d+) failed; (\d+) ignored', out)
    return f'{sum(int(p) for p, _, _ in results)} passed, {sum(int(f) for _, f, _ in results)} failed, {sum(int(i) for _, _, i in results)} ignored' if results else ''


def he_count(out):
    """שורת הכיסוי של he_coverage.py, להצגה ליד ok."""
    found = re.findall(r'Hebrew: \d+ \(([\d.]+)%\)[^;]*; missing: (\d+)', out)
    if not found:
        return ''
    return 'Hebrew UI: ' + ', '.join(f'{kind} {p}% ({n} missing)' for kind, (p, n) in zip(('direct', 'indirect', 'framework'), found))


def made_docs():
    """מסמכי make_docs.py (300 הערות ועוד), פעם אחת לכל הרצה."""
    if not hasattr(made_docs, 'dir'):
        made_docs.dir = Path(tempfile.mkdtemp(prefix='check-docs-'))
        subprocess.run([PY, str(ROOT / 'tests/make_docs.py'), str(made_docs.dir)], check=True, capture_output=True)
    return made_docs.dir


def run(cmd, cwd, env, limit):
    """מריץ בדיקה. מי שעברה את הזמן שלה נעצרת עם כל מה שפתחה (חלון תקוע לא נסגר לבד).

    הפלט נכתב לקובץ ולא לצינור: תהליך שנשאר (WebView2) מחזיק צינור פתוח, ואז אבד כל מה שהבדיקה
    שנתקעה כבר אמרה.
    """
    late = ''
    with tempfile.TemporaryFile() as f:
        p = subprocess.Popen(cmd, cwd=cwd, env=env, stdout=f, stderr=subprocess.STDOUT)
        try:
            p.wait(timeout=limit)
        except subprocess.TimeoutExpired:
            if WIN:
                subprocess.run(['taskkill', '/T', '/F', '/PID', str(p.pid)], capture_output=True)
            p.kill()
            p.wait()
            late = f'\nFAIL timed out after {limit} s\n'
        f.seek(0)
        out = f.read().decode('utf-8', 'replace').replace('\r\n', '\n')
    return subprocess.CompletedProcess(cmd, p.returncode if not late else 1, out + late, '')


T = 'tests/'
WINDOW_LIMIT = 420  # שניות, לבדיקת חלון אחת
# פער ידוע: [(מזהה בקטלוג, שורת הכישלון הצפויה)]. כל כישלון אחר באותה בדיקה הוא FAIL רגיל
NOTE_PAGE = [('layout.notes-two-columns', 'FAIL pdf: each note starts on the page of its mark')]
NOTE_MARGIN = [('layout.notes-many-columns', 'FAIL pdf: no word outside the margins')]
CHECKS = [
    # שם, צריך, פקודה (רשימה או פונקציה שמחזירה רשימה), איך יודעים שעבר, פער ידוע מהקטלוג
    ('catalog', None, [PY, 'tools/catalog.py', '--check'], exit_code, None),
    # הממשק העברי: שורה פגומה ב־wordcraft/he-*.txt; ומחרוזת אחת בממשק שאין לה עברית
    ('he-words', None, [PY, 'tools/he_coverage.py', '--lint'], says('all good'), None),
    ('he-coverage', strings, [PY, 'tools/he_coverage.py', '--strict'], says('all good'), None),
    ('he-lint', None, [PY, T + 'he_lint_check.py'], says('all good'), None),
    ('build-pane', None, [PY, 'build-pane.py'], exit_code, None),
    # העותק הנעול של הספרייה המשותפת: שינוי בו, שם כפול וייבוא חסר עוצרים את הבנייה
    ('shared-copy', None, [PY, T + 'shared_copy_check.py'], says('all good'), None),
    # החיפושים שבקובץ המשותף לשלוש התוכנות, דרך החיפוש של החלון
    ('shared-find', node_pane, ['node', T + 'shared_find_check.mjs', 'pane'], says('all good'), None),
    # מסמך העומס נבנה מחדש מהטקסט ויוצא זהה, כדי שאפשר לשנות אותו רק דרך המחולל
    ('stress-sample', None, [PY, T + 'stress_make.py', 'samples/מילים-ארוכות.txt', STRESS, '--check'], exit_code, None),
    ('edits:sample', cli, [PY, T + 'edits_check.py', SAMPLE], says('all good'), None),
    ('edits:stress', cli, [PY, T + 'edits_check.py', STRESS], says('all good'), None),
    ('stress', cli, [PY, T + 'stress_check.py', STRESS], says('all good'), None),
    ('stress:2cols', pdftotext, [PY, T + 'stress_check.py', STRESS, '--cols', '2'], says('all good'), NOTE_PAGE),
    ('stress:6cols', pdftotext, [PY, T + 'stress_check.py', STRESS, '--cols', '6'], says('all good'), NOTE_PAGE + NOTE_MARGIN),
    ('notes300', pdftotext, lambda: [PY, T + 'stress_check.py', str(made_docs() / 'notes.docx')], says('all good'), None),
    ('notes300:2cols', pdftotext, lambda: [PY, T + 'stress_check.py', str(made_docs() / 'notes.docx'), '--cols', '2'], says('all good'), NOTE_PAGE),
    ('bidi', cli, lambda: [PY, T + 'stress_check.py', str(made_docs() / 'bidi.docx')], says('all good'), None),
    # הדף, תמונות וטבלאות; הערה בתוך הערה ופסקאות בתוך טבלה – מה שהגשר מוסר ומה שמגיע לחלונית (בלי דפדפן, כשיש node)
    ('reader', cli, [PY, T + 'reader_check.py'], says('all good'), None),
    ('reader-merge', None, [PY, T + 'reader_merge_check.py'], says('all good'), None),
    ('nested', cli, [PY, T + 'nested_check.py'], says('all good'), None),
    # הערה בתוך הערה והזזת ציון, מפקודות של WordCraft (שלנו), ונקראות בגשר אחרי שמירה
    ('inner-note', cli_has('references.innerNote'), [PY, T + 'inner_note_check.py'], says('all good'), None),
    ('page-edit', cli_has('references.moveNote'), [PY, T + 'page_edit_check.py'], says('nothing failed'), None),
    # צורות, תיבות טקסט, קבוצות, תרשימים ותמונות בכותרות: שום דבר לא נעלם בחלונית, והמקומות נשארים מכוונים. בדפדפן – גם מה שנראה
    ('shapes', cli_has('object.png'), [PY, T + 'shapes_check.py'], says('all good'), None),
    # השם בלי pane.cjs: window-tests.yml מבקש את pane.cjs לפי חלק מהשם, ואוסר דילוג
    ('shapes-chrome', lambda: browser() or cli_has('object.png')(), ['node', T + 'shapes_pane.cjs'], says('all good'), None),
    # תוסף האיות העברי (addons/hebrew-spelling, רישיון נפרד): מותקן לתיקייה זמנית ונבדק דרך WordCraft שלנו
    ('hebrew-spelling', cli_has('references.innerNote'), [PY, 'addons/hebrew-spelling/test_install.py'], says('all good'), None),
    # שפת ההגהה של עברית: מסמך חדש (w:bidi="he-IL" כמו Word עברי), ובחירת אנגלית על טקסט עברי מפסיקה את בדיקתו
    ('proof-lang', cli_has('references.innerNote'), [PY, T + 'proof_lang_check.py'], says('all good'), None),
    # כלי הטקסט (ניקוי, תיקוני הבדיקה לפני הדפסה, מילים ראשונות) ב־node, דרך הגשר ו־WordCraft, ובחזרה
    # הודעה על שינוי: הגשר מול ערוץ שליטה מדומה, עם הפקודה החדשה ובלעדיה (WordCraft הרשמי)
    ('page-server', None, [PY, T + 'page_server_check.py'], says('all good'), None),
    ('notify', None, [PY, T + 'notify_check.py'], says('all good'), None),
    # לחיצה בעמוד המעומד בזמן שהחלונית משנה משהו: נשמרת, האחרונה קובעת, והסמן מגיע למקום גם כשהטקסט זז
    ('busy-click', node_cli, [PY, T + 'busy_click_check.py'], says('all good'), None),
    # שמירה מהחלונית לא כותבת מעל קובץ שתוכנה אחרת שינתה (ערוץ מדומה)
    ('save', None, [PY, T + 'save_check.py'], says('all good'), None),
    # גרסאות קודמות: עותקים, רשימה, צפייה ושחזור (ערוץ מדומה), והשחזור של WordCraft עצמו; וקובץ ‎.ktav שלא מגיע אליו
    # קובץ של "רושם" נפתח כמסמך חדש: ההמרה, WordCraft, והעימוד שיוצא מזה בחלונית
    ('ktav', node_cli, [PY, T + 'ktav_check.py'], says('all good'), None),
    ('versions', None, [PY, T + 'versions_check.py'], says('all good'), None),
    ('versions-engine', cli_has('file.restoreVersion'), [PY, T + 'versions_check.py', '--engine'], says('all good'), None),
    ('tools', node_cli, [PY, T + 'tools_check.py'], says('all good'), None),
    # מרושם אופיס 0.13 בסרגל הצד: נתוני החיבור, מראי מקומות, הערות שהוקלדו ביד והפרדת הערות למערכות – ב־node, דרך הגשר ו־WordCraft
    ('features', node_cli, [PY, T + 'features_check.py'], says('all good'), None),
    # כל תוצאות החיפוש מסומנות גם בדפי הכתיבה: החיפוש ב־node, דרך הגשר, ועד view.markFound ב־WordCraft שלנו
    ('find-marks', lambda: node_cli() or cli_has('view.markFound')(), [PY, T + 'find_marks_check.py'], says('all good'), None),
    # מה שרושם אופיס כתב ברשומת העימוד ואין לו מקום כאן נשאר במסמך אחרי שינוי הגדרה, ולא עובר למקום אחר
    ('settings', node_pane, ['node', T + 'settings_check.mjs', 'pane/pane'], says('all good'), None),
    ('shell.cjs', chrome, ['node', T + 'shell.cjs', SAMPLE, STRESS], says('all good'), None),
    # שהבדיקות האלה באמת ירוצו ב־GitHub, ועל התוכנה הנכונה; צילום, מגבלת זמן וסיכום המהירות
    ('window-setup', None, [PY, T + 'window_setup_check.py'], says('all good'), None),
    # החשבון של המדידה בחלון (click_type.cjs): לאן הגיעו האותיות שהוקלדו אחרי לחיצה. המדידה עצמה ב־window-tests.yml
    ('click-type', lambda: None if shutil.which('node') else 'no node', ['node', T + 'click_type.cjs', '--check'], says('all good'), None),
    ('inside_check.py', window, [PY, T + 'inside_check.py'], says('failed: none'), None, WINDOW_LIMIT),
    ('pane.cjs', window_page if WIN else never('not Windows (starts the WordCraft window through bridge/main.py, powershell)'),
     ['node', T + 'pane.cjs', SAMPLE], says('all good'), None, WINDOW_LIMIT),
    ('focus_check.cjs', window_page if WIN else never('not Windows (WordCraft window, user32)'), ['node', T + 'focus_check.cjs'], says('all good'), None, WINDOW_LIMIT),
    ('windows_check.py', never('not Windows (start.cmd)' if not WIN else 'no verdict line: run by hand and look at "left open"'), [], exit_code, None),
    ('channel.py', never('not Windows (WordCraft window)' if not WIN else 'timings and a screenshot, no verdict: run by hand'), [], exit_code, None),
    ('notecost.py', never('not Windows (WordCraft window)' if not WIN else 'timings, no verdict: run by hand'), [], exit_code, None),
    ('embed_try.py', never('not Windows (user32, Edge)' if not WIN else 'an experiment with screenshots, no verdict'), [], exit_code, None),
    ('hebrew_ui.py', never('not Windows (screenshots of the window)' if not WIN else 'screenshots, no verdict: look at tests/out/he-*.png'), [], exit_code, None),
    ('profile.cjs', never('timings, no verdict; the Chrome path is fixed to Windows in the file'), [], exit_code, None),
    ('bugs_make.py', never('makes documents to compare with Word by hand (python-docx, Word); two columns are checked by stress:2cols'), [], exit_code, None),
    ('compare_pages.py', never('a helper for PDFs from Word (word-pdf.vbs); the same relation is checked inside stress_check.py'), [], exit_code, None),
]
for crate in ('wordcraft-layout', 'wordcraft-doc', 'wordcraft-engine'):
    CHECKS.append((f'rust:{crate}', rust, ['cargo', 'test', '--release', '--locked', '-p', crate, '--lib', '-j', '2'], cargo_ok, None))
# בתהליך נפרד: תיקיית המילונים שהבדיקה קובעת משותפת לכל התהליך
CHECKS.append(('rust:wordcraft-layout:proof_complex_script', rust,
               ['cargo', 'test', '--release', '--locked', '-p', 'wordcraft-layout', '--test', 'proof_complex_script', '-j', '2'], cargo_ok, None))
CHECKS.append(('rust:wordcraft-engine:hebrew_new_documents', rust,
               ['cargo', 'test', '--release', '--locked', '-p', 'wordcraft-engine', '--test', 'hebrew_new_documents', '-j', '2'], cargo_ok, None))
# מהממשק רק מה ששינינו: הפס של חבילות השפה, וסימון תוצאות החיפוש. cargo_ok לבדה מקבלת גם אפס בדיקות (שם שהשתנה)
for only in ('language_packs', 'found_marks'):
    CHECKS.append((f'rust:wordcraft-ui-egui:{only}', rust, ['cargo', 'test', '--release', '--locked', '-p', 'wordcraft-ui-egui', '--lib', '-j', '2', only],
                   lambda r, out: cargo_ok(r, out) and not re.search(r'result: ok\. 0 passed', out), None))
# הממשק העברי של WordCraft (סמלים, כותרת ההדפסה, שורת המצב, חיפוש והחלפה, שדות שערכם ארוך); שאר הבדיקות של החבילה הזאת ארוכות
CHECKS.append(('rust:wordcraft-ui-egui:hebrew', rust,
               ['cargo', 'test', '--release', '--locked', '-p', 'wordcraft-ui-egui', '--lib', '-j', '2', '--', 'symbol_tip_speaks', 'symbol_dialog_names_subsets',
                'print_job_title_speaks', 'command_error_is_translated', 'translated_named_value_reads', 'find_dialog_speak'], cargo_ok, None))


def known_status(id):
    cat = json.loads((ROOT / 'docs/catalog.json').read_text(encoding='utf-8'))
    return next((f['status'] for f in cat['features'] if f['id'] == id), None)


def main():
    verbose = '-v' in sys.argv
    only = [a for a in sys.argv[1:] if not a.startswith('-')]
    LOGS.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, PYTHON=PY, PYTHONIOENCODING='utf-8', PYTHONDONTWRITEBYTECODE='1')
    rows, lacking = [], []  # lacking: דולגה רק כי חסר כאן כלי
    for name, need, cmd, passed, known, *limit in CHECKS:
        if only and not any(o in name for o in only):
            continue
        why = need() if need else None
        if why:
            rows.append(('SKIP', name, why))
            if not getattr(need, 'never', False) and not why.startswith('not Windows'):
                lacking.append(name)
            print(f'SKIP  {name}: {why}', flush=True)
            continue
        cwd = Path(SRC) if name.startswith('rust:') else ROOT
        if '--dry' in sys.argv:
            print(f'RUN   {name}: (cwd {cwd}) ' + ' '.join(map(str, cmd if not callable(cmd) else ['…', name])))
            continue
        cmd = cmd() if callable(cmd) else cmd
        t = time.time()
        r = run(cmd, cwd, env, limit[0] if limit else None)
        out = r.stdout
        log = LOGS / (re.sub(r'[^\w.-]', '_', name) + '.log')
        log.write_text(f'$ {" ".join(map(str, cmd))}\n(cwd {cwd}, exit {r.returncode})\n\n{out}', encoding='utf-8')
        took = f'{time.time() - t:.1f}s'
        ok = passed(r, out)
        more = cargo_count(out) if name.startswith('rust:') else he_count(out) if name == 'he-coverage' else ''
        lines = out.strip().splitlines()
        fails = [l for l in lines if l.startswith('FAIL ') or 'panicked' in l][:3]
        if any(l.startswith('Traceback') for l in lines):
            fails.append('crashed: ' + lines[-1])  # שורת השגיאה היא האחרונה
        # פער ידוע רק אם כל מה שנכשל הוא השורה הצפויה
        hit = {id for l in fails for id, line in known or [] if l.startswith(line)}
        expected = known and fails and all(any(l.startswith(line) for _, line in known) for l in fails)
        if known and not ok and expected:
            state = 'KNOWN'
            note = '; '.join(f'known gap {id} ({known_status(id)})' for id in sorted(hit)) + ': ' + ' | '.join(l[len('FAIL '):] for l in fails)
        elif known and ok:
            state = 'ok'
            # פער שכבר סומן "יש" בקטלוג תוקן ב־roshem.patch; עם WordCraft הרשמי הוא עדיין יופיע כ־KNOWN
            open_ids = [id for id, _ in known if known_status(id) != 'יש']
            note = 'passes now: update ' + ', '.join(open_ids) + ' in docs/catalog.json' if open_ids else more
        else:
            state = 'ok' if ok else 'FAIL'
            note = more if ok else (more + ' ' if more else '') + ('; '.join(fails) or f'exit {r.returncode}, see {log.relative_to(ROOT)}')
        rows.append((state, name, note))
        print(f'{state:<5} {name} ({took}){": " + note if note else ""}', flush=True)
        # מי שנתקעה: כל הפלט, כי שורת הזמן לבדה לא אומרת איפה
        if verbose or (state == 'FAIL' and (not fails or 'timed out after' in out)):
            print('      ' + out.strip().replace('\n', '\n      ')[-3000:])
    if hasattr(made_docs, 'dir'):
        shutil.rmtree(made_docs.dir, ignore_errors=True)
    count = {s: sum(r[0] == s for r in rows) for s in ('ok', 'FAIL', 'KNOWN', 'SKIP')}
    print('\n' + ', '.join(f'{v} {k}' for k, v in count.items()) + f'  (logs: {LOGS.relative_to(ROOT)})')
    print('FAILED: ' + ', '.join(r[1] for r in rows if r[0] == 'FAIL') if count['FAIL'] else 'nothing failed')
    if '--need' in sys.argv or '--need-here' in sys.argv:
        missing = ([r[1] for r in rows if r[0] == 'SKIP'] if '--need' in sys.argv else lacking) + [o for o in only if not any(o in r[1] for r in rows)]
        if missing:
            print('NOT RUN, and it had to run: ' + ', '.join(missing))
            return 1
    return 1 if count['FAIL'] else 0


if __name__ == '__main__':
    sys.exit(main())
