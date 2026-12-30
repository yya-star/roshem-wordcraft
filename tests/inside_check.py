"""העימוד בתוך החלון של WordCraft: פתיחה, לשונית "רושם", מערכת חדשה, תפריט מעל החלונית, שינוי גודל, מזעור, סגירה וזכירה.
צילומים ב־out/in-*.png"""
import ctypes, json, shutil, subprocess, sys, tempfile, time
from ctypes import wintypes
from pathlib import Path
here = Path(__file__).resolve().parent; root = here.parent
sys.path.insert(0, str(root / 'bridge'))
import windows
from channel import Channel, CommandError, execute
from PIL import Image
u, g = ctypes.windll.user32, ctypes.windll.gdi32
H = lambda h: wintypes.HWND(h)
for f in (u.GetDC, g.CreateCompatibleDC, g.CreateCompatibleBitmap, g.SelectObject, u.FindWindowExW, u.GetFocus): f.restype = ctypes.c_void_p
bad = []
def check(what, ok, more=''):
    print('ok  ' if ok else 'BAD ', what, more, flush=True)
    if not ok: bad.append(what)
def shot(h, name):
    r = wintypes.RECT(); u.GetWindowRect(H(h), ctypes.byref(r)); w, t = r.right - r.left, r.bottom - r.top
    dc = ctypes.c_void_p(u.GetDC(None)); mem = ctypes.c_void_p(g.CreateCompatibleDC(dc)); bmp = ctypes.c_void_p(g.CreateCompatibleBitmap(dc, w, t))
    g.SelectObject(mem, bmp); u.PrintWindow(H(h), mem, 2)
    head = (ctypes.c_uint32 * 10)(40, w, 2**32 - t, 1 | 32 << 16); buf = ctypes.create_string_buffer(w * t * 4)
    g.GetDIBits(mem, bmp, 0, t, buf, head, 0); g.DeleteObject(bmp); g.DeleteDC(mem); u.ReleaseDC(None, dc)
    Image.frombuffer('RGB', (w, t), buf, 'raw', 'BGRX', 0, 1).save(here / f'out/in-{name}.png')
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
    t = time.time(); b = subprocess.Popen([sys.executable, '-X', 'utf8', str(root / 'bridge/main.py'), str(doc), '--info'], stdout=subprocess.PIPE, text=True)
    info = json.loads(b.stdout.readline()); c = Channel(info['port'], info['token'])
    ps = subprocess.run(['powershell', '-NoProfile', '-c', f'(Get-CimInstance Win32_Process -Filter "ParentProcessId={b.pid}" | ? Name -eq wordcraft.exe).ProcessId'], capture_output=True, text=True).stdout.split()
    until(lambda: windows.main_window(int(ps[0])), 15); main = windows.main_window(int(ps[0])); print('open after', round(time.time() - t, 1), 's', flush=True)
    return b, c, int(ps[0]), main
def ui(c, name, /, **p):
    r = c.many([('engine.execute', {'command': name, 'params': p})], quiet=True)[0]
    if isinstance(r, CommandError): check(name, False, str(r)[:200])
    return r
tmp = Path(tempfile.mkdtemp()); doc = tmp / 'try.docx'; shutil.copy2(root / 'samples/דוגמה.docx', doc); pid = None
try:
    b, c, pid, main = start(doc); windows.place(main, 40, 30, 1340, 860)
    ui(c, 'ui.roshemPane', value=True); check('the page is inside the window', until(lambda: page(main)[0], 20), str(page(main))); time.sleep(5)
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
finally:
    if pid: subprocess.run(['taskkill', '/T', '/F', '/PID', str(pid)], capture_output=True)
    b.kill(); shutil.rmtree(tmp, ignore_errors=True)
print('failed:', bad or 'none')
