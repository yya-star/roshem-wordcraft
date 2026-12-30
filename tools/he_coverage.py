"""כיסוי הממשק העברי של WordCraft: python3 tools/he_coverage.py [--src DIR] [--i18n DIR] [--strict] [--list] [--area X] [--lint] [--merge-into DIR]

אוסף מקוד המקור של WordCraft (crates/ui-egui, crates/engine) את המחרוזות האנגליות שהממשק מציג,
ומשווה אותן לכל מקורות העברית: הקטלוג של craft-i18n (locales/he/common.tsv ו־wordcraft.tsv)
והקבצים שלנו wordcraft/he-app.txt ו־he-plural.txt. מדפיס כיסוי לפי אזור, ועם --list גם את מה שחסר.

  --src DIR        עץ המקור של WordCraft (ברירת מחדל: WORDCRAFT_SRC, אחר כך wordcraft/src כמו ב־build.sh)
  --i18n DIR       עותק craft-i18n (ברירת מחדל: CRAFT_I18N_DIR, אחר כך wordcraft/craft-i18n כמו ב־build.sh).
                   במחשב של המשתמש: התיקייה שהבנייה באמת קוראת, שאולי כבר מוזגו אליה he-extra ו־he-lib
  --framework      גם המילים של craft-libs (חלונות, תפריטים ופקודות של המסגרת); --craft-libs DIR לעותק אחר
  --strict         הכול (--probable ו־--framework), ויוצא ב־1 אם חסרה עברית למחרוזת אחת, או אם אי אפשר לבדוק
  --program FILE   בודק את רשימת NOT_SHOWN מול התוכנה הבנויה (wordcraft או wordcraft.exe): סדרת מילים
                   שרשומה כ"לא מוצגת" ובכל זאת נמצאת בתוכנה היא כישלון
  --list           גם רשימת המחרוזות שאין להן עברית, לפי אזור
  --area X         רק אזורים שמתחילים ב־X (ribbon, file, options, dialogs:font ...)
  --probable       גם מחרוזות "כנראה מוצגות" (מילים בקוד הממשק שעוברות ל־tl! דרך משתנה)
  --json FILE      כל המחרוזות (אזור, אנגלית, עברית) לקובץ JSON, לעבודה בכלים אחרים
  --lint           רק בדיקת התקינות של קובצי he-*.txt (בלי קוד המקור)
  --merge-into DIR כותב את השורות של he-app.txt ו־he-plural.txt לתוך DIR/locales/he/wordcraft.tsv
                   (מחליף שורה קיימת עם אותו מפתח, ומוסיף בסוף את השאר; הרצה חוזרת לא משכפלת)

יוצא ב־1 רק אם יש שורה פגומה בקובצי he-*.txt: מצייני מקום ({name}) או "…" בסוף שונים בין האנגלית לעברית,
אותו מפתח פעמיים עם עברית אחרת, עברית ריקה, תו בקרה או לוכסן הפוך שהקטלוג דוחה. כיסוי חסר הוא כישלון רק עם --strict.

מה --strict לא סופר, והפלט אומר כמה: NOT_INTERFACE (מחרוזות בקוד הממשק שאינן ממשק), NOT_SHOWN ו־NOT_BUILT
(מילים של המסגרת ש־WordCraft לא מציג), הודעות השגיאה של הפקודות (הן עונות גם לסקריפטים, ובממשק מתורגמות
רק אלה שיש להן שורה), והודעות של המנוע שיש בהן חלק משתנה (format!): הן נשארות באנגלית, חוץ מ־ENGINE_SENTENCES.
גם מילים בקוד הממשק שמתחילות באות קטנה או בספרה לא נספרות אם הן לא עוברות בתרגום, ונכתבות עם --list.
בלי מספר בפלט: שמות וקיצורים (SAME, CODES, BUILTIN_NUMBERED), "bad parameters" (רק סקריפטים מקבלים אותן), ומה שבתוך יומן,
JSON ותבנית format! שלא נמסרת ישר לתצוגה (NOT_UI). רשימת NOT_SHOWN נבדקת מול התוכנה הבנויה רק עם --program.
הודעות ההתקדמות של מנגנון העדכון של המסגרת (updater.rs) לא נסרקות: הבדיקה לעדכונים כבויה בגרסה שלנו.

he-extra.txt ו־he-lib.txt כתובים לפי מיקום ברשימה שנוצרה פעם במחשב של המשתמש (שורה בלי אנגלית / מספר|עברית),
והרשימה עצמה לא נשמרה בחבילה. לכן אי אפשר לדעת לאיזו מחרוזת שייכת כל שורה: הכלי בודק רק את הצורה שלהן.
הן נכנסות לבנייה רק אם כבר מוזגו לעותק craft-i18n שהבנייה קוראת (--i18n שלו יראה אותן).
"""
import argparse
import json
import os
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HE = ROOT / 'wordcraft'
ARROW = '⇒'
# עברית: one, two, other (CLDR); שורת @plural בקטלוג צריכה שלוש צורות
HE_FORMS = 3


# ---------- קריאת הקטלוג כמו craft-i18n (crates/i18n/src/catalog.rs)
def placeholders(text):
    """מצייני המקום {name} ממוינים: מותר לשנות את הסדר, לא את הקבוצה."""
    names, rest = [], text
    while '{' in rest:
        _, after = rest.split('{', 1)
        if '}' not in after:
            break
        name, rest = after.split('}', 1)
        names.append(name)
    return sorted(names)


def unescape(text):
    out, i = [], 0
    while i < len(text):
        c = text[i]
        if c != '\\':
            out.append(c)
            i += 1
            continue
        nxt = text[i + 1:i + 2]
        if nxt not in ('n', 't', '\\'):
            raise ValueError(f'unknown escape \\{nxt}' if nxt else 'trailing backslash')
        out.append({'n': '\n', 't': '\t', '\\': '\\'}[nxt])
        i += 2
    return ''.join(out)


def escape(text):
    return text.replace('\\', '\\\\').replace('\n', '\\n').replace('\t', '\\t')


def has_control(text):
    return any((ord(c) < 32 or 0x7f <= ord(c) < 0xa0 or c == '\ufeff') and c != '\t' for c in text)


def row_problem(context, source, translation, forms=HE_FORMS):
    """הבעיה שבגללה האפליקציה הייתה מדלגת על השורה (ומציגה אנגלית), או None."""
    if not source or not translation:
        return 'empty source text or translation'
    if context == '@plural':
        en = source.split('|')
        if len(en) != 2 or not all(en) or placeholders(en[0]) != placeholders(en[1]):
            return 'plural source must be one|other with the same placeholders'
        tr = translation.split('|')
        if len(tr) != forms or not all(tr):
            return f'expected {forms} nonempty plural forms'
        if any(placeholders(f) != placeholders(en[1]) for f in tr):
            return 'plural form placeholders differ from the source text'
        return None
    if context.startswith('@') and context not in ('@id', '@msg'):
        return f'unknown reserved context {context}'
    if context == '@id':
        return None
    if placeholders(source) != placeholders(translation):
        return 'placeholders differ from the source text'
    if source.endswith('…') != translation.endswith('…'):
        return 'trailing … differs from the source text'
    return None


def read_catalog(path):
    """{(context, source): translation}; שורה כפולה – הראשונה נשמרת, כמו באפליקציה."""
    rows, problems = {}, []
    if not path.is_file():
        return rows, problems
    text = path.read_text(encoding='utf-8-sig')
    for n, line in enumerate(text.split('\n'), 1):
        line = line.rstrip('\r')
        if not line or line.startswith('#'):
            continue
        cols = line.split('\t')
        if len(cols) != 3:
            problems.append(f'{path.name}:{n}: {len(cols)} columns')
            continue
        try:
            ctx, src, tr = map(unescape, cols)
        except ValueError as e:
            problems.append(f'{path.name}:{n}: {e}')
            continue
        why = row_problem(ctx, src, tr)
        if why:
            problems.append(f'{path.name}:{n}: {why}')
        elif (ctx, src) in rows:
            problems.append(f'{path.name}:{n}: defined twice')
        else:
            rows[(ctx, src)] = tr
    return rows, problems


