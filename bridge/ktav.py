"""מסמך של "רושם" (‎.ktav) ← מסמך Word שהגשר והחלונית מכירים, עם מערכות ההערות והגדרות העימוד שלו.

הקובץ של רושם הוא JSON: ‏format, ‏version, ‏meta (מערכות, סגנונות ועימוד) ו־doc (עץ הפסקאות). read קורא ובודק אותו, ורק
הוא מכיר את המעטפת; convert בונה את קובץ ה־Word. מה שאין לו מקום במסמך Word נרשם ב־lost ומוצג למשתמש: שום דבר
לא נעלם בשקט. הגדרה של העימוד שנראית אחרת נאמרת רק כשהיא נוגעת לתוכן שיש בחיבור. הקובץ המקורי רק נקרא.
"""
import base64
import binascii
import io
import json
import re
import struct
import zipfile
import zlib
from collections import Counter
from xml.sax.saxutils import escape, quoteattr

import marks

VERSION = 1  # הגרסה של הקובץ שאנחנו מכירים
BIGGEST = 400 << 20
LONG = 10_000_000  # טקסט של המשתמש, בלי קיצור
CELLS = 200_000  # בכל הטבלאות יחד: קובץ קטן עם מיזוגים ענקיים היה ממלא את הזיכרון
DEEPEST = 200  # רשימות וטבלאות זו בתוך זו
OURS, INNER = 'רושם – ', 'רושם בתוך הערה – '
SIDE = 'כותרות צד'  # השם שהחלונית מזהה לפיו את כותרות הצד
PLAIN = 'הערות שוליים'
TWIP = 1440 / 25.4  # במילימטר
EMU = 36000
LEADING = 1.3  # ריווח השורות של רושם הוא ביחס לגודל האות, ושל Word – ביחס לגובה השורה של הגופן
W = ('xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
     'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
     'xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"')
X = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
REL = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
KIND = 'application/vnd.openxmlformats-officedocument.wordprocessingml.'
TEMPLATES = {'regular', 'classic', 'mb', 'sa', 'gemara', 'parallel'}
ROLES = {'main': 'ביאור', 'ext': 'הרחבה', 'source': 'ציונים ומקורות', 'foot': PLAIN, 'end': 'הערות סוף', 'side': SIDE, 'review': 'בירורים פרטיים'}
# המערכות של רושם בחיבור שלא רשומות בו מערכות
DEFAULTS = [('s1', 'main', 'paren-heb'), ('s2', 'ext', 'star'), ('s3', 'source', 'bracket-heb'), ('s4', 'foot', 'num'), ('s5', 'end', 'num'), ('s6', 'side', 'none')]
LIST = {'decimal': ('decimal', '%{}.'), 'heb': ('hebrew1', '%{}.'), 'heb-paren': ('hebrew1', '%{})'), 'heb-g': ('hebrew1', '%{}'), 'alpha': ('lowerLetter', '%{}.')}
BULLETS = '•◦▪–'
DIVIDER = {'ornament': '❦', 'stars': '✻   ✻   ✻', 'diamond': '◆', 'leaves': '☙ ❦ ❧', 'pearls': '●', 'label': '✦', 'bars': '✧'}
UNDERLINE = {'double': 'double', 'thick': 'thick', 'dotted': 'dotted', 'dashed': 'dash', 'wavy': 'wave'}
HIGHLIGHT = {'yellow': (255, 255, 0), 'green': (0, 255, 0), 'cyan': (0, 255, 255), 'magenta': (255, 0, 255), 'red': (255, 0, 0), 'blue': (0, 0, 255), 'lightGray': (192, 192, 192)}
PICTURE = {'png': 'png', 'jpeg': 'jpeg', 'jpg': 'jpeg', 'gif': 'gif', 'webp': 'webp', 'bmp': 'bmp'}
# אותיות לועזיות, עם מה שביניהן: רצף משמאל לימין. ספרות וסימנים לבדם נשארים עם העברית
LATIN = re.compile(r"[A-Za-z\u00c0-\u024f\u0370-\u04ff](?:[^\u0590-\u08ff\ufb1d-\ufdff\ufe70-\ufeff\t\n]*[A-Za-z0-9\u00c0-\u024f\u0370-\u04ff])?")
CONTROL = re.compile('[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]')


GAP = '<w:r><w:rPr><w:rtl/></w:rPr><w:t xml:space="preserve"> </w:t></w:r>'


class Unreadable(Exception):
    """קובץ שאי אפשר לפתוח. הטקסט מוצג למשתמש כמו שהוא."""


def num(v, low, high, otherwise=None):
    ok = isinstance(v, (int, float)) and not isinstance(v, bool) and v == v
    return min(high, max(low, v)) if ok else otherwise


def dict_of(v):
    return v if isinstance(v, dict) else {}


def list_of(v):
    return v if isinstance(v, list) else []


def text_of(v, longest=250):
    return CONTROL.sub('', v)[:longest] if isinstance(v, str) else ''


def hex_of(v):
    m = re.fullmatch(r'#([0-9a-f]{6}|[0-9a-f]{3})', v.strip(), re.I) if isinstance(v, str) else None
    if m:
        return (m[1] if len(m[1]) == 6 else ''.join(c * 2 for c in m[1])).upper()
    m = re.fullmatch(r'rgba?\((\d{1,3}),\s*(\d{1,3}),\s*(\d{1,3}).*\)', v.strip()) if isinstance(v, str) else None
    return '%02X%02X%02X' % tuple(min(255, int(n)) for n in m.groups()) if m else ''


def safe(v):
    """הגדרות מהקובץ נכנסות ל־XML ול־JSON.parse של החלונית כמו שהן: בלי תווים אסורים, ובלי מספר שאינו מספר."""
    if isinstance(v, str):
        return CONTROL.sub('', v)
    if isinstance(v, float) and not -1e300 < v < 1e300:
        return None
    if isinstance(v, dict):
        return {CONTROL.sub('', k): safe(x) for k, x in v.items()}
    return [safe(x) for x in v] if isinstance(v, list) else v


# ---------- הקובץ
def read(path):
    """הקובץ אחרי בדיקה: ‏{'meta', 'doc', 'orphans', 'word'}. פותח לקריאה בלבד."""
    with open(path, 'rb') as f:
        raw = f.read(BIGGEST + 1)
    if len(raw) > BIGGEST:
        raise Unreadable('הקובץ גדול מדי.')
    try:
        data = json.loads(raw.decode('utf-8-sig'))
    except (ValueError, RecursionError) as e:
        raise Unreadable('הקובץ פגום או קטוע, ואי אפשר לקרוא אותו.') from e
    if isinstance(data, dict) and 'format' not in data and data.get('type') == 'doc':
        data = {'format': 'ktav-yad', 'doc': data}
    if not isinstance(data, dict) or data.get('format') != 'ktav-yad':
        raise Unreadable('זה לא מסמך של "רושם".')
    version = data.get('version', VERSION)
    if not isinstance(version, int) or isinstance(version, bool) or version < 1:
        raise Unreadable('מספר הגרסה שבקובץ אינו תקין.')
    if version > VERSION:
        raise Unreadable('הקובץ נשמר בגרסה חדשה יותר של "רושם", שהתוכנה הזאת עוד לא מכירה.')
    doc = data.get('doc')
    if not isinstance(doc, dict) or doc.get('type') != 'doc' or not isinstance(doc.get('content'), list):
        raise Unreadable('המסמך שבתוך הקובץ פגום.')
    meta = dict_of(data.get('meta'))
    if not list_of(meta.get('systems')):
        meta = meta | {'systems': [{'id': id, 'role': role, 'markFmt': mark, 'labelFmt': mark} for id, role, mark in DEFAULTS]}
    return {'meta': meta, 'doc': doc, 'orphans': list_of(data.get('orphans')), 'package': dict_of(data.get('wordPkg')).get('b64') if meta.get('word') else None}


# ---------- המערכות
class System:
    def __init__(self, raw, at):
        self.id = raw.get('id') if isinstance(raw.get('id'), str) else f's{at + 1}'
        self.role = raw.get('role') if raw.get('role') in ROLES else 'other'
        self.raw, self.section, self.style, self.inner = raw, {}, '', ''
        self.name = text_of(raw.get('name'), 60).strip() or ROLES.get(self.role) or 'הערות'


