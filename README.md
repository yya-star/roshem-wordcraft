# רושםקראפט

עורך תורני בעברית, שנקרא קודם "רושם בתוך WordCraft": העורך [WordCraft](https://github.com/storytold/wordcraft) בממשק עברי, ולצידו חלונית העימוד של [רושם](https://github.com/yya-star/ktavya) – כמה מערכות הערות בחיבור אחד, משנה ברורה, שולחן ערוך, דף גמרא, תצוגה רציפה, ליטוש העמוד וכלי טקסט. **ניסיוני, ל־Windows.** מתקין לניסיון נבנה אוטומטית ונמצא ב־[Releases](https://github.com/yya-star/roshem-wordcraft/releases).

## מה יש כאן
| תיקייה | מה |
|---|---|
| `bridge/` | הגשר (Python, בלי ספריות חיצוניות): קורא את המסמך מ־WordCraft, שולח אותו לעימוד ומחזיר שינויים |
| `shell-src/` | סרגל הצד, החלוניות והקשר לגשר |
| `office-0.13/` | חלונית העימוד, הכלים ומנוע העימוד של רושם, מרושם אופיס 0.13 |
| `shared/` | הספרייה המשותפת לשלוש התוכנות, עותק נעול מהמאגר של רושם |
| `wordcraft/` | השינויים ב־WordCraft ‏0.22.0 (`roshem.patch`), התרגום לעברית וסקריפט הבנייה |
| `addons/hebrew-spelling/` | תוסף איות בעברית, נפרד, ברישיון משלו |
| `tools/`, `docs/` | בדיקה אחת לכול (`tools/check.py`), קטלוג התכונות ומסמך המצב |
| `tests/`, `samples/` | בדיקות, ומסמך דוגמה ממילים אקראיות |

## בנייה
דרוש: Python 3, ‏Rust, ‏Git Bash, ו־WebView2 (קיים ב־Windows 10 ו־11).

```bash
python build-pane.py                       # החלונית ← pane/
mkdir hebrew && cp wordcraft/* hebrew/ && cd hebrew
git clone --depth 1 --branch v0.22.0 https://github.com/storytold/wordcraft src
git clone https://github.com/storytold/craft-i18n
git clone https://github.com/storytold/craft-fonts
git -C src apply ../roshem.patch
bash build.sh                              # ארוך: כ־25 דקות, כמה GB בדיסק
```
את `hebrew/target/release/wordcraft.exe` מעתיקים ל־`app-hebrew/`, ופותחים עם `start.cmd` (אפשר לגרור אליו מסמך Word, או מסמך `.ktav` של רושם). לפני הפתיחה נשמר עותק של המסמך ב־`backups/`, וחוזרים אליו מ"גרסאות קודמות" בסרגל הצד של החלונית.

התרגומים שב־`he-*.txt` הם שורות `English⇒עברית`. לפני `build.sh` מכניסים אותם לקובצי `craft-i18n/locales/he` בפקודה אחת: `python tools/he_coverage.py --merge-into hebrew/craft-i18n`.

## בדיקות
```bash
WORDCRAFT_CLI=<wordcraft-cli> python tools/check.py
```
כל בדיקה שאפשר להריץ במחשב רצה, ולכל אחת נכתב ok, FAIL או SKIP עם הסיבה.

## רישיון
ראו [NOTICE.md](NOTICE.md). הפרויקט אינו קשור למפתחי WordCraft ואינו מאושר על ידם.
