"""החלונית של WordCraft: python build-pane.py ← pane/

pane/pane/ – חלונית העימוד של רושם אופיס, מהעותק שב־office-0.13 (src/pane, src/shared, src/features/*/pane), עם המנוע של התגית שלו.
pane/      – הדף שסביבה (shell-src), והכלים של רושם אופיס (src/shared, src/features/*/window) – בתיקייה אחת.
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
for f in [office / 'panels.css', *(here / 'shell-src').iterdir()]:
    shutil.copy2(f, out)
# תמונות בכותרות העמוד: קובץ שלנו שרץ בתוך החלונית, אחרי שהיא נטענה. נוסף לדף הבנוי, כדי שהעותק ב־office-0.13 יישאר כמו שהוא
(out / 'pane-heads.js').rename(out / 'pane/pane-heads.js')
page, last = out / 'pane/index.html', '<script type="module" src="pane/pane.js"></script>'
html = page.read_text(encoding='utf-8')
assert html.count(last) == 1, 'the pane page has changed: where does pane-heads.js go?'
page.write_text(html.replace(last, last + '\n<script type="module" src="pane-heads.js"></script>'), encoding='utf-8', newline='')
print('engine', tag)
