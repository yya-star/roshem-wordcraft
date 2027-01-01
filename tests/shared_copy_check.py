"""העותק הנעול של הספרייה המשותפת, ומה שעוצר את build-pane.py: python tests/shared_copy_check.py

רץ על עותק זמני של מה שהבנייה צריכה. בכל פעם שינוי אחד, והבנייה צריכה להיכשל ולומר על איזה קובץ.
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
bad = 0


def ok(name, good, more=''):
    global bad
    print(('ok   ' if good else 'FAIL ') + name + ('' if good else ': ' + more[-400:]))
    bad += not good


with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp) / 'repo'
    for d in ('office-0.13', 'shell-src', 'shared', 'tests/shared'):
        shutil.copytree(ROOT / d, root / d)
    for f in ('build-pane.py', 'take-shared.py'):
        shutil.copy2(ROOT / f, root)

    def build():
        r = subprocess.run([sys.executable, str(root / 'build-pane.py')], capture_output=True, text=True, encoding='utf-8', errors='replace')
        return r.returncode == 0, r.stdout + r.stderr

    def caught(name, file, data, *words):
        f = root / file
        was = f.read_bytes() if f.exists() else None
        f.unlink() if data is None else f.write_bytes(data)
        good, out = build()
        f.unlink(missing_ok=True) if was is None else f.write_bytes(was)
        ok(name, not good and all(w in out for w in words), out)

    good, out = build()
    ok('the build', good, out)
    ok('the library is in the pane, without its lock', (root / 'pane/lib/gematria.js').is_file() and not (root / 'pane/lib/LOCK.json').exists())
    lib, doc = root / 'shared/gematria.js', root / 'tests/shared/notes-own.docx'
    caught('a changed library', 'shared/gematria.js', lib.read_bytes() + b'\n', 'gematria.js: changed')
    caught('a changed ornament', 'shared/ornaments/draw.js', (root / 'shared/ornaments/draw.js').read_bytes() + b'\n', 'draw.js: changed')
    caught('a changed document', 'tests/shared/notes-own.docx', doc.read_bytes() + b'x', 'notes-own.docx: changed')
    caught('a missing file', 'shared/gematria.js', None, 'gematria.js: missing')
    caught('a file that was added by hand', 'shared/mine.js', '// © רושם\n'.encode(), 'mine.js: not in LOCK.json')
    caught('a new name that is taken twice', 'shell-src/toolbox.js', b'export const x = 1\n', 'toolbox.js')
    caught('a listed name that is not taken twice any more', 'shell-src/sources.js', None, 'sources.js')
    shell = root / 'shell-src/help.js'
    caught('a missing import', 'shell-src/help.js', b"import { no } from './lib/no.js'\n" + shell.read_bytes(), 'help.js', 'no.js')

print('all good' if not bad else f'{bad} failed')
sys.exit(1 if bad else 0)
