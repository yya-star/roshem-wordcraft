"""ניסיון: דף העימוד כחלון־ילד בתוך החלון של WordCraft, מעל חלונית ההערות (Comments) הקיימת. צילומים ב־out/embed-*.png"""
import ctypes, json, os, shutil, subprocess, sys, tempfile, time
from ctypes import wintypes
from pathlib import Path
here = Path(__file__).resolve().parent; root = here.parent
sys.path.insert(0, str(root / 'bridge'))
import windows
from channel import Channel, execute
from PIL import Image
u, g = ctypes.windll.user32, ctypes.windll.gdi32
H = lambda h: wintypes.HWND(h)
for f in (u.GetDC, g.CreateCompatibleDC, g.CreateCompatibleBitmap, g.SelectObject, u.SetParent, u.GetWindowLongPtrW, u.SetWindowLongPtrW, u.GetParent): f.restype = ctypes.c_void_p
u.SetWindowLongPtrW.argtypes = (ctypes.c_void_p, ctypes.c_int, ctypes.c_ssize_t); u.GetWindowLongPtrW.argtypes = (ctypes.c_void_p, ctypes.c_int)
u.SetParent.argtypes = (ctypes.c_void_p, ctypes.c_void_p)
def shot(h, name):
    r = wintypes.RECT(); u.GetWindowRect(H(h), ctypes.byref(r)); w, t = r.right - r.left, r.bottom - r.top
    dc = ctypes.c_void_p(u.GetDC(None)); mem = ctypes.c_void_p(g.CreateCompatibleDC(dc)); bmp = ctypes.c_void_p(g.CreateCompatibleBitmap(dc, w, t))
    g.SelectObject(mem, bmp); u.PrintWindow(H(h), mem, 2)
    head = (ctypes.c_uint32 * 10)(40, w, 2**32 - t, 1 | 32 << 16); buf = ctypes.create_string_buffer(w * t * 4)
    g.GetDIBits(mem, bmp, 0, t, buf, head, 0); g.DeleteObject(bmp); g.DeleteDC(mem); u.ReleaseDC(None, dc)
    Image.frombuffer('RGB', (w, t), buf, 'raw', 'BGRX', 0, 1).save(here / f'out/embed-{name}.png'); print('shot', name, (w, t), flush=True)
tmp = Path(tempfile.mkdtemp()); doc = tmp / 'try.docx'; shutil.copy2(root / 'samples/דוגמה.docx', doc)
bridge = subprocess.Popen([sys.executable, str(root / 'bridge/main.py'), str(doc), '--no-pane'], stdout=subprocess.PIPE, text=True)
edge = None; pid = None
try:
    info = json.loads(bridge.stdout.readline()); c = Channel(info['port'], info['token'])
    out = subprocess.run(['powershell', '-NoProfile', '-c', f'(Get-CimInstance Win32_Process -Filter "ParentProcessId={bridge.pid}" | ? Name -eq wordcraft.exe).ProcessId'], capture_output=True, text=True).stdout.split()
    pid = int(out[0]); main = windows.main_window(pid); print('wordcraft', pid, main, flush=True)
    windows.place(main, 60, 40, 1340, 860); time.sleep(1.5)
    exe = next(p for p in (Path(os.environ[v]) / 'Microsoft/Edge/Application/msedge.exe' for v in ('ProgramFiles(x86)', 'ProgramFiles')) if p.exists())
    edge = subprocess.Popen([str(exe), f'--app={info["url"]}', f'--user-data-dir={tmp / "edge"}', '--no-first-run', '--no-default-browser-check', '--window-position=-3000,0', '--window-size=400,600'])
    child = None
    for _ in range(100):
        child = windows.main_window(edge.pid)
        if child: break
        time.sleep(.1)
    c.run('view.commentsPane'); time.sleep(1); shot(main, '1-before')
    r = wintypes.RECT(); u.GetClientRect(H(main), ctypes.byref(r)); print('client', r.right, r.bottom, 'child', child, flush=True)
    WS_CHILD, WS_POPUP, CAPTION, THICK = 0x40000000, 0x80000000, 0x00C00000, 0x00040000
    s = u.GetWindowLongPtrW(child, -16)
    u.SetWindowLongPtrW(child, -16, ((s & ~(WS_POPUP | CAPTION | THICK)) | WS_CHILD) & 0xFFFFFFFF if (s & 0xFFFFFFFF) < 2**31 else ctypes.c_int32(((s & ~(WS_POPUP | CAPTION | THICK)) | WS_CHILD) & 0xFFFFFFFF).value)
    print('parent was', u.SetParent(child, main), 'err', ctypes.GetLastError(), flush=True)
    s = u.GetWindowLongPtrW(main, -16); print('clipchildren', bool(s & 0x02000000)); u.SetWindowLongPtrW(main, -16, s | 0x02000000)
    k = windows.scale(); top = round(230 * k)
    u.SetWindowPos(H(child), None, 0, top, round(290 * k), r.bottom - top - round(30 * k), 0x0034); time.sleep(3); shot(main, '2-inside')
    c.many([('ui.clickText', {'text': 'הוספה'})], quiet=True); time.sleep(1); shot(main, '3-tab')
    windows.place(main, 100, 80, 1200, 780); time.sleep(1); shot(main, '4-resized')
    t = time.perf_counter(); c.many([('ui.inspect', {})]); print('answers in', round((time.perf_counter() - t) * 1000), 'ms')
    c.run('text.insert', text='בדיקה '); time.sleep(1.5); shot(main, '5-typed')
    print('visible', bool(u.IsWindowVisible(H(child))), 'hung', bool(u.IsHungAppWindow(H(main))), flush=True)
finally:
    if edge: subprocess.run(['taskkill', '/T', '/F', '/PID', str(edge.pid)], capture_output=True)
    if pid: subprocess.run(['taskkill', '/F', '/PID', str(pid)], capture_output=True)
    time.sleep(2); bridge.kill(); shutil.rmtree(tmp, ignore_errors=True)