# ---------- הקבצים שלנו
def read_project(he_dir=HE):
    """השורות עם מפתח (he-app, he-plural) כשורות קטלוג, ורשימת הבעיות (FAIL) ואזהרות."""
    rows, origin, problems, warnings = {}, {}, [], []

    def add(key, tr, where):
        if key in rows and rows[key] != tr:
            problems.append(f'{where}: "{key[1]}" again with other Hebrew (first at {origin[key]})')
        elif key in rows:
            warnings.append(f'{where}: "{key[1]}" again, same Hebrew (first at {origin[key]})')
        else:
            rows[key], origin[key] = tr, where

    app = he_dir / 'he-app.txt'
    for n, line in enumerate(app.read_text(encoding='utf-8-sig').split('\n'), 1):
        line = line.rstrip('\r')
        where = f'he-app.txt:{n}'
        if not line.strip():
            continue
        parts = line.split(ARROW)
        if len(parts) != 2:
            problems.append(f'{where}: expected English{ARROW}Hebrew, found {len(parts) - 1} arrows')
            continue
        en, he = parts
        if '\t' in line or has_control(line):
            problems.append(f'{where}: tab or control character')
            continue
        if '\\' in line:
            try:
                en, he = unescape(en), unescape(he)
            except ValueError as e:
                problems.append(f'{where}: {e}')
                continue
        if en != en.strip() or he != he.strip():
            warnings.append(f'{where}: space at the start or end')
        why = row_problem('', en, he)
        if why:
            problems.append(f'{where}: {why}: {en!r} {ARROW} {he!r}')
            continue
        add(('', en), he, where)

    plural = he_dir / 'he-plural.txt'
    for n, line in enumerate(plural.read_text(encoding='utf-8-sig').split('\n'), 1):
        line = line.rstrip('\r')
        where = f'he-plural.txt:{n}'
        if not line.strip():
            continue
        parts = line.split(ARROW)
        # one⇒other⇒עברית-אחד⇒עברית-רבים, או עם צורת "שניים" באמצע (שלוש צורות)
        if len(parts) not in (4, 5):
            problems.append(f'{where}: expected one{ARROW}other{ARROW}Hebrew one{ARROW}[two{ARROW}]Hebrew other')
            continue
        en = parts[:2]
        he = parts[2:] if len(parts) == 5 else [parts[2], parts[3], parts[3]]
        why = row_problem('@plural', '|'.join(en), '|'.join(he))
        if why:
            problems.append(f'{where}: {why}')
            continue
        add(('@plural', '|'.join(en)), '|'.join(he), where)

    # שורות לפי מיקום: אפשר לבדוק רק שאינן ריקות ושאין מספר כפול
    extra = (he_dir / 'he-extra.txt').read_text(encoding='utf-8-sig').rstrip('\n').split('\n')
    for n, line in enumerate(extra, 1):
        if not line.rstrip('\r').strip():
            problems.append(f'he-extra.txt:{n}: empty Hebrew')
    lib = he_dir / 'he-lib.txt'
    seen = {}
    for n, line in enumerate(lib.read_text(encoding='utf-8-sig').split('\n'), 1):
        line = line.rstrip('\r')
        if not line:
            continue
        m = re.fullmatch(r'(\d+)\|(.*)', line)
        if not m or not m.group(2).strip():
            problems.append(f'he-lib.txt:{n}: expected number|Hebrew')
            continue
        k = int(m.group(1))
        if k in seen and seen[k] != m.group(2):
            problems.append(f'he-lib.txt:{n}: number {k} again with other Hebrew')
        seen[k] = m.group(2)
    return rows, origin, problems, warnings


def unkeyed_counts(he_dir=HE):
    lines = lambda p: [l for l in p.read_text(encoding='utf-8-sig').split('\n') if l.strip()]
    return len(lines(he_dir / 'he-extra.txt')), len(lines(he_dir / 'he-lib.txt'))


# ---------- קוד המקור של WordCraft
RAW = re.compile(r'(?:b?r(#*)")')


def lex(src):
    """המחרוזות בקוד (טקסט, התחלה, סוף) וקוד "מוסתר": הערות ותוכן מחרוזות מוחלפים ברווחים/x, כדי שחיפוש בקוד לא ייפול בתוכם."""
    out, lits, i, n = [], [], 0, len(src)
    while i < n:
        c = src[i]
        if src.startswith('//', i):
            j = src.find('\n', i)
            j = n if j < 0 else j
            out.append(' ' * (j - i))
            i = j
        elif src.startswith('/*', i):
            depth, j = 1, i + 2
            while j < n and depth:
                if src.startswith('/*', j):
                    depth, j = depth + 1, j + 2
                elif src.startswith('*/', j):
                    depth, j = depth - 1, j + 2
                else:
                    j += 1
            out.append(re.sub(r'[^\n]', ' ', src[i:j]))
            i = j
        elif c in 'rb' and (i == 0 or not (src[i - 1].isalnum() or src[i - 1] == '_')) and RAW.match(src, i) and (c == 'r' or src[i + 1] == 'r'):
            m = RAW.match(src, i)
            close = '"' + m.group(1)
            start = m.end()
            j = src.find(close, start)
            j = n if j < 0 else j
            lits.append((src[start:j], start, j))
            out.append(src[i:start] + re.sub(r'[^\n]', 'x', src[start:j]) + close)
            i = j + len(close)
        elif c == '"' or (c == 'b' and src.startswith('b"', i) and (i == 0 or not src[i - 1].isalnum())):
            start = i + (2 if c == 'b' else 1)
            j, buf = start, []
            while j < n and src[j] != '"':
                if src[j] == '\\' and j + 1 < n:
                    e = src[j + 1]
                    if e == 'n':
                        buf.append('\n')
                    elif e == 't':
                        buf.append('\t')
                    elif e == '\n':
                        # המשך שורה: הרווחים בתחילת השורה הבאה נבלעים
                        k = j + 2
                        while k < n and src[k] in ' \t\n':
                            k += 1
                        j = k
                        continue
                    elif e == 'u' and src[j + 2:j + 3] == '{':
                        k = src.index('}', j)
                        buf.append(chr(int(src[j + 3:k], 16)))
                        j = k + 1
                        continue
                    else:
                        buf.append(e)
                    j += 2
                    continue
                buf.append(src[j])
                j += 1
            lits.append((''.join(buf), start, j))
            out.append(src[i:start] + re.sub(r'[^\n]', 'x', src[start:j]) + '"')
            i = j + 1
        elif c == "'" and re.match(r"'(\\.|[^\\'])'|'\\u\{[0-9a-fA-F]+\}'", src[i:i + 12]):
            m = re.match(r"'(\\u\{[0-9a-fA-F]+\}|\\.|[^\\'])'", src[i:])
            out.append("'x'" + ' ' * (m.end() - 3))
            i += m.end()
        else:
            out.append(c)
            i += 1
    return lits, ''.join(out)


def balanced_end(code, open_at):
    """המקום שאחרי הסוגר המתאים לסוגר שב־open_at (בקוד המוסתר, אין בו מחרוזות)."""
    pairs = {'(': ')', '[': ']', '{': '}'}
    stack = [pairs[code[open_at]]]
    i = open_at + 1
    while i < len(code) and stack:
        c = code[i]
        if c in pairs:
            stack.append(pairs[c])
        elif stack and c == stack[-1]:
            stack.pop()
        i += 1
    return i


def test_ranges(code):
    """קוד בדיקות בתוך קובץ: מה שאחרי #[cfg(test)] (מודול, פונקציה או בלוק)."""
    ranges = []
    for m in re.finditer(r'#\[cfg\((?:test|all\(test[^\]]*)\)\]', code):
        j = m.end()
        semi, brace = code.find(';', j), code.find('{', j)
        if brace < 0 or (0 <= semi < brace):
            ranges.append((m.start(), semi + 1))
        else:
            ranges.append((m.start(), balanced_end(code, brace)))
    return ranges


def args_of(code, open_at):
    """הארגומנטים ברמה העליונה של קריאה: [(התחלה, סוף)]."""
    end = balanced_end(code, open_at)
    out, depth, start = [], 0, open_at + 1
    for i in range(open_at + 1, end - 1):
        c = code[i]
        if c in '([{':
            depth += 1
        elif c in ')]}':
            depth -= 1
        elif c == ',' and depth == 0:
            out.append((start, i))
            start = i + 1
    out.append((start, end - 1))
    return [(a, b) for a, b in out if code[a:b].strip()]


