"""עדכון מגרסה ששמה היה אחר: python update_check.py <מתקין קודם> <מתקין חדש>

מתקין את הקודם עם קיצור דרך על שולחן העבודה, ומעליו את החדש, ובודק שנשארה תוכנה אחת בשם החדש, גם ב"פתח באמצעות".
משנה את ההתקנה של המחשב שהוא רץ בו, ולכן רץ רק במחשבי הבדיקה של GitHub (window-tests.yml)."""
import ctypes
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import winreg
from ctypes import wintypes
from pathlib import Path

OLD, NEW = 'רושם בוורדקראפט', 'רושםקראפט'
MENU = Path(os.environ['APPDATA']) / 'Microsoft/Windows/Start Menu/Programs'
DESKTOP = Path(os.environ['USERPROFILE']) / 'Desktop'
UNINSTALL = r'Software\Microsoft\Windows\CurrentVersion\Uninstall'
bad = []


def check(ok, text):
    print(('ok    ' if ok else 'FAIL  ') + text, flush=True)
    if not ok:
        bad.append(text)


def setup(file, *more):
    subprocess.run([file, '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', '/CURRENTUSER', *more], check=True, timeout=600)


def links():
    """קיצורי הדרך של שני השמות, וגם תיקייה ריקה שנשארה: נתיב ← היעד."""
    found = [p for name in (OLD, NEW) for p in [MENU / name, *(MENU / name).glob('*'), DESKTOP / f'{name}.lnk'] if p.exists()]
    # WScript.Shell קורא שמות בקידוד של המחשב, ובשם עברי הוא מחזיר יעד ריק
    ask = '$s = New-Object -ComObject Shell.Application; [Console]::OutputEncoding = [Text.Encoding]::UTF8; ' \
          'ConvertTo-Json -Compress @($env:LINKS -split "\\|" | ForEach-Object { ' \
          '[string]$s.Namespace((Split-Path $_)).ParseName((Split-Path $_ -Leaf)).GetLink.Path })'
    files = [str(p) for p in found if p.suffix == '.lnk']
    out = subprocess.run(['powershell', '-NoProfile', '-Command', ask], env={**os.environ, 'LINKS': '|'.join(files)},
                         capture_output=True, encoding='utf-8', check=True).stdout if files else '[]'
    targets = dict(zip(files, json.loads(out)))
    return {str(p.relative_to(MENU if MENU in p.parents else DESKTOP)).replace('\\', '/'): targets.get(str(p), '') for p in found}


def programs():
    """מה שרשום ב"אפליקציות מותקנות": (שם, תיקייה)."""
    rows = []
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, UNINSTALL) as key:
        for i in range(winreg.QueryInfoKey(key)[0]):
            with winreg.OpenKey(key, winreg.EnumKey(key, i)) as one:
                try:
                    rows.append((winreg.QueryValueEx(one, 'DisplayName')[0], winreg.QueryValueEx(one, 'InstallLocation')[0]))
                except OSError:
                    pass
    return [r for r in rows if 'roshem' in r[1].lower() or OLD in r[0] or NEW in r[0]]


def open_with(kind):
    """מה ש־Windows מציג ב"פתח באמצעות" של סוג קובץ: שם ← (הקובץ שמופעל, הקובץ של הסמל)."""
    ctypes.OleDLL('ole32').CoInitialize(None)
    text = ctypes.POINTER(ctypes.c_wchar_p)

    def call(it, slot, *args):
        """פונקציה של ממשק COM לפי מקומה בטבלה שלו."""
        table = ctypes.cast(it, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        return ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *(type(a) for a in args))(table[slot])(it, *args)

    def read(it, slot, *more):
        out = ctypes.c_wchar_p()
        call(it, slot, ctypes.cast(ctypes.byref(out), text), *more)
        return out.value or ''

    every = ctypes.c_void_p()
    ctypes.OleDLL('shell32').SHAssocEnumHandlers(ctypes.c_wchar_p(kind), 0, ctypes.byref(every))
    rows = {}
    while True:
        one, got = ctypes.c_void_p(), wintypes.ULONG()
        call(every, 3, wintypes.ULONG(1), ctypes.pointer(one), ctypes.pointer(got))
        if not got.value:
            return rows
        index = ctypes.c_int()
        rows[read(one, 4)] = (read(one, 3), read(one, 5, ctypes.pointer(index)))


