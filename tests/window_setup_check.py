"""מה שבדיקות החלון צריכות כדי לרוץ על התוכנה שבנינו או התקנו, בלי חלון ובלי Windows: python window_setup_check.py

בדיקות החלון עצמן רצות רק ב־Windows (window-tests.yml). כאן נבדק מה שקובע אם הן בכלל ירוצו, ועל איזו תוכנה,
וסיכום מדידת המהירות (speed.py) על מספרים ידועים."""
import contextlib
import io
import os
import re
import struct
import sys
import tempfile
import types
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'tests'), str(ROOT / 'bridge')]
try:
    import windows  # noqa: F401
except (AttributeError, OSError):
    sys.modules['windows'] = types.ModuleType('windows')  # רק ב־Windows יש חלונות
import check as tool

bad = []


def check(ok, text):
    print(('ok    ' if ok else 'FAIL  ') + text, flush=True)
    if not ok:
        bad.append(text)


def make(root, *names):
    for name in names:
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_bytes(b'')
    return root


OURS, OFFICIAL = 'app-hebrew/wordcraft.exe', 'app/wordcraft-x/wordcraft.exe'
kept = tool.ROOT, tool.WIN, dict(os.environ)
os.environ.pop('ROSHEM_APP', None)
os.environ['CHECK_WINDOW'] = '1'
tool.WIN = True
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    # התוכנה שבנינו היא מה שהמשתמש מקבל, ולכן עליה בדיקות החלון צריכות לרוץ
    tool.ROOT = make(tmp / 'ours', OURS)
    os.environ['ROSHEM_APP'] = str(tool.ROOT)
    check(tool.window() is None, f'the window tests run on our own build ({tool.window()})')
    # תוכנה מותקנת במקום אחר; הבדיקות נשארות בעותק של המאגר
    tool.ROOT = make(tmp / 'empty', 'README.md')
    os.environ['ROSHEM_APP'] = str(make(tmp / 'installed', OURS, 'installed.txt'))
    check(tool.window() is None, f'and on an installed copy named by ROSHEM_APP ({tool.window()})')
    os.environ['ROSHEM_APP'] = str(tmp / 'empty')
    check(bool(tool.window()), 'without a program they are skipped with a reason')
    try:
        import program
    except ImportError:
        program = None
    check(program is not None, 'tests/program.py finds the program')
    if program:
        both = make(tmp / 'both', OURS, OFFICIAL)
        check(program.exe(both) == both / OURS, 'with both builds, the one the bridge starts (ours)')
        check(program.exe(make(tmp / 'official', OFFICIAL)) == tmp / 'official' / OFFICIAL, 'with the official build alone, that one')
        # צילום בלי ספריות: פיקסלים של Windows (BGRX) חוזרים כ־RGB
        program.png(tmp / 'x.png', 2, 1, bytes([1, 2, 3, 0, 4, 5, 6, 0]))
        data = (tmp / 'x.png').read_bytes()
        parts, at = {}, 8
        while at < len(data):
            n = struct.unpack('>I', data[at:at + 4])[0]
            parts[data[at + 4:at + 8]] = data[at + 8:at + 8 + n]
            crc = struct.unpack('>I', data[at + 8 + n:at + 12 + n])[0]
            check(crc == zlib.crc32(data[at + 4:at + 8 + n]), f'screenshot: a sound {data[at + 4:at + 8].decode()} part')
            at += 12 + n
        check(data[:8] == b'\x89PNG\r\n\x1a\n' and struct.unpack('>II', parts[b'IHDR'][:8]) == (2, 1)
              and zlib.decompress(parts[b'IDAT']) == bytes([0, 3, 2, 1, 6, 5, 4]), 'screenshot: a PNG with the right size and colours')
tool.ROOT, tool.WIN = kept[:2]
os.environ.clear()
os.environ.update(kept[2])


def outcome(*args, **checks):
    """main של check.py על בדיקות מדומות: (קוד היציאה, הפלט)."""
    was, argv, out = tool.CHECKS, sys.argv, io.StringIO()
    tool.CHECKS, sys.argv = [(n, *c) for n, c in checks.items()], ['check.py', *args]
    try:
        with contextlib.redirect_stdout(out):
            return tool.main(), out.getvalue()
    finally:
        tool.CHECKS, sys.argv = was, argv