def literal_arg(code, lits_at, span):
    """הטקסט אם הארגומנט הוא מחרוזת אחת בלבד (אפשר עם & לפניה)."""
    a, b = span
    text = code[a:b].strip().lstrip('&').strip()
    for (val, s, e) in lits_at:
        if a <= s and e <= b:
            inner = code[a:b]
            # רק המחרוזת: בלי קריאה, חיבור או format סביבה
            if re.fullmatch(r'\s*&?\s*(?:b?r#*)?"x*"#*\s*', inner.replace('\n', ' ')):
                return val
            return None
    return None


# קריאות לתרגום: שם → אילו ארגומנטים הם טקסט אנגלי, ובאיזה הקשר
CALLS = {
    'tl!': ('plain', [0]),
    't': ('plain', [0]),
    'tr': ('plain', [1]),
    'tc': ('context', [0, 1]),
    'trc': ('context', [1, 2]),
    'get': ('context', [0, 1]),
    'tn': ('plural', [1, 2]),
    'location': ('location', [0]),
    'prefixed': ('prefixed', [0, 1]),
}
CALL_RE = re.compile(r'(?<![\w.])(?:(?:crate|super)::)?(?:i18n::)?(tl!|tc|trc|tn|location|prefixed)\s*\(|(?<![\w.])(?:crate::|super::)?i18n::(t|tr|get)\s*\(|(?<![\w.:])(t)\s*\(')
# מאקרו וקריאות שהטקסט בהן אינו ממשק: יומן, שגיאות למתכנת, JSON לערוץ השליטה, תבניות format בלי תרגום
NOT_UI = re.compile(r'(?<![\w])(?:log::\w+!|(?:e?println|e?print|panic|unreachable|todo|unimplemented|debug_assert\w*|assert\w*|write|writeln|format|format_args|json|concat|include_str|include_bytes|env|option_env|matches|warn|error|info|debug|trace)!|\.expect|\.context|\.with_context|\.unwrap_or_else|anyhow!|bail!)\s*\(')


# format! שנמסר ישר למה שמציג אותו ("{} results"): הוא לא עובר בתרגום, ולכן חסר גם אם יש שורה כזאת בקטלוג (ההקשר @format)
SHOWN_FORMAT = re.compile(r'(?:\b(?:Text|Label|Span|Notice)::(?:new|from)\(|\.(?:label|tooltip|status|status_long)\()[^"();]{0,80}?format!\(\s*"')


def area_of(rel):
    """האזור בממשק לפי הקובץ."""
    p = rel.replace('\\', '/')
    stem = Path(p).stem
    if p.startswith('crates/engine'):
        return 'engine:' + stem
    p = p[len('crates/ui-egui/src/'):]
    if p.startswith('ribbon') or p in ('equation_tab.rs', 'wordart_menus.rs', 'mini_toolbar.rs') or p.startswith('mini_toolbar/'):
        return 'ribbon:' + stem
    if p.startswith(('backstage', 'print_page', 'printing', 'save_types', 'file_dialogs', 'file_browser', 'documents', 'open_with')):
        return 'file:' + stem
    if p.startswith(('options', 'prefs', 'language_packs', 'theme')):
        return 'options:' + stem
    if p.startswith('dialogs'):
        return 'dialogs:' + stem
    if p.startswith('chrome') or p.startswith('app/') or p in ('app.rs', 'windows.rs', 'window_ui.rs'):
        return 'chrome:' + stem
    if p.startswith('roshem'):
        return 'roshem'
    if p.startswith('panes') or p.endswith('_pane.rs') or p.startswith('a11y'):
        return 'panes:' + stem
    return 'other:' + stem


def rust_files(base):
    for p in sorted(base.rglob('*.rs')):
        rel = p.as_posix()
        if '/tests/' in rel or p.name in ('tests.rs', 'test_harness.rs') or p.stem.endswith('_tests') or 'stories' in p.stem or '/i18n/audit.rs' in rel or '/benches/' in rel:
            continue
        yield p


class Found:
    def __init__(self):
        # (הקשר, אנגלית) → {אזורים}; הקשר '' רגיל, '@plural' לספירה, אחר – הקשר של tc
        self.keys = defaultdict(set)
        self.where = {}
        self.probable = defaultdict(set)
        # הודעות של המנוע שיש בהן חלק משתנה; לא נספרות, רק נכתב כמה הן
        self.changing = []
        # מילים בקוד הממשק שלא נראות כמו כיתוב (מתחילות באות קטנה): {אנגלית: מקום}. לא נספרות, רק נכתבות
        self.odd = {}

    def add(self, ctx, text, area, where, probable=False):
        target = self.probable if probable else self.keys
        target[(ctx, text)].add(area)
        self.where.setdefault((ctx, text), where)


def english_words(s):
    """יש מה לתרגם: לפחות מילה אנגלית אחת מחוץ למצייני המקום."""
    s = re.sub(r'\{[^}]*\}', ' ', s)
    return bool(re.search(r'[A-Za-z]{2,}', s))


def looks_like_label(s):
    """טקסט שנראה כמו כיתוב בממשק ולא כמו מזהה, נתיב או קוד."""
    if not s or len(s) > 300 or not re.match(r'[A-Z(…]', s) or not english_words(s):
        return False
    if re.search(r'::|\{:|\{\}|\.rs\b|^[A-Z][A-Z0-9_]+$|https?:|\\|/[a-z]|\.[a-z]{2,4}$', s):
        return False
    if re.fullmatch(r'[A-Za-z0-9]+(?:[._][A-Za-z0-9]+)+', s):
        return False
    if ' ' not in s and re.search(r'[a-z][A-Z]', s):
        # CamelCase: שם של טיפוס או מקש (PageUp), לא כיתוב
        return False
    return True


def disabled_reasons(files):
    """[(סיבה, מקום)]: מה שפקודה כבויה אומרת ברמז של הכפתור.

    הסיבות מתחילות באות קטנה (not in a table), ולכן אי אפשר לזהות אותן לפי הצורה. לוקחים כל משפט שבתוך .when(…)
    או בפונקציה שמחזירה Option<&'static str>, וגם את הקבועים שהם מחזירים.
    """
    consts, spans, out = {}, [], []
    for rel, text, code, lits, skip in files:
        line_of = lambda pos: text.count('\n', 0, pos) + 1
        for m in re.finditer(r"\bconst (\w+)\s*:\s*&(?:'static )?str\s*=\s*\"", code):
            consts.update((m.group(1), (v, f'{rel}:{line_of(s)}')) for v, s, _ in lits if s == m.end() and ' ' in v)
        for m in re.finditer(r"\.when\s*\(|\bfn \w+[^{;]*->\s*Option<&'static str>\s*\{", code):
            if not any(a <= m.start() < b for a, b in skip):
                spans.append((rel, line_of, code, lits, m.end(), balanced_end(code, m.end() - 1)))
    for rel, line_of, code, lits, a, b in spans:
        out += [consts[name] for name in re.findall(r'\b[A-Z][A-Z0-9_]+\b', code[a:b]) if name in consts]
        for (val, s, e) in lits:
            # תבנית של match או השוואה היא ערך ולא סיבה, וסיבה היא תמיד משפט (עם רווח)
            before, after = code[max(0, s - 8):s - 1].rstrip(), code[e + 1:e + 6].lstrip()
            if a <= s < b and ' ' in val and english_words(val) and not after.startswith(('=>', '|', '==')) and not before.endswith(('|', '==', '!=')):
                out.append((val, f'{rel}:{line_of(s)}'))
    return out


