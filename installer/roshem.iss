; מתקין של רושםקראפט (העורך WordCraft עם חלונית העימוד של רושם). נבנה ב־.github/workflows/windows-installer.yml (Inno Setup 6)
; התיקייה stage\ מוכנה לפני כן: app-hebrew\ (WordCraft שנבנה עם roshem.patch), python\ (Python מוטמע),
; bridge\, pane\ (אחרי build-pane.py), shell-src\, samples\, addons\, והקבצים שליד. הרישיונות נלקחים ישר מ־office-0.13\.

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#define AppName "רושםקראפט"
; השם עד 1.1.2027. המזהה, התיקייה והמפתחות לא השתנו, ולכן ההתקנה היא עדכון של אותה תוכנה
#define OldName "רושם בוורדקראפט"

; המפעיל של "פתח באמצעות", עם השם והסמל של התוכנה
#define Csc GetEnv("WINDIR") + "\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
#if Exec(Csc, "/nologo /codepage:65001 /target:winexe /r:System.Windows.Forms.dll /win32icon:stage\app-hebrew\wordcraft.ico /out:stage\RoshemWordCraft.exe open.cs", SourcePath) != 0
  #error open.cs does not compile
#endif

[Setup]
AppId={{6B3E2E57-6C64-4F1B-9B0D-52A1C3D0F7A1}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=Roshem
DefaultDirName={autopf}\Roshem-WordCraft
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
; אחרת עדכון היה ממשיך עם התיקייה של השם הקודם בתפריט התחל
UsePreviousGroup=no
; כל משתמש יכול להתקין לעצמו בלי הרשאות מנהל, ומי שרוצה – לכל המחשב
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist
OutputBaseFilename=Roshem-WordCraft-Setup-{#AppVersion}
SetupIconFile=stage\app-hebrew\wordcraft.ico
UninstallDisplayIcon={app}\app-hebrew\wordcraft.exe
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ShowLanguageDialog=no
LicenseFile=stage\NOTICE.md

[Languages]
Name: "he"; MessagesFile: "compiler:Languages\Hebrew.isl"

[Tasks]
Name: "desktop"; Description: "קיצור דרך על שולחן העבודה"; GroupDescription: "קיצורי דרך:"
Name: "openwith"; Description: "להוסיף את ""{#AppName}"" לתפריט ""פתח באמצעות"" של קובצי Word ושל מסמכי רושם"; GroupDescription: "קבצים:"

[Files]
Source: "stage\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
; הרישיונות של הספריות והגופנים, ומקור הגופן Taamey Frank (GPL). כל קובץ בשמו ולא "*": כך הבנייה נכשלת כשאחד מהם חסר
Source: "..\office-0.13\engine\source\vendor\GPL-2.0.txt"; DestDir: "{app}\licenses"; Flags: ignoreversion
Source: "..\office-0.13\engine\source\vendor\NOTICES.md"; DestDir: "{app}\licenses"; Flags: ignoreversion
Source: "..\office-0.13\engine\source\vendor\OFL-1.1.txt"; DestDir: "{app}\licenses"; Flags: ignoreversion
Source: "..\office-0.13\engine\source\vendor\floating-ui-LICENSE.txt"; DestDir: "{app}\licenses"; Flags: ignoreversion
Source: "..\office-0.13\engine\source\vendor\fluent-LICENSE.txt"; DestDir: "{app}\licenses"; Flags: ignoreversion
Source: "..\office-0.13\engine\source\vendor\fuse-LICENSE.txt"; DestDir: "{app}\licenses"; Flags: ignoreversion
Source: "..\office-0.13\engine\source\vendor\lucide-LICENSE.txt"; DestDir: "{app}\licenses"; Flags: ignoreversion
Source: "..\office-0.13\engine\source\vendor\mekorot-OFL.txt"; DestDir: "{app}\licenses"; Flags: ignoreversion
Source: "..\office-0.13\engine\source\vendor\moveable-LICENSE.txt"; DestDir: "{app}\licenses"; Flags: ignoreversion
Source: "..\office-0.13\engine\source\vendor\sortablejs-LICENSE.txt"; DestDir: "{app}\licenses"; Flags: ignoreversion
Source: "..\office-0.13\engine\source\vendor\fonts-src\taamey-frank-clm\LICENSE"; DestDir: "{app}\licenses\fonts-src\taamey-frank-clm"; Flags: ignoreversion
Source: "..\office-0.13\engine\source\vendor\fonts-src\taamey-frank-clm\README"; DestDir: "{app}\licenses\fonts-src\taamey-frank-clm"; Flags: ignoreversion
Source: "..\office-0.13\engine\source\vendor\fonts-src\taamey-frank-clm\TaameyFrankCLM-Bold.sfd"; DestDir: "{app}\licenses\fonts-src\taamey-frank-clm"; Flags: ignoreversion
Source: "..\office-0.13\engine\source\vendor\fonts-src\taamey-frank-clm\TaameyFrankCLM-Medium.sfd"; DestDir: "{app}\licenses\fonts-src\taamey-frank-clm"; Flags: ignoreversion

[InstallDelete]
; קיצורי הדרך בשם הקודם. רק אלה שהמתקין יצר, ותיקייה שנשאר בה משהו אחר לא נמחקת
Type: files; Name: "{autoprograms}\{#OldName}\{#OldName}.lnk"
Type: files; Name: "{autoprograms}\{#OldName}\מסמך הדגמה.lnk"
Type: files; Name: "{autoprograms}\{#OldName}\מה לראות במסמך ההדגמה.lnk"
Type: files; Name: "{autoprograms}\{#OldName}\הסרת {#OldName}.lnk"
Type: dirifempty; Name: "{autoprograms}\{#OldName}"
Type: files; Name: "{autodesktop}\{#OldName}.lnk"

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\python\pythonw.exe"; Parameters: "-X utf8 ""{app}\bridge\main.py"""; WorkingDir: "{app}"; IconFilename: "{app}\app-hebrew\wordcraft.exe"
Name: "{group}\מסמך הדגמה"; Filename: "{app}\python\pythonw.exe"; Parameters: "-X utf8 ""{app}\bridge\main.py"" ""{app}\samples\הדגמה.docx"""; WorkingDir: "{app}"; IconFilename: "{app}\app-hebrew\wordcraft.exe"
Name: "{group}\מה לראות במסמך ההדגמה"; Filename: "{app}\samples\הדגמה-מה-לראות.txt"
Name: "{group}\הסרת {#AppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\python\pythonw.exe"; Parameters: "-X utf8 ""{app}\bridge\main.py"""; WorkingDir: "{app}"; IconFilename: "{app}\app-hebrew\wordcraft.exe"; Tasks: desktop

[Registry]
Root: HKA; Subkey: "Software\Classes\Applications\RoshemWordCraft.exe"; ValueType: string; ValueName: "FriendlyAppName"; ValueData: "{#AppName}"; Flags: uninsdeletekey; Tasks: openwith
Root: HKA; Subkey: "Software\Classes\Applications\RoshemWordCraft.exe\shell\open\command"; ValueType: string; ValueData: """{app}\RoshemWordCraft.exe"" ""%1"""; Tasks: openwith
Root: HKA; Subkey: "Software\Classes\Applications\RoshemWordCraft.exe\SupportedTypes"; ValueType: string; ValueName: ".docx"; ValueData: ""; Tasks: openwith
Root: HKA; Subkey: "Software\Classes\Applications\RoshemWordCraft.exe\SupportedTypes"; ValueType: string; ValueName: ".ktav"; ValueData: ""; Tasks: openwith
Root: HKA; Subkey: "Software\Classes\.docx\OpenWithList\RoshemWordCraft.exe"; ValueType: string; ValueData: ""; Flags: uninsdeletekey; Tasks: openwith
; מסמך של "רושם" נפתח כאן כמסמך חדש. רק ברשימה של "פתח באמצעות": התוכנה שפותחת אותו בלחיצה כפולה נשארת רושם
Root: HKA; Subkey: "Software\Classes\.ktav\OpenWithList\RoshemWordCraft.exe"; ValueType: string; ValueData: ""; Flags: uninsdeletekey; Tasks: openwith

[Run]
Filename: "{app}\python\pythonw.exe"; Parameters: "-X utf8 ""{app}\bridge\main.py"" ""{app}\samples\הדגמה.docx"""; WorkingDir: "{app}"; Description: "לפתוח את מסמך ההדגמה"; Flags: postinstall nowait skipifsilent unchecked

[UninstallDelete]
; מה שהגשר כתב ליד התוכנה (בהתקנה הוא כותב בתיקייה של המשתמש, אבל ליתר ביטחון)
Type: filesandordirs; Name: "{app}\bridge\__pycache__"