def opened(file, seconds=60):
    """שורת הפקודה של הגשר שנפתח עם הקובץ; סוגר אותו ואת מה שהוא פתח."""
    ask = '[Console]::OutputEncoding = [Text.Encoding]::UTF8; ConvertTo-Json -Compress @(Get-CimInstance Win32_Process ' \
          '-Filter "Name=\'pythonw.exe\'" | ForEach-Object { ,@($_.ProcessId, $_.CommandLine) })'
    for _ in range(seconds):
        out = subprocess.run(['powershell', '-NoProfile', '-Command', ask], capture_output=True, encoding='utf-8').stdout
        for pid, line in json.loads(out or '[]'):
            if str(file) in (line or ''):
                subprocess.run(['taskkill', '/F', '/T', '/PID', str(pid)], capture_output=True)
                return line
        time.sleep(1)
    return ''


def names(name):
    return {name, f'{name}/{name}.lnk', f'{name}/מסמך הדגמה.lnk', f'{name}/מה לראות במסמך ההדגמה.lnk', f'{name}/הסרת {name}.lnk', f'{name}.lnk'}


if __name__ == '__main__':
    if os.environ.get('GITHUB_ACTIONS') != 'true':
        sys.exit('this check installs over the installed program; it runs only on the GitHub test machines')
    setup(sys.argv[1], '/TASKS=desktop,openwith')
    was, before = links(), programs()
    print('before:', *was, before, open_with('.docx'), sep='\n  ')
    check(set(was) == names(OLD) and len(before) == 1, 'the earlier version is installed, with its shortcuts')
    # בלי /TASKS: מה שנבחר בהתקנה הקודמת נשאר, כמו אצל מי שלוחץ "הבא"
    setup(sys.argv[2])
    now, after = links(), programs()
    print('after:', *(f'{k} -> {v}' for k, v in now.items()), after, sep='\n  ')
    check(not [n for n in now if OLD in n], 'no shortcut and no folder of the earlier name is left')
    check(set(now) == names(NEW), 'the same shortcuts are there in the new name, on the desktop too')
    check(all(Path(t).is_file() for n, t in now.items() if n.endswith('.lnk')), 'and each opens a file that exists')
    check(len(after) == 1 and after[0][0].startswith(NEW), 'one program is listed for removal, in the new name')
    check([r[1] for r in after] == [r[1] for r in before], 'in the same folder')
    for kind in ('.docx', '.ktav'):
        shown = open_with(kind)
        print(kind, *(f'{k} -> {v}' for k, v in shown.items()), sep='\n  ')
        files = [Path(f).name.lower() for f in shown.get(NEW, ())]
        check(files == ['roshemwordcraft.exe'] * 2, f'"open with" of {kind} shows the new name and its own icon')
        check(not [n for n in shown if 'python' in n.lower()], f'and no "Python" for {kind}')
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        file = Path(folder) / 'שם עם רווח.docx'
        shutil.copy(Path(after[0][1]) / 'samples' / 'הדגמה.docx', file)
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Classes\Applications\RoshemWordCraft.exe\shell\open\command') as key:
            command = winreg.QueryValueEx(key, '')[0]
        subprocess.run(command.replace('%1', str(file)), check=True, timeout=60)
        check(opened(file), 'and the command there opens the document')
    print('all good' if not bad else f'{len(bad)} failed')
    sys.exit(1 if bad else 0)
