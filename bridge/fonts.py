"""הגופנים שמותקנים ב־Windows, לבורר הגופנים של העימוד, והתיקיות של המשתמש."""
import ctypes
import re
import sys
from pathlib import Path

WINDOWS = sys.platform == 'win32'
if WINDOWS:
    from ctypes import wintypes

    gdi, user = ctypes.WinDLL('gdi32'), ctypes.WinDLL('user32')
    HEBREW_CHARSET, DEFAULT_CHARSET = 177, 1


    class LogFont(ctypes.Structure):
        _fields_ = [(n, wintypes.LONG) for n in ('height', 'width', 'escapement', 'orientation', 'weight')] + [
            (n, ctypes.c_byte) for n in ('italic', 'underline', 'strike', 'charset', 'out', 'clip', 'quality', 'pitch')] + [('face', wintypes.WCHAR * 32)]


    Found = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.POINTER(LogFont), ctypes.c_void_p, wintypes.DWORD, wintypes.LPARAM)
    gdi.EnumFontFamiliesExW.argtypes = [wintypes.HDC, ctypes.POINTER(LogFont), Found, wintypes.LPARAM, wintypes.DWORD]
    user.GetDC.restype = wintypes.HDC
    user.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]


    def families(charset):
        names = set()

        @Found
        def each(font, _metrics, _kind, _):
            if not font.contents.face.startswith('@'):
                names.add(font.contents.face)
            return 1

        dc, wanted = user.GetDC(None), LogFont()
        wanted.charset = charset if charset < 128 else charset - 256
        gdi.EnumFontFamiliesExW(dc, ctypes.byref(wanted), each, 0, 0)
        user.ReleaseDC(None, dc)
        return names


def shown(css):
    """כל הגופנים: שם, אם יש בהם עברית, ואם הם מצורפים לעימוד. css – קובץ הגופנים המצורפים."""
    own = set(re.findall(r'font-family:"([^"]+)"', css.read_text(encoding='utf-8')))
    hebrew = families(HEBREW_CHARSET) if WINDOWS else set()
    return [{'name': n, 'title': n, 'he': n in own or n in hebrew, 'own': n in own} for n in sorted(own | (families(DEFAULT_CHARSET) if WINDOWS else set()), key=str.lower)]


def downloads():
    """תיקיית ההורדות, גם אם המשתמש העביר אותה."""
    if not WINDOWS:
        return Path.home() / 'Downloads'
    path = ctypes.c_wchar_p()
    id = (ctypes.c_byte * 16).from_buffer_copy(bytes.fromhex('90e24d373f126545916439c4925e467b'))
    if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(id), 0, None, ctypes.byref(path)) == 0:
        found = Path(path.value)
        ctypes.windll.ole32.CoTaskMemFree(path)
        return found
    return Path.home() / 'Downloads'
