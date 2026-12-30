"""איפה התוכנה שבדיקות החלון מפעילות. הבדיקות נשארות במאגר, והתוכנה יכולה להיות מותקנת במקום אחר:

  ROSHEM_APP     התיקייה של התוכנה (bridge\\, app-hebrew\\). בלעדיו – המאגר עצמו
  ROSHEM_PYTHON  ה־Python שמריץ את הגשר; בהתקנה python\\python.exe. בלעדיו – זה שמריץ את הבדיקה

נטען גם בלי Windows (check.py, window_setup_check.py), ולכן כל מה שנוגע ל־user32 נקרא רק בתוך הפונקציות."""
import os
import struct
import sys
import zlib
from pathlib import Path


def root():
    return Path(os.environ.get('ROSHEM_APP') or Path(__file__).resolve().parent.parent)


def python():
    return os.environ.get('ROSHEM_PYTHON') or sys.executable


def exe(where):
    """אותה בחירה כמו ב־bridge/main.py: הגרסה שבנינו, ואם אין – הרשמית. None – אין תוכנה."""
    ours = Path(where) / 'app-hebrew/wordcraft.exe'
    return ours if ours.is_file() else next((Path(where) / 'app').glob('*/wordcraft.exe'), None)


def bridge(doc, *more):
    return [python(), '-X', 'utf8', str(root() / 'bridge/main.py'), str(doc), *more]


def png(path, w, h, bgrx):
    """שומר פיקסלים כמו ש־Windows מוסר אותם (BGRX, מלמעלה למטה)."""
    rgb = bytearray(w * h * 3)
    rgb[0::3], rgb[1::3], rgb[2::3] = bgrx[2::4], bgrx[1::4], bgrx[0::4]
    rows = b''.join(b'\0' + rgb[y * w * 3:(y + 1) * w * 3] for y in range(h))

    def part(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b'\x89PNG\r\n\x1a\n' + part(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + part(b'IDAT', zlib.compress(rows)) + part(b'IEND', b''))


def shot(path, window=None):
    """צילום של חלון (גם כשהוא מכוסה), או של כל המסך."""
    import ctypes
    from ctypes import wintypes
    u, g = ctypes.windll.user32, ctypes.windll.gdi32
    for f in (u.GetDC, g.CreateCompatibleDC, g.CreateCompatibleBitmap, g.SelectObject):
        f.restype = ctypes.c_void_p
    if window:
        r = wintypes.RECT()
        u.GetWindowRect(wintypes.HWND(window), ctypes.byref(r))
        w, h = r.right - r.left, r.bottom - r.top
    else:
        w, h = u.GetSystemMetrics(0), u.GetSystemMetrics(1)
    dc = ctypes.c_void_p(u.GetDC(None))
    mem, bmp = ctypes.c_void_p(g.CreateCompatibleDC(dc)), ctypes.c_void_p(g.CreateCompatibleBitmap(dc, w, h))
    g.SelectObject(mem, bmp)
    if window:
        u.PrintWindow(wintypes.HWND(window), mem, 2)
    else:
        g.BitBlt(mem, 0, 0, w, h, dc, 0, 0, 0x00CC0020)
    head = (ctypes.c_uint32 * 10)(40, w, 2**32 - h, 1 | 32 << 16)
    buf = ctypes.create_string_buffer(w * h * 4)
    g.GetDIBits(mem, bmp, 0, h, buf, head, 0)
    g.DeleteObject(bmp)
    g.DeleteDC(mem)
    u.ReleaseDC(None, dc)
    png(path, w, h, buf.raw)


def to_front(hwnd):
    """מעלה את החלון לקדמה גם כשתהליך אחר פעיל. מחזיר אם הצליח."""
    import ctypes
    from ctypes import wintypes
    u = ctypes.windll.user32
    u.GetForegroundWindow.restype = ctypes.c_void_p
    u.SystemParametersInfoW(0x2001, 0, None, 0)  # בלי ההשהיה ש־Windows שם לפני שחלון של תוכנה אחרת עולה
    u.keybd_event(0x12, 0, 0, 0)  # Windows מרשה להחליף חלון פעיל רק למי שקיבל קלט
    u.keybd_event(0x12, 0, 2, 0)
    u.SetForegroundWindow(wintypes.HWND(hwnd))
    return u.GetForegroundWindow() == hwnd


if __name__ == '__main__':
    shot(sys.argv[1])  # python program.py desktop.png – צילום המסך