def systems_of(meta, used, lost):
    """המערכות, כל אחת עם המדור שלה, בסדר שהחלונית מצפה לו: ביאור, הרחבה, מקורות, והשאר. כותרות הצד אחרי השלוש
    הראשונות, כי התפקיד נקבע לפי המקום ברשימה (record.js). הערות השוליים הראשונות הן אלה של Word."""
    found = {}
    for i, raw in enumerate(list_of(meta.get('systems'))):
        if isinstance(raw, dict):
            s = System(raw, i)
            found.setdefault(s.id, s)
    for id in used:  # ביאור של מערכת שלא רשומה בקובץ
        if id not in found:
            found[id] = System({'id': id}, 0)
    sections = [s for s in list_of(dict_of(meta.get('layout')).get('sections')) if isinstance(s, dict)]
    for sec in sections:
        ids = [i for i in list_of(sec.get('systems')) if isinstance(i, str) and i in found]
        for id in ids:
            s = found[id]
            s.section = s.section or sec
            title = text_of(sec.get('title'), 60).strip()
            # השם של מערכת מודפס בחלונית ככותרת של המדור, ולכן כותרת שהודפסה ברושם היא השם
            if len(ids) == 1 and sec.get('showTitle') and sec.get('position') != 'hidden' and title and not (s.raw.get('nameSet') and not sec.get('titleSet')):
                s.name = title
    every = [s for s in found.values() if s.role != 'review' or s.id in used]
    foot = next((s for s in every if s.role == 'foot'), None)
    side = next((s for s in every if s.role == 'side' and s.raw.get('side') not in ('right', 'left')), None)
    ends = [s for s in every if s.role == 'end']
    rest = [s for s in every if s not in (foot, side) and s not in ends]
    first = []
    for role in ('main', 'ext', 'source'):
        one = next((s for s in rest if s.role == role), None)
        if one:
            first.append(one)
            rest.remove(one)
    layout = dict_of(meta.get('layout'))
    order = {i: n for n, sec in enumerate(sections) for i in list_of(sec.get('systems')) if isinstance(i, str)}
    if layout.get('template') == 'regular':
        # בעימוד רגיל המדורים באים בסדר שהמשתמש קבע, והתפקיד לא משנה. בתבניות התורניות שלוש הראשונות קבועות
        first, rest = [], sorted(first + rest, key=lambda s: order.get(s.id, 1000))
    own = first + rest
    # הערות השוליים של Word תמיד אחרונות בחלונית
    shown = [order[s.id] for s in own if s.id in order and s.id in used and s.section.get('position') == 'bottom']
    if shown != sorted(shown) or (foot and foot.id in used and any(n > order.get(foot.id, 1000) for n in shown)):
        lost['סדר המדורים בתחתית העמוד'] += 1
    if len([s for s in ends if s.id in used]) > 1:
        lost['מערכת נוספת של הערות סוף, שנכנסה לראשונה'] += len([s for s in ends if s.id in used]) - 1
    if side:
        side.name = SIDE
        own.insert(min(3, len(own)), side)
    names = {PLAIN.lower(), 'הערת שוליים'}
    for n, s in enumerate(own):
        name, k = s.name, 2
        while name.lower() in names:  # שתי מערכות בשם אחד היו הופכות לסגנון אחד
            name, k = f'{s.name} {k}', k + 1
        s.name = name
        names.add(name.lower())
        s.style, s.inner = f'Note{n + 1}', f'Inner{n + 1}'
    for s in [foot, *ends]:
        if s:
            s.style, s.inner = ('FootnoteText' if s is foot else 'EndnoteText'), 'Inner0'
    return found, own, foot, ends


# ---------- הגדרות העימוד, כמו שהחלונית שומרת אותן (office-0.13/src/pane/settings.js)
PLACE = {'right': 'inner', 'left': 'outer', 'top': 'bottom', 'hidden': 'bottom', 'inline': 'bottom'}


def role_settings(s):
    sec, raw = s.section, s.raw
    lead = sec.get('lead')
    out = {'mark': raw.get('markFmt'), 'label': raw.get('labelFmt'), 'reset': raw.get('reset'), 'rule': raw.get('separator')}
    out = {k: v for k, v in out.items() if isinstance(v, str) and re.fullmatch(r'[\w-]{1,20}', v)}
    if sec:
        place = sec.get('position') if isinstance(sec.get('position'), str) else 'bottom'
        out |= {'show': place != 'hidden', 'place': PLACE.get(place, place), 'cols': int(num(sec.get('columns'), 1, 3, 1)), 'runIn': bool(sec.get('runIn')),
                'title': bool(sec.get('showTitle')), 'font': font_of(sec.get('font')), 'size': num(sec.get('fontSize'), 4, 96, 10),
                'lead': 'until' if lead == 'until' else str(int(num(sec.get('leadN'), 1, 3))) if lead == 'words' and sec.get('leadN') else ''}
    if s.role == 'review':
        out['show'] = False
    return out


def settings_of(meta, own, foot, wants, by_hand=()):
    layout, S = dict_of(meta.get('layout')), dict_of(meta.get('settings'))
    page, body, styles = dict_of(layout.get('page')), dict_of(layout.get('body')), dict_of(meta.get('styles'))
    base = layout.get('template') if layout.get('template') in TEMPLATES else 'mb'
    template = 'classic' if layout.get('preset') == 'classic' and base == 'regular' else base
    para = dict_of(dict_of(styles.get('para')).get('body'))
    free = base in ('regular', 'parallel')
    roles, extra = {}, {'base': template,  # החלונית מקבלת את extra רק כשהוא של התבנית שנבחרה
                          'page': page, 'body': body, 'top': {k: v for k, v in layout.items() if not isinstance(v, (dict, list))}, 'sections': {}}
    for i, s in enumerate(own):
        key = 'side0' if s.name == SIDE else ('main0', 'ext0', 'source0')[i] if i < 3 else f'main{i - 2}'
        roles[key], extra['sections'][key] = role_settings(s), s.section
    if foot:
        roles['foot0'], extra['sections']['foot0'] = role_settings(foot), foot.section
    zones = page.get('hfZones')
    if isinstance(zones, dict):
        extra['zones'] = zones
    heads = {}
    for level in '1234':
        h = dict_of(dict_of(styles.get('heading')).get(level))
        if h:
            heads[level] = {'font': font_of(h.get('font')), 'size': num(h.get('size'), 5, 96, 0), 'align': h.get('align') if h.get('align') in ('right', 'center', 'left') else '',
                            'deco': text_of(h.get('deco'), 20), # רמה שהמספר כתוב בכל הכותרות שלה ביד: מספור אוטומטי היה נוסף עליו
                            'num': '' if h.get('num') == 'none' or level in by_hand else text_of(h.get('num'), 20), 'numBefore': text_of(h.get('numBefore'), 40),
                            'numForm': text_of(h.get('numForm'), 20), 'numAfter': text_of(h.get('numAfter'), 40), 'start': text_of(h.get('startOn'), 10), 'drop': num(h.get('dropTop'), 0, 200, 0)}
    marks_ = dict_of(layout.get('marks'))
    rule = next((r for r in (marks_.get('toraniRule'), S.get('toraniRule'), (S.get('noteRule') or S.get('pwSep')) if free else None) if isinstance(r, str) and r), '')
    side = dict_of(marks_.get('sideHead') or S.get('sideHead'))
    shown = [s.section for s in own if s.section and s.section.get('position') not in ('hidden', 'margin', 'end')]
    number = page.get('pageNum')
    return {'v': 3, 'template': template, 'paper': 'own', **{k: num(page.get(k), 0, 1000, d) for k, d in PAGE.items()}, 'margin': 20,
            'mirror': page.get('mirror') is not False, 'header': 'zones' if 'zones' in extra else '' if page.get('header') is False else 'title' if page.get('headerText') == 'title' else 'auto',
            'pageNum': number if number in ('bottom-center', 'bottom-outer', 'top-outer', '') else 'bottom-center', 'pageNumFmt': 'num' if page.get('pageNumFmt') == 'num' else 'heb',
            'cols': int(num(body.get('columns'), 1, 3, 1)) if free else 0, 'colRule': bool(body.get('colRule')), 'headIn': bool(body.get('headInCols')), 'alignCols': bool(body.get('alignCols')), 'print': bool(body.get('print')),
            'font': font_of(para.get('font')), 'size': num(para.get('size'), 5, 96, 13), 'lh': num(para.get('lh'), 0.8, 4, 1.4), 'gap': num(para.get('spaceAfter'), 0, 100, 2), 'lastCenter': bool(para.get('lastCenter')),
            'paraNum': '' if para.get('num') in (None, 'none') else text_of(para.get('num'), 20), 'noteLh': num(shown[0].get('lh'), 0.8, 4, 0) if shown else 0, 'rule': rule,
            'side': {k: v for k, v in side.items() if k in ('side', 'look', 'align', 'color', 'bold', 'at') and isinstance(v, (str, bool))}, 'heads': heads, 'roles': roles, 'extra': extra, **wants}


PAGE = {'w': 210, 'h': 297, 'top': 20, 'bottom': 20, 'inner': 22, 'outer': 18}


def font_of(v):
    """הגופן הראשון ברשימה, כמו ב־CSS."""
    return re.sub(r'[^\w .,()\'-]', '', text_of(v, 200).split(',')[0]).strip()[:60]


# ---------- הסגנונות
class Look:
    """מה שידוע על הפסקה שנכתבת עכשיו: הגודל שלה, כי ברושם הזחות וסגנונות תו נמדדים ביחס אליו."""
    def __init__(self, size, inner=None):
        self.size, self.inner = size, inner


def rpr(p):
    """עיצוב של רצף, בסדר שהתקן קובע. לטקסט עברי יש ב־Word גודל, גופן והדגשה משלו, ולכן הכול נכתב פעמיים."""
    out = []
    add = out.append
    if p.get('style'):
        add(f'<w:rStyle w:val="{p["style"]}"/>')
    if p.get('font'):
        f = quoteattr(p['font'])
        add(f'<w:rFonts w:ascii={f} w:hAnsi={f} w:eastAsia={f} w:cs={f}/>')
    for k, one, two in (('b', 'b', 'bCs'), ('i', 'i', 'iCs')):
        if p.get(k) is not None:
            v = '' if p[k] else ' w:val="0"'
            add(f'<w:{one}{v}/><w:{two}{v}/>')
    if p.get('caps'):
        add(f'<w:{p["caps"]}/>')
    if p.get('strike'):
        add(f'<w:{p["strike"]}/>')
    if p.get('hidden'):
        add('<w:vanish/>')
    if p.get('color'):
        add(f'<w:color w:val="{p["color"]}"/>')
    if p.get('spacing'):
        add(f'<w:spacing w:val="{round(p["spacing"] * 20)}"/>')
    if p.get('raise'):
        add(f'<w:position w:val="{round(p["raise"] * 2)}"/>')
    if p.get('size'):
        z = max(2, round(p['size'] * 2))
        add(f'<w:sz w:val="{z}"/><w:szCs w:val="{z}"/>')
    if p.get('highlight'):
        add(f'<w:highlight w:val="{p["highlight"]}"/>')
    if p.get('u'):
        add('<w:u w:val="%s"%s/>' % (p['u'], f' w:color="{p["uc"]}"' if p.get('uc') else ''))
    if p.get('vert'):
        add(f'<w:vertAlign w:val="{p["vert"]}"/>')
    if p.get('rtl', True):
        add('<w:rtl/>')
    return f'<w:rPr>{"".join(out)}</w:rPr>' if out else ''