def status_messages(files):
    """הודעות שהמנוע שם בשורת המצב (session.status), במישרין, דרך משתנה או בזרועות של match: [(הודעה קבועה, מקום)],
    ואחריהן ההודעות שיש בהן חלק משתנה."""
    out, changing = [], []
    for rel, text, code, lits, skip in files:
        named = defaultdict(set)
        for m in re.finditer(r"\b(?:const|let) (\w+)\s*(?::\s*&(?:'static )?str)?\s*=\s*(\"|match\b[^;{]*\{)", code):
            if m.group(2) == '"':
                named[m.group(1)].update(v for v, s, _ in lits if s == m.end())
            else:
                b = balanced_end(code, m.end() - 1)
                named[m.group(1)].update(v for v, s, _ in lits if m.end() <= s < b and code[:s - 1].rstrip().endswith('=>'))
        for m in re.finditer(r'\.status\s*=(?!=)|(?<!fn )\blocked\(s,', code):
            if any(a <= m.start() < b for a, b in skip):
                continue
            end = m.end()
            while end < len(code) and code[end] not in ';)]}':
                end = balanced_end(code, end) if code[end] in '([{' else end + 1
            # מה שבתוך format! מכיל חלק משתנה; הוא נספר בנפרד (engine_messages)
            filled = [(f.start(), balanced_end(code, f.end() - 1)) for f in re.finditer(r'\bformat!\s*\(', code[:end]) if f.start() >= m.end()]
            changing += [v for v, s, _ in lits if any(a <= s < b for a, b in filled)]
            found = [v for v, s, _ in lits if m.end() <= s < end and not any(a <= s < b for a, b in filled)]
            found += sorted(v for name in set(re.findall(r'\b\w+\b', code[m.end():end])) if name in named for v in named[name])
            out += [(v, f'{rel}:{text.count(chr(10), 0, m.start()) + 1}') for v in found if ' ' in v and english_words(v)]
    return out, changing


def scan(src_root):
    found = Found()
    reasons, command_ids = [], set()
    ui = src_root / 'crates/ui-egui/src'
    engine = src_root / 'crates/engine/src'
    for base in (ui, engine):
        for path in rust_files(base):
            rel = path.relative_to(src_root).as_posix()
            text = path.read_text(encoding='utf-8')
            lits, code = lex(text)
            skip = test_ranges(code)
            in_test = lambda pos: any(a <= pos < b for a, b in skip)
            area = area_of(rel)
            line_of = lambda pos: text.count('\n', 0, pos) + 1
            direct = set()
            # הקריאות לתרגום; ב־engine אין תרגום (הוא לא תלוי בממשק), ו־t( שם הוא פונקציה אחרת
            for m in CALL_RE.finditer(code if base == ui else ''):
                name = m.group(1) or m.group(2) or m.group(3)
                if in_test(m.start()):
                    continue
                open_at = m.end() - 1
                kind, idx = CALLS[name]
                spans = args_of(code, open_at)
                vals = [literal_arg(code, lits, spans[i]) if i < len(spans) else None for i in idx]
                where = f'{rel}:{line_of(m.start())}'
                if kind == 'plain' and vals[0] is not None:
                    found.add('', vals[0], area, where)
                elif kind == 'context' and vals[1] is not None:
                    found.add(vals[0] or '', vals[1], area, where)
                elif kind == 'plural' and None not in vals:
                    found.add('@plural', '|'.join(vals), area, where)
                elif kind == 'location' and vals[0] is not None:
                    for seg in vals[0].split(' › '):
                        found.add('', seg, area, where)
                elif kind == 'prefixed' and vals[0] is not None:
                    found.add('', vals[0], area, where)
                    found.add('', vals[0] + ' {action}', area, where)
                    if vals[1]:
                        found.add('', vals[1], area, where)
                for sp in spans:
                    direct.update(s for (_, s, e) in lits if sp[0] <= s < sp[1])
            # הפקודות: התווית והמיקום ברצועת הכלים (Home › Font)
            for m in re.finditer(r'CommandSpec::new\s*\(', code):
                if in_test(m.start()):
                    continue
                spans = args_of(code, m.end() - 1)
                if len(spans) < 3:
                    continue
                command_ids.add(literal_arg(code, lits, spans[0]))
                label, loc = literal_arg(code, lits, spans[1]), literal_arg(code, lits, spans[2])
                where = f'{rel}:{line_of(m.start())}'
                tab = (loc or 'Editing').split(' › ')[0] or 'Editing'
                if label:
                    found.add('', label, 'commands:' + tab, where)
                for seg in (loc or '').split(' › '):
                    if seg:
                        found.add('', seg, 'commands:' + tab, where)
            # שמות של ערכים במנוע שהממשק מציג דרך tl!(x.label()) (צבע הנייר באפשרויות, סינון במיזוג דואר)
            if base == engine:
                for m in re.finditer(r"fn label\(&?self\)\s*->\s*&'static str\s*\{", code):
                    if in_test(m.start()):
                        continue
                    end = balanced_end(code, m.end() - 1)
                    shown = 'options:engine' if rel.endswith('cmd/view.rs') else 'dialogs:engine'
                    for (val, s, e) in lits:
                        if m.end() <= s < end and code[max(0, s - 6):s - 1].rstrip().endswith('=>'):
                            found.add('', val, shown, f'{rel}:{line_of(s)}')
            if base == engine and '/cmd/' in rel:
                reasons.append((rel, text, code, lits, skip))
            # טבלאות שהממשק מציג דרך tl!(name): תווים וקבוצות בחלון הסמלים, ערכות סגנונות, משפטים של המנוע
            if base == ui:
                for m in re.finditer(r'\bconst (?:DEFAULT_SYMBOLS|SUBSETS|ENGINE_SENTENCES|STYLE_SETS|SEPARATORS)\s*:[^=]*=\s*&?\[', code):
                    end = balanced_end(code, m.end() - 1)
                    for (val, s, e) in lits:
                        if m.end() <= s < end:
                            direct.add(s)
                            found.add('', val, area, f'{rel}:{line_of(s)}')
            # "כנראה מוצגות": כיתובים בקוד הממשק שעוברים לתרגום דרך משתנה (טבלאות של רצועת הכלים, חלונות)
            if base == ui:
                not_ui = []
                for m in SHOWN_FORMAT.finditer(code):
                    if not in_test(m.start()):
                        found.add('@format', next(v for v, s, _ in lits if s == m.end()), area, f'{rel}:{line_of(m.start())}', probable=True)
                for m in NOT_UI.finditer(code):
                    not_ui.append((m.start(), balanced_end(code, m.end() - 1)))
                for (val, s, e) in lits:
                    if s in direct or in_test(s) or any(a <= s < b for a, b in not_ui):
                        continue
                    after = code[e + 1:e + 6].lstrip()
                    before = code[max(0, s - 4):s - 1].rstrip()
                    # תבנית של match, השוואה או מפתח – לא כיתוב
                    if after.startswith(('=>', '|', '==', '!=')) or before.endswith(('|', '==', '!=', '[')):
                        continue
                    if looks_like_label(val):
                        found.add('', val, area, f'{rel}:{line_of(s)}', probable=True)
                    elif ' ' in val and english_words(val) and not re.search(r'[<>{};=\\]|//', val):
                        found.odd[val] = f'{rel}:{line_of(s)}'
    for text, where in disabled_reasons(reasons):
        found.add('', text, 'commands:reasons', where)
    messages, found.changing = status_messages(reasons)
    for text, where in messages:
        found.add('', text, 'commands:status', where)
    # תכונות של Word שעוד אין להן פקודה: Tools › Customize Keyboard מציג אותן, כבויות (Tab|Group|Feature|id)
    listed = engine / 'catalog.rs'
    if listed.is_file():
        for text, _, _ in lex(listed.read_text(encoding='utf-8'))[0]:
            for row in (line.split('|') for line in text.split('\n') if text.count('\n') > 20):
                if len(row) == 4 and row[3] not in command_ids:
                    for part in row[:3]:
                        found.add('', part, 'commands:' + row[0], 'crates/engine/src/catalog.rs')
    # הכרטיסיות של רצועת הכלים
    tabs = engine / 'ribbon.rs'
    if tabs.is_file():
        lits, code = lex(tabs.read_text(encoding='utf-8'))
        m = re.search(r'pub const TABS\s*:[^=]*=\s*\[', code)
        if m:
            end = balanced_end(code, m.end() - 1)
            for (val, s, e) in lits:
                if m.end() <= s < end:
                    found.add('', val, 'ribbon:tabs', 'crates/engine/src/ribbon.rs')
    # גלריית המשוואות: הכותרות, הקטעים והתבניות מוצגים בתפריטים של לשונית המשוואה
    gallery = engine / 'math_gallery.rs'
    if gallery.is_file():
        lits, code = lex(gallery.read_text(encoding='utf-8'))
        val_at = {s: v for v, s, e in lits}
        where = 'crates/engine/src/math_gallery.rs'
        for m in re.finditer(r'\b\w+\(\s*"(x*)"\s*,\s*"(x*)"\s*,', code):
            found.add('', val_at[m.start(2)], 'ribbon:equation', where)
        for m in re.finditer(r'\blabel:\s*"(x*)"', code):
            found.add('', val_at[m.start(1)], 'ribbon:equation', where)
        for m in re.finditer(r'\(\s*"(x*)"\s*,\s*&\[', code):
            found.add('', val_at[m.start(1)], 'ribbon:equation', where)
        for name, pat in (('SYMBOL_SETS', r'\(\s*"(x*)"\s*,\s*"x*"\s*\)'), ('BUILT_INS', r'\(\s*"x*"\s*,\s*"(x*)"\s*,\s*"x*"\s*\)')):
            m = re.search(rf'pub const {name}\s*:[^=]*=\s*&\[', code)
            if m:
                end = balanced_end(code, m.end() - 1)
                for mm in re.finditer(pat, code[m.end():end]):
                    found.add('', val_at[m.end() + mm.start(1)], 'ribbon:equation', where)
    for t in ('Table Design', 'Table Layout', 'Good morning', 'Good afternoon', 'Good evening'):
        found.add('', t, 'ribbon:tabs' if t.startswith('Table') else 'file:home', 'i18n/audit.rs')
    for k in list(found.probable):
        if k in found.keys:
            del found.probable[k]
    return found


