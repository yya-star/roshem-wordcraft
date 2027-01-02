# קטלוג התכונות: רושםקראפט

נוצר מ־`docs/catalog.json` בעזרת `python3 tools/catalog.py` – לא לערוך ביד. עודכן: 2026-12-31.

**68 מתוך 88 תכונות קיימות ונבדקו (77.3%); 65 מהן שמורות בבדיקה.**

| מחלקה | יש | חלקי | חסר | לא נבדק | סה״כ | עם בדיקה |
|---|---|---|---|---|---|---|
| עימוד WordCraft | 13 | 0 | 0 | 0 | 13 | 11 |
| קבצים ושמירה | 10 | 0 | 0 | 1 | 11 | 10 |
| עברית וממשק | 7 | 3 | 0 | 0 | 10 | 8 |
| הגשר | 9 | 1 | 1 | 0 | 11 | 10 |
| חלונית העימוד | 11 | 2 | 1 | 4 | 18 | 15 |
| כלים | 12 | 4 | 0 | 0 | 16 | 16 |
| בדיקות ושיטה | 6 | 1 | 1 | 1 | 9 | 6 |

מצב: **יש** – עובד ויש עדות; **חלקי** – עובד בחלקו; **חסר** – אין; **לא נבדק** – קיים בקוד, אין עדות שעובד.
גודל לפער: S – שעות, M – יום–יומיים, L – שבוע ויותר. `rust:` – בדיקה ב־`wordcraft/roshem.patch`.

## עימוד WordCraft

איפה: WordCraft, Rust: crates/layout, crates/doc, crates/engine (wordcraft/roshem.patch)

| מזהה | תכונה | מצב | גודל | עדות | בדיקה |
|---|---|---|---|---|---|
| `layout.notes-one-column` | הערה מתחילה בעמוד של הציון שלה (טור אחד) | יש |  | WORDCRAFT-TRY.md, 300 הערות: 281 הציונים שזוהו באותו עמוד כמו ב־Word; מסמך העומס: 14 מ־14 | `tests/stress_check.py` |
| `layout.notes-two-columns` | הערות בטקסט של שני טורים באותו עמוד של הציון | יש |  | roshem.patch (29.12): מקום להערות נשמר בכל הטורים, והעמוד מעומד שוב כשצריך. cols.docx: מ־98 הערות בעמוד אחר ל־0; 300 הערות בשני טורים: 0. ב־0.22.0 הרשמי עדיין 4 מ־14 במסמך העומס. גם tests/stress_check.py --cols 2 | `rust:footnotes_in_two_right_to_left_columns_start_on_their_reference_s_page` |
| `layout.notes-many-columns` | בעמוד של כמה טורים, אזור ההערות בתוך השוליים ולא עולה על הטקסט | יש |  | roshem.patch (29.12): במסמך העומס בשישה טורים אין מילה מחוץ לשוליים וכל הערה בעמוד של הציון | `tests/stress_check.py --cols 6` |
| `layout.long-notes` | הערה ארוכה שממשיכה לעמוד הבא | יש |  | WORDCRAFT-TRY.md: הערות ארוכות, 18 עמודים, כל 281 הציונים באותו עמוד כמו ב־Word; מסמך העומס: הערה 14 ממשיכה לעמוד 9 | `tests/stress_check.py` |
| `layout.long-words` | מילים ארוכות מהשורה, מיושר לשני הצדדים, מימין לשמאל | יש |  | מסמך העומס: כל אות מודפסת ואף מילה לא יוצאת מהשוליים (29.12) | `tests/stress_check.py` |
| `layout.bidi` | עברית ולועזית באותה שורה: מקף, סוגריים, מספרים, ניקוד | יש |  | WORDCRAFT-TRY.md: 20 מ־20 כמו ב־Chrome, 19 מ־20 כמו ב־Word | `rust:visual_shaping_draws_hebrew_right_to_left` |
| `layout.page-count` | מספר העמודים כמו ב־Word | יש |  | WORDCRAFT-TRY.md, 27.12: זהה ב־8 מ־8 מסמכים; 948 מ־1,052 שורות זהות ובאותו עמוד | – |
| `layout.hebrew-numbering` | מספור באותיות עבריות ברשימות, בהערות ובמספרי עמודים | יש |  | WORDCRAFT-TRY.md, תוקן בקוד (hebrew1, hebrew2); בדיקות Rust של doc עברו (26.12) | `rust:hebrew_numbers_read_as_in_word` |
| `layout.rtl-table` | טבלה מימין לשמאל | יש |  | WORDCRAFT-TRY.md, ליקויים: "תקין" מול Word | – |
| `layout.note-speed` | הוספת הערה במסמך גדול בלי קיפאון | יש |  | roshem.patch (29.12, סבב 5): בספר של מיליון תווים ו־3,810 הערות, הוספת הערה בהתחלה: עימוד מ־1.5–2.1 שניות ל־0.2–0.24; באמצע מ־0.75–0.9 ל־0.14–0.21; העמודים זהים לעימוד מאפס. נשאר: מספור באותיות (hebrew1) עדיין כ־0.9 שנייה בהתחלה, וציור העמודים מוסיף כ־0.13 | `rust:a_new_note_draws_new_numbers_into_the_layouts_after_it` |
| `layout.note-ref-glued` | ציון הערה לא נפרד מהמילה או מהסימן שהוא צמוד אליהם בסוף שורה | יש |  | roshem.patch (29.12): הציון נספר כספרה בחיפוש מקומות שבירה; 300 הערות בשני טורים: מ־1 שגויה ל־0 | `rust:a_reference_inside_a_word_wraps_with_it` |
| `layout.footnote-columns` | הערות שוליים בכמה טורים (ספר קלאסי בשני טורים), מימין לשמאל | יש |  | roshem.patch (29.12): footnoteColumns מעומד בטורים מאוזנים, הראשון מימין בעברית; פקודה references.footnoteColumns ובחירה בחלון "הערות שוליים וסיום". ברירת המחדל (בלי הגדרה) – רוחב מלא, כמו קודם | `rust:footnotes_in_two_right_to_left_columns_under_one_text_column` |
| `layout.rtl-separator` | קו ההפרדה של ההערות מתחיל מימין בטקסט עברי | יש |  | roshem.patch (29.12): גם קו ההפרדה שבקובץ עצמו. נבדק בציור הדוגמה | `rust:right_to_left_footnote_separator_starts_at_the_right_edge` |