def ppr(p):
    out = []
    add = out.append
    if p.get('style'):
        add(f'<w:pStyle w:val="{p["style"]}"/>')
    for k in ('keepNext', 'keepLines', 'pageBreakBefore'):
        if p.get(k):
            add(f'<w:{k}/>')
    if p.get('widow') is not None:
        add('<w:widowControl/>' if p['widow'] else '<w:widowControl w:val="0"/>')
    if p.get('list'):
        add(f'<w:numPr><w:ilvl w:val="{p["list"][1]}"/><w:numId w:val="{p["list"][0]}"/></w:numPr>')
    if p.get('border'):
        line = lambda side: f'<w:{side} w:val="{p.get("line", "single")}" w:sz="6" w:space="4" w:color="{p.get("borderColor") or "auto"}"/>'
        add(f'<w:pBdr>{"".join(line(s) for s in p["border"])}</w:pBdr>')
    if p.get('shade'):
        add(f'<w:shd w:val="clear" w:color="auto" w:fill="{p["shade"]}"/>')
    if p.get('tabs'):
        add('<w:tabs>' + ''.join(f'<w:tab w:val="{a}" w:leader="{l}" w:pos="{at}"/>' for at, a, l in p['tabs']) + '</w:tabs>')
    if p.get('bidi') is not None:
        add('<w:bidi/>' if p['bidi'] else '<w:bidi w:val="0"/>')
    space = [f'w:{k}="{round(p[v] * 20)}"' for k, v in (('before', 'before'), ('after', 'after')) if p.get(v) is not None]
    if p.get('line_rule'):
        space.append('w:line="%d" w:lineRule="%s"' % p['line_rule'])
    if space:
        add(f'<w:spacing {" ".join(space)}/>')
    ind = [f'w:{k}="{round(p[v])}"' for k, v in (('left', 'start'), ('right', 'end')) if p.get(v) is not None]
    if p.get('first') is not None:
        ind.append(f'w:{"firstLine" if p["first"] >= 0 else "hanging"}="{abs(round(p["first"]))}"')
    if ind:
        add(f'<w:ind {" ".join(ind)}/>')
    if p.get('context') is not None:
        add('<w:contextualSpacing/>' if p['context'] else '<w:contextualSpacing w:val="0"/>')
    if p.get('mirror'):
        add('<w:mirrorIndents/>')
    if p.get('align'):
        # ב־Word "שמאל" של פסקה מימין לשמאל הוא צד ההתחלה שלה
        side = {'right': 'left', 'left': 'right'}.get(p['align'], p['align']) if p.get('rtl', True) else p['align']
        add(f'<w:jc w:val="{"both" if side == "justify" else side}"/>')
    if p.get('outline'):
        add(f'<w:outlineLvl w:val="{p["outline"] - 1}"/>')
    if p.get('section'):
        add(p['section'])
    return f'<w:pPr>{"".join(out)}</w:pPr>' if out else ''