# ---------- מילים של המסגרת (craft-libs): חלונות, תפריטים וחלוניות שהמסגרת מציירת בשביל WordCraft
WORD_ROW = re.compile(r'\b\w+\s*:\s*(template|unit|plain|count|context|array)?([^;]*);')


def craft_libs_dir(src_root, given):
    """עותק craft-libs שהבנייה של WordCraft משתמשת בו (לפי ה־rev ב־Cargo.toml), אם cargo כבר הוריד אותו."""
    if given:
        return Path(given)
    m = re.search(r'craft-libs", rev = "([0-9a-f]{7})', (src_root / 'Cargo.toml').read_text(encoding='utf-8'))
    if not m:
        return None
    hits = sorted(Path.home().glob(f'.cargo/git/checkouts/craft-libs-*/{m.group(1)}'))
    return hits[0] if hits else None


def scan_framework(src_root, libs):
    """כל מילה של המסגרת: (בעלים, ארגז, סוג, מזהה, אנגלית). הבעלים הוא שם הסדרה (struct של words!, או enum של פקודות).

    הסוג קובע איזו שורה בקטלוג תופסת אותה (ראו framework_keys), לפי Words::from_i18n ב־craft-i18n.
    """
    lock = (src_root / 'Cargo.lock').read_text(encoding='utf-8')
    crates = re.findall(r'name = "([^"]+)"\nversion = "[^"]+"\nsource = "git\+https://github.com/storytold/craft-libs', lock)
    out = []
    for name in sorted(set(crates)):
        d = libs / 'crates' / ('craft' if name == 'craft' else name.removeprefix('craft-')) / 'src'
        if not d.is_dir():
            continue
        for path in rust_files(d):
            if '/testing/' in path.as_posix() or path.stem == 'testing':
                continue
            out += [(owner, name, kind, wid, en) for owner, kind, wid, en in framework_words(path.read_text(encoding='utf-8'))]
    return out


def framework_words(text):
    """המילים בקובץ אחד של המסגרת: words! { struct … }, ‏Word::keyed/plain/in_context, פקודות (CommandSet) ו־PlatformText."""
    if not any(w in text for w in ('words!', 'Word::', '#[command(', 'PlatformText {')):
        return []
    out = []
    lits, code = lex(text)
    val_at = {s: v for v, s, _ in lits}
    skip = test_ranges(code)
    in_test = lambda pos: any(a <= pos < b for a, b in skip)
    strings = lambda a, b: [val_at[a + m.start() + 1] for m in re.finditer(r'"x*"', code[a:b].replace('\n', 'x'))]
    for m in re.finditer(r'\bwords!\s*[{(]', code):
        end = balanced_end(code, m.end() - 1)
        head = re.search(r'struct\s+(\w+)\s*\{', code[m.end():end])
        if in_test(m.start()) or not head:
            continue
        a = m.end() + head.end()
        b = balanced_end(code, a - 1) - 1
        for row in WORD_ROW.finditer(code, a, b):
            kind, vals = row.group(1), strings(row.start(2), row.end(2))
            if kind == 'count' and len(vals) == 3:
                out.append((head.group(1), 'count', vals[0], f'{vals[1]}|{vals[2]}'))
            elif kind == 'context' and len(vals) == 2:
                out.append((head.group(1), 'context', vals[0], vals[1]))
            elif kind == 'plain' and len(vals) == 1:
                out.append((head.group(1), 'plain', None, vals[0]))
            elif vals and len(vals) % 2 == 0:
                out += [(head.group(1), 'id', wid, en) for wid, en in zip(vals[::2], vals[1::2])]
    for m in re.finditer(r'\bWord::(keyed|plain|in_context)\s*\(', code):
        vals = [literal_arg(code, lits, span) for span in args_of(code, m.end() - 1)]
        if not in_test(m.start()) and vals and None not in vals:
            kind = {'keyed': 'id', 'plain': 'plain', 'in_context': 'context'}[m.group(1)]
            out.append(('Word', kind, vals[0] if len(vals) == 2 else None, vals[-1]))
    for m in re.finditer(r'\bconst (\w+)\s*:\s*PlatformText\s*=\s*PlatformText\s*\{', code):
        vals = strings(m.end(), balanced_end(code, m.end() - 1))
        if not in_test(m.start()) and len(vals) == 2:
            # WordCraft מתרגם אותן לפי האנגלית (tl!(text.english)), ולא לפי המזהה
            out.append((m.group(1), 'plain', vals[0], vals[1]))
    # תוויות של פקודות: Tools › Customize Keyboard מציג כל פקודה שרשומה בתוכנה
    for m in re.finditer(r'#\[command\([^\]]*\bprefix\s*=\s*"(x*)"', code):
        brace = code.find('{', m.end())
        name = re.search(r'\benum\s+(\w+)', code[m.end():brace])
        if in_test(m.start()) or not name:
            continue
        end = balanced_end(code, brace)
        for c in re.finditer(r'#\[command\s*\(', code[brace:end]):
            open_at = brace + c.end() - 1
            close = balanced_end(code, open_at)
            label = re.search(r'\blabel\s*=\s*"(x*)"', code[open_at:close])
            variant = re.compile(r'\]\s*(?:#\[[^\]]*\]\s*)*(\w+)').match(code, close)
            if label and variant:
                snake = re.sub(r'(?<!^)([A-Z])', r'_\1', variant.group(1)).lower()
                out.append((name.group(1), 'id', f'{val_at[m.start(1)]}.{snake}', val_at[open_at + label.start(1)]))
    return out


def framework_keys(kind, wid, en):
    """השורות בקטלוג שהמסגרת קוראת למילה הזאת, לפי הסדר. ספירה והקשר לא נופלים לשורה רגילה."""
    if kind == 'count':
        return [('@plural', en)]
    if kind == 'context':
        return [(wid, en)]
    return [('@id', wid), ('', en)] if kind == 'id' else [('', en)]


def in_catalog(kind, wid, en, *tables):
    """יש שורה, ומצייני המקום שלה כמו באנגלית (אחרת המסגרת זורקת אותה ומציגה אנגלית)."""
    for key in framework_keys(kind, wid, en):
        row = next((t[key] for t in tables if key in t), None)
        if row is not None:
            return key[0] == '@plural' or placeholders(row) == placeholders(en)
    return False


