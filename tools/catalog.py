"""קטלוג התכונות: python3 tools/catalog.py [--check]

קורא את docs/catalog.json, בודק אותו, מדפיס סיכום כיסוי לכל מחלקה, וכותב את docs/catalog.md.
--check – לא כותב; נכשל אם הקטלוג לא תקין או ש־catalog.md לא מעודכן (בשביל tools/check.py).
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC, OUT = ROOT / 'docs/catalog.json', ROOT / 'docs/catalog.md'
STATES = ['יש', 'חלקי', 'חסר', 'לא נבדק']
SIZES = {'S': 'קטן', 'M': 'בינוני', 'L': 'גדול'}


def problems(cat):
    """מה לא תקין בקטלוג: מזהה כפול, מצב או מחלקה לא מוכרים, פער בלי גודל, בדיקה שלא קיימת."""
    out, seen = [], set()
    depts = {d['id'] for d in cat['departments']}
    patch = (ROOT / 'wordcraft/roshem.patch').read_text(encoding='utf-8')
    for f in cat['features']:
        id = f.get('id')
        if id in seen:
            out.append(f'{id}: duplicate id')
        seen.add(id)
        if f.get('dept') not in depts:
            out.append(f'{id}: unknown department {f.get("dept")}')
        if f.get('status') not in STATES:
            out.append(f'{id}: unknown status {f.get("status")}')
        if not f.get('name') or not f.get('evidence'):
            out.append(f'{id}: name and evidence are required')
        # לפער צריך הערכת גודל, כדי שאפשר יהיה לדרג אותו ב־STATUS.md
        if f.get('status') in ('חלקי', 'חסר') and f.get('size') not in SIZES:
            out.append(f'{id}: a gap needs a size (S/M/L)')
        test = f.get('test')
        if test:
            if test.startswith('rust:'):
                # בדיקת Rust שלנו: נמצאת בתיקון של WordCraft
                if f'fn {test[5:]}(' not in patch:
                    out.append(f'{id}: Rust test {test[5:]} not in wordcraft/roshem.patch')
            elif not (ROOT / test.split()[0]).exists():
                out.append(f'{id}: test file {test.split()[0]} not found')
    return out


def table(cat):
    feats = cat['features']
    lines = ['# קטלוג התכונות: רושם בתוך WordCraft', '',
             f'נוצר מ־`docs/catalog.json` בעזרת `python3 tools/catalog.py` – לא לערוך ביד. עודכן: {cat["updated"]}.', '']
    have = sum(f['status'] == 'יש' for f in feats)
    guarded = sum(f['status'] == 'יש' and bool(f.get('test')) for f in feats)
    lines += [f'**{have} מתוך {len(feats)} תכונות קיימות ונבדקו ({100 * have / len(feats):.1f}%); {guarded} מהן שמורות בבדיקה.**', '',
              '| מחלקה | ' + ' | '.join(STATES) + ' | סה״כ | עם בדיקה |', '|---|' + '---|' * (len(STATES) + 2)]
    for d in cat['departments']:
        mine = [f for f in feats if f['dept'] == d['id']]
        lines.append(f'| {d["name"]} | ' + ' | '.join(str(sum(f['status'] == s for f in mine)) for s in STATES)
                     + f' | {len(mine)} | {sum(bool(f.get("test")) for f in mine)} |')
    lines += ['', 'מצב: **יש** – עובד ויש עדות; **חלקי** – עובד בחלקו; **חסר** – אין; **לא נבדק** – קיים בקוד, אין עדות שעובד.',
              'גודל לפער: S – שעות, M – יום–יומיים, L – שבוע ויותר. `rust:` – בדיקה ב־`wordcraft/roshem.patch`.', '']
    for d in cat['departments']:
        lines += [f'## {d["name"]}', '', f'איפה: {d["where"]}', '', '| מזהה | תכונה | מצב | גודל | עדות | בדיקה |', '|---|---|---|---|---|---|']
        for f in (f for f in feats if f['dept'] == d['id']):
            cell = lambda s: str(s or '').replace('|', '\\|')
            lines.append(f'| `{f["id"]}` | {cell(f["name"])} | {f["status"]} | {f.get("size") or ""} | {cell(f["evidence"])} | '
                         + (f'`{f["test"]}`' if f.get('test') else '–') + ' |')
        lines.append('')
    return '\n'.join(lines)


def summary(cat):
    feats = cat['features']
    print(f'{"department":<22}' + ''.join(f'{s:>9}' for s in STATES) + f'{"total":>7}{"tested":>8}')
    for d in cat['departments']:
        mine = [f for f in feats if f['dept'] == d['id']]
        print(f'{d["name"]:<22}' + ''.join(f'{sum(f["status"] == s for f in mine):>9}' for s in STATES)
              + f'{len(mine):>7}{sum(bool(f.get("test")) for f in mine):>8}')
    have = sum(f['status'] == 'יש' for f in feats)
    print(f'{have} of {len(feats)} features work with evidence ({100 * have / len(feats):.1f}%)')


if __name__ == '__main__':
    cat = json.loads(SRC.read_text(encoding='utf-8'))
    bad = problems(cat)
    for b in bad:
        print('FAIL', b)
    summary(cat)
    text = table(cat) + '\n'
    if '--check' in sys.argv:
        stale = not OUT.exists() or OUT.read_text(encoding='utf-8') != text
        if stale:
            print('FAIL docs/catalog.md is not up to date: run python3 tools/catalog.py')
        sys.exit(1 if bad or stale else 0)
    OUT.write_text(text, encoding='utf-8')
    print('wrote', OUT.relative_to(ROOT))
    sys.exit(1 if bad else 0)