class Writer:
    def __init__(self, data):
        self.meta, self.doc = data['meta'], data['doc']
        self.lost = Counter()
        self.body, self.notes, self.ends, self.comments = [], [], [], []
        self.rels, self.media, self.lists = [], {}, []
        self.bookmarks = self.pictures = 0
        self.before = None  # מעבר עמוד או טור שמחכה לפסקה הבאה
        self.cover = ''
        self.toc = self.index = self.tables_apart = False
        self.cells = 0
        styles = dict_of(self.meta.get('styles'))
        self.paras = {k: v for k, v in dict_of(styles.get('para')).items() if isinstance(v, dict)}
        self.chars = {k: v for k, v in dict_of(styles.get('chars')).items() if isinstance(v, dict)}
        self.wchars = {k: v for k, v in dict_of(styles.get('wchars')).items() if isinstance(v, dict)}
        self.heading = {k: v for k, v in dict_of(styles.get('heading')).items() if isinstance(v, dict)}
        self.usual = {'font': 'Frank Ruhl Libre', 'size': 13, 'lh': 1.4, 'align': 'justify', 'spaceAfter': 2} | self.paras.get('body', {})
        self.size = num(self.usual.get('size'), 2, 400, 13)
        self.lh = num(self.usual.get('lh'), 0.5, 6, 1.4)
        self.page = {k: num(dict_of(dict_of(self.meta.get('layout')).get('page')).get(k), 0, 1000, d) for k, d in PAGE.items()}
        self.page['w'], self.page['h'] = max(40, self.page['w']), max(40, self.page['h'])
        self.columns = dict_of(dict_of(self.meta.get('layout')).get('body'))
        self.style_id = {k: f'P{n + 1}' for n, k in enumerate(k for k in self.paras if k not in ('body', 'note'))}
        self.char_id = {k: f'C{n + 1}' for n, k in enumerate(self.chars)}
        self.wchar_id = {k: f'T{n + 1}' for n, k in enumerate(self.wchars)}
        self.remarks = {c['id']: c for c in list_of(dict_of(self.meta.get('settings')).get('comments')) if isinstance(c, dict) and isinstance(c.get('id'), str)}
        self.remark_number, self.open_remarks = {}, set()
        used, self.last_remark = [], {}
        self.numbered, self.by_hand = set(), set()  # רמות שיש בהן כותרת עם מספר אוטומטי, ושיש בהן כותרת בלעדיו
        self.last = None  # הסגנון של הקטע האחרון שנכתב בהערה הנוכחית, אם הוא של הערה פנימית
        self.closing = []
        self.survey(self.doc, used, 0)
        self.systems, self.own, self.foot, _ = systems_of(self.meta, dict.fromkeys(used), self.lost)
        self.told(set(used))

    def survey(self, node, used, deep):
        """אילו מערכות באמת בשימוש, ואיפה נגמרת כל הערת מגיה."""
        if deep > DEEPEST:
            raise Unreadable('המסמך שבתוך הקובץ פגום.')
        for n in list_of(node.get('content')):
            if not isinstance(n, dict) or not isinstance(n.get('type'), str):
                raise Unreadable('המסמך שבתוך הקובץ פגום.')
            if n['type'] == 'heading':
                a = dict_of(n.get('attrs'))
                (self.by_hand if a.get('numbered') is False else self.numbered).add(str(min(4, int(num(a.get('level'), 1, 6, 1)))))
            if n['type'] == 'note':
                used.append(self.sys_of(n))
            for m in list_of(n.get('marks')):
                if isinstance(m, dict) and m.get('type') == 'comment':
                    self.last_remark[dict_of(m.get('attrs')).get('id')] = id(n)
            if n.get('content'):
                self.survey(n, used, deep + 1)

    def told(self, used):
        """הגדרות של העימוד שאין לחלונית מקום להן, ושמשנות את מה שרואים בחיבור הזה."""
        layout = dict_of(self.meta.get('layout'))
        page = dict_of(layout.get('page'))
        if page.get('header') and page.get('headerText') not in (None, 'auto', 'title') and not page.get('hfZones'):
            self.lost['צורת הכותרת העליונה'] += 1
        if page.get('pageNumFmt') not in (None, 'heb', 'num'):
            self.lost['צורת מספרי העמודים'] += 1
        if any(isinstance(v, (dict, list)) and v and k not in ('page', 'body', 'sections', 'marks', 'mine', 'look', 'ready') for k, v in layout.items()):
            self.lost['הגדרות מיוחדות של התבנית'] += 1
        for s in self.systems.values():
            if s.id not in used:
                continue
            sec, end = s.section, s.role == 'end'
            if s.raw.get('prefix') or (s.raw.get('suffix') and not end):
                self.lost['תוספת לפני הציון או אחריו'] += 1
            if s.raw.get('leadN'):
                self.lost['מילים פותחות שנקבעו למערכת'] += 1
            if end and (num(sec.get('columns'), 1, 9, 1) > 1 or (sec.get('title') or 'הערות סוף') not in ('הערות', 'הערות סוף')):
                self.lost['עיצוב המדור של הערות הסוף'] += 1
            if s is self.foot and sec.get('showTitle') and sec.get('title') not in (None, '', PLAIN):
                self.lost['הכותרת של הערות השוליים'] += 1
        for sec in list_of(layout.get('sections')):
            if isinstance(sec, dict) and sec.get('showTitle') and len([i for i in list_of(sec.get('systems')) if i in used]) > 1:
                self.lost['מדור משותף לכמה מערכות, שנחלק'] += 1
        leaflet = dict_of(self.meta.get('leaflet'))
        if leaflet:
            self.page |= {k: num(leaflet.get(k), 40, 1000, self.page[k]) for k in ('w', 'h')}
            pictures = [f for f in list_of(leaflet.get('frames')) if isinstance(f, dict) and any(isinstance(v, str) and v.startswith('data:image/') for v in f.values())]
            if pictures:
                self.lost['תמונה שבמסגרת של עלון'] += len(pictures)

    @staticmethod
    def sys_of(n):
        v = dict_of(n.get('attrs')).get('sys')
        return v if isinstance(v, str) and v else 's1'

    # ---- פסקאות
    def shape(self, st, size):
        """עיצוב של סגנון או של פסקה: ‏השדות של שניהם נקראים אותו דבר."""
        em = lambda k: None if num(st.get(k), -100, 100) is None else num(st.get(k), -100, 100) * size * 20
        out = {'align': st.get('align') if st.get('align') in ('justify', 'right', 'left', 'center') else None, 'start': em('indent'), 'end': em('indentEnd'), 'first': em('firstIndent'),
               'before': num(st.get('spaceBefore'), 0, 1000), 'after': num(st.get('spaceAfter'), 0, 1000), 'keepNext': bool(st.get('keepNext')),
               'shade': hex_of(st.get('shade')), 'borderColor': hex_of(st.get('borderColor')), 'context': st.get('ctxSpace') if isinstance(st.get('ctxSpace'), bool) else None,
               'widow': st.get('widow') if isinstance(st.get('widow'), bool) else None, 'mirror': st.get('mirror') is True, 'outline': int(num(st.get('outline'), 0, 9, 0)),
               'border': {'box': ('top', 'left', 'bottom', 'right'), 'top': ('top',), 'bottom': ('bottom',), 'topbottom': ('top', 'bottom')}.get(st.get('border') if isinstance(st.get('border'), str) else '')}
        lh = num(st.get('lineHeight', st.get('lh')), 0.5, 6)
        if num(st.get('lineExact'), 1, 500):
            out['line_rule'] = (round(num(st['lineExact'], 1, 500) * 20), 'exact')
        elif num(st.get('lineMin'), 1, 500):
            out['line_rule'] = (round(num(st['lineMin'], 1, 500) * 20), 'atLeast')
        elif lh:
            out['line_rule'] = (round(240 * lh / LEADING), 'auto')
        if isinstance(st.get('tabs'), str):
            tabs = []
            for t in st['tabs'].split(';')[:60]:
                at, align, leader = (t.split(':') + ['', ''])[:3]
                if re.fullmatch(r'\d{1,4}(\.\d+)?', at) and float(at):
                    tabs.append((round(float(at) * TWIP), {'center': 'center', 'end': 'right'}.get(align, 'left'), {'dot': 'dot', 'hyphen': 'hyphen', 'line': 'underscore'}.get(leader, 'none')))
            out['tabs'] = sorted(tabs)
        return {k: v for k, v in out.items() if v not in (None, '', False, 0) or k in ('start', 'end', 'first', 'before', 'after', 'context', 'widow') and v is not None}

    def polish(self, a, st, text):
        """הליטוש של הפסקה (marks.py): מה שיש לו מקום בעימוד ולא ב־Word. מה שנקבע לסגנון נכתב בכל פסקה שלו."""
        pick = lambda k: a[k] if a.get(k) is not None else st.get(k)
        lead = num(pick('lead'), 0, 99, 0)
        until = pick('leadEnd')
        if isinstance(until, str) and until and until in text:
            lead = len(text[:text.index(until) + len(until)].split())
        drop = pick('dropcap')
        out = {'b': a.get('breakBefore') == 'lock', 'n': num(a.get('nudge'), -99, 99, 0), 't': num(pick('track'), -100, 500, 0), 'k': bool(a.get('keepTogether')),
               'x': bool(pick('lastCenter')) and not (st is self.usual or self.usual.get('lastCenter')), 'd': 3 if drop is True else num(drop, 0, 9, 0), 'l': lead,
               'g': pick('ending') == 'goblet', 'c': num(pick('cols'), 0, 6, 0)}
        if pick('indent2'):
            self.lost['הזחה של השורה השנייה'] += 1
        if num(pick('wordSpace'), 0, 1000, 100) != 100:
            self.lost['ריווח בין המילים בפסקה'] += 1
        name = marks.name_of({k: int(v) for k, v in out.items()})
        if not name:
            return None
        # מספר רץ במקום אקראי: בספר ארוך שני שמות אקראיים היו זהים, ואחד מהם נמחק
        name = f'{marks.PREFIX}{self.bookmarks + 1:05x}_' + name[len(marks.PREFIX):].split('_', 1)[1]
        while len(name) > 40:  # האורך הגדול ביותר ב־Word
            name = name.rsplit('_', 1)[0]
            self.lost['פרט אחד בליטוש של פסקה'] += 1
        return name

    def paragraph(self, node, more=None, keep=False):
        a = dict_of(node.get('attrs'))
        level = int(num(a.get('level'), 1, 6, 1)) if node['type'] == 'heading' else 0
        name = a.get('style') if isinstance(a.get('style'), str) else 'body'
        st = self.heading.get(str(min(4, level)), {}) if level else self.paras.get(name, self.usual) if name != 'body' else self.usual
        size = num(a.get('size'), 2, 400) or num(st.get('size'), 2, 400, self.size)
        p = {'bidi': None} | self.shape(a, size)
        style = f'Heading{min(4, level)}' if level else self.style_id.get(name)
        if style:
            p['style'] = style
        if a.get('dir') == 'ltr':
            p['bidi'], p['rtl'] = False, False
            if 'align' not in p:  # היישור של הסגנון נכתב לפסקה מימין לשמאל
                p['align'] = st.get('align') if st.get('align') in ('justify', 'center', 'right', 'left') else 'left'
        if a.get('breakBefore') == 'page':
            p['pageBreakBefore'] = True
        if level:
            if a.get('deco') and a.get('deco') != st.get('deco'):
                self.lost['עיטור של כותרת אחת'] += 1
            if a.get('numbered') is False and str(min(4, level)) in self.numbered and st.get('num') not in (None, 'none'):
                self.lost['כותרת בלי מספר'] += 1
            if a.get('tpl'):
                self.lost['החלפת תבנית באמצע החיבור'] += 1
        elif a.get('numbered') is False and self.usual.get('num') not in (None, 'none'):
            self.lost['פסקה בלי מספר'] += 1
        own = {'font': font_of(a.get('font')), 'size': num(a.get('size'), 2, 400)}
        label = ''
        if isinstance(a.get('wl'), str) and a['wl'].count('|') >= 1:
            # מסמך שבא מ־Word: המספר עצמו נשמר כטקסט
            label = self.text(text_of(a['wl'].split('|')[1], 60) + '\t', own)
            self.lost['מספור אוטומטי שהפך לטקסט'] += 1
        text = plain(node)
        runs = label + self.inline(node, Look(size), {k: v for k, v in own.items() if v})
        mark = self.polish(a, st, text)
        if mark:
            self.bookmarks += 1
            runs = f'<w:bookmarkStart w:id="{self.bookmarks}" w:name="{mark}"/><w:bookmarkEnd w:id="{self.bookmarks}"/>' + runs
        self.put(p | (more or {}), runs, keep)

    def put(self, p, runs='', keep=False):
        if self.before and not keep:
            if self.before == 'page':
                p['pageBreakBefore'] = True
            else:
                runs = '<w:r><w:br w:type="column"/></w:r>' + runs
            self.before = None
        self.body.append((p, runs))

    # ---- טקסט
    def look_of(self, marks_, base, look):
        """העיצוב של רצף אחד. סגנון של רושם נכתב כסגנון תו, והגודל היחסי שלו – כגודל עצמו."""
        p, scale, size = dict(base), 1, None
        for m in marks_:
            a, kind = dict_of(m.get('attrs')), m.get('type')
            if kind in self.char_id:
                st = self.chars[kind]
                p['style'] = self.char_id[kind]
                scale *= num(st.get('scale'), 0.1, 10, 1)
                if kind == 'spaced':
                    p.setdefault('spacing', 0.22 * look.size)  # ברושם זה מה שמדגיש אותו
            elif kind == 'wchar' and a.get('id') in self.wchar_id:
                p['style'] = self.wchar_id[a['id']]
                size = num(self.wchars[a['id']].get('size'), 2, 400) or size
            elif kind == 'bold':
                p['b'] = True
            elif kind == 'italic':
                p['i'] = True
            elif kind == 'underline':
                p['u'], p['uc'] = UNDERLINE.get(a.get('kind'), 'single'), hex_of(a.get('color'))
            elif kind == 'strike':
                p['strike'] = 'dstrike' if a.get('double') else 'strike'
            elif kind in ('sup', 'sub'):
                p['vert'] = kind + 'erscript' if kind == 'sup' else 'subscript'
            elif kind == 'hidden':
                p['hidden'] = True
            elif kind == 'raise':
                p['raise'] = num(a.get('pt'), -100, 100, 0)
            elif kind == 'letterspace':
                p['spacing'] = num(a.get('pt'), -50, 100, 0)
            elif kind == 'caps':
                p['caps'] = 'caps' if a.get('kind') == 'all' else 'smallCaps'
            elif kind == 'color':
                p['color'] = hex_of(a.get('color'))
            elif kind == 'highlight':
                p['highlight'] = nearest(hex_of(a.get('color')) or 'FFF2A8')
            elif kind == 'font':
                p['font'] = font_of(a.get('family'))
            elif kind == 'size':
                size = num(a.get('pt'), 2, 400)
            elif kind == 'scale':
                scale *= num(a.get('pct'), 10, 1000, 100) / 100
        if size or scale != 1:
            p['size'] = (size or look.size) * scale
        if look.inner:
            p['style'] = look.inner  # הסגנון הזה הוא מה שאומר שזו הערה בתוך הערה; ההדגשה והגופן של הסגנון השני נכתבים ישירות
            for m in marks_:
                st = self.chars.get(m.get('type')) or {}
                if st:
                    p.setdefault('b', True) if st.get('bold') else None
                    p.setdefault('font', font_of(st.get('font'))) if st.get('font') else None
        return p

    def text(self, text, p):
        out = []
        text = CONTROL.sub('', text)

        def add(part, rtl):
            if not part:
                return
            look = rpr(p | {'rtl': rtl})
            inside, last = [], 0
            for m in re.finditer(r'[\t\n]', part):
                inside += [said(part[last:m.start()]), '<w:tab/>' if m[0] == '\t' else '<w:br/>']
                last = m.end()
            out.append(f'<w:r>{look}{"".join(inside)}{said(part[last:])}</w:r>')
        last = 0
        for m in LATIN.finditer(text):
            add(text[last:m.start()], True)
            add(m[0], False)
            last = m.end()
        add(text[last:], True)
        return ''.join(out)

    def inline(self, node, look, base=None, note=None):
        """התוכן של פסקה או של הערה. note: בתוך הערה – הערה פנימית היא קטע בסגנון שלה, ולא הערה של Word."""
        base, out, after = base or {}, [], False
        code = f'<w:rPr><w:rStyle w:val="{look.inner}"/></w:rPr>' if look.inner else ''  # גם מעבר שורה וערך למפתח שייכים להערה הפנימית
        for n in list_of(node.get('content')):
            kind, a = n['type'], dict_of(n.get('attrs'))
            marks_ = [m for m in list_of(n.get('marks')) if isinstance(m, dict)]
            p = self.look_of(marks_, base, look)
            if note is not None and kind != 'note':
                if after and look.inner:
                    self.lost['הערה פנימית שממשיכה אחרי הערה שבתוכה, ונחלקה לשתיים'] += 1
                    out.append(GAP if self.last == look.inner else '')
                after, self.last = False, look.inner
            link = next((dict_of(m.get('attrs')) for m in marks_ if m.get('type') == 'link'), None)
            begin, end = self.remark(n, marks_, note)
            out.append(begin)
            if kind == 'text':
                run = self.text(n['text'] if isinstance(n.get('text'), str) else '', p)
                href = link and text_of(link.get('href'), 2000)
                if href and re.match(r'(https?:|mailto:)', href, re.I) and note is None:
                    self.rels.append(('hyperlink', href, True))
                    run = f'<w:hyperlink r:id="rId{len(self.rels) + 20}">{run}</w:hyperlink>'
                elif link:
                    self.lost['קישור שהפך לטקסט'] += 1
                out.append(run)
            elif kind == 'hard_break':
                out.append(f'<w:r>{code}<w:br/></w:r>')
            elif kind == 'note':
                out.append(self.note(n, a, note))
                after = True
            elif kind == 'index_entry':
                out.append(entry(a, code))
                self.index = True
            elif kind == 'xref':
                out.append(self.text(text_of(a.get('cache'), LONG) or '?', p))
                self.lost['הפניה צולבת שהפכה לטקסט'] += 1
            elif kind == 'word_object':
                out.append(self.item(a, p, note))
            else:
                self.lost['פריט שלא מוכר'] += 1
                out.append(self.inline(n, look, base, note) if n.get('content') else '')
            out.append(end)
        return ''.join(out)

    def note(self, n, a, outer):
        system = self.systems[self.sys_of(n)]
        if a.get('done'):
            self.lost['סימון "טופל" של הערה'] += 1
        if a.get('look'):
            self.lost['עיצוב של כותרת צד אחת'] += 1
        size = num(system.section.get('fontSize'), 2, 400) or num(self.paras.get('note', {}).get('size'), 2, 400, 10.5)
        if outer is not None:
            if not n.get('content'):
                self.lost['הערה פנימית ריקה'] += 1
                return ''
            if system.role == 'end':
                self.lost['הערת סוף בתוך הערה, שהפכה להערת שוליים'] += 1
            # שני קטעים צמודים באותו סגנון היו נהיים הערה אחת
            gap = GAP if self.last == system.inner else ''
            self.last = system.inner
            return gap + self.inline(n, Look(size, system.inner), {}, outer)
        ends = system.role == 'end'
        kept = self.ends if ends else self.notes
        number = len(kept) + 1
        kept.append('')
        word = 'endnote' if ends else 'footnote'
        held, self.last = [], None
        runs = self.inline(n, Look(size), {}, held)
        ref = f'<w:r><w:rPr><w:rStyle w:val="{word.capitalize()}Reference"/></w:rPr>'
        kept[number - 1] = f'<w:{word} w:id="{number}"><w:p><w:pPr><w:pStyle w:val="{system.style}"/></w:pPr>{ref}<w:{word}Ref/></w:r>{runs}</w:p></w:{word}>'
        # הערת מגיה על טקסט שבתוך הערה מסומנת ליד הציון שלה; ואם היא התחילה בגוף – שם היא נגמרת
        begin = ''.join(f'<w:commentRangeStart w:id="{c}"/>' for c in held)
        end = ''.join(f'<w:commentRangeEnd w:id="{c}"/><w:r><w:commentReference w:id="{c}"/></w:r>' for c in held + self.closing)
        self.closing = []
        return f'{begin}{ref}<w:{word}Reference w:id="{number}"/></w:r>{end}'

    def remark(self, n, marks_, note):
        """הערות מגיה: תחילת הטווח וסופו. כמה טווחים של אותה הערה נהיים אחד, מהראשון עד האחרון."""
        begin, end = [], []
        for m in marks_:
            key = dict_of(m.get('attrs')).get('id')
            if m.get('type') != 'comment' or key not in self.remarks:
                continue
            if key not in self.remark_number:
                c = self.remarks[key]
                self.remark_number[key] = number = len(self.comments)
                if c.get('done'):
                    self.lost['סימון "טופל" של הערת מגיה'] += 1
                when = c.get('date') if isinstance(c.get('date'), str) and re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d+)?Z?', c['date']) else ''
                paras = ''.join(f'<w:p><w:pPr><w:bidi/></w:pPr>{self.text(t, {})}</w:p>' for t in text_of(c.get('text'), LONG).split('\n'))
                self.comments.append(f'<w:comment w:id="{number}" w:author={quoteattr(text_of(c.get("author"), 100) or "רושם")}' + (f' w:date="{when}"' if when else '') + f' w:initials="">{paras}</w:comment>')
                if note is None:
                    begin.append(f'<w:commentRangeStart w:id="{number}"/>')
                    self.open_remarks.add(key)
                else:
                    note.append(number)
            if key in self.open_remarks and self.last_remark.get(key) == id(n):
                number = self.remark_number[key]
                if note is not None:
                    self.closing.append(number)
                    self.open_remarks.discard(key)
                    continue
                end.append(f'<w:commentRangeEnd w:id="{number}"/><w:r><w:commentReference w:id="{number}"/></w:r>')
                self.open_remarks.discard(key)
        return ''.join(begin), ''.join(end)

    # ---- תמונות
    def picture(self, src, mm, crop=(0, 0, 0, 0), name='', high=None, most=None):
        """תמונה בתוך השורה, ברוחב של mm. ריק – התמונה לא בקובץ, או שהיא מסוג שאי אפשר לשים במסמך."""
        m = re.match(r'data:image/([a-z+.]+)(?:;[^,;]*)*;base64,', src, re.I) if isinstance(src, str) else None
        kind = m and PICTURE.get(m[1].lower())
        try:
            data = base64.b64decode(re.sub(r'\s', '', src[m.end():]), validate=True) if kind else b''
        except (binascii.Error, ValueError):
            data = b''
        w, h = pixels(data)
        if not data or not (w and h):
            return ''
        if data not in self.media:
            self.media[data] = (f'image{len(self.media) + 1}.{kind}', len(self.rels) + 21)
            self.rels.append(('image', 'media/' + self.media[data][0], False))
        t, r, b, l = (num(v, 0, 90, 0) for v in crop)
        high = high or mm * (h * max(1, 100 - t - b)) / (w * max(1, 100 - l - r))
        if most and high > most:
            mm, high = mm * most / high, most
        self.pictures += 1
        cx, cy = max(1, round(mm * EMU)), max(1, round(high * EMU))
        cut = f'<a:srcRect l="{round(l * 1000)}" t="{round(t * 1000)}" r="{round(r * 1000)}" b="{round(b * 1000)}"/>' if t or r or b or l else ''
        return (f'<w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="{cx}" cy="{cy}"/><wp:docPr id="{self.pictures}" name={quoteattr(name or f"תמונה {self.pictures}")}/>'
                f'<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:pic><pic:nvPicPr><pic:cNvPr id="{self.pictures}" name="{self.media[data][0]}"/><pic:cNvPicPr/></pic:nvPicPr>'
                f'<pic:blipFill><a:blip r:embed="rId{self.media[data][1]}"/>{cut}<a:stretch><a:fillRect/></a:stretch></pic:blipFill><pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
                f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r>')

    @property
    def width(self):
        return max(10, self.page['w'] - self.page['inner'] - self.page['outer'])

    @property
    def tall(self):
        return max(10, self.page['h'] - self.page['top'] - self.page['bottom'])

    def image(self, a):
        percent = num(a.get('width'), 1, 100, 60)
        run = self.picture(a.get('src'), self.width * percent / 100, [a.get(k) for k in ('cropT', 'cropR', 'cropB', 'cropL')], text_of(a.get('caption')), most=self.tall) if note_free(a) else ''
        align = a.get('align') if a.get('align') in ('left', 'right', 'center') else 'center'
        caption = text_of(a.get('caption'), LONG)
        if not run:
            self.lost['תמונה'] += 1
            run = self.text('[תמונה שלא הועברה]', {})
        elif a.get('wrap') not in (None, 'none'):
            self.lost['תמונה שהטקסט עטף, ועומדת עכשיו בשורה משלה'] += 1
        self.put({'align': align, 'keepNext': bool(caption)}, run)
        if caption:
            self.put({'align': align}, self.text(caption, {'size': self.size * 0.85}))

    def item(self, a, p, note):
        """פריט שבא מ־Word: תמונה בשורה, תיבת טקסט, או שורה של טבלה שנשמרה כמו שהייתה."""
        run = self.picture(a.get('src'), num(a.get('w'), 0.5, 1000, 0) or 20, name=text_of(a.get('label')), high=num(a.get('h'), 0.5, 1000), most=self.tall) if note is None else ''
        if run:
            return run
        words = '\n'.join(''.join(text_of(t, LONG) for t in list_of(row)) for row in list_of(a.get('boxParts'))) or text_of(a.get('label'), LONG)
        self.lost['תמונה בתוך הערה' if note is not None and isinstance(a.get('src'), str) and a['src'] else 'תיבת טקסט, ורק הטקסט שלה הועבר'] += 1
        return self.text(f'[{words or "פריט שלא הועבר"}]', p)

    # ---- הבלוקים
    def blocks(self, nodes, more=None, deep=0, level=0):
        if deep > DEEPEST:
            raise Unreadable('המסמך שבתוך הקובץ פגום.')
        for n in nodes:
            kind, a = n['type'], dict_of(n.get('attrs'))
            if kind in ('paragraph', 'heading'):
                self.paragraph(n, more)
            elif kind in ('ordered_list', 'bullet_list'):
                self.list(n, a, kind, deep, level)
            elif kind == 'blockquote':
                self.blocks(list_of(n.get('content')), (more or {}) | {'start': 400 + (more or {}).get('start', 0), 'end': 400}, deep + 1, level)
            elif kind == 'divider':
                self.divider(a)
            elif kind == 'page_break':
                self.settle()
                self.before = 'page'
                if a.get('story'):
                    self.lost['מסגרות של עלון'] += 1
            elif kind == 'column_break':
                self.settle()
                self.before = 'column'
            elif kind == 'section_break':
                self.section(a)
            elif kind == 'toc':
                self.contents(a)
            elif kind == 'index_block':
                self.index = True
                if a.get('title') not in (None, '', 'מפתח עניינים') or a.get('by') == 'seif':
                    self.lost['כותרת או צורה של המפתח'] += 1
                if n is not self.doc['content'][-1]:
                    self.lost['מקום המפתח: הוא נבנה בסוף החיבור'] += 1
            elif kind == 'image':
                self.image(a)
            elif kind == 'title_page':
                self.title(n, a)
            elif kind == 'table':
                self.settle()
                if self.body and isinstance(self.body[-1], str):
                    self.tables_apart = True
                    self.body.append(({'style': 'Between'}, ''))  # שתי טבלאות צמודות נראות ב־Word כטבלה אחת
                self.body.append(self.table(n, a, deep))
            elif n.get('content') and all(isinstance(c, dict) and c.get('type') in ('text', 'note', 'hard_break') for c in n['content']):
                self.lost['פריט שלא מוכר'] += 1
                self.paragraph({**n, 'type': 'paragraph', 'attrs': {}}, more)
            else:
                self.lost['פריט שלא מוכר'] += 1
                self.blocks(list_of(n.get('content')), more, deep + 1, level)

    def settle(self):
        """מעבר שמחכה, ואין אחריו פסקה שתישא אותו."""
        if self.before:
            self.put({})

    def list(self, n, a, kind, deep, level):
        form = 'bullet' if kind == 'bullet_list' else a.get('kind') if a.get('kind') in LIST else 'decimal'
        same = next((i for i in range(len(self.lists) - 1, -1, -1) if self.lists[i][:2] == (form, level)), None)
        if a.get('cont') and same is not None:
            number = same + 1
        else:
            self.lists.append((form, level, int(num(a.get('order'), 0, 30000, 1))))
            number = len(self.lists)
        at = 720 * (level + 1)
        for entry_ in list_of(n.get('content')):
            for i, b in enumerate(list_of(entry_.get('content'))):
                if b['type'] in ('ordered_list', 'bullet_list'):
                    self.list(b, dict_of(b.get('attrs')), b['type'], deep + 1, min(8, level + 1))
                elif b['type'] == 'paragraph':
                    # הזחה של הפסקה עצמה אינה גוברת על זו של הרשימה
                    self.paragraph(b, {'list': (number, level), 'start': at, 'first': -360} if not i else {'start': at, 'first': 0})
                else:
                    self.blocks([b], {'start': at}, deep + 1, min(8, level + 1))

    def divider(self, a):
        kind, caption = a.get('kind') if isinstance(a.get('kind'), str) else 'ornament', text_of(a.get('caption'), LONG).strip()
        if kind in ('line', 'double') and not caption:
            return self.put({'border': ('bottom',), 'line': 'double' if kind == 'double' else 'single', 'after': 6})
        sign = DIVIDER.get(kind, '')
        self.put({'align': 'center', 'before': 6, 'after': 6}, self.text(f'{sign} {caption} {sign}'.strip() if caption and kind in ('ornament', 'stars', 'diamond') else caption or sign or '❦', {}))

    def contents(self, a):
        """תוכן עניינים: שדה של Word, ובתוכו הכותרות כמו שהן עכשיו. מספרי העמודים נקבעים בעימוד."""
        if self.toc:
            self.lost['תוכן עניינים נוסף'] += 1
            return
        self.toc = True
        depth = int(num(a.get('depth'), 1, 4, 2))
        title = text_of(a.get('title'), LONG)
        if title:
            self.put({'align': 'center', 'keepNext': True}, self.text(title, {'b': True, 'size': self.size * 1.2}))
        found = [(int(num(dict_of(n.get('attrs')).get('level'), 1, 4, 1)), plain(n)) for n in self.doc['content'] if n['type'] == 'heading' and plain(n).strip()]
        found = [x for x in found if x[0] <= depth] or [(1, '')]
        field = lambda t: f'<w:r><w:fldChar w:fldCharType="{t}"/></w:r>'
        for i, (level, text) in enumerate(found):
            begin = field('begin') + f'<w:r><w:instrText xml:space="preserve"> TOC \\o "1-{depth}" \\h \\z \\u </w:instrText></w:r>' + field('separate') if not i else ''
            self.put({'style': f'TOC{level}'}, begin + self.text(text, {}) + (field('end') if i == len(found) - 1 else ''))

    def title(self, n, a):
        first = n is self.doc['content'][0]
        if first:
            self.cover = a.get('look') if a.get('look') in ('plain', 'frame', 'gate', 'full') else 'plain'
        else:
            self.settle()
            self.before = 'page' if self.body else None
            self.lost['דף שער באמצע החיבור, שהפך לעמוד רגיל'] += 1
        for q in list_of(n.get('content')):
            self.paragraph(q, {'align': 'center'})
        self.before = 'page'

    # ---- טבלאות
    def table(self, n, a, deep):
        rows, tall, count = [], {}, 0  # tall: עמודה ← [כמה שורות נשארו, כמה עמודות]
        widths = {}
        every = list_of(n.get('content'))
        for at, r in enumerate(every):
            cells, col = [], 0
            queue = list_of(r.get('content'))[::-1]
            while queue or tall and col <= max(tall):
                self.cells += 1
                if self.cells > CELLS:
                    raise Unreadable('הטבלאות שבמסמך גדולות מדי.')
                if col in tall:
                    left, span = tall[col]
                    cells.append((span, {}, None, 'continue', ''))
                    tall[col] = (left - 1, span)
                    if left <= 1:
                        del tall[col]
                    col += span
                    continue
                if not queue:  # שורה קצרה: תא ריק, כדי שהמיזוג שאחריו יישאר בעמודה שלו
                    cells.append((1, {}, None, '', ''))
                    col += 1
                    continue
                c = queue.pop()
                q = dict_of(c.get('attrs'))
                span, deepc = int(num(q.get('colspan'), 1, 60, 1)), int(num(q.get('rowspan'), 1, len(every) - at, 1))
                for i, w in enumerate(list_of(q.get('colwidth'))[:span]):
                    widths.setdefault(col + i, num(w, 1, 5000, 0))
                cells.append((span, q, list_of(c.get('content')), 'restart' if deepc > 1 else '', c['type']))
                if deepc > 1:
                    tall[col] = (deepc - 1, span)
                col += span
            count = max(count, col)
            rows.append(cells)
        count = max(1, count)
        whole = self.width * TWIP
        known = all(widths.get(i) for i in range(count))
        total = sum(widths[i] for i in range(count)) if known else count
        # ברושם הרוחב בפיקסלים; טבלה שרחבה מהעמוד מתכווצת אליו
        grid = [max(100, round((widths[i] if known else 1) * (min(15, whole / total) if known else whole / total))) for i in range(count)]
        lines = lambda on: ''.join(f'<w:{s} w:val="{"single" if s in on else "nil"}" w:sz="4" w:space="0" w:color="auto"/>' for s in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV'))
        on = {'outer': 'top left bottom right', 'inner': 'insideH insideV', 'horiz': 'top bottom insideH', 'none': ''}.get(a.get('borders'), 'top left bottom right insideH insideV').split()
        align = {'center': 'center', 'end': 'right'}.get(a.get('align'))
        out = [f'<w:tbl><w:tblPr><w:bidiVisual/><w:tblW w:w="{sum(grid)}" w:type="dxa"/>' + (f'<w:jc w:val="{align}"/>' if align else '') + f'<w:tblBorders>{lines(on)}</w:tblBorders><w:tblLayout w:type="fixed"/></w:tblPr>'
               f'<w:tblGrid>{"".join(f"<w:gridCol w:w={quoteattr(str(g))}/>" for g in grid)}</w:tblGrid>']
        for i, cells in enumerate(rows):
            if not cells:
                continue
            head = i == 0 and all(kind == 'table_header' for *_, kind in cells)
            out.append('<w:tr>' + ('<w:trPr><w:tblHeader/></w:trPr>' if head else ''))
            col = 0
            for span, q, content, merge, _ in cells:
                valign = {'middle': 'center', 'bottom': 'bottom'}.get(q.get('valign'))
                fill = hex_of(q.get('background'))
                out.append(f'<w:tc><w:tcPr><w:tcW w:w="{sum(grid[col:col + span])}" w:type="dxa"/>' + (f'<w:gridSpan w:val="{span}"/>' if span > 1 else '')
                           + (f'<w:vMerge w:val="{merge}"/>' if merge else '') + (f'<w:shd w:val="clear" w:color="auto" w:fill="{fill}"/>' if fill else '') + (f'<w:vAlign w:val="{valign}"/>' if valign else '') + '</w:tcPr>')
                col += span
                kept, self.body = self.body, []
                self.blocks(content or [], None, deep + 1)
                if self.before:
                    self.settle()
                if not self.body or isinstance(self.body[-1], str):
                    self.body.append(({}, ''))
                inside, self.body = self.body, kept
                out.append(xml_of(inside) + '</w:tc>')
            out.append('</w:tr>')
        return ''.join(out) + '</w:tbl>'

    # ---- מקטעים
    def section(self, a):
        """סוף של מקטע. ב־Word המאפיינים של מקטע כתובים בפסקה האחרונה שלו, וברושם – במעבר שלפניו."""
        self.settle()
        if not self.body or isinstance(self.body[-1], str) or 'section' in self.body[-1][0]:
            self.body.append(({}, ''))
        self.body[-1][0]['section'] = self.section_xml()
        self.now = {k: a[k] for k in ('start', 'cols', 'colGap', 'colRule', 'top', 'bottom', 'inner', 'outer') if a.get(k) is not None}

    now = {}

    def section_xml(self):
        a, page = self.now, self.page | {k: num(self.now.get(k), 0, 1000) for k in ('top', 'bottom', 'inner', 'outer') if num(self.now.get(k), 0, 1000) is not None}
        raw = dict_of(dict_of(self.meta.get('layout')).get('page'))
        t = lambda mm: round(mm * TWIP)
        cols = int(num(a.get('cols'), 1, 6) or (num(self.columns.get('columns'), 1, 6, 1) if dict_of(self.meta.get('layout')).get('template') in ('regular', 'parallel', None) else 1))
        gap = num(a.get('colGap', self.columns.get('colGap')), 0, 200, 8)
        rule = a.get('colRule', self.columns.get('colRule'))
        start = {'odd': 'oddPage', 'even': 'evenPage', 'continuous': 'continuous'}.get(a.get('start'), 'nextPage')
        first = int(num(raw.get('firstPage'), 0, 30000, 1))
        letters = 'decimal' if raw.get('pageNumFmt') == 'num' else 'hebrew1'
        foot = '<w:footerReference w:type="default" r:id="rId5"/>' if raw.get('pageNum', 'bottom-center') else ''
        number = f'<w:pgNumType w:fmt="{letters}"' + (f' w:start="{first}"' if not a else '') + '/>'
        return (f'<w:sectPr>{foot}<w:type w:val="{start}"/><w:pgSz w:w="{t(page["w"])}" w:h="{t(page["h"])}"/>'
                f'<w:pgMar w:top="{t(page["top"])}" w:right="{t(page["inner"])}" w:bottom="{t(page["bottom"])}" w:left="{t(page["outer"])}" w:header="{t(min(8, page["top"] / 2))}" w:footer="{t(min(8, page["bottom"] / 2))}" '
                f'w:gutter="{t(num(raw.get("gutter"), 0, 100, 0))}"/>{number}<w:cols w:num="{cols}" w:space="{t(gap)}"{" w:sep=%s" % quoteattr("1") if rule else ""}/><w:bidi/></w:sectPr>')

    # ---- החבילה
    def styles(self):
        out = []

        def style(id, name, kind, p='', r='', based=None, more=''):
            out.append(f'<w:style w:type="{kind}"{more} w:styleId="{id}"><w:name w:val={quoteattr(name)}/>' + (f'<w:basedOn w:val="{based}"/>' if based else '') + '<w:qFormat/>' + p + r + '</w:style>')
        custom = ' w:customStyle="1"'
        look = lambda st: rpr({'font': font_of(st.get('font')), 'size': num(st.get('size'), 2, 400), 'b': True if st.get('bold') else None, 'i': True if st.get('italic') else None,
                               'u': 'single' if st.get('underline') else None, 'color': hex_of(st.get('color')), 'rtl': False})
        base = self.usual
        style('Normal', 'Normal', 'paragraph', ppr({'bidi': True} | self.shape(base, self.size)), look(base), None, ' w:default="1"')
        taken = {'normal', 'footnote text', 'endnote text'}

        def free(name, otherwise):
            name = text_of(name, 100).strip().replace(',', ' ') or otherwise
            made, n = name, 2
            while made.lower() in taken:
                made, n = f'{name} {n}', n + 1
            taken.add(made.lower())
            return made
        for level in '1234':
            h = self.heading.get(level, {})
            size = num(h.get('size'), 2, 400, self.size)
            style('Heading' + level, 'heading ' + level, 'paragraph', ppr(self.shape({'align': 'right'} | h, size) | {'keepNext': True, 'before': num(h.get('spaceBefore'), 0, 1000, 8), 'after': num(h.get('spaceAfter'), 0, 1000, 4), 'outline': int(level)}),
                  look({'bold': True} | h), 'Normal')
            style('TOC' + level, 'toc ' + level, 'paragraph', ppr({'start': 300 * (int(level) - 1)}), '', 'Normal')
        for k, id in self.style_id.items():
            st = self.paras[k]
            style(id, free(st.get('name'), k), 'paragraph', ppr(self.shape(st, num(st.get('size'), 2, 400, self.size))), look(st), 'Normal', custom)
        note = {'font': base.get('font'), 'size': 10.5, 'lh': 1.32, 'spaceAfter': 0, 'align': 'justify'} | self.paras.get('note', {})

        def of(s):
            sec = s.section if s else {}
            return look({'font': font_of(sec.get('font')) or note.get('font'), 'size': num(sec.get('fontSize'), 2, 400) or note.get('size'), 'color': s.raw.get('color') if s else None})
        shape = ppr(self.shape(note, num(note.get('size'), 2, 400, 10.5)))
        if self.tables_apart:
            style('Between', free('בין טבלאות', ''), 'paragraph', ppr({'before': 0, 'after': 0, 'line_rule': (20, 'exact')}), rpr({'size': 1, 'rtl': False}), 'Normal', custom)
        style('FootnoteText', 'footnote text', 'paragraph', shape, of(self.foot), 'Normal')
        style('EndnoteText', 'endnote text', 'paragraph', shape, of(next((s for s in self.systems.values() if s.role == 'end'), None)), 'Normal')
        for n in ('footnote', 'endnote'):
            style(n.capitalize() + 'Reference', n + ' reference', 'character', '', '<w:rPr><w:vertAlign w:val="superscript"/></w:rPr>')
        for s in self.own:
            style(s.style, OURS + s.name, 'paragraph', '', of(s), 'FootnoteText', custom)
        # סגנון לכל מערכת גם בתוך הערה: כך הגשר יודע שקטע בהערה הוא הערה פנימית
        style('Inner0', INNER + PLAIN, 'character', '', '', None, custom)
        for s in self.own:
            style(s.inner, INNER + s.name, 'character', '', rpr({'color': hex_of(s.raw.get('color')), 'rtl': False}), None, custom)
        for k, id in self.char_id.items():
            st = self.chars[k]
            style(id, free(st.get('name'), k), 'character', '', look({**st, 'size': None}), None, custom)
        for k, id in self.wchar_id.items():
            style(id, free(self.wchars[k].get('name'), k), 'character', '', look(self.wchars[k]), None, custom)
        return (f'{X}<w:styles {W}><w:docDefaults><w:rPrDefault><w:rPr><w:lang w:val="en-US" w:bidi="he-IL"/></w:rPr></w:rPrDefault><w:pPrDefault/></w:docDefaults>{"".join(out)}</w:styles>')

    def numbering(self):
        """לכל רשימה הגדרה משלה, עם המספר שהיא מתחילה בו: הגשר לא מכיר התחלה מחדש (startOverride) של הגדרה משותפת."""
        many, one = [], []
        for n, (form, at, start) in enumerate(self.lists):
            levels = []
            for level in range(9):
                kind, text = ('bullet', BULLETS[level % 4]) if form == 'bullet' else (LIST[form][0], LIST[form][1].format(level + 1))
                levels.append(f'<w:lvl w:ilvl="{level}"><w:start w:val="{start if level == at else 1}"/><w:numFmt w:val="{kind}"/><w:lvlText w:val="{text}"/><w:lvlJc w:val="left"/><w:pPr><w:ind w:left="{720 * (level + 1)}" w:hanging="360"/></w:pPr></w:lvl>')
            many.append(f'<w:abstractNum w:abstractNumId="{n}"><w:multiLevelType w:val="hybridMultilevel"/>{"".join(levels)}</w:abstractNum>')
            one.append(f'<w:num w:numId="{n + 1}"><w:abstractNumId w:val="{n}"/></w:num>')
        return f'{X}<w:numbering {W}>{"".join(many)}{"".join(one)}</w:numbering>'

    def package(self):
        self.blocks(self.doc['content'])
        self.settle()
        if not self.body or isinstance(self.body[-1], str):
            self.body.append(({}, ''))
        for key in sorted(self.open_remarks):  # טווח שלא נסגר היה משאיר הערה שלא קשורה לכלום
            number = self.remark_number[key]
            self.body[-1] = self.body[-1][0], self.body[-1][1] + f'<w:commentRangeEnd w:id="{number}"/><w:r><w:commentReference w:id="{number}"/></w:r>'
        unused = len(self.remarks) - len(self.remark_number)
        if unused:
            self.lost['הערת מגיה שהטקסט שלה נמחק'] += unused
        body = xml_of(self.body) + self.section_xml()
        wants = {'index': self.index, 'toc': 'doc' if self.toc else '', 'w': self.page['w'], 'h': self.page['h']}
        if self.cover:
            wants['cover'] = self.cover
        chosen = safe(settings_of(self.meta, self.own, self.foot, wants, self.by_hand - self.numbered))
        settings = json.dumps(chosen, ensure_ascii=False, allow_nan=False)
        if len(settings.encode()) > 700_000:  # הגשר לא קורא הגדרות של יותר ממגה אחד
            self.lost['הגדרות מיוחדות של התבנית'] += 1
            settings = json.dumps(chosen | {'extra': None}, ensure_ascii=False, allow_nan=False)
        title = text_of(self.meta.get('title'), 200).strip()
        many = lambda word, id, inside: (f'<w:{word} w:type="separator" w:id="-1"><w:p><w:r><w:separator/></w:r></w:p></w:{word}><w:{word} w:type="continuationSeparator" w:id="0"><w:p><w:r><w:continuationSeparator/></w:r></w:p></w:{word}>'
                                         + ''.join(inside))
        types = ['<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>']
        types += [f'<Default Extension="{e}" ContentType="image/{e}"/>' for e in sorted({n.rsplit('.', 1)[1] for n, _ in self.media.values()})]
        parts = {'document': ('document.main', f'<w:document {W}><w:body>{body}</w:body></w:document>'), 'styles': ('styles', self.styles()[len(X):]),
                 'footnotes': ('footnotes', f'<w:footnotes {W}>{many("footnote", 0, self.notes)}</w:footnotes>'), 'endnotes': ('endnotes', f'<w:endnotes {W}>{many("endnote", 0, self.ends)}</w:endnotes>'),
                 'numbering': ('numbering', self.numbering()[len(X):]), 'footer1': ('footer', f'<w:ftr {W}><w:p><w:pPr><w:bidi/><w:jc w:val="center"/></w:pPr><w:fldSimple w:instr=" PAGE "><w:r><w:t>1</w:t></w:r></w:fldSimple></w:p></w:ftr>'),
                 'settings': ('settings', f'<w:settings {W}>{"<w:mirrorMargins/>" if dict_of(dict_of(self.meta.get("layout")).get("page")).get("mirror") is not False else ""}<w:themeFontLang w:val="en-US" w:bidi="he-IL"/></w:settings>')}
        if self.comments:
            parts['comments'] = ('comments', f'<w:comments {W}>{"".join(self.comments)}</w:comments>')
        types += [f'<Override PartName="/word/{n}.xml" ContentType="{KIND}{k}+xml"/>' for n, (k, _) in parts.items()]
        types.append('<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/><Override PartName="/customXml/itemProps1.xml" ContentType="application/vnd.openxmlformats-officedocument.customXmlProperties+xml"/>')
        fixed = [('styles', 'styles.xml'), ('footnotes', 'footnotes.xml'), ('endnotes', 'endnotes.xml'), ('numbering', 'numbering.xml'), ('footer', 'footer1.xml'), ('settings', 'settings.xml'), ('customXml', '../customXml/item1.xml')] + (
            [('comments', 'comments.xml')] if self.comments else [])
        rel = lambda id, kind, target, out=False: f'<Relationship Id="rId{id}" Type="{REL}{kind}" Target={quoteattr(target)}{" TargetMode=%s" % quoteattr("External") if out else ""}/>'
        rels = lambda inside: f'{X}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">{inside}</Relationships>'
        files = {'[Content_Types].xml': f'{X}<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">{"".join(types)}</Types>',
                 '_rels/.rels': rels(rel(1, 'officeDocument', 'word/document.xml') + '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>'),
                 'word/_rels/document.xml.rels': rels(''.join(rel(i + 1, *r) for i, r in enumerate(fixed)) + ''.join(rel(i + 21, *r) for i, r in enumerate(self.rels))),
                 **{f'word/{n}.xml': X + text for n, (_, text) in parts.items()},
                 'docProps/core.xml': f'{X}<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>{escape(title)}</dc:title></cp:coreProperties>',
                 'customXml/item1.xml': f'{X}<layout xmlns="urn:roshem:layout">{escape(settings)}</layout>',
                 'customXml/itemProps1.xml': f'{X}<ds:datastoreItem ds:itemID="{{7B0B1A52-6C2E-4D57-9A53-2F6D1C8E4A10}}" xmlns:ds="http://schemas.openxmlformats.org/officeDocument/2006/customXml"><ds:schemaRefs><ds:schemaRef ds:uri="urn:roshem:layout"/></ds:schemaRefs></ds:datastoreItem>',
                 'customXml/_rels/item1.xml.rels': rels(rel(1, 'customXmlProps', 'itemProps1.xml'))}
        out = io.BytesIO()
        with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
            for name, text in files.items():
                z.writestr(name, text)
            for data, (name, _) in self.media.items():
                z.writestr('word/media/' + name, data, zipfile.ZIP_STORED)
        return out.getvalue()


def note_free(a):
    return isinstance(a.get('src'), str)


def said(text):
    return f'<w:t xml:space="preserve">{escape(text)}</w:t>' if text else ''


def xml_of(body):
    return ''.join(b if isinstance(b, str) else f'<w:p>{ppr(b[0])}{b[1]}</w:p>' for b in body)


def plain(node):
    """הטקסט של פסקה, בלי ההערות שבה."""
    return ''.join(n['text'] if n['type'] == 'text' and isinstance(n.get('text'), str) else ' ' if n['type'] == 'hard_break' else '' for n in list_of(node.get('content')))


def entry(a, look=''):
    """ערך למפתח: שדה XE, כמו שהחלונית כותבת (edits.py)."""
    clean = lambda t: re.sub(r'([\\":])', r'\\\1', text_of(t).strip())
    term, sub, see = clean(a.get('term')), clean(a.get('sub')), clean(a.get('see'))
    if not term:
        return ''
    code = f' XE "{term}{":" + sub if sub else ""}"' + (f' \\t "ראה {see}"' if see else '') + ' '
    return f'<w:r>{look}<w:fldChar w:fldCharType="begin"/></w:r><w:r>{look}<w:instrText xml:space="preserve">{escape(code)}</w:instrText></w:r><w:r>{look}<w:fldChar w:fldCharType="end"/></w:r>'


def nearest(color):
    """ב־Word יש רק כמה צבעי מרקר: הקרוב ביותר לפי הגוון. צבע בהיר מאוד של רושם הוא אותו גוון, חלש."""
    rgb = [int(color[i:i + 2], 16) for i in (0, 2, 4)]
    low, high = min(rgb), max(rgb)
    if high - low < 12:
        return 'lightGray'
    full = [255 * (c - low) / (high - low) for c in rgb]
    return min((k for k in HIGHLIGHT if k != 'lightGray'), key=lambda k: sum((x - y) ** 2 for x, y in zip(full, HIGHLIGHT[k])))


def pixels(data):
    """מידות התמונה בפיקסלים, מהכותרת של הקובץ. (0, 0) – לא תמונה שאנחנו מכירים."""
    try:
        if data[:8] == b'\x89PNG\r\n\x1a\n':
            return struct.unpack('>II', data[16:24])
        if data[:6] in (b'GIF87a', b'GIF89a'):
            return struct.unpack('<HH', data[6:10])
        if data[:2] == b'BM':
            w, h = struct.unpack('<ii', data[18:26])
            return abs(w), abs(h)
        if data[:4] == b'RIFF' and data[8:12] == b'WEBP':
            if data[12:16] == b'VP8X':
                return 1 + int.from_bytes(data[24:27], 'little'), 1 + int.from_bytes(data[27:30], 'little')
            if data[12:16] == b'VP8L':
                bits = int.from_bytes(data[21:25], 'little')
                return (bits & 0x3fff) + 1, (bits >> 14 & 0x3fff) + 1
            w, h = struct.unpack('<HH', data[26:30])
            return w & 0x3fff, h & 0x3fff
        if data[:2] == b'\xff\xd8':
            at = 2
            while at + 9 < len(data):
                if data[at] != 0xff:
                    at += 1
                elif 0xc0 <= data[at + 1] <= 0xcf and data[at + 1] not in (0xc4, 0xc8, 0xcc):
                    h, w = struct.unpack('>HH', data[at + 5:at + 9])
                    return w, h
                elif data[at + 1] in (0xff, 0x01) or 0xd0 <= data[at + 1] <= 0xd8:
                    at += 1 if data[at + 1] == 0xff else 2
                else:
                    at += 2 + struct.unpack('>H', data[at + 2:at + 4])[0]
    except struct.error:
        pass
    return 0, 0


def heads_of(package):
    """האם בקובץ ה־Word ששמור בתוך החיבור (מסמך שבא מ־Word) יש כותרות עמוד עם טקסט. רושם שומר אותן רק שם."""
    try:
        with zipfile.ZipFile(io.BytesIO(base64.b64decode(package))) as z:
            return any(re.search(rb'<w:t[ >]', z.read(i)) for i in z.infolist() if re.fullmatch(r'word/(header|footer)\d*\.xml', i.filename) and i.file_size < 1 << 22)
    except (TypeError, ValueError, zipfile.BadZipFile, OSError, RuntimeError, NotImplementedError, zlib.error):
        return False


def convert(path):
    """@returns (קובץ ה־Word, השם של החיבור, מה שלא עבר: [(מה, כמה)])."""
    data = read(path)
    try:
        writer = Writer(data)
        out = writer.package()
    except (KeyError, TypeError, AttributeError, IndexError, RecursionError, ValueError, OverflowError, MemoryError) as e:
        raise Unreadable('המסמך שבתוך הקובץ פגום.') from e
    if data['orphans']:
        writer.lost['ביאור מנותק (מהסל של הביאורים שנמחקו)'] += len(data['orphans'])
    if heads_of(data['package']):
        writer.lost['הכותרות העליונות והתחתונות של קובץ ה־Word המקורי'] += 1
    if len(list_of(data['meta'].get('profiles'))) > 1:
        writer.lost['פרופיל תצוגה'] += len(data['meta']['profiles']) - 1
    return out, text_of(data['meta'].get('title'), 200).strip(), writer.lost.most_common()