## קבצים ושמירה

איפה: WordCraft: crates/docx, file.save; bridge/edits.py

| מזהה | תכונה | מצב | גודל | עדות | בדיקה |
|---|---|---|---|---|---|
| `files.docx-roundtrip` | פתיחה ושמירה של docx בלי לאבד סגנונות, כיוון והערות | יש |  | WORDCRAFT-TRY.md: 864 מ־864 שורות זהות; 27.12: 8 מ־8 מסמכים נפתחים, שום טקסט או מבנה לא אבד | `tests/stress_check.py` |
| `files.json-copy` | עותק JSON של כל המסמך, עם סגנונות ההערות, בלי לגעת בקובץ | יש |  | WORDCRAFT-TRY.md: file.save עם copy; 0.2 שנ' למסמך שלם | `tests/edits_check.py` |
| `files.polish-kept` | ליטוש (סימנייה _roshem_) נשמר אחרי שמירה | יש |  | edits_check.py: polish after a save | `tests/edits_check.py` |
| `files.index-kept` | ערכי מפתח (XE) נשמרים ונמחקים בלי לפגוע בטקסט | יש |  | edits_check.py: index entries, and without them | `tests/edits_check.py` |
| `files.settings-in-doc` | הגדרות העימוד בתוך המסמך (urn:roshem:layout) | יש |  | WORDCRAFT-TRY.md 29.12: roshem.rs settings; pane.cjs בודק את החלק ב־customXml; 1.1.2027: מה שרושם אופיס כתב ברשומה ואין לו מקום כאן נשמר (settings_check.mjs) | `tests/pane.cjs` |
| `files.autosave-overwrite` | שמירה אוטומטית שלא דורסת שינוי של תוכנה אחרת | יש |  | כבר ב־0.22.0: השמירה האוטומטית בודקת גודל ותאריך ולא כותבת מעל קובץ ששונה. roshem.patch (29.12): הודעה משלה בעברית, 20 שניות | `rust:autosave_says_in_its_own_message_that_it_left_a_changed_file` |
| `files.backup` | עותק גיבוי לפני הפתיחה (backups) | יש |  | עותק בכל פתיחה של מסמך שהשתנה, גם כשנפתח מתוך WordCraft, ולפני שחזור גם של קובץ שתוכנה אחרת שינתה; שום עותק לא נדרס ולא נמחק (versions_check.py). לא נבדק בחלון | `tests/versions_check.py` |
| `files.versions` | גרסאות קודמות של המסמך | יש |  | 30.12, סבב 8: כפתור "גרסאות קודמות" בסרגל הצד: רשימת העותקים של המסמך, פתיחה לצפייה (גם גרסה עם סיסמה – WordCraft מבקש אותה) ושחזור במקום שאפשר לבטל, אחרי שנשמר ונבדק עותק מלא של המצב הנוכחי; מסמך rtf או odt נשמר כ־docx. versions_check.py (גם --engine, ב־wordcraft-cli), shell.cjs וארבע בדיקות Rust. לא נבדק בחלון של Windows | `tests/versions_check.py` |
| `files.rtf-odt` | קריאת RTF ו־OpenDocument | לא נבדק |  | WORDCRAFT-TRY.md 27.12: מועמד, לא נבדק | – |
| `files.manual-save-safe` | שמירה ידנית (וגם מהחלונית) שואלת לפני שהיא כותבת מעל קובץ שתוכנה אחרת שינתה | יש |  | roshem.patch (29.12): Ctrl+S, "שמור" בשאלה שבסגירה וביציאה, ושמירה מהחלונית (ui.save) – שואלים לפני שכותבים מעל קובץ ששונה: החלפה, שמירה בשם או ביטול (ביטול גם עוצר את הסגירה). file.close {save:true} מאוטומציה מסרב. לא נוסה ביד בחלון | `tests/save_check.py` |
| `files.ktav` | פתיחת מסמך של "רושם" (‎.ktav) | יש |  | 31.12: גרירה אל התוכנה או "פתח באמצעות" – נפתח כמסמך חדש (bridge/ktav.py), עם המערכות, הערות בתוך הערות, הסגנונות, הטבלאות, התמונות והגדרות העימוד; הקובץ המקורי נקרא בלבד, ומה שלא עובר נאמר בהודעה. ktav_check.py: חיבור עם כל סוגי התוכן, ב־wordcraft-cli ובחלונית (node). על 57 קבצים אמיתיים של רושם (גרסאות 1.0–2.4 והדוגמאות) שום אות לא אבדה. חיבור קטן נפתח גם בחלון של Windows (inside_check.py). לא נבדק ב־Word. מתוך WordCraft עצמו (קובץ, פתיחה) הוא עדיין נפתח כטקסט, ושמירה מעליו נדחית | `tests/ktav_check.py` |