# ב־GitHub בדיקה שדולגה היא כישלון: אחרת עבודה שלא בדקה כלום הייתה ירוקה
skipped = (tool.never('no window here'), [], tool.exit_code, None)
check(outcome(a=skipped)[0] == 0, 'a skipped test does not fail an ordinary run')
check(outcome('--need', a=skipped)[0] == 1, 'with --need, it does')
check(outcome('--need', 'no-such-test', a=skipped)[0] == 1, 'with --need, so does a name that matches nothing')
# ב־GitHub בלי חלון (checks.yml): מה ששייך לחלון או נעשה ביד מותר לדלג, וכל דילוג אחר הוא כישלון
missing = (lambda: 'CHROME not set', [], tool.exit_code, None)
elsewhere = (lambda: 'not Windows (opens a window)', [], tool.exit_code, None)
check(outcome('--need-here', a=missing)[0] == 1, 'with --need-here, a test that only lacks a tool fails the run')
check(outcome('--need-here', a=skipped, b=elsewhere)[0] == 0, 'but one that needs Windows, or has no verdict, does not')
# חלון תקוע לא תופס את כל העבודה
slow = (None, [sys.executable, '-c', 'import time; print("begun", flush=True); time.sleep(60)'], tool.exit_code, None, 1)
code, text = outcome(a=slow)
check(code == 1 and 'timed out' in text, 'a test over its time limit is stopped and fails')
# מה שכבר אמרה לא אובד גם כשתהליך שפתחה נשאר ומחזיק את הפלט (WebView2)
held = 'import subprocess, sys, time; print("begun", flush=True); subprocess.Popen([sys.executable, "-c", "import time; time.sleep(20)"]); time.sleep(60)'
check('begun' in outcome(a=(None, [sys.executable, '-c', held], tool.exit_code, None, 2))[1], 'and what it already said is kept')

# קובצי העבודה: המתקין לא מחכה לבדיקות החלון, והן רצות על המתקין שנבנה
flows = {n: p.read_text(encoding='utf-8') if (p := ROOT / f'.github/workflows/{n}.yml').is_file() else '' for n in ('windows-installer', 'window-tests', 'checks')}
jobs = dict(re.findall(r'^  ([\w-]+):\n((?:(?:    .*)?\n)+)', flows['windows-installer'].split('\njobs:\n')[-1], re.M))
check('needs: installer' in jobs.get('window-tests', ''), 'the window tests take the installer that was just built')
check('needs:' not in jobs.get('installer', 'needs:'), 'the installer waits for nothing')
# עבודה שנקראת מאחרת לא מקבלת יותר הרשאות ממנה: בלי זה GitHub לא מתחיל אף אחת מהן
check('actions: read' in flows['window-tests'] and 'actions: read' in jobs.get('window-tests', ''), 'and may read the installers of earlier runs')
# דחיפה שמשנה רק בדיקות: המתקין האחרון שנבנה מ־next, גם אם הוא לא פורסם
try:
    import newest_installer
except ImportError:
    newest_installer = None
check(newest_installer is not None and 'tests/newest_installer.py' in flows['window-tests'], 'a push of tests alone asks for the newest installer of next')
if newest_installer:
    def built(run, day, branch='next', expired=False, repo=1):
        return {'expired': expired, 'created_at': f'2026-12-{day}T00:00:00Z',
                'workflow_run': {'id': run, 'head_branch': branch, 'head_sha': f'sha{run}', 'repository_id': 1, 'head_repository_id': repo}}
    of_next = [built(1, 10), built(2, 12), built(3, 11)]
    others = [built(4, 20, branch='fix/x'), built(5, 21, expired=True), built(6, 22, repo=2)]
    check(newest_installer.newest(others + of_next) == (2, 'sha2'), 'the newest of next: not of another branch, an expired one, or a fork')
    check(newest_installer.newest(others) is None, 'and none when next has none')

# כל check.py ב־GitHub, על wordcraft-cli שנבנה שם
checks = flows['checks']
ran = re.findall(r'tools/check\.py(.*)', checks.split('\njobs:\n')[-1])
check(len(ran) == 1 and '--need-here' in ran[0] and not re.search(r'\s[^-\s|>&]', ran[0].split('|')[0]), 'the whole of check.py runs there, and a test that lacks a tool is a failure')
check(all(f'{v}=' in checks for v in ('WORDCRAFT_CLI', 'WORDCRAFT_SRC', 'CRAFT_I18N_DIR', 'CHROME')) and 'cargo build' in checks,
      'with a wordcraft-cli built there, its source, the language data and Chrome')
check('head.repo.full_name == github.repository' in checks, 'and never on the code of a fork')
# check.py מחפש לפי חלק מהשם: בדיקה אחרת שנתפסת בטעות ומדולגת שם הייתה מפילה את כולן
asked = re.search(r'check\.py .*--need (.+)', flows['window-tests']).group(1).split()
caught = {name: [c[0] for c in tool.CHECKS if name in c[0]] for name in asked}
wrong = {name: found for name, found in caught.items() if len(found) != 1}
check(not wrong, f'each name asked for there is one test {wrong or ""}')
check(all(t in flows['window-tests'] for t in ('pane.cjs', 'inside_check.py', 'focus_check.cjs', '--need', 'upload-artifact')),
      'all three window tests run there, none may be skipped, and the screenshots are kept')

