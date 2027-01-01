"""החלונית של WordCraft: python build-pane.py ← pane/

pane/pane/ – חלונית העימוד של רושם אופיס, מהעותק שב־office-0.13 (src/pane, src/shared, src/features/*/pane), עם המנוע של התגית שלו.
pane/      – הדף שסביבה (shell-src), והכלים של רושם אופיס (src/shared, src/features/*/window) – בתיקייה אחת.
pane/lib/  – הספרייה המשותפת לשלוש התוכנות, מהעותק הנעול שב־shared (take-shared.py).
"""
import posixpath
import re
import shutil
import subprocess
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
office, out = here / 'office-0.13', here / 'pane'
src = office / 'src'
tag = (office / 'ENGINE.txt').read_text(encoding='utf-8').strip()
assert (office / 'engine/TAG').read_text(encoding='utf-8').strip() == tag, 'the engine is not the one ENGINE.txt names'
# שינוי ביד בעותק הנעול אובד בלקיחה הבאה, ולכן הוא עוצר כאן. התיקון נכנס במאגר של רושם
subprocess.run([sys.executable, str(here / 'take-shared.py'), 'check', str(here / 'shared'), str(here / 'tests/shared')], check=True)
# קובץ של המעטפת שמחליף בכוונה כלי בעל אותו שם. כל שם כפול אחר הוא דריסה בשקט, ועוצר
REPLACED = {'hebrew.js', 'sources.js', 'match.js', 'find.js'}
if out.exists():
    shutil.rmtree(out)
out.mkdir()
subprocess.run([sys.executable, str(src / 'pane/build.py'), str(office / 'engine/source'), str(out / 'pane')], check=True)

# הכלים יושבים ברושם אופיס בתיקיות של היכולות, והמעטפת מייבאת אותם מתיקייה אחת ('./find.js').
# לכן הם מועתקים לצד המעטפת, והייבוא שביניהם מקבל את השם לבד. שם שחוזר פעמיים היה דורס קובץ – עוצרים
tools = [*sorted((src / 'shared').glob('*.js')), *sorted(src.glob('features/*/window/*.js'))]
names = [f.name for f in tools]
assert len(set(names)) == len(names), f'two tools with the same name: {names}'
taken = {f.resolve() for f in tools}


def flat(f):
    def one(m):
        to = posixpath.normpath(posixpath.join(f.parent.relative_to(src).as_posix(), m[2]))
        assert (src / to).resolve() in taken, f'{f.name} imports {m[2]}, which is not taken'
        return m[1] + './' + posixpath.basename(to) + m[3]
    return re.sub(r"""(\bfrom\s+['"])(\.[^'"]+)(['"])""", one, f.read_text(encoding='utf-8'))


for f in tools:
    (out / f.name).write_text(flat(f), encoding='utf-8', newline='')
ours = [office / 'panels.css', *(here / 'shell-src').iterdir()]
twice = {f.name for f in ours if (out / f.name).exists()}
assert twice == REPLACED, f'shell-src and the tools share these names: {sorted(twice)}, and build-pane.py expects {sorted(REPLACED)}'
for f in ours:
    shutil.copy2(f, out)
shutil.copytree(here / 'shared', out / 'lib', ignore=shutil.ignore_patterns('LOCK.json'))
for f in [*out.glob('*.js'), *(out / 'lib').rglob('*.js')]:
    for name in re.findall(r"""^\s*(?:import|export)\b[^'"]*?['"](\.[^'"]+)['"]""", f.read_text(encoding='utf-8'), re.M):
        assert (f.parent / name).is_file(), f'{f.relative_to(out)} imports {name}, which is not there'
# תמונות בכותרות העמוד: קובץ שלנו שרץ בתוך החלונית, אחרי שהיא נטענה. נוסף לדף הבנוי, כדי שהעותק ב־office-0.13 יישאר כמו שהוא
(out / 'pane-heads.js').rename(out / 'pane/pane-heads.js')
page, last = out / 'pane/index.html', '<script type="module" src="pane/pane.js"></script>'
html = page.read_text(encoding='utf-8')
assert html.count(last) == 1, 'the pane page has changed: where does pane-heads.js go?'
page.write_text(html.replace(last, last + '\n<script type="module" src="pane-heads.js"></script>'), encoding='utf-8', newline='')
print('engine', tag)
