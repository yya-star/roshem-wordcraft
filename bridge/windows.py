"""חלונות: WordCraft בצד ימין של המסך והעימוד בצד שמאל."""
import ctypes
from ctypes import wintypes

user = ctypes.WinDLL('user32', use_last_error=True)
try:
    user.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
except AttributeError:
    pass


def work_area():
    r = wintypes.RECT()
    user.SystemParametersInfoW(0x30, 0, ctypes.byref(r), 0)
    return r.left, r.top, r.right, r.bottom


def main_window(pid):
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def each(h, _):
        owner = wintypes.DWORD()
        user.GetWindowThreadProcessId(h, ctypes.byref(owner))
        if owner.value == pid and user.IsWindowVisible(h) and user.GetWindowTextLengthW(h):
            found.append(h)
        return True

    user.EnumWindows(each, 0)
    return found[0] if found else None


def place(hwnd, left, top, right, bottom):
    user.ShowWindow(wintypes.HWND(hwnd), 9)
    user.SetWindowPos(wintypes.HWND(hwnd), None, left, top, right - left, bottom - top, 0x14)


def say(title, text):
    """הודעה שרואים גם כשעוד אין חלון: pythonw לא מציג שגיאות. מימין לשמאל, מעל החלונות האחרים, עם סימן אזהרה."""
    user.MessageBoxW(None, text, title, 0x100000 | 0x80000 | 0x10000 | 0x40000 | 0x30)


def front(hwnd):
    user.SetForegroundWindow(wintypes.HWND(hwnd))


def scale():
    return user.GetDpiForSystem() / 96
