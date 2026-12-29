# SPDX-License-Identifier: AGPL-3.0-only
"""Assemble the pagination pane: Roshem's layout engine (as is, from code/source) and the files next to this script.

    python build.py <code/source> <out>
"""
import json
import posixpath
import re
import shutil
import sys
from pathlib import Path

here, code, out = Path(__file__).resolve().parent, Path(sys.argv[1]), Path(sys.argv[2])
src = here.parent
# הקבצים שלנו נשמרים באותו מבנה תיקיות כמו במקור, ולכן הייבוא ביניהם עובד בלי שינוי
OWN = [f for d in (here, src / 'shared', *sorted(src.glob('features/*/pane'))) for f in sorted(d.iterdir()) if f.is_file()]
ENTRIES = ['layout/choose.js', 'ui/pages/linepages.js']
STYLES = ['01-base', '03-editor', '04-pages', '05-pagewrite', '44-lines-engine']
# כללים של עמודים מעומדים יש גם בקובצי עיצוב של הממשק. משם נלקחים רק הם
PAGE_RULE = re.compile(r'\.(flow-|adaptive-page|lane-|word-object|wo-)')
found, packages = {}, {}


def page_rules(css):
    css = re.sub(r'/\*.*?\*/', '', css, flags=re.S)
    out, start, depth = [], 0, 0
    for m in re.finditer(r'[{}]', css):
        depth += 1 if m[0] == '{' else -1
        if not depth:
            rule = css[start:m.end()].strip()
            start = m.end()
            if not rule.startswith('@') and PAGE_RULE.search(rule.split('{')[0]):
                out.append(rule + '\n')
    return ''.join(out)


def collect(text):
    for m in re.finditer(r"import\s*\{([^}]+)\}\s*from\s*'(prosemirror-[\w-]+|fflate)'", text):
        packages.setdefault(m[2], set()).update(x.strip().split(' as ')[0] for x in m[1].split(',') if x.strip())


def visit(name):
    if name in found:
        return
    text = found[name] = (code / 'src' / name).read_text(encoding='utf-8')
    for m in re.finditer(r"""(?:\bfrom\s+|\bimport\s*\(\s*|\bimport\s+)['"]([^'"]+)['"]""", text):
        if m[1].startswith('.'):
            path = posixpath.normpath(posixpath.join(posixpath.dirname(name), m[1]))
            if (code / 'src' / path).exists():
                visit(path)
    collect(text)


for e in ENTRIES:
    visit(e)
for f in OWN:
    if f.suffix != '.js':
        continue
    text = f.read_text(encoding='utf-8')
    # גם קובץ שנטען רק כשצריך (import בתוך הקוד) נמצא ב־OWN, ומה שהוא מייבא נאסף מכאן
    for m in re.finditer(r"from 'roshem/([^']+)'", text):
        visit(m[1])
    collect(text)

if out.exists():
    shutil.rmtree(out)
for name, text in found.items():
    p = out / 'roshem' / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding='utf-8', newline='')
(out / 'lib').mkdir()
shutil.copy2(code / 'vendor/runtime.js', out / 'lib')
imports = {}
for name, keys in packages.items():
    (out / 'lib' / f'{name}.js').write_text(f'export const {{ {", ".join(sorted(keys))} }} = window.KYDependencies\n', encoding='utf-8')
    imports[name] = f'./lib/{name}.js'
# מיקום של חלוניות צפות: מיובא בדרך אגב ולא נקרא בעימוד
(out / 'lib/floating-ui.js').write_text('export const computePosition = null, autoUpdate = null, flip = null, shift = null, offset = null, size = null, limitShift = null, hide = null\n', encoding='utf-8')
imports['floating-ui'] = './lib/floating-ui.js'
shutil.copy2(code / 'vendor/fonts.css', out)
css = ''
for f in sorted((code / 'src/styles').glob('*.css')):
    text = f.read_text(encoding='utf-8')
    css += text if f.stem in STYLES else page_rules(text)
(out / 'book.css').write_text(css, encoding='utf-8')
imports['roshem/'] = './roshem/'
for f in OWN:
    if f.suffix == '.css':
        shutil.copy2(f, out)
    if f.suffix != '.js':
        continue
    to = out / f.relative_to(src)
    to.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(f, to)
for page in OWN:
    if page.suffix != '.html':
        continue
    (out / page.name).write_text(page.read_text(encoding='utf-8').replace('{{IMPORTS}}', json.dumps({'imports': imports})), encoding='utf-8')
print(len(found), 'modules', sum(f.stat().st_size for f in out.rglob('*') if f.is_file()) // 1024, 'KB')
