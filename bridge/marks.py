"""ליטוש של פסקה, כמו ברושם אופיס: סימנייה מוסתרת בתחילתה, ‎_roshem_k3f9a_n2_tm6 ← ‎{n: 2, t: -6}."""
import re
import secrets

PREFIX = '_roshem_'


def names(para):
    return [o['name'] for o in para.get('objects') or [] if o.get('type') == 'bookmarkStart' and o['name'].startswith(PREFIX)]


def parse(name):
    out = {}
    for code in name[len(PREFIX):].split('_')[1:]:
        m = re.fullmatch(r'([a-z])(m?)(\d{1,3})', code)
        if m:
            out[m[1]] = -int(m[3]) if m[2] else int(m[3])
    return out


def read(para):
    found = names(para)
    return parse(found[0]) if found else None


def name_of(values):
    """שם שלא היה במסמך: סימנייה בשם קיים מוחקת את הקודמת. None – אין מה לשמור."""
    kept = {k: v for k, v in values.items() if v}
    if not kept:
        return None
    return PREFIX + secrets.token_hex(3)[:5] + ''.join(f"_{k}{'m' if v < 0 else ''}{abs(v)}" for k, v in kept.items())