## עברית וממשק

איפה: WordCraft: crates/ui-egui, wordcraft/he-*.txt, crates/engine (מרכאות, כיוון, מספור)

| מזהה | תכונה | מצב | גודל | עדות | בדיקה |
|---|---|---|---|---|---|
| `hebrew.ui` | ממשק בעברית, מימין לשמאל: לשוניות, קובץ, חלונות גופן, פסקה וחיפוש | חלקי | S | WORDCRAFT-TRY.md: נבדק בצילומים (hebrew_ui.py); לא עברנו על כל החלונות. tools/he_coverage.py (29.12, סבב 3, מקוד המקור): 2,229 מתוך 2,230 מחרוזות שעוברות ישירות בתרגום יש להן עברית (לפני: 1,910, 85.7%), ועוד 731 מתוך 833 כיתובים שעוברים בתרגום דרך משתנה (לפני: 701); לא נבדק בחלון אחרי בנייה | `rust:hebrew_locales_and_saved_preference_work_without_changing_the_document` |
| `hebrew.ui-leftovers` | בלי שאריות באנגלית ובלי מילים חתוכות בממשק | יש |  | 30.12, סבב 8: he_coverage.py --strict בלי חסרים (2,430 מחרוזות ישירות, 728 כנראה מוצגות, 1,925 של המסגרת), כולל סוגים שהכלי לא ראה קודם; שדות "ללא הגבלה" ו"אוטומטי" רחבים כמו המילה. לא נבדק בחלון של Windows | `tests/he_lint_check.py` |
| `hebrew.straight-quotes` | מרכאות ישרות בטקסט עברי (רש"י, 1/2) | יש |  | WORDCRAFT-TRY.md, תוקן; בדיקות Rust של engine עברו | `rust:hebrew_text_keeps_straight_quotes_and_fractions` |
| `hebrew.note-direction` | הערה חדשה בכיוון של הפסקה שלה | יש |  | WORDCRAFT-TRY.md, תוקן | `rust:a_new_note_takes_the_direction_of_its_text` |
| `hebrew.direction-key` | קיצור לכיוון פסקה: Ctrl עם Shift ימני או שמאלי | חלקי | S | WORDCRAFT-TRY.md: בדיקת Rust עברה; לא נוסה בחלון | `rust:ctrl_and_a_shift_ask_for_a_direction_only_alone` |
| `hebrew.letter-list` | "א. " ו"א) " פותחים רשימה | יש |  | WORDCRAFT-TRY.md, תוקן | `rust:a_typed_hebrew_letter_starts_a_list` |
| `hebrew.dictionary` | בדיקת איות בעברית | יש |  | תוסף נפרד addons/hebrew-spelling (מילון Hspell, AGPL): מותקן לתיקיית המילונים של WordCraft. roshem.patch: עברית במסמך Word (w:lang="en-US" w:bidi="he-IL") נבדקת בשפת הכתב המורכב, וראשי תיבות (רש"י, חז״ל, צה”ל) נבדקים כמילה אחת. חסר: במסמך חדש צריך לבחור עברית כברירת מחדל פעם אחת; לא נבדק בחלון ב־Windows. סבב 5: מסמך חדש בממשק עברי מקבל עברית כשפת הגהה, ושורת המצב ו"סקירה › שפה" לפי סוג הטקסט. סבב 8: סגירת הפס "הגהה לשפה עברית אינה מותקנת" נשמרת לשפה, בכל המסמכים ואחרי הפעלה מחדש (rust:wordcraft-ui-egui:language_packs); הפס עוד לא מכיר את המילון של התוסף | `addons/hebrew-spelling/test_install.py` |
| `hebrew.roshem-tab` | לשונית "רושם" והחלונית בתוך חלון אחד | יש |  | WORDCRAFT-TRY.md 29.12: inside_check.py – גודל, תפריטים, מזעור, סגירה וזכירה (Windows) | `tests/inside_check.py` |
| `hebrew.no-discord-update` | בלי Discord ובלי עדכון עצמי בממשק | יש |  | WORDCRAFT-TRY.md: הוסרו (נשארו פקודה פנימית וקישור באודות של Nightly) | – |
| `hebrew.command-errors` | הודעות שגיאה של פקודות בעברית | חלקי | M | 30.12: שגיאה קבועה שיש לה שורה מתורגמת במקום שהיא מוצגת (218 מתוך 354). 420 שגיאות שיש בהן חלק משתנה נשארות באנגלית, וביניהן פתיחת קובץ פגום או מסוג לא מתאים. המספרים מ־he_coverage.py | – |

## הגשר

איפה: bridge/*.py

| מזהה | תכונה | מצב | גודל | עדות | בדיקה |
|---|---|---|---|---|---|
| `bridge.read` | המסמך של WordCraft ← הנתונים של החלונית, בלי לאבד אות או הערה | יש |  | stress_check.py: הגוף וכל 14 ההערות זהים, לפי הסדר; edits_check.py על 3 מסמכים | `tests/stress_check.py` |
| `bridge.only-changed` | רק מה שהשתנה נשלח; הקלדה בפסקה אחת שולחת רק אותה | יש |  | WORDCRAFT-TRY.md: pane.cjs – אות בעימוד אחרי 0.16 שנ' (חציון) | `tests/pane.cjs` |
| `bridge.change-notice` | הודעה יזומה מ־WordCraft על שינוי, במקום שאלה כל 0.12 שנייה | יש | S | roshem.patch (29.12): document.revision ו־document.waitChange בערוץ השליטה; הגשר מחכה להודעה במקום לשאול, ונופל לשאלה כל 0.12 שנייה מול 0.22.0 הרשמי. בערוץ מדומה: 0 שאלות בשקט במקום 37, שינוי נקלט אחרי 0–1 אלפיות. 30.12: בחלון אמיתי ב־GitHub, "change notice: yes" בכל ההפעלות. גם rust:wait_change_answers_in_the_frame_that_typed | `tests/notify_check.py` |
| `bridge.caret` | מקום הסמן הלוך ושוב: בתים של UTF-8 ↔ תווים בעימוד, בגוף ובהערה | יש |  | WORDCRAFT-TRY.md 28.12: אומת הלוך ושוב; shell.cjs: click; nested_check.py: כל מקום בגוף, בתאים, בטבלה שבתוך תא, בהערות ובהערה בתוך הערה – הגשר ובחזרה, והחלונית (Book) ובחזרה | `tests/nested_check.py` |
| `bridge.edits` | שינויים מהחלונית: החלפה במכה, עיצוב, מחיקה, ליטוש, מפתח | יש |  | edits_check.py: 4,864 החלפות בדוגמה, 532 במסמך העומס; nested_check.py: בתאים, בטבלה שבתוך תא ובהערה בתוך הערה; tools_check.py: הכלים עצמם עד WordCraft, ושינוי שנמשך לפסקה אחרת נעצר כשמה שביניהן השתנה בינתיים | `tests/edits_check.py` |
| `bridge.inner-notes-read` | קריאת הערה בתוך הערה (סגנון "רושם בתוך הערה – ") | יש |  | nested_check.py: הערות בתוך הערות של שתי מערכות, גם בתחילת הערה, בהערה של שתי פסקאות ובהערה שבתא – הקורא מסמן כל קטע במערכת שלו, ובחלונית (Book) כל אחד הוא הערה של המערכת שלו בתוך ההערה החיצונית; הסמן הלוך ושוב בכל מקום, בגשר ובחלונית, גם בתצוגה הרציפה; החלפה והדגשה בתוכה והיא נשארת פנימית; נשמרת אחרי שמירה | `tests/nested_check.py` |
| `bridge.table-paras` | פסקאות בתוך טבלה, עם מזהה לכל אחת | יש |  | nested_check.py: מזהה לכל פסקה בתא, גם בטבלה שבתוך תא, והחלונית מכירה אותו; הסמן הלוך ושוב בכל מקום, בגשר (spot/place) ובחלונית (Book.toNode/toEditor), בעמודים ובתצוגה הרציפה; הקלדה בתא (Reader.one) שולחת רק את הטבלה, כמו קריאה מלאה; המזהים נשארים אחרי שינוי; החלפה, הדגשה, מחיקה בין שתי פסקאות של תא, הערה מסוגריים בתא, ושינויים רבים יחד בגוף, בתאים ובהערות. תוקן 29.12: הפסקה של הסמן בתא, ושל הציון של הערה שבתא, היא הפסקה שבתא (Reader.id_at). עיצוב התאים – pane.table-cells | `tests/nested_check.py` |
| `bridge.covered-window` | חלון ממוזער או מכוסה: הגשר ממתין ולא נתקע | חלקי | M | WORDCRAFT-TRY.md 29.12: החלון לא עונה לפקודות; הגשר ממתין בשקט – עדכון העימוד נעצר עד אז | `tests/inside_check.py` |
| `bridge.local-only` | שרת מקומי בלבד, עם מפתח לכל הפעלה | יש |  | bridge/main.py; WORDCRAFT-TRY.md 24.12 | `tests/pane.cjs` |
| `bridge.page-server` | החלונית נטענת תמיד, גם כשכל הקבצים שלה מבוקשים יחד | יש |  | 30.12: תור של 5 חיבורים השאיר חלונית ריקה בחלק מהפתיחות ב־Windows (GitHub); עכשיו התור מלא, 100 חיבורים בבת אחת נענים. ב־Windows עוד לא הורצה הגרסה המתוקנת | `tests/page_server_check.py` |
| `bridge.list-restart` | רשימה שמתחילה מחדש במסמך Word מקבלת בחלונית את המספר שלה | חסר | S | 31.12: Reader.number ב־bridge/reader.py לא מכיר startOverride, ולכן שתי רשימות מאותה הגדרה ממוספרות בעימוד ברצף | – |

## חלונית העימוד

איפה: office-0.13/src/pane, office-0.13/src/features/*/pane (עותק מרושם אופיס 0.13), shell-src/, build-pane.py

| מזהה | תכונה | מצב | גודל | עדות | בדיקה |
|---|---|---|---|---|---|
| `pane.templates` | שבע תבניות, עמודים או רציף | יש |  | shell.cjs: כל התבניות, ואין אחת שנכשלת; flow | `tests/shell.cjs` |
| `pane.design-form` | טופס העיצוב ותבניות שמורות בתיקייה המשותפת | יש |  | shell.cjs: design form, settings kept | `tests/shell.cjs` |
| `pane.print` | הדפסה וחוברת | חלקי | S | WORDCRAFT-TRY.md 29.12: יש; הדפסה מתוך החלון לא נבדקה | – |
| `pane.click-caret` | לחיצה בעימוד מעבירה את הסמן לאותה מילה, והמקלדת חוזרת לכתיבה | חלקי | S | focus_check.cjs: הלחיצה מדומה; חזרת המקלדת אחרי עכבר אמיתי לא הוכחה. 2.1.2027: לחיצה בזמן שהחלונית משנה משהו נשמרת, האחרונה קובעת, והסמן מגיע לאותה מילה גם כשהטקסט שלפניה השתנה (busy_click_check.py: העורך, הגשר ו־wordcraft-cli). חסר: הקלדה מהירה מיד אחרי לחיצה (תור, 10ב) | `tests/focus_check.cjs` |
| `pane.speed` | עימוד תוך כדי כתיבה, גם במסמך של מיליון תווים | יש |  | WORDCRAFT-TRY.md 29.12: pane.cjs – דוגמה 0.16 שנ'; מיליון תווים, 299 עמודים: 0.2 שנ' | `tests/pane.cjs` |
| `pane.page-from-doc` | גודל הדף והשוליים מהמסמך | יש |  | reader_check.py: מידות, שוליים, מרווח לכריכה, שוליים במראה, מרחק הכותרות, מספור עמודים (התחלה ואותיות), טורים ומקטעים – מהמסמך, ומגיעים ל־buildMeta של החלונית (pane_node.mjs). כשבוחרים שוליים בטופס, הם גוברים | `tests/reader_check.py` |
| `pane.write-in-page` | כתיבה בתוך העמוד המעומד (שלב 4ב) | חסר | L | 30.12, סבב 8: תוכנית ב־docs/WRITE-IN-PAGE-PLAN.md; שלבים 0 ו־1 אושרו ב־31.12, השאר ממתין להחלטה; אין קוד. מצב הכתיבה שכבר קיים בחלונית נוסה עם גשר מדומה (562 עמודים), לא בחלון | – |
| `pane.shapes` | צורות ותרשימים | יש |  | 30.12, סבב 8: צורה, תיבת טקסט, קבוצה, קנבס, תרשים ודיאגרמה מופיעים במקומם כתמונה ש־WordCraft מצייר, גם עם הטקסט שבתוך קבוצה. מה שאי אפשר לצייר מסומן במקומו במסגרת מקווקוות וכיתוב "לא מוצג". נבדק ב־shapes_check.py, בדפדפן (shapes_pane.cjs) ובבדיקות object.png במנוע. צורה צפה בלי עטיפת טקסט. בחלון של Windows לא נבדק | `tests/shapes_check.py` |
| `pane.pictures` | תמונות בעימוד | יש |  | reader_check.py: התמונה עצמה (media), גודל במ״מ וביחס לרוחב הטקסט, חיתוך בכל צד בצד שלו (תוקן 29.12), בתוך השורה, צפה ובתא – והחלונית מבקשת ומציגה אותן (pane_node.mjs). חוץ מ־EMF, WMF ו־TIFF ומתמונות בכותרות: pane.pictures-more | `tests/reader_check.py` |
| `pane.pictures-more` | תמונות EMF, WMF ו־TIFF, ותמונות בכותרת העליונה והתחתונה | יש |  | 30.12, סבב 8: תמונות EMF, WMF ו־TIFF מצוירות מהקובץ עצמו (בדיקות במנוע). תמונות וצורות בכותרות מופיעות בכל עמוד במקומן; כשאין מקום, או כשיש בצורה מספר עמוד, נשאר סימון "[לא מוצג: …]", וכך גם סימן מים. הכותרות – מהמקטע הראשון שיש לו. תמונה שהקובץ שלה חסר או מקושר מבחוץ עדיין נעלמת בקריאה של WordCraft. בחלון של Windows ובהדפסה לא נבדק | `tests/shapes_check.py` |
| `pane.table-cells` | עיצוב תאי טבלה (רקע, גבולות, יישור) | יש |  | 29.12: הגשר שולח, ו־src/pane/book.js (שינוי קטן בעותק, רשום ב־office-0.13/README.md) מעביר לחלונית רקע, יישור אנכי, רוחב, שורת כותרת, מיזוג לגובה, גבולות ויישור טבלה. מ־0.13 הרוחב הופך לאלפיות מרוחב השורה, ולכל רוחב יש כלל עיצוב (features/page-edit/pane/columns.js), כך שהעמודות מוצגות ברוחב שלהן. נבדק ב־node בלי דפדפן | `tests/reader_check.py` |
| `pane.find-highlight` | הדגשת תוצאות החיפוש בדפי הכתיבה | יש |  | 30.12, סבב 8: כל תוצאות החיפוש של החלונית מסומנות גם בדפי הכתיבה ובהערות (view.markFound ב־roshem.patch); הסימון על המסך בלבד, והקובץ השמור זהה. עד 500,000 סימונים; בעימוד מסומנות 3,000 הראשונות. גם rust:wordcraft-ui-egui:found_marks. לא נראה בחלון | `tests/find_marks_check.py` |
| `pane.engine-0.3.87` | מנוע העימוד של רושם v0.3.87 (מרושם אופיס 0.13, במקום v0.3.84) | לא נבדק |  | 29.12: נבנה (build-pane.py), ומה שמגיע ל־Book ול־buildMeta זהה לקודם בשתי הדוגמאות (דף, גוף, הערות; ברציף פחות צמתים כי הביאורים סגורים). שינויים במנוע לפי מה חדש: מדידת פסקאות בטורים, גמרא ושולחן ערוך לא נכשלים כשמשהו משתנה באמצע החישוב, הסרת הגדרה מסגנון מעדכנת מיד. העמודים עצמם צריכים דפדפן: shell.cjs ו־pane.cjs לא הורצו כאן | `tests/shell.cjs` |
| `pane.flow-folds` | רציף: ביאורים סגורים, נפתחים בלחיצה על הציון, וכפתור "ביאורים פתוחים" בסרגל | לא נבדק |  | 29.12: מרושם אופיס 0.13 (features/view-switch/pane/folds.js); הכפתור ב־shell-src/shell.js. nested_check.py: סמן שנכנס להערה ברציף פותח אותה ועובר הלוך ושוב. הכפתור עצמו – shell.cjs, צריך דפדפן | `tests/nested_check.py` |
| `pane.col-grid` | שורות הטורים זו מול זו (בטופס העיצוב, כשיש כמה טורים) | לא נבדק |  | 29.12: מרושם אופיס 0.13 (form.js, settings.colGrid ← userPrefs.colGrid של המנוע). לא נבדק בדפדפן | – |
| `pane.sources-index` | מפתח מקורות בסוף העימוד, עם מספרי העמודים | יש |  | 29.12 ערב: Book של החלונית (ב־node, על מה שהגשר שולח) מוסיף בסוף מעבר עמוד, כותרת ושורה לכל ספר לפי הסדר, גם ממקומות שבהערות; מספרי העמודים נכנסים בבנייה השנייה. המספרים עצמם ניתנו בבדיקה במקום העימוד של המנוע, שלא רץ כאן | `tests/features_check.py` |
| `pane.page-edit` | עריכה בעמוד המעומד: גודל תמונה ועמודות בגרירה, גרירת ציון, כותרת בלחיצה כפולה | יש | M | 29.12 ערב: הגשר מבצע את מה שהחלונית של 0.13 שולחת. resize-image הופך ל־picture.size באחוזים, resize-columns ל־table.columnWidth לשתי העמודות שליד הקו (רוחב הטבלה נשאר), move-mark ל־references.moveNote, ו־header פותח את עריכת הכותרת או השוליים התחתונים. נבדק ב־wordcraft-cli; בחלון עצמו לא נבדק | `tests/page_edit_check.py` |
| `pane.prefs` | העדפות החלונית והכלים נשמרות יחד (גופנים אחרונים, הגדרות, חיפוש) | לא נבדק |  | 29.12: src/shared/prefs.js של 0.13; shell-src/shell.js שומר אותן ב־localStorage של המעטפת ושולח לחלונית ב־prefs. shell.cjs: pane prefs kept by the shell – צריך דפדפן | `tests/shell.cjs` |

## כלים

איפה: office-0.13/src/features/*/window, shell-src/checks.js, bridge/edits.py, bridge/marks.py

| מזהה | תכונה | מצב | גודל | עדות | בדיקה |
|---|---|---|---|---|---|
| `tools.find-replace` | חיפוש והחלפה | יש |  | shell.cjs: panel find; edits_check.py: replace | `tests/edits_check.py` |
| `tools.clean` | ניקוי הטקסט | יש |  | tools_check.py: כל כללי הניקוי (tools.js) רצים ב־node על מה שהגשר שולח, ועוברים ב־Edits וב־wordcraft-cli – הטקסט שיוצא הוא בדיוק מה שהכלי התכוון אליו, בגוף, בתאים, בהערות ובהערה בתוך הערה, כולל פסקאות ריקות ברצף (בגוף ובתא), ומעבר עמוד שעומד ביניהן נשאר; מסמך מלוכלך, הדוגמה (100 תיקונים) ומסמך העומס. החלון עצמו: shell.cjs | `tests/tools_check.py` |
| `tools.brackets-notes` | סוגריים להערה ובחזרה, עם עיצוב | יש |  | edits_check.py: text to a note, its system and bold, a note to text | `tests/edits_check.py` |
| `tools.polish` | ליטוש פסקה | יש |  | edits_check.py: polish; shell.cjs: polish sent | `tests/edits_check.py` |
| `tools.index` | ערכים למפתח העניינים | יש |  | edits_check.py: index entries | `tests/edits_check.py` |
| `tools.notes-list` | רשימת הערות | חלקי | S | shell.cjs: החלונית נפתחת ויש בה טקסט; התוכן לא נבדק | `tests/shell.cjs` |
| `tools.small` | מילים ראשונות, תווים מיוחדים, תאריך עברי | חלקי | S | tools_check.py: מילים ראשונות – שתי מילים מודגשות בכל פסקה שבגוף, עד WordCraft, והטקסט לא השתנה (3 מסמכים); shell.cjs: החלונות נפתחים, התאריך נשלח בעברית; תווים מיוחדים – לא נבדקו לפי תוצאה | `tests/tools_check.py` |
| `tools.print-check` | בדיקה לפני הדפסה: גרש וגרשיים בשתי צורות | חלקי | S | tools_check.py: התיקון של גרש וגרשיים בשתי צורות (checks.js) מגיע ל־WordCraft ולא נוגע בשום דבר אחר. shell.cjs פותח את החלונית בלבד | `tests/tools_check.py` |
| `tools.inner-note-create` | יצירת הערה בתוך הערה מהלשונית | יש |  | roshem.patch (29.12): references.innerNote וכפתור "הערה בתוך הערה" בלשונית רושם; הגשר קורא את התוצאה כהערה פנימית של המערכת. לא נוסה ביד בחלון | `tests/inner_note_check.py` |
| `tools.move-mark` | הזזת ציון של הערה למקום אחר | יש |  | roshem.patch (29.12): references.moveNote ו"לקיחת הציון" / "הצבת הציון כאן" בלשונית רושם; ההערה שומרת טקסט ומערכת, ביטול אחד. לא נוסה ביד בחלון | `tests/inner_note_check.py` |
| `tools.sources` | מראי מקומות: הפסוקים, הדפים והסימנים שכתובים בחיבור, לפי סדר הספרים, ומעבר לכל אחד | חלקי | M | מרושם אופיס 0.13 (shared/sources.js, ובחלונית "נתוני החיבור" של stats). features_check.py: פסוקים, דפים וסימנים לפי סדר הספרים, גם מההערות; מקום שכתוב פעמיים – פעם אחת עם שני המופעים; כל מעבר מסמן ב־WordCraft בדיוק את המקור; החלונית (על דף מדומה) – כפתור לכל מקום, ולחיצה שולחת אותו. חסר: מפתח המקורות בסוף העימוד עם מספרי העמודים – צריך את החלונית של 0.13 (sourceindex). לא נפתח בדפדפן | `tests/features_check.py` |
| `tools.stats` | נתוני החיבור: מילים, אותיות והערות, לפי מערכת ולפי פרק | יש |  | מרושם אופיס 0.13 (features/stats). features_check.py: מילים ואותיות של הטקסט ושל כל מערכת והערות לכל מערכת – כמו בספירה עצמאית; פרקים לפי כותרות, ההערות של כל פרק, והפרקים יחד הם כל הטקסט; החלונית (על דף מדומה) – שורה לכל מערכת ולכל פרק. לא נפתח בדפדפן | `tests/features_check.py` |
| `tools.typed-notes` | הערות שהוקלדו ביד: סימנים כמו (א) בטקסט ורשימה בהמשך הופכים להערות אמיתיות במקומן | יש |  | מרושם אופיס 0.13 (features/typed-notes). features_check.py: (א) בטקסט ורשימה אחריו, וגם ספרות עיליות – כל סימן הופך להערה במקומו, במערכת שנבחרה, דרך Edits ו־wordcraft-cli; הרשימה יורדת, וכל שאר הטקסט אות באות; החלון (על דף מדומה) שולח את אותו שינוי. לא נפתח בדפדפן | `tests/features_check.py` |
| `tools.split-notes` | הפרדת ההערות של מסמך Word רגיל למערכות, לפי ציון, צבע, גופן או תחילת ההערה | יש |  | מרושם אופיס 0.13 (features/split-notes, החלק של החלון; הפעולה במסמך נכתבה מחדש בגשר: Edits.split). features_check.py: הערות בצבע אחר במסמך Word רגיל עוברות למערכת חדשה ("רושם – ..." בצבע שלה) או לקיימת, השאר נשארות, ושום אות לא השתנתה; החלון מציע ושולח את אותה חלוקה. הציון לא נצבע בצבע המערכת (כמו בהערה של מערכת מ־WordCraft עצמו). לא נפתח בדפדפן | `tests/features_check.py` |
| `tools.help` | מדריך בסרגל הצד, עם חיפוש (F1) | יש |  | מרושם אופיס 0.13 (features/help: החלונית והחיפוש); הנושאים נכתבו מחדש לכפתורים של רושםקראפט. features_check.py: חיפוש מוצא נושאים, אותו דבר עם ניקוד, שתי מילים – רק נושאים שיש בהם את שתיהן; כל שם של כפתור שבמרכאות קיים בסרגל הצד או בממשק העברי של WordCraft, וכל מקש שמוזכר קיים; החלונית (על דף מדומה) מציגה הכול, ואחרי חיפוש רק מה שנמצא. לא נפתח בדפדפן | `tests/features_check.py` |
| `tools.notes-desk` | שולחן ההערות: כל ההערות ברצף עם המילים שהן עליהן, עריכה במקום, שינוי מקום, והעברה של כמה למערכת אחרת | יש |  | מרושם אופיס 0.13 (features/notes-desk, החלון; השינויים עוברים בגשר: Edits.change, Edits.move_note דרך references.moveNote, Edits.split). features_check.py: שורה לכל הערה במספר שלה במערכת, עם הפרק והמילים שלפני הציון ואחריו; עריכה במקום משנה רק את ההערה; הציון עובר אל אחרי המילה שנבחרה וההערה שומרת טקסט ומערכת; כמה הערות עוברות יחד למערכת אחרת; החלון (על דף מדומה) – כתיבה בשדה ולחיצה על מילה שולחות את אותם שינויים. לא נפתח בדפדפן; גלילה ומקשים (Ctrl+חץ) לא נבדקו | `tests/features_check.py` |

## בדיקות ושיטה

איפה: tests/, tools/, docs/, AGENTS.md

| מזהה | תכונה | מצב | גודל | עדות | בדיקה |
|---|---|---|---|---|---|
| `method.check` | פקודת בדיקה אחת: python3 tools/check.py | יש |  | tools/check.py (29.12); ok / FAIL / SKIP עם סיבה. 31.12: רץ כולו ב־GitHub (checks.yml) על כל בקשת מיזוג, ודילוג בגלל כלי חסר הוא שם כישלון | `tools/check.py` |
| `method.catalog` | קטלוג תכונות וטבלת כיסוי | יש |  | docs/catalog.json ← tools/catalog.py ← docs/catalog.md | `tools/catalog.py` |
| `method.stress` | מסמך עומס: מילים ארוכות, מיושר, עם הערות | יש |  | samples/מילים-ארוכות.docx מ־tests/stress_make.py | `tests/stress_check.py` |
| `method.gui-tests` | בדיקות החלון (Windows) רצות אוטומטית | יש | M | 30.12, סבב 8: window-tests.yml מתקין ב־GitHub (windows-latest) את המתקין שנבנה ומריץ את inside_check.py, pane.cjs ו־focus_check.cjs; שלושתן עברו שם על 20261230.3, והצילומים והיומנים נשמרים; בדיקה שדולגה היא שם כישלון. windows_check, hebrew_ui, embed_try, channel ו־notecost נשארו ידניות | `tests/window_setup_check.py` |
| `method.chrome-tests` | בדיקות Chrome בלי חלון (shell.cjs) על כל מחשב | יש | S | 31.12: shell.cjs ו־shapes_pane.cjs עוברות ב־Linux עם Chrome ו־puppeteer-core, ורצות ב־GitHub (checks.yml) על כל בקשת מיזוג | `tests/shell.cjs` |
| `method.real-use` | הקלדה ועכבר ביד, הדפסה מהחלון, מסמכים אמיתיים | לא נבדק |  | WORDCRAFT-TRY.md 29.12: לא נבדק | – |
| `method.page-compare` | השוואת עמודים מ־PDF (ציון <n> מול הערה #n) | חלקי | S | compare_pages.py: ציון בסוף שורה לפני הערה בשורה הבאה נקרא כהערה (n\s*# בולע שורה חדשה); stress_check.py עוקף | – |
| `method.license` | החלטת רישיון לחלק של רושם אופיס לפני הפצה | חסר | S | NOTICE.md: לא נקבע רישיון לקבצים של YYA_STAR, וכל הזכויות שמורות; הבחירה של בעל הפרויקט. הרישיונות של הספריות והגופנים, ומקור הגופן Taamey Frank: ב־office-0.13/engine/source/vendor, ובתוכנה המותקנת בתיקייה licenses (window_setup_check.py) | – |
| `method.shared` | ספרייה משותפת לשלוש התוכנות, בעותק נעול | יש |  | 1.1.2027: shared/ ו־tests/shared מהמאגר של רושם, עם LOCK.json. שינוי ביד, שם כפול חדש וייבוא חסר עוצרים את build-pane.py. עדיין לא בשימוש בחלונית: החיפוש עובר אליה בפריט 15 | `tests/shared_copy_check.py` |

