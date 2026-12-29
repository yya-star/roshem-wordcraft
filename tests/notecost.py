"""כמה זמן לוקחת כל פקודה ב־WordCraft עצמו, בלי הגשר ובלי העימוד: notecost.py <docx>"""
import os, secrets, shutil, subprocess, sys, tempfile, time
from pathlib import Path
here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent / 'bridge'))
from channel import Channel, execute
app = next((here.parent / 'app').glob('*/wordcraft.exe'))
tmp = Path(tempfile.mkdtemp()); doc = tmp / 'd.docx'; shutil.copy2(sys.argv[1], doc)
token = secrets.token_hex(32)
p = subprocess.Popen([str(app), '--control', '47992', str(doc)], env=dict(os.environ, WORDCRAFT_CONTROL_TOKEN=token, WORDCRAFT_PROFILE_DIR=str(here.parent / 'profile')))
while True:
    try: c = Channel(47992, token); break
    except OSError: time.sleep(.1)
def t(label, *reqs):
    s = time.perf_counter(); r = c.many(list(reqs)); print(f'{label}: {(time.perf_counter() - s) * 1000:.0f} ms', flush=True); return r
try:
    while not c.many([('ui.inspect', {})])[0].get('documents'): time.sleep(.1)
    time.sleep(3)
    ask = [execute('document.selection'), execute('edit.undoHistory'), execute('document.paragraph', story='body', path=[1])]
    for _ in range(3): t('ask', *ask)
    at = {'story': 'body', 'path': [1], 'off': 0}
    t('select', execute('select.range', anchor=at, focus=at))
    for k in range(3): t('type in body', execute('text.insert', text='אבג'))
    t('json copy', execute('file.save', path=str(tmp / 'd.json'), copy=True))
    t('footnote', execute('references.footnote')); t('ask after', *ask)
    t('style', execute('para.style', style='NoteA')); t('rtl', execute('para.rtl'))
    for k in range(4): t('type in note', execute('text.insert', text='אבג')); t('  ask after', *ask)
    t('json copy', execute('file.save', path=str(tmp / 'd.json'), copy=True))
    print('perf', c.many([('ui.inspect', {})])[0].get('perf'))
finally:
    p.kill(); p.wait(); shutil.rmtree(tmp, ignore_errors=True)
