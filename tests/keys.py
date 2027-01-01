"""עכבר ומקלדת של Windows, כמו שהמשתמש לוחץ, ואיפה המקלדת בכל רגע. click_type.cjs מפעילה: python keys.py <pid> <תיקיית bridge>

שורת JSON לכל בקשה, ושורת JSON לכל תשובה:
  {"click": [x, y], "keys": ["A", "B"], "delay": 50, "gap": 30, "watch": 1500}
  x ו־y – בתוך הדף של החלונית, בפיקסלים של המסך. delay – מהלחיצה עד המקש הראשון, gap – בין המקשים, watch – כמה עוקבים אחרי המקלדת
התשובה: at – שעת הלחיצה (או המקש הראשון), left ו־back – אחרי כמה אלפיות שנייה המקלדת עברה לדף וחזרה לכתיבה, keys – לכל מקש [מתי, איפה הייתה המקלדת]"""
import ctypes
import faulthandler
import json
import sys
import time
from ctypes import wintypes

sys.path.insert(0, sys.argv[2])
import windows

u = ctypes.windll.user32
u.FindWindowExW.restype = ctypes.c_void_p
NAMED = {'BACK': 0x08, 'ENTER': 0x0D, 'CTRL': 0x11}


class Gui(ctypes.Structure):
    _fields_ = [('size', wintypes.DWORD), ('flags', wintypes.DWORD)] + [(k, wintypes.HWND) for k in ('active', 'focus', 'capture', 'menu', 'move', 'caret')] + [('rect', wintypes.RECT)]


main = windows.main_window(int(sys.argv[1]))
thread = u.GetWindowThreadProcessId(wintypes.HWND(main), None)


def where():
    g = Gui()
    g.size = ctypes.sizeof(g)
    u.GetGUIThreadInfo(thread, ctypes.byref(g))
    return 'editor' if g.focus == main else 'page' if g.focus else 'none'


def press(name):
    held, key = name.split('+') if '+' in name else (None, name)
    codes = [NAMED.get(k) or ord(k) for k in (held, key) if k]
    for code in codes:
        u.keybd_event(code, u.MapVirtualKeyW(code, 0), 0, 0)
    for code in reversed(codes):
        u.keybd_event(code, u.MapVirtualKeyW(code, 0), 2, 0)


def act(job):
    keys, gap = job.get('keys') or [], job.get('gap', 30) / 1000
    if job.get('click'):
        page = u.FindWindowExW(wintypes.HWND(main), None, 'WRY_WEBVIEW', None)
        r = wintypes.RECT()
        u.GetWindowRect(wintypes.HWND(page), ctypes.byref(r))
        u.SetCursorPos(r.left + round(job['click'][0]), r.top + round(job['click'][1]))
        time.sleep(.15)
    out = {'at': time.time() * 1000, 'left': None, 'back': None, 'keys': []}
    start = time.perf_counter()
    if job.get('click'):
        u.mouse_event(2, 0, 0, 0, 0)
        u.mouse_event(4, 0, 0, 0, 0)
    due = start + job.get('delay', 0) / 1000
    end = max(start + job.get('watch', 0) / 1000, due + gap * len(keys))
    while (now := time.perf_counter()) < end or len(out['keys']) < len(keys):
        here, ms = where(), round((now - start) * 1000, 1)
        if here != 'editor':
            out['left'], out['back'] = ms if out['left'] is None else out['left'], None
        elif out['left'] is not None and out['back'] is None:
            out['back'] = ms
        if len(out['keys']) < len(keys) and now >= due:
            press(keys[len(out['keys'])])
            out['keys'].append([ms, here])
            due += gap
        time.sleep(.001)
    return out


for line in sys.stdin:
    job = json.loads(line)
    # בקשה שלא נגמרת: איפה היא עומדת, ליומן. click_type.cjs עוצרת את המדידה כמה שניות אחר כך
    faulthandler.dump_traceback_later(10 + (job.get('watch', 0) + job.get('delay', 0) + job.get('gap', 30) * len(job.get('keys') or [])) / 1000)
    out = act(job)
    faulthandler.cancel_dump_traceback_later()
    print(json.dumps(out), flush=True)
