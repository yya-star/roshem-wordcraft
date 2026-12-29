# קובץ התבנית המשותף – `.ktlayout` (28.12.2026)

משותף לרושם, לרושם אופיס ולרושם וורדקראפט. לפי `SHARED-TEMPLATES-PLAN.md`. המקור לבדיקת הקובץ: `code\source\src\doc\mylayout.js` (`checkRecord`).

קובץ JSON, UTF-8, עם תבנית אחת, או `{ "format": "ktav-layout", "templates": [ … ] }`.

```json
{
  "kind": "ktav-layout", "v": 1,
  "id": "a1b2c3d4", "name": "הספר שלי", "desc": "", "saved": "2026-12-28T10:00:00.000Z",
  "base": "mb",
  "layout": {
    "page": { "w": 170, "h": 240, "top": 20, "bottom": 20, "inner": 20, "outer": 20 },
    "body": { "columns": 1 },
    "sections": [ { "id": "x1", "position": "bottom", "roles": [ { "role": "main", "n": 0 } ] } ]
  },
  "style": { "v": 1 },
  "app": { "roshem-office": { "v": 3, "saved": "2026-12-28T10:00:00.000Z", "values": {} } }
}
```

## מה כבר קיים (`v: 1`)
`layout` הוא `meta.layout` של רושם. במקום מזהי מערכות יש בכל מדור `roles`: התפקיד, ומספר המערכת מאותו תפקיד. `base`: ‏`regular`, `mb`, `sa`, `gemara`, `parallel`.

חובה: ב־`page` – `w`, `h`, `top`, `bottom`, `inner`, `outer`; בכל מדור – `id`, `position` ו־`roles`.

## מה נוסף: `style` (רשות)
קובץ בלי `style` הוא תקין, והמראה נשאר של המסמך. כל שדה בתוכו רשות; שדה חסר = "כמו במסמך".

| שדה | מה |
|---|---|
| `v` | 1 |
| `body` | `font`, `size` (נקודות), `lh`, `spaceAfter`, `lastCenter`, `num` (מ־`PARA_NUM_FORMATS`) |
| `headings` | לכל רמה "1"–"4": ‏`font`, `size`, `align`, `deco` (מ־`HEADING_DECOS`), `num` (מ־`HEADING_FORMATS`; ב־`custom` גם `numBefore`, `numForm` מ־`NUMBER_FORMS`, ו־`numAfter`), `startOn`, `dropTop` |
| `marks` | רשימה: `{ role, n, mark, reset, ink }`. ‏`mark` מ־`MARK_FORMATS`; ‏`ink` – הציון בצבע המערכת. רשות: `label` – הצורה ליד הביאור עצמו, כשהיא שונה מ־`mark`. ‏`reset`: ‏`none`, `h1`, `h2`, `h3` |
| `rule` | הקו בין הטקסט להערות (מ־`RULE_STYLES`) |
| `cover` | צורת דף השער (`look` של `title_page`) |

## `app` (רשות)
אובייקט לפי שם התוכנה: `roshem`, `roshem-office`, `roshem-wordcraft`. כל תוכנה כותבת רק את המפתח שלה, מתעלמת מהאחרים **ומשאירה אותם כשהיא שומרת את הקובץ שוב**. ‏`saved` בתוך המפתח הוא העתק של `saved` של התבנית: אם הם שונים, תוכנה אחרת שינתה את התבנית אחר כך, ואז לא קוראים מ־`app` אלא מ־`layout` ומ־`style`. לכן כל שינוי בתבנית מעדכן את `saved`. אסור ששם יהיה משהו שבלעדיו התבנית לא מובנת.

**ברושם (0.3.87):** `app.roshem` = `{ v: 1, saved, values }`, ו־`values` הוא כל שדות המראה של רושם (`doc/looks.js`).

## כללים
- **תפקידים:** המערכת הראשונה שאינה הערות שוליים = `main`, השנייה = `ext`, השלישית = `source`, והבאות `main` עם `n` עולה מ־1. הערות שוליים = `foot`, הערות סיום = `end`, כותרות צד = `side`.
- **תיקייה משותפת:** `%LOCALAPPDATA%\Roshem\templates`, קובץ לכל תבנית, `<שם>-<id>.ktlayout`. המזהה קובע ולא שם הקובץ. כותבים לקובץ זמני ומחליפים.
- **קובץ מבחוץ נבדק** בכל השדות: רק ערכים מוכרים ומספרים בטווח; מחרוזות (גופן, שם) באורך מוגבל ובלי תווים שיכולים להיכנס ל־CSS.
- **הטווחים:** `size` ‏5–96 נק׳; ‏`lh` ‏0.8–4; ‏`spaceAfter` ‏0–100 נק׳; ‏`dropTop` ‏0–200 מ״מ; גופן עד 80 תווים; ‏`numBefore` ו־`numAfter` עד 40; כל מפתח ב־`app` עד 20KB. ערך מחוץ לטווח נחשב חסר, והתבנית נפתחת. במידות העמוד ובמדורים ערך שגוי דוחה את הקובץ, כמו ב־`checkRecord`.
- **מה שלא נתמך:** התבנית נפתחת בלעדיו, והתוכנה אומרת מה חסר.
- שדה חדש לא מעלה `v`. ‏`v` עולה רק כשקובץ חדש לא מובן לתוכנה ישנה.
