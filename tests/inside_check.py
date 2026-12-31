"""העימוד בתוך החלון של WordCraft: פתיחה, לשונית "רושם", מערכת חדשה, תפריט מעל החלונית, שינוי גודל, מזעור, סגירה וזכירה.
צילומים ב־out/in-*.png"""
import ctypes, json, os, shutil, subprocess, sys, tempfile, time
from ctypes import wintypes
from pathlib import Path
here = Path(__file__).resolve().parent; root = here.parent
sys.path.insert(0, str(here))
import program
sys.path.insert(0, str(program.root() / 'bridge'))
import windows
from channel import Channel, CommandError, execute
u = ctypes.windll.user32
H = lambda h: wintypes.HWND(h)
for f in (u.FindWindowExW, u.GetFocus): f.restype = ctypes.c_void_p
bad = []
def check(what, ok, more=''):
    print('ok  ' if ok else 'BAD ', what, more, flush=True)
    if not ok: bad.append(what)
def shot(h, name): program.shot(here / f'out/in-{name}.png', h)
def page(main):
    """חלון הדף, אם הוא מוצג: (מקום ביחס לחלון, רוחב, גובה)"""
    h = u.FindWindowExW(H(main), None, 'WRY_WEBVIEW', None)
    if not h: return None, None
    r, p = wintypes.RECT(), wintypes.POINT(0, 0)
    u.GetWindowRect(H(h), ctypes.byref(r)); u.ClientToScreen(H(main), ctypes.byref(p))
    return bool(u.IsWindowVisible(H(h))), (r.left - p.x, r.top - p.y, r.right - r.left, r.bottom - r.top)
def until(f, seconds=8):
    end = time.time() + seconds
    while time.time() < end:
        if f(): return True
        time.sleep(.1)
    return False
def start(doc):
    t = time.time(); b = subprocess.Popen(program.bridge(doc, '--info'), stdout=subprocess.PIPE, text=True)
    info = json.loads(b.stdout.readline()); c = Channel(info['port'], info['token'])
    ps = subprocess.run(['powershell', '-NoProfile', '-c', f'(Get-CimInstance Win32_Process -Filter "ParentProcessId={b.pid}" | ? Name -eq wordcraft.exe).ProcessId'], capture_output=True, text=True).stdout.split()
    until(lambda: windows.main_window(int(ps[0])), 15); main = windows.main_window(int(ps[0])); print('open after', round(time.time() - t, 1), 's', flush=True)
    return b, c, int(ps[0]), main
def ui(c, name, /, **p):
    r = c.many([('engine.execute', {'command': name, 'params': p})], quiet=True)[0]
    if isinstance(r, CommandError): check(name, False, str(r)[:200])
    return r
def why(c):
    """מה פתוח מעל החלונית, ומה כתוב ביומנים: ב־GitHub אין מי שיסתכל בחלון."""
    seen = c.many([('ui.inspect', {})], quiet=True)[0]
    if isinstance(seen, CommandError): return print('  [state]', seen)
    print('  [state]', json.dumps({k: seen.get(k) for k in ('dialogs', 'status', 'window', 'focused', 'title', 'documents')} | {'pane': seen.get('ui', {}).get('roshemPane'), 'backstage': seen.get('ui', {}).get('backstage')}, ensure_ascii=False)[:1500])
    data = Path(os.environ.get('ROSHEM_DATA') or program.root())
    for log in sorted(data.glob('profile*/logs/*'), key=lambda p: p.stat().st_mtime)[-1:]:
        print('  [log]', log.name, *[l[:300] for l in log.read_text(encoding='utf-8', errors='replace').splitlines()[-15:]], sep='\n    ')
    r = subprocess.run(['powershell', '-NoProfile', '-c', "(Get-CimInstance Win32_Process -Filter \"Name='msedgewebview2.exe'\" | Measure-Object).Count"], capture_output=True, text=True)
    print('  [WebView2 processes]', r.stdout.strip(), flush=True)
