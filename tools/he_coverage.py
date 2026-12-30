"""כיסוי הממשק העברי של WordCraft: python3 tools/he_coverage.py [--src DIR] [--i18n DIR] [--list] [--area X] [--lint] [--merge-into DIR]

אוסף מקוד המקור של WordCraft (crates/ui-egui, crates/engine) את המחרוזות האנגליות שהממשק מציג,
ומשווה אותן לכל מקורות העברית: הקטלוג של craft-i18n (locales/he/common.tsv ו־wordcraft.tsv)
והקבצים שלנו wordcraft/he-app.txt ו־he-plural.txt. מדפיס כיסוי לפי אזור, ועם --list גם את מה שחסר.

  --src DIR        עץ המקור של WordCraft (ברירת מחדל: WORDCRAFT_SRC, אחר כך wordcraft/src כמו ב־build.sh)
  --i18n DIR       עותק craft-i18n (ברירת מחדל: CRAFT_I18N_DIR, אחר כך wordcraft/craft-i18n כמו ב־build.sh).
                   במחשב של המשתמש: התיקייה שהבנייה באמת קוראת, שאולי כבר מוזגו אליה he-extra ו־he-lib
  --framework      גם המילים של craft-libs (חלונות ותפריטים של המסגרת), לידיעה; --craft-libs DIR לעותק אחר
  --list           גם רשימת המחרוזות שאין להן עברית, לפי אזור
  --area X         רק אזורים שמתחילים ב־X (ribbon, file, options, dialogs:font ...)
  --probable       גם מחרוזות "כנראה מוצגות" (מילים בקוד הממשק שעוברות ל־tl! דרך משתנה)
  --json FILE      כל המחרוזות (אזור, אנגלית, עברית) לקובץ JSON, לעבודה בכלים אחרים
  --lint           רק בדיקת התקינות של קובצי he-*.txt (בלי קוד המקור)
  --merge-into DIR כותב את השורות של he-app.txt ו־he-plural.txt לתוך DIR/locales/he/wordcraft.tsv
                   (מחליף שורה קיימת עם אותו מפתח, ומוסיף בסוף את השאר; הרצה חוזרת לא משכפלת)

יוצא ב־1 רק אם יש שורה פגומה בקובצי he-*.txt: מצייני מקום ({name}) או "…" בסוף שונים בין האנגלית לעברית,
אותו מפתח פעמיים עם עברית אחרת, עברית ריקה, תו בקרה או לוכסן הפוך שהקטלוג דוחה. כיסוי חסר אינו כישלון.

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


def scan(src_root):
    found = Found()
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
            # סיבות לפקודה כבויה (מוצגות ברמז של הכפתור)
            if base == engine and '/cmd/' in rel:
                for m in re.finditer(r'\.when\s*\(', code):
                    if in_test(m.start()):
                        continue
                    end = balanced_end(code, m.end() - 1)
                    for (val, s, e) in lits:
                        if m.end() <= s < end and looks_like_label(val):
                            found.add('', val, 'commands:reasons', f'{rel}:{line_of(s)}')
                for m in re.finditer(r"fn \w+\([^)]*\)\s*->\s*Option<&'static str>\s*\{", code):
                    if in_test(m.start()):
                        continue
                    end = balanced_end(code, m.end() - 1)
                    for (val, s, e) in lits:
                        if m.end() <= s < end and looks_like_label(val):
                            found.add('', val, 'commands:reasons', f'{rel}:{line_of(s)}')
            # "כנראה מוצגות": כיתובים בקוד הממשק שעוברים לתרגום דרך משתנה (טבלאות של רצועת הכלים, חלונות)
            if base == ui:
                not_ui = []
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
WORD_ROW = re.compile(r'\b\w+\s*:\s*(?:template\s+|unit\s+|context\s+"x*"\s+|count\s+"x*"\s+)?"(x+)"\s*=\s*"(x*)"\s*;')
PLAIN_ROW = re.compile(r'\b\w+\s*:\s*plain\s*"(x+)"\s*;')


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
    """(id, אנגלית, ארגז) לכל מילה של words! בארגזי craft-libs ש־WordCraft תלוי בהם (Cargo.lock)."""
    lock = (src_root / 'Cargo.lock').read_text(encoding='utf-8')
    crates = re.findall(r'name = "([^"]+)"\nversion = "[^"]+"\nsource = "git\+https://github.com/storytold/craft-libs', lock)
    out = []
    for name in sorted(set(crates)):
        d = libs / 'crates' / ('craft' if name == 'craft' else name.removeprefix('craft-')) / 'src'
        if not d.is_dir():
            continue
        for path in rust_files(d):
            text = path.read_text(encoding='utf-8')
            if 'words!' not in text:
                continue
            lits, code = lex(text)
            val_at = {s: v for v, s, e in lits}
            skip = test_ranges(code)
            for m in WORD_ROW.finditer(code):
                if not any(a <= m.start() < b for a, b in skip):
                    out.append((val_at[m.start(1)], val_at[m.start(2)], name))
            for m in PLAIN_ROW.finditer(code):
                if not any(a <= m.start() < b for a, b in skip):
                    out.append((None, val_at[m.start(1)], name))
    return out


def report_framework(words, cat, project, args):
    """כיסוי מילות המסגרת: שורת @id לפי המזהה, ואחריה שורה רגילה לפי האנגלית (כמו I18n::tid)."""
    seen, rows = set(), []
    for wid, en, crate in words:
        if (wid, en) in seen or not english_words(en) or en in SAME:
            continue
        seen.add((wid, en))
        have = (wid and (('@id', wid) in cat or ('@id', wid) in project)) or ('', en) in cat or ('', en) in project
        rows.append((crate, wid, en, have))
    total, have = len(rows), sum(r[3] for r in rows)
    print(f'\nFRAMEWORK words (craft-libs words! in the crates WordCraft uses; not all are shown in WordCraft): {total}')
    print(f'  Hebrew: {have} ({100 * have / max(total, 1):.1f}%); missing: {total - have}')
    if args.list:
        by = defaultdict(list)
        for crate, wid, en, h in rows:
            if not h:
                by[crate].append((wid, en))
        for crate in sorted(by, key=lambda c: -len(by[c])):
            print(f'\n[framework:{crate}] {len(by[crate])}')
            for wid, en in sorted(by[crate], key=lambda r: r[0] or '')[:400]:
                print(f'  {wid or "(plain)"}  {en!r}')


# ---------- השוואה
# שמות שנשארים באנגלית גם בממשק העברי (מותגים, סוגי קבצים, יחידות), כמו ב־i18n/audit.rs
SAME = {'LaTeX', 'LaTeX (*.tex)', 'Unicode', 'APA', 'Chicago', 'IEEE', 'MLA', 'Turabian', 'WordCraft', 'ArtCraft', 'OK', 'PDF', 'Zotero',
        'Markdown', 'OpenDocument Text', 'OpenDocument Text Template', 'OpenDocument Text Template (*.ott)',
        'Flat OpenDocument Text (*.fodt)', 'Wayland', 'X11 (XWayland)', 'WordCraft Nightly', 'Inter', 'Mono', '{n} KB', '{n} MB'}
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


def report(found, cat, project, args, cat_dir):
    def bucket(keys):
        rows = []
        for key, areas in keys.items():
            ctx, src = key
            if not english_words(src) or src in SAME or BUILTIN_NUMBERED.match(src) or CODES.match(src):
                continue
            if src.startswith('bad parameters: '):
                continue
            tr, ours = translated(key, cat, project)
            area = min(areas, key=lambda a: (priority(a), a))
            rows.append((area, key, tr, ours))
        return rows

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
        print('\nmissing:')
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
    return direct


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
    ap.add_argument('--framework', action='store_true', help='also the craft-libs words (framework dialogs and menus)')
    ap.add_argument('--craft-libs', help='craft-libs checkout (default: the one cargo fetched for the rev in Cargo.toml)')
    args = ap.parse_args()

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
    if not args.lint:
        src = Path(args.src)
        if not (src / 'crates/ui-egui/src').is_dir():
            print(f'no WordCraft source at {src} (--src or WORDCRAFT_SRC): coverage not computed')
        elif not he_dir.is_dir():
            print(f'no Hebrew catalog at {he_dir} (--i18n or CRAFT_I18N_DIR): coverage not computed')
        else:
            report(scan(src), cat, project, args, args.i18n)
            if args.framework:
                libs = craft_libs_dir(src, args.craft_libs)
                if libs and libs.is_dir():
                    report_framework(scan_framework(src, libs), cat, project, args)
                else:
                    print('\nframework words: no craft-libs checkout found (--craft-libs)')
    print('\nall good' if not problems else f'\nFAIL: {len(problems)} malformed lines in wordcraft/he-*.txt')
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main())