# סדרות של המסגרת ש־WordCraft לא מציג. ההוכחה: הרכיב שלהן לא נמצא בתוכנה הבנויה (--program, בודק את המזהים שבתוכה)
NOT_SHOWN = {
    'craft-automation': ('חלונית הפעולות המוקלטות: ל־WordCraft יש מאקרו משלו',
        'ActionsWords'),
    'craft-browse': ('דפדוף בתיקיות והשוואת קבצים',
        'BinWords CompareWords LinkListWords PlacesWords RelinkWords'),
    'craft-color-ui': ('חלוניות צבע ודגימת צבע של תוכנות ציור',
        'BalanceWheelWords ColorChoiceWords ColorDiscWords ColorPanelWords ColorWheelWords EyedropperWords '
        'HarmonyWords InfoWords LutWords PaintWords ProfileWords SamplerWords ScreenPickerWords SwatchesWords '
        'ThemeColorMenuWords'),
    'craft-dialogs': ('שדה של נתיב לקובץ',
        'PathFieldWords'),
    'craft-draw': ('כלי ציור, נתיבים, מברשות ומעברי צבע',
        'AddBesideWords ArtboardToolWords ArtboardWords BezierWords BrushPresetWords BrushSettingsWords '
        'ConnectorBarWords ConnectorWords CornerWords CreateShapeWords CropBarWords CropWords '
        'GradientFillWords GradientLineWords GradientMapWords PaintBarWords PathOptionsWords PathsWords '
        'PatternWords PenWords PictureFillWords RulerWords ShapeDragWords ShapeWords SliceToolWords '
        'SliceWords StrokeWords SymmetryWords TransformBarWords TransformFieldWords TransformMenuWords'),
    'craft-font-manager': ('ניהול גופנים; WordCraft משתמש רק בבורר הגופנים',
        'AxisSlidersWords DetailsWords FontSourcesWords FontsBrowseWords FontsPanelWords GlyphsWords'),
    'craft-menu': ('שורת תפריטים, עזרה וכרטיסיית קובץ של המסגרת: ל־WordCraft יש משלו',
        'BackstageWords BarWords HelpLabels ImportOfferWords ThemeLabels'),
    'craft-pages': ('רשימת עמודים וחלון טבלה של המסגרת',
        'ColumnBarWords HeaderFooterZonesWords PageListWords PageRangeFieldWords PageRangeOptionsWords '
        'TablePropertiesWords ThumbnailWords'),
    'craft-print': ('חלון ההדפסה של המסגרת: ל־WordCraft יש משלו',
        'PrintDialogWords'),
    'craft-review': ('צ׳אט, גרסאות, חתימות והערות של קובצי PDF',
        'AnnotateWords ChatWords JoinWords PresenceWords RevisionsWords SignatureWords ThreadWords '
        'VersionsWords VoteWords'),
    'craft-table': ('גיליון נתונים',
        'CellGridWords ErrorTagWords FieldListWords FilterButtonWords OutlineBandWords SlicerWords StatsWords'),
    'craft-text': ('חלוניות עיצוב הטקסט של המסגרת: ל־WordCraft יש משלו',
        'CharacterWords CheckSpellingWords FormatTextWords NotesLabels ParagraphWords PathTextWords '
        'TextStyleOptionsWords TextStylesWords TypeBarWords TypeOptionWords'),
    'craft-ui-canvas': ('חלוקת משטח הציור',
        'SplitWords'),
    'craft-ui-panels': ('סידור חלוניות עגינה, שאין ב־WordCraft',
        'DockCommandWords RailWords ReorderableWords'),
    'craft-ui-patterns': ('חלונות מוכנים של המסגרת ש־WordCraft לא פותח',
        'BugReportWords ExportWords FormatOptionsWords GuideDialogWords LanguagePackWords '
        'NavigatorOptionsWords NewDocumentPresetWords NewDocumentWords OutputPathWords PdfExportWords '
        'PreferencesCaptionWords PropertiesWords SaveForWebWords SettingsDocumentWords SizingWords '
        'TableFileWords WatermarkWords WorkspaceDialogWords'),
    'craft-ui-widgets': ('פקדים ש־WordCraft לא משתמש בהם',
        'ChipWords EventWords GraphWords LinkedWords MetadataWords StatusWords ValueDragWords'),
}
NOT_SHOWN = {(crate, name): why for crate, (why, names) in NOT_SHOWN.items() for name in names.split()}
# ארגזים שרשומים ב־Cargo.lock רק כתלות אפשרית, ולא נבנים עם WordCraft (cargo tree -p wordcraft)
NOT_BUILT = {
    'craft-imaging': 'עריכת תצלומים',
    'craft-timeline': 'ציר זמן של וידאו',
    'craft-theme-store': 'חנות ערכות נושא',
    'craft-audio': 'עריכת שמע',
}


def report_framework(words, cat, project, args):
    """כיסוי מילות המסגרת; מחזיר את החסרות. מה שלא נספר (NOT_SHOWN, NOT_BUILT) נכתב עם הסיבה."""
    seen, rows, left_out, owners = set(), [], defaultdict(set), set()
    for owner, crate, kind, wid, en in words:
        owners.add((crate, owner))
        shown_en = en.split('|')[-1] if kind == 'count' else en
        if (kind, wid, en) in seen or not english_words(shown_en) or shown_en in SAME:
            continue
        why = NOT_BUILT.get(crate) or NOT_SHOWN.get((crate, owner))
        if why:
            left_out[why].add((wid, en))
            continue
        seen.add((kind, wid, en))
        rows.append((crate, owner, kind, wid, en, in_catalog(kind, wid, en, project, cat)))
    missing = [r[:-1] for r in rows if not r[-1]]
    total, have = len(rows), len(rows) - len(missing)
    print(f'\nFRAMEWORK words (craft-libs components and commands that are in the program): {total}')
    print(f'  Hebrew: {have} ({100 * have / max(total, 1):.1f}%); missing: {len(missing)}')
    print(f'  not counted, the component is not in WordCraft: {sum(map(len, left_out.values()))}')
    for why in sorted(left_out, key=lambda w: -len(left_out[w])):
        print(f'    {len(left_out[why]):>4}  {why}')
    for crate, name in sorted(set(NOT_SHOWN) - owners):
        if crate in {c for c, _ in owners}:
            print(f'  note NOT_SHOWN: {crate} {name} is no longer in craft-libs')
    if args.list or args.strict:
        for crate, owner, kind, wid, en in sorted(missing, key=lambda r: (r[0], r[1])):
            print(f'  MISSING {crate} {owner} {wid or "(plain)"} {kind}: {en!r}')
    return missing


def check_program(words, program):
    """הסדרות ב־NOT_SHOWN שכל המזהים שלהן בתוך התוכנה הבנויה, כלומר הרכיב נמצא בה והרשימה טועה.

    המזהים (module.name) נשמרים בתוכנה כמו שהם, והמקשר משמיט רכיב שאיש לא קורא לו. חלק מהמזהים של סדרה
    יכולים להופיע במקרה (פקודה או מפתח באותו שם), ולכן רק סדרה שלמה נחשבת.
    """
    ids = defaultdict(set)
    for owner, crate, kind, wid, _ in words:
        if wid and kind in ('id', 'count') and crate not in NOT_BUILT:
            ids[crate, owner].add(wid)
    # המחרוזות בתוכנה צמודות זו לזו: לוקחים את הרצפים שיש בהם נקודה, ומחפשים בתוכם
    runs = set(re.findall(rb'[A-Za-z0-9_.]{4,}', Path(program).read_bytes()))
    joined = b'\n'.join(r for r in runs if b'.' in r)
    return sorted(o for o in ids if o in NOT_SHOWN and all(i.encode() in joined for i in ids[o]))


# ---------- השוואה
# שמות שנשארים באנגלית גם בממשק העברי (מותגים, סוגי קבצים, יחידות), כמו ב־i18n/audit.rs
SAME = {'LaTeX', 'LaTeX (*.tex)', 'Unicode', 'APA', 'Chicago', 'IEEE', 'MLA', 'Turabian', 'WordCraft', 'ArtCraft', 'OK', 'PDF', 'Zotero',
        'Markdown', 'OpenDocument Text', 'OpenDocument Text Template', 'OpenDocument Text Template (*.ott)',
        'Flat OpenDocument Text (*.fodt)', 'Wayland', 'X11 (XWayland)', 'WordCraft Nightly', 'Inter', 'Mono', '{n} KB', '{n} MB',
        # דוגמאות של מספור במילים: WordCraft כותב אותן במסמך באנגלית בכל שפה (cardinal_text, ordinal_text)
        'One, Two, Three, …', 'First, Second, Third, …'}
# מקשים ותבניות תאריך: לא מילים לתרגום
CODES = re.compile(r'^(?:(?:Mod|Ctrl|Alt|Shift|Cmd)\+.*|[HhMmdyYs:\-., ]+)$')
BUILTIN_NUMBERED = re.compile(r'(?:Heading|TOC|Index) \d+$')