tmp = Path(tempfile.mkdtemp()); doc = tmp / 'try.docx'; shutil.copy2(root / 'samples/דוגמה.docx', doc); pid = b = None
try:
    b, c, pid, main = start(doc); windows.place(main, 40, 30, 1340, 860)
    ui(c, 'ui.roshemPane', value=True); check('the page is inside the window', until(lambda: page(main)[0], 20), str(page(main))); time.sleep(5)
    if not page(main)[0]: why(c); shot(main, '0-no-page')
    ui(c, 'ui.tab', tab='Roshem'); time.sleep(1); shot(main, '1-tab')
    at = {'story': 'body', 'path': [1], 'off': 3}; ui(c, 'select.range', anchor=at, focus=at)
    t = time.perf_counter(); ui(c, 'ui.roshem', action='system', name='הגהות'); print('new system', round((time.perf_counter() - t) * 1000), 'ms')
    ui(c, 'text.insert', text='הערת ניסיון '); time.sleep(2); shot(main, '2-system')
    for k in range(3):
        t = time.perf_counter(); ui(c, 'ui.roshem', action='note'); print('note', round((time.perf_counter() - t) * 1000), 'ms')
    ui(c, 'edit.undo')
    size = page(main)[1]; windows.place(main, 40, 30, 1100, 700); check('follows a new window size', until(lambda: page(main)[1] != size), str(page(main)[1])); time.sleep(1); shot(main, '3-resized')
    # בחלון צר הקבוצה מתקפלת לכפתור אחד
    for label in ('מערכת\nחדשה', 'מערכת חדשה', 'מערכות\nהערות', 'מערכות הערות'):
        r = c.many([('ui.click', {'label': label})], quiet=True)[0]
        if not isinstance(r, CommandError): break
    check('the menu button is clicked', not isinstance(r, CommandError), str(r)[:200]); time.sleep(1); shot(main, '4-menu'); print('menu open, page shown:', page(main)[0]); c.many([('ui.key', {'key': 'Escape'})], quiet=True)
    ui(c, 'ui.dialog', name='roshemSystem'); time.sleep(1); shot(main, '5-dialog'); print('dialog open, page shown:', page(main)[0]); ui(c, 'ui.closeDialog')
    ui(c, 'ui.backstage', value=True); check('hidden under File', until(lambda: not page(main)[0])); shot(main, '6-file'); ui(c, 'ui.backstage', value=False)
    check('back after File', until(lambda: page(main)[0]))
    u.ShowWindow(H(main), 6); time.sleep(1); u.ShowWindow(H(main), 9); check('back after minimising', until(lambda: page(main)[0])); time.sleep(1); shot(main, '7-restored')
    ui(c, 'ui.roshemPane', value=False); check('closes', until(lambda: not page(main)[0])); shot(main, '8-closed')
    t = time.perf_counter(); c.many([('ui.inspect', {})]); print('answers in', round((time.perf_counter() - t) * 1000), 'ms'); check('not hung', not u.IsHungAppWindow(H(main)))
    c.many([('app.quit', {'force': True})], quiet=True); b.wait(15); pid = None
    b, c, pid, main = start(doc); time.sleep(3); check('stays closed next time', not page(main)[0]); ui(c, 'ui.roshemPane'); check('opens again', until(lambda: page(main)[0], 20))
    c.many([('app.quit', {'force': True})], quiet=True); b.wait(15); pid = None
    # הפעלה ראשונה, בלי הגדרות ובלי פרופיל של הדפדפן: לפעמים החלונית לא עלתה בה בכלל
    data, up = os.environ.get('ROSHEM_DATA'), []
    for k in range(6):
        os.environ['ROSHEM_DATA'] = str(tmp / f'first{k}'); Path(os.environ['ROSHEM_DATA']).mkdir()
        b, c, pid, main = start(doc); ui(c, 'ui.roshemPane', value=True); up.append(until(lambda: page(main)[0], 20))
        if not up[-1]: why(c); shot(main, f'first-{k}')
        c.many([('app.quit', {'force': True})], quiet=True); b.wait(15); pid = None
    os.environ.pop('ROSHEM_DATA') if data is None else os.environ.update(ROSHEM_DATA=data)
    check('the page is there in every first start', all(up), str(up))
    # מסמך של "רושם" נפתח כמסמך חדש, בלי קובץ
    text = lambda t: {'type': 'text', 'text': t}
    made = tmp / 'חיבור.ktav'; made.write_text(json.dumps({'format': 'ktav-yad', 'version': 1, 'meta': {'title': 'חיבור לבדיקה'}, 'doc': {'type': 'doc', 'content': [
        {'type': 'paragraph', 'content': [text('שלחן ספר בית '), {'type': 'note', 'attrs': {'sys': 's1'}, 'content': [text('דרך מים עיר')]}, text(' חלון גשר')]}]}}), encoding='utf-8'); was = made.read_bytes()
    b, c, pid, main = start(made)
    def found():
        r = c.many([('engine.execute', {'command': 'edit.advancedFind', 'params': {'text': 'שלחן ספר בית', 'highlight': False}})], quiet=True)[0]
        return not isinstance(r, CommandError) and r.get('count') == 1
    check('a document of Roshem opens', until(found, 40)); docs = c.many([('ui.inspect', {})])[0].get('documents', [])
    check('as one new document without a file', len(docs) == 1 and not docs[0].get('path'), str(docs)[:200]); check('and its own file is as it was', made.read_bytes() == was); time.sleep(4); shot(main, '9-ktav')
    c.many([('app.quit', {'force': True})], quiet=True); b.wait(15); pid = None
finally:
    if pid: subprocess.run(['taskkill', '/T', '/F', '/PID', str(pid)], capture_output=True)
    if b: b.kill()
    shutil.rmtree(tmp, ignore_errors=True)
print('failed:', bad or 'none')
