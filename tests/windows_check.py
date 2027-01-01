"""start.cmd כמו שהמשתמש מפעיל: שני החלונות נפתחים זה ליד זה, וסגירת WordCraft סוגרת את הגשר."""
import ctypes, os, sys, time
from ctypes import wintypes
from pathlib import Path
from PIL import Image
root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root / 'bridge'))
import windows
u = windows.user
def titled():
    out = {}
    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def each(h, _):
        b = ctypes.create_unicode_buffer(300); u.GetWindowTextW(h, b, 300)
        if u.IsWindowVisible(h) and ('עימוד – ' in b.value or 'רושםקראפט' in b.value or 'WordCraft' in b.value): out[h] = b.value
        return True
    u.EnumWindows(each, 0); return out
def shot(h):
    # PrintWindow עם 2: גם חלון שהדפדפן מצייר בכרטיס המסך, ורק החלון עצמו
    g = ctypes.windll.gdi32; r = wintypes.RECT(); u.GetWindowRect(wintypes.HWND(h), ctypes.byref(r)); w, t = r.right - r.left, r.bottom - r.top
    for f in (u.GetDC, g.CreateCompatibleDC, g.CreateCompatibleBitmap, g.SelectObject): f.restype = ctypes.c_void_p
    dc = ctypes.c_void_p(u.GetDC(None)); mem = ctypes.c_void_p(g.CreateCompatibleDC(dc)); bmp = ctypes.c_void_p(g.CreateCompatibleBitmap(dc, w, t))
    g.SelectObject(mem, bmp); u.PrintWindow(wintypes.HWND(h), mem, 2)
    head = (ctypes.c_uint32 * 10)(40, w, 2**32 - t, 1 | 32 << 16); buf = ctypes.create_string_buffer(w * t * 4)
    g.GetDIBits(mem, bmp, 0, t, buf, head, 0); g.DeleteObject(bmp); g.DeleteDC(mem); u.ReleaseDC(None, dc)
    return Image.frombuffer('RGB', (w, t), buf, 'raw', 'BGRX', 0, 1)
before = titled()
os.startfile(root / 'start.cmd', arguments=f'"{root / "samples/דוגמה.docx"}"')
t = time.time(); new = {}
while time.time() - t < 25 and len(new) < 2:
    time.sleep(.3); new = {h: n for h, n in titled().items() if h not in before}
print('opened after', round(time.time() - t, 1), 's'); time.sleep(7)
new = {h: n for h, n in titled().items() if h not in before}
for h, n in new.items():
    r = wintypes.RECT(); u.GetWindowRect(wintypes.HWND(h), ctypes.byref(r)); print(repr(n), (r.left, r.top, r.right, r.bottom))
    name = 'win-pane.png' if 'עימוד – ' in n else 'win-wordcraft.png'
    try: shot(h).save(root / 'tests/out' / name)
    except Exception as e: print('capture', e)
print('work area', windows.work_area())
main = [h for h, n in new.items() if 'עימוד – ' not in n]
for h in main: u.ShowWindow(wintypes.HWND(h), 6)
time.sleep(12); print('while minimized:', list(titled().values()))
for h in main: u.ShowWindow(wintypes.HWND(h), 9)
time.sleep(4)
for h, n in new.items():
    if 'עימוד – ' not in n: u.PostMessageW(wintypes.HWND(h), 0x10, 0, 0)
time.sleep(5); print('left open:', [n for h, n in titled().items() if h not in before])
