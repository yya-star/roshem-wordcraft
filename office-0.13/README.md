# חלונית העימוד של רושם

עותק של החלונית, הכלים ומנוע העימוד מ[רושם אופיס](https://github.com/yya-star/roshem-office-app) ‏0.13 (commit ‏`587eefc`, 29.12.2026), במקום העותק של 0.11.1. מעדכנים רק מגרסה חדשה של רושם אופיס, חוץ מהשינויים שבטבלה; מה ששייך ל־WordCraft נמצא ב־`shell-src/` וב־`bridge/`.

המבנה כמו ב־`src/` של רושם אופיס, כדי שהייבוא בין הקבצים ו־`src/pane/build.py` יעבדו בלי שינוי:

| מה | מאיפה ברושם אופיס 0.13 | שינוי |
|---|---|---|
| `src/pane/` | `src/pane` – העמוד המעומד (`heads.js` במקום `firstpage.js` של 0.11.1) | רק `book.js`, ראו למטה |
| `src/shared/` | `src/shared` – בניית אלמנטים, בורר הגופנים, העדפות, מספרים עבריים, מראי מקומות | בלי |
| `src/features/*/pane/` | החלק שבעימוד של: `design-form`, `page-edit`, `page-polish`, `print`, `sources`, `templates`, `view-switch` | בלי |
| `src/features/*/window/` | הכלים שהמעטפת משתמשת בהם: `find`, `page-polish` (ליטוש), `side-bars` (`panels.js` בלבד), `toolbox` | רק `toolbox.js` |
| `src/features/*/feature.json` | התיאור של כל יכולת שנלקחה | בלי |
| `panels.css` | הסגנונות של החלוניות, מתוך `src/ui/extras.js` ו־`src/ui/host.css` | נשאר מ־0.11.1; לא השתנה ב־0.13 |
| `engine/` | `engine/` – מנוע העימוד של רושם, תגית `v0.3.87`: רק הקבצים שהחלונית צריכה (מה ש־`src/pane/build.py` מוצא), כל קובצי העיצוב, `runtime.js`, `fonts.css` והרישיונות שב־`vendor` | בלי |

**השינויים שלנו:**
- `src/pane/book.js`, ‏`table()`: הטבלה מקבלת גבולות ויישור, והתא רקע, יישור אנכי, מיזוג לגובה (`rowspan`) ושורת כותרת, ממה שהגשר שולח. הרוחב בא מהגשר בפיקסלים (`colwidth`) ונהיה אלפיות מרוחב השורה, כמו `c.w` של רושם אופיס, כדי ש־`features/page-edit/pane/columns.js` יציג אותו (29.12, באישור המשתמש; כדאי להכניס גם לרושם אופיס).
- `src/features/toolbox/window/toolbox.js`: "גרש וגרשיים תוך כדי הכתיבה" מוצג רק כשהתוכנה תומכת בזה (`on.smart &&`).

**מה לא נלקח:** `src/addon` (התוסף לעורך של ONLYOFFICE), `src/host`, `src/ui` (החלון של רושם אופיס; המעטפת כאן היא `shell-src/`), `upstream/`, `app/`, היכולות שאין להן חלק בעימוד, ו־`features/roshem-files` (ייצוא ל־‎.ktav ול־Word מתוך העימוד, שהמעטפת לא מבקשת; `pane.js` טוען אותו רק כשמבקשים). אין כאן אף קובץ של ONLYOFFICE או של Ascensio System SIA.

**רישיון:** רושם אופיס כולו הוא AGPL-3.0 עם התנאים הנוספים של ONLYOFFICE, כי הוא בנוי על ONLYOFFICE. הקבצים כאן הם החלק של YYA_STAR בלבד (כתוב בראש כל קובץ: `SPDX-License-Identifier: AGPL-3.0-only`), והמנוע של רושם נמסר ברושם אופיס תחת אותו רישיון (`LICENSE.txt` כאן – נוסח הרישיון כמו ברושם אופיס: AGPL עם התנאים הנוספים של ONLYOFFICE, שחלים על רושם אופיס כולו). הספריות והגופנים שב־`engine/source/vendor` – לפי `NOTICES.md` ובקובצי הרישיון שלידו. מקורות הגופן Taamey Frank CLM (‏`.sfd`) לא הועתקו; הם ב־`engine/source/vendor/fonts-src` של רושם אופיס.

**בנייה:** `python build-pane.py` בתיקייה שמעל. הכלים שב־`src/shared` וב־`src/features/*/window` מועתקים לתיקייה אחת עם המעטפת, והייבוא ביניהם מקבל את שם הקובץ לבד.