def translated(key, cat, project):
    ctx, src = key
    for table in (project, cat):
        if key in table:
            return table[key], table is project
        if ctx and not ctx.startswith('@') and ('', src) in table:
            return table[('', src)], table is project
    return None, False


def priority(area):
    """המשתמש רואה קודם את רצועת הכלים, קובץ, אפשרויות והחלונות הנפוצים."""
    order = ['ribbon', 'commands:Home', 'commands:Insert', 'commands:Layout', 'commands:References', 'commands:Review',
             'commands:View', 'commands:File', 'commands:Roshem', 'file', 'options', 'chrome', 'roshem',
             'dialogs:font', 'dialogs:paragraph', 'dialogs:page_setup', 'dialogs:dialogs_layout', 'dialogs:dialogs_notes',
             'dialogs:find', 'dialogs:find_replace', 'dialogs:styles', 'dialogs:style_forms', 'dialogs:dialogs_table_style',
             'dialogs', 'commands', 'panes', 'other', 'engine']
    return next((i for i, p in enumerate(order) if area.startswith(p)), len(order))


# מחרוזות בקוד הממשק שנראות כמו כיתוב ואינן: (סוף הנתיב של הקובץ, הטקסט) → למה. רק בסריקת "כנראה מוצגות"
NOT_INTERFACE = {
    ('src/file_dialogs.rs', 'No file dialog can open: {cause}'): 'רק בגרסת הדפדפן של WordCraft; בתוכנה המשפט בא מהמסגרת ומתורגם',
    ('dialogs_layout/print.rs', 'Envelope '): 'תחילית של שם גודל נייר, שמוסרת לפני ההצגה',
    ('ribbon/galleries.rs', 'Heading1'): 'מזהה של סגנון',
    ('ribbon/home.rs', 'I. II. III.'): 'דוגמה של מספור',
    ('open_with.rs', 'Extension'): 'שם בתוך קובץ docx',
    ('open_with.rs', 'External'): 'ערך בתוך קובץ docx',
    ('open_with.rs', 'Override'): 'שם בתוך קובץ docx',
    ('open_with.rs', 'ID;'): 'חתימה של סוג קובץ',
    ('open_with.rs', 'PKx03x04'): 'חתימה של סוג קובץ',
    ('open_with.rs', 'Response'): 'שם בפרוטוקול של Linux',
    ('open_with.rs', 'System32'): 'תיקייה של Windows',
    ('src/lib.rs', 'String'): 'שם של טיפוס בקוד',
    ('app/fonts.rs', 'Cyrl'): 'קוד של כתב',
    ('app/fonts.rs', 'Grek'): 'קוד של כתב',
    ('dialogs/style_forms.rs', 'Style1'): 'שם הסגנון החדש, שנכתב במסמך עצמו; המשתמש משנה אותו',
    ('dialogs_insert/field.rs', 'Caps'): 'ערך של מתג בשדה; לידו יש כיתוב מתורגם',
    ('dialogs_insert/field.rs', 'Lower'): 'ערך של מתג בשדה; לידו יש כיתוב מתורגם',
    ('dialogs_insert/field.rs', 'Upper'): 'ערך של מתג בשדה; לידו יש כיתוב מתורגם',
    ('src/content_controls.rs', 'Developer > Check Box ticks the control the caret is in'): 'הסבר למי שבודק נגישות בקוד (pointer_only)',
    ('src/content_controls.rs', 'Developer > Choose Item and Set Date run the same commands'): 'הסבר למי שבודק נגישות בקוד (pointer_only)',
    ('icons/glyphs.rs', 'Aa'): 'ציור של סמל',
    ('src/i18n.rs', 'Heading '): 'תחילית של שם סגנון; התבנית Heading {n} מתורגמת',
    ('src/i18n.rs', 'TOC '): 'תחילית של שם סגנון; התבנית TOC {n} מתורגמת',
    ('src/i18n.rs', 'Index '): 'תחילית של שם סגנון; התבנית Index {n} מתורגמת',
    ('src/updates_ui.rs', 'Updates for WordCraft Nightly are managed by ArtCraft Launcher. Open ArtCraft Launcher to update it.'):
        'רק בגרסת Nightly של WordCraft, ולא בגרסה שלנו (refused_check)',
}


def not_interface(src, where):
    path = where.rsplit(':', 1)[0]
    return next((why for (end, text), why in NOT_INTERFACE.items() if text == src and path.endswith(end)), None)


def changing_errors(src_root):
    """כמה שגיאות של פקודות נבנות עם חלק משתנה (Failed(format!("…"))): הן מוצגות באנגלית בכל שפה."""
    count = 0
    for path in [*rust_files(src_root / 'crates/engine/src'), *rust_files(src_root / 'crates/ui-egui/src')]:
        _, code = lex(path.read_text(encoding='utf-8'))
        skip = test_ranges(code)
        found = re.finditer(r'(?:\b(?:Err|Failed|Disabled)\(|\.ok_or\(|\.ok_or_else\(\|\||\.map_err\(\|\w+\|)\s*(?:CmdError::\w+\()?format!\(', code)
        count += sum(not any(a <= m.start() < b for a, b in skip) for m in found)
    return count


def engine_messages(src_root):
    """הודעות שגיאה קבועות של פקודות, במנוע ובממשק (Failed("…"), Disabled("…"), Err("…")): {אנגלית}. לידיעה: בשורת המצב מתורגמות אלה שיש להן שורה."""
    out = set()
    for path in [*rust_files(src_root / 'crates/engine/src'), *rust_files(src_root / 'crates/ui-egui/src')]:
        lits, code = lex(path.read_text(encoding='utf-8'))
        skip = test_ranges(code)
        for m in re.finditer(r'(?:\b(?:Err|Failed|Disabled)\(|\.ok_or\(|\.ok_or_else\(\|\|)\s*"', code):
            if not any(a <= m.start() < b for a, b in skip):
                # מזהה הפקודה שלפני הסיבה (edit.undo: …) לא מוצג בשורת המצב, ולכן אינו חלק מהשורה בקטלוג
                out.update(re.sub(r'^\w+\.\w+: ', '', v) for v, s, _ in lits if s == m.end() and ' ' in v and english_words(v))
    return out


def report(found, cat, project, args, cat_dir):
    def bucket(keys):
        rows = []
        for key, areas in keys.items():
            ctx, src = key
            if not english_words(src) or src in SAME or BUILTIN_NUMBERED.match(src) or CODES.match(src):
                continue
            if src.startswith('bad parameters: '):
                continue
            if keys is found.probable and not_interface(src, found.where[key]):
                left_out.append(src)
                continue
            tr, ours = translated(key, cat, project)
            area = min(areas, key=lambda a: (priority(a), a))
            rows.append((area, key, tr, ours))
        return rows

    left_out = []
    direct = bucket(found.keys)
    prob = bucket(found.probable) if args.probable else []
    rows = direct + [(a, k, t, o) for a, k, t, o in prob]
    if args.area:
        rows = [r for r in rows if r[0].startswith(args.area)]
        direct = [r for r in direct if r[0].startswith(args.area)]

    def summary(rs):
        total = len(rs)
        have = sum(1 for r in rs if r[2] is not None)
        ours = sum(1 for r in rs if r[3])
        return total, have, ours

    print(f'source: {args.src}')
    print(f'catalogs: {cat_dir}/locales/he (common.tsv + wordcraft.tsv), {len(cat)} rows; project rows (he-app, he-plural): {len(project)}')
    extra, lib = unkeyed_counts()
    print(f'not matched (position-only, no English kept): he-extra.txt {extra} lines, he-lib.txt {lib} lines')
    t, h, o = summary(direct)
    print(f'\nDIRECT strings (tl!/tc/tn/location, command labels and places, ribbon tabs, reasons): {t}')
    print(f'  Hebrew: {h} ({100 * h / max(t, 1):.1f}%), of them from he-app/he-plural: {o}; missing: {t - h}')
    if args.probable:
        pt, ph, po = summary(prob)
        print(f'PROBABLE strings (labels in UI code passed through a variable): {pt}')
        print(f'  Hebrew: {ph} ({100 * ph / max(pt, 1):.1f}%), of them from he-app: {po}; missing: {pt - ph}')
        print(f'  not counted, not interface text (NOT_INTERFACE, each with its reason): {len(left_out)}')
        known = {src for _, src in found.probable}
        for end, text in NOT_INTERFACE:
            if text not in known:
                print(f'  note NOT_INTERFACE: {text!r} ({end}) is no longer in the source')
    by = defaultdict(lambda: [0, 0])
    group = lambda a: a.split(':')[0] if not a.startswith(('commands:', 'dialogs:')) else a
    for area, key, tr, _ in rows:
        by[group(area)][0] += 1
        by[group(area)][1] += tr is not None
    print('\nby area (total / Hebrew / missing):')
    for a in sorted(by, key=lambda a: (priority(a), a)):
        tot, hv = by[a]
        print(f'  {a:<34} {tot:>5} {hv:>5} {tot - hv:>5}')
    if args.list:
        print('\nmissing, by area:' if any(r[2] is None for r in rows) else '\nmissing: nothing')
        cur = None
        for area, key, tr, _ in sorted(rows, key=lambda r: (priority(r[0]), r[0], r[1][1])):
            if tr is not None:
                continue
            if area != cur:
                cur = area
                print(f'\n[{area}]')
            ctx, src = key
            tag = '' if not ctx else f'({ctx}) '
            print(f'  {tag}{src!r}  {found.where.get(key, "")}')
    if args.json:
        Path(args.json).write_text(json.dumps([{'area': a, 'context': k[0], 'english': k[1], 'hebrew': t, 'project': o} for a, k, t, o in rows], ensure_ascii=False, indent=1), encoding='utf-8')
    return [r for r in rows if r[2] is None]


