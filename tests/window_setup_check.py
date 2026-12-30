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
# חלון תקוע לא תופס את כל העבודה
slow = (None, [sys.executable, '-c', 'import time; print("begun", flush=True); time.sleep(60)'], tool.exit_code, None, 1)
code, text = outcome(a=slow)
check(code == 1 and 'timed out' in text, 'a test over its time limit is stopped and fails')
# מה שכבר אמרה לא אובד גם כשתהליך שפתחה נשאר ומחזיק את הפלט (WebView2)
held = 'import subprocess, sys, time; print("begun", flush=True); subprocess.Popen([sys.executable, "-c", "import time; time.sleep(20)"]); time.sleep(60)'
check('begun' in outcome(a=(None, [sys.executable, '-c', held], tool.exit_code, None, 2))[1], 'and what it already said is kept')

# שני קובצי העבודה: המתקין לא מחכה לבדיקות החלון, והן רצות על המתקין שנבנה
flows = {n: p.read_text(encoding='utf-8') if (p := ROOT / f'.github/workflows/{n}.yml').is_file() else '' for n in ('windows-installer', 'window-tests')}
jobs = dict(re.findall(r'^  ([\w-]+):\n((?:(?:    .*)?\n)+)', flows['windows-installer'].split('\njobs:\n')[-1], re.M))
check('needs: installer' in jobs.get('window-tests', ''), 'the window tests take the installer that was just built')
check('needs:' not in jobs.get('installer', 'needs:'), 'the installer waits for nothing')
# check.py מחפש לפי חלק מהשם: בדיקה אחרת שנתפסת בטעות ומדולגת שם הייתה מפילה את כולן
asked = re.search(r'check\.py .*--need (.+)', flows['window-tests']).group(1).split()
caught = {name: [c[0] for c in tool.CHECKS if name in c[0]] for name in asked}
wrong = {name: found for name, found in caught.items() if len(found) != 1}
check(not wrong, f'each name asked for there is one test {wrong or ""}')
check(all(t in flows['window-tests'] for t in ('pane.cjs', 'inside_check.py', 'focus_check.cjs', '--need', 'upload-artifact')),
      'all three window tests run there, none may be skipped, and the screenshots are kept')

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