# הרישיונות של הספריות והגופנים, ומקור הגופן ברישיון GPL, מגיעים למשתמש. כל קובץ רשום במתקין בשמו: כשהוא חסר, Inno Setup נכשל
VENDOR = ROOT / 'office-0.13/engine/source/vendor'
FONT = 'fonts-src/taamey-frank-clm'
texts = sorted(f.relative_to(VENDOR).as_posix() for f in VENDOR.rglob('*')
               if f.is_file() and (f.suffix in ('.txt', '.md', '.sfd') or f.parent != VENDOR))
check({'NOTICES.md', 'GPL-2.0.txt', *(f'{FONT}/{n}' for n in ('LICENSE', 'TaameyFrankCLM-Medium.sfd', 'TaameyFrankCLM-Bold.sfd'))} <= set(texts),
      'the licenses and the source of the GPL font are in the package')
packed = {}
for source, folder, flags in re.findall(r'^Source: "([^"]+)"; DestDir: "\{app\}\\(licenses[^"]*)"; Flags: (.+)$',
                                        (ROOT / 'installer/roshem.iss').read_text(encoding='utf-8-sig'), re.M):
    file = ROOT / 'installer' / source.replace('\\', '/')
    check('*' not in source and 'skipifsourcedoesntexist' not in flags and file.is_file(), f'the installer build fails without {file.name}')
    packed[f"{folder}/{file.name}".replace('\\', '/')] = file.resolve()
check(packed == {f'licenses/{t}': (VENDOR / t).resolve() for t in texts}, 'the installer takes every one of them, in the same places')
installed = Path(os.environ.get('ROSHEM_APP') or ROOT)
if (installed / 'installed.txt').is_file():
    # סופי השורות תלויים ב־git של המחשב שבנה
    lost = [t for t in texts if not (f := installed / 'licenses' / t).is_file()
            or f.read_bytes().replace(b'\r\n', b'\n') != (VENDOR / t).read_bytes().replace(b'\r\n', b'\n')]
    check(not lost, f'and the installed program has them {lost or ""}')

# השם הוא רושםקראפט, ועדכון של גרסה בשם הקודם לא משאיר את קיצורי הדרך שלה. העדכון עצמו נבדק ב־update_check.py
iss = (ROOT / 'installer/roshem.iss').read_text(encoding='utf-8-sig')
defined = dict(re.findall(r'^#define (\w+) "([^"]*)"', iss, re.M))
part = {n: body for n, body in re.findall(r'^\[(\w+)\]\n(.*?)(?=^\[|\Z)', iss, re.M | re.S)}
check(defined.get('AppName') == 'רושםקראפט', 'the installer has the name of the program')
check('UsePreviousGroup=no' in part['Setup'], 'an update does not keep the start menu folder of the earlier name')
deleted = set(re.findall(r'^Type: files; Name: "([^"]+)"', part.get('InstallDelete', ''), re.M))
of_old = {n.replace('{group}', r'{autoprograms}\{#OldName}').replace('{#AppName}', '{#OldName}') + '.lnk' for n in re.findall(r'^Name: "([^"]+)"', part['Icons'], re.M)}
check(deleted == of_old and defined.get('OldName') == 'רושם בוורדקראפט', f'and it deletes exactly the shortcuts of that name {deleted ^ of_old or ""}')
check('AppId={{6B3E2E57-6C64-4F1B-9B0D-52A1C3D0F7A1}' in iss and r'DefaultDirName={autopf}\Roshem-WordCraft' in iss, 'it is the same program in the same folder, so installing it is an update')
check('tests/update_check.py' in flows['window-tests'], 'and a real update is tried on GitHub')

# הסיכום של מדידת המהירות: רק הבדל עקבי שגדול מהרעש נקרא הבדל
try:
    import speed
except ImportError:
    speed = None
check(speed is not None, 'tests/speed.py summarises a comparison')
if speed:
    base = [100, 104, 98, 101, 99, 103]
    same = [101, 99, 102, 100, 98, 104]
    check(speed.verdict(base, same, same) == 'none', 'equal numbers: no difference')
    check(speed.verdict(base, [x * 1.3 for x in base], same) == 'slower', '30% more in every round: slower')
    check(speed.verdict(base, [x * .7 for x in base], same) == 'faster', '30% less in every round: faster')
    check(speed.verdict(base, [*same[:5], 900], same) == 'none', 'one slow round alone is noise')
    check(speed.verdict(base, [x * 1.3 for x in base], [x * 1.4 for x in base]) == 'none', 'no more than the noise between two equal versions: no difference')
    check(speed.verdict(base[:2], [200, 200], same[:2]) == 'few', 'too few rounds decide nothing')

print('all good' if not bad else f'{len(bad)} failed')
sys.exit(1 if bad else 0)
