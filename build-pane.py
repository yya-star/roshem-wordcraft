"""החלונית של WordCraft: python build-pane.py ← pane/

pane/pane/ – חלונית העימוד של רושם אופיס, מהעותק הקבוע שב־office-0.11.1, עם המנוע של התגית שלו.
pane/      – הדף שסביבה (shell-src), והכלים של רושם אופיס.
"""
import shutil
import subprocess
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
office, out = here / 'office-0.11.1', here / 'pane'
tag = (office / 'ENGINE.txt').read_text(encoding='utf-8').strip()
assert (office / 'engine/TAG').read_text(encoding='utf-8').strip() == tag, 'the engine is not the one ENGINE.txt names'
if out.exists():
    shutil.rmtree(out)
out.mkdir()
subprocess.run([sys.executable, str(office / 'pane/build.py'), str(office / 'engine/source'), str(out / 'pane')], check=True)
for f in [*(office / 'ui').iterdir(), *(here / 'shell-src').iterdir()]:
    shutil.copy2(f, out)
print('engine', tag)
