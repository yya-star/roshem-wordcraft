"""עדכון מגרסה ששמה היה אחר: python update_check.py <מתקין קודם> <מתקין חדש>

מתקין את הקודם עם קיצור דרך על שולחן העבודה, ומעליו את החדש, ובודק שנשארה תוכנה אחת בשם החדש.
משנה את ההתקנה של המחשב שהוא רץ בו, ולכן רץ רק במחשבי הבדיקה של GitHub (window-tests.yml)."""
import json
import os
import subprocess
import sys
import winreg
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


def names(name):
    return {name, f'{name}/{name}.lnk', f'{name}/מסמך הדגמה.lnk', f'{name}/מה לראות במסמך ההדגמה.lnk', f'{name}/הסרת {name}.lnk', f'{name}.lnk'}


if __name__ == '__main__':
    if os.environ.get('GITHUB_ACTIONS') != 'true':
        sys.exit('this check installs over the installed program; it runs only on the GitHub test machines')
    setup(sys.argv[1], '/TASKS=desktop,openwith')
    was, before = links(), programs()
    print('before:', *was, before, sep='\n  ')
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
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Classes\Applications\RoshemWordCraft.exe') as key:
        check(winreg.QueryValueEx(key, 'FriendlyAppName')[0] == NEW, '"open with" shows the new name')
    print('all good' if not bad else f'{len(bad)} failed')
    sys.exit(1 if bad else 0)