def merge_into(target_dir, project, replace=False):
    """כותב את השורות שלנו לקטלוג העברי של עותק craft-i18n: מחליף שורה עם אותו מפתח, ומוסיף את השאר בגוש בסוף."""
    path = Path(target_dir) / 'locales/he/wordcraft.tsv'
    begin, end = '# --- roshem: wordcraft/he-app.txt, he-plural.txt (tools/he_coverage.py --merge-into) ---', '# --- roshem end ---'
    text = path.read_text(encoding='utf-8-sig')
    if begin in text:
        head, rest = text.split(begin, 1)
        text = head.rstrip('\n') + '\n' + (rest.split(end, 1)[1].lstrip('\n') if end in rest else '')
    lines, placed = text.split('\n'), set()
    for i, line in enumerate(lines):
        if not line or line.startswith('#'):
            continue
        cols = line.split('\t')
        if len(cols) != 3:
            continue
        try:
            key = (unescape(cols[0]), unescape(cols[1]))
        except ValueError:
            continue
        if key in project and key not in placed:
            # תרגום שכבר קיים בקטלוג נשאר: ייתכן שנבחר ביד
            if replace or not cols[2].strip():
                lines[i] = '\t'.join([cols[0], cols[1], escape(project[key])])
            placed.add(key)
    block = [begin] + ['\t'.join(map(escape, (k[0], k[1], v))) for k, v in project.items() if k not in placed] + [end]
    out = '\n'.join(lines).rstrip('\n') + '\n\n' + '\n'.join(block) + '\n'
    path.write_text(out, encoding='utf-8')
    rows, problems = read_catalog(path)
    print(f'merged into {path}: {len(placed)} already there, {len(block) - 2} added; {len(rows)} rows, {len(problems)} problems')
    for p in problems:
        print('  ' + p)
    return 1 if problems else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--src', default=os.environ.get('WORDCRAFT_SRC') or str(HE / 'src'))
    ap.add_argument('--i18n', default=os.environ.get('CRAFT_I18N_DIR') or str(HE / 'craft-i18n'))
    ap.add_argument('--list', action='store_true')
    ap.add_argument('--area')
    ap.add_argument('--probable', action='store_true')
    ap.add_argument('--lint', action='store_true')
    ap.add_argument('--json')
    ap.add_argument('--merge-into')
    ap.add_argument('--replace', action='store_true')
    ap.add_argument('--framework', action='store_true', help='also the craft-libs words (framework dialogs, menus and commands)')
    ap.add_argument('--strict', action='store_true', help='check everything; exit 1 when a string has no Hebrew or nothing could be checked')
    ap.add_argument('--program', help='built wordcraft program: check NOT_SHOWN against it')
    ap.add_argument('--craft-libs', help='craft-libs checkout (default: the one cargo fetched for the rev in Cargo.toml)')
    args = ap.parse_args()
    if args.strict:
        args.probable = args.framework = args.list = True
    if args.program:
        args.framework = True

    project, origin, problems, warnings = read_project()
    cat, cat_problems = {}, []
    he_dir = Path(args.i18n) / 'locales/he'
    common, p1 = read_catalog(he_dir / 'common.tsv')
    app, p2 = read_catalog(he_dir / 'wordcraft.tsv')
    # שורה של האפליקציה גוברת על המשותפת
    cat.update(common)
    cat.update(app)
    cat_problems = p1 + p2
    # שורה שלנו שכבר בקטלוג: אם העברית שונה היא מחליפה (מכוון); אם זהה – מיותרת
    same = [k for k in project if cat.get(k) == project[k]]
    differs = [k for k in project if k in cat and cat[k] != project[k]]
    if same:
        # אחרי --merge-into כל השורות שלנו כבר בקטלוג: זה צפוי, ולכן רק ספירה
        warnings.append(f'{len(same)} rows are already in the catalog with the same Hebrew (merged before, or redundant)')
    for k in differs:
        warnings.append(f'{origin[k]}: replaces the catalog\'s "{cat[k]}" for "{k[1]}"')

    print(f'he-*.txt: {len(project)} keyed rows, {len(problems)} problems, {len(warnings)} notes')
    for p in problems:
        print('  FAIL ' + p)
    for w in warnings:
        print('  note ' + w)
    if cat_problems:
        print(f'catalog rows the app would skip ({he_dir}): {len(cat_problems)}')
        for p in cat_problems[:20]:
            print('  ' + p)
    if args.merge_into:
        return 1 if problems else merge_into(args.merge_into, project, args.replace)
    failures = [f'{len(problems)} malformed lines in wordcraft/he-*.txt'] if problems else []
    if not args.lint:
        src = Path(args.src)
        blocked = None
        if not (src / 'crates/ui-egui/src').is_dir():
            blocked = f'no WordCraft source at {src} (--src or WORDCRAFT_SRC)'
        elif not he_dir.is_dir():
            blocked = f'no Hebrew catalog at {he_dir} (--i18n or CRAFT_I18N_DIR)'
        if blocked:
            print(f'{blocked}: coverage not computed')
        else:
            found = scan(src)
            missing = report(found, cat, project, args, args.i18n)
            errors = engine_messages(src)
            have = sum(('', e) in project or ('', e) in cat for e in errors)
            print(f'\nCOMMAND error messages, constant ones (they answer scripts too; the interface translates the ones with a row): {len(errors)}, with Hebrew: {have}')
            print(f'COMMAND error messages with a changing part (English in every language): {changing_errors(src)}')
            odd = {v: where for v, where in found.odd.items() if ('', v) not in cat and ('', v) not in project}
            print(f'not shaped like a label (small first letter), without Hebrew, not counted: {len(odd)}')
            if args.list:
                for v, where in sorted(odd.items(), key=lambda x: x[1]):
                    print(f'  {v!r}  {where}')
            print(f'ENGINE status messages with a changing part (English, except ENGINE_SENTENCES): {len(found.changing)}')
            if args.framework:
                libs = craft_libs_dir(src, args.craft_libs)
                if libs and libs.is_dir():
                    words = scan_framework(src, libs)
                    missing += report_framework(words, cat, project, args)
                    if args.program:
                        wrong = check_program(words, args.program)
                        print(f'\n{args.program}: {len(wrong)} of the {len(NOT_SHOWN)} NOT_SHOWN sets are in it')
                        failures += [f'NOT_SHOWN: {crate} {name} is in the program' for crate, name in wrong]
                else:
                    blocked = 'no craft-libs checkout found (--craft-libs)'
                    print(f'\nframework words: {blocked}')
            if args.strict and missing:
                failures.append(f'{len(missing)} interface strings without Hebrew')
        if args.strict and blocked:
            failures.append(blocked)
    print()
    for f in failures:
        print('FAIL ' + f)
    print('all good' if not failures else f'FAIL: {len(failures)}')
    return 1 if failures else 0


if __name__ == '__main__':
    sys.exit(main())
