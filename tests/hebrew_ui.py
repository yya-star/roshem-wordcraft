"""מצלם את הממשק העברי: hebrew_ui.py <שם או שם:דיאלוג או file:עמוד> …  → out/he-*.png"""
import ctypes, os, secrets, shutil, subprocess, sys, tempfile, time
from ctypes import wintypes
from pathlib import Path
from PIL import Image
here = Path(__file__).resolve().parent; root = here.parent
sys.path.insert(0, str(root / 'bridge'))
from channel import Channel, CommandError, execute
import windows
u, g = windows.user, ctypes.windll.gdi32
for f in (u.GetDC, g.CreateCompatibleDC, g.CreateCompatibleBitmap, g.SelectObject): f.restype = ctypes.c_void_p

def shot(h):
    r = wintypes.RECT(); u.GetWindowRect(wintypes.HWND(h), ctypes.byref(r)); w, t = r.right - r.left, r.bottom - r.top
    dc = ctypes.c_void_p(u.GetDC(None)); mem = ctypes.c_void_p(g.CreateCompatibleDC(dc)); bmp = ctypes.c_void_p(g.CreateCompatibleBitmap(dc, w, t))
    g.SelectObject(mem, bmp); u.PrintWindow(wintypes.HWND(h), mem, 2)
    head = (ctypes.c_uint32 * 10)(40, w, 2**32 - t, 1 | 32 << 16); buf = ctypes.create_string_buffer(w * t * 4)
    g.GetDIBits(mem, bmp, 0, t, buf, head, 0); g.DeleteObject(bmp); g.DeleteDC(mem); u.ReleaseDC(None, dc)
    return Image.frombuffer('RGB', (w, t), buf, 'raw', 'BGRX', 0, 1)

def of(pid):
    out = []
    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def each(h, _):
        p = wintypes.DWORD(); u.GetWindowThreadProcessId(wintypes.HWND(h), ctypes.byref(p))
        if p.value == pid and u.IsWindowVisible(wintypes.HWND(h)): out.append(h)
        return True
    u.EnumWindows(each, 0); return out

tmp = Path(tempfile.mkdtemp()); doc = tmp / 'דוגמה.docx'; shutil.copy2(root / 'samples/דוגמה.docx', doc)
token = secrets.token_hex(32)
p = subprocess.Popen([str(root / 'app-hebrew/wordcraft.exe'), '--control', '47993', str(doc)], env=dict(os.environ, WORDCRAFT_CONTROL_TOKEN=token, WORDCRAFT_PROFILE_DIR=str(tmp / 'profile')))
try:
    while True:
        try: c = Channel(47993, token); break
        except OSError: time.sleep(.1); assert p.poll() is None, 'WordCraft closed'
    while not c.many([('ui.inspect', {})])[0].get('documents'): time.sleep(.1)
    print('language', {k: v for k, v in c.run('ui.language', value='he').items() if k != 'available'})
    main = of(p.pid)[0]; u.ShowWindow(wintypes.HWND(main), 3); time.sleep(1.5)
    for name in sys.argv[1:]:
        kind, _, arg = name.partition(':')
        try:
            if kind == 'dialog': c.run('ui.dialog', name=arg)
            elif kind == 'file': c.run('ui.backstage', page=arg, show=True)
            else: c.run('ui.tab', tab=kind)
        except CommandError as e: print(name, e); continue
        time.sleep(.9)
        for k, h in enumerate(of(p.pid)):
            im = shot(h)
            if im.width > 60: im.save(here / f"out/he-{name.replace(':', '-').replace(' ', '')}{'-' + str(k) if h != main else ''}.png"); print(name, k, im.size)
        if kind == 'dialog': c.run('ui.closeDialog')
        if kind == 'file': c.run('ui.tab', tab='Home')
finally:
    p.kill(); p.wait(); shutil.rmtree(tmp, ignore_errors=True)
