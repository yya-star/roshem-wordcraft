"""מדידת מהירות של כמה גרסאות מותקנות, על אותו מחשב ולסירוגין: python speed.py קודמת=תיקייה חדשה=תיקייה [רעש=תיקייה] [--rounds 6]

נמדד בספר של כמיליון תווים (big.docx מ־make_docs.py, מילים אקראיות), בכל הרצה עם עותק חדש ותיקיית נתונים חדשה:
  פתיחה    מהפעלת התוכנה עד שהחלון מראה עמודים
  הקלדה    אות אחת ופריסת הטקסט מחדש ב־WordCraft (הפקודה ושאלה על המצב באותו ציור)
  לעימוד   מאות שהוקלדה עד שהיא בעמוד המעומד, והעמודים הראשונים (pane.cjs --times, צריך CHROME)
הגרסה השלישית היא עותק נוסף של קוד זהה: ההפרש שלה מהקודמת הוא הרעש של המדידה.
אין כאן פסק דין של עבר או נכשל. הטבלה ב־tests/out/speed/table.md, והמספרים ב־runs.json."""
import json
import os
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / 'out/speed'
FEWEST, MARGIN = 5, 0.10
NAMES = {'open': 'פתיחה', 'type': 'הקלדה ב־WordCraft', 'first': 'עמודים ראשונים בעימוד', 'pane': 'מאות לעימוד'}
WORDS = {'slower': 'איטית יותר', 'faster': 'מהירה יותר', 'none': 'לא נמצא הבדל', 'few': 'מעט מדי מדידות'}


def verdict(old, new, noise=None):
    """השוואה בזוגות, סבב מול סבב. הבדל הוא רק מה שגדול מ־10%, גדול מהרעש, וחוזר כמעט בכל הסבבים."""
    n = min(len(old), len(new))
    if n < FEWEST:
        return 'few'
    ratios = [b / a for a, b in zip(old, new)]
    change = statistics.median(ratios) - 1
    still = abs(statistics.median(b / a for a, b in zip(old, noise)) - 1) if noise else 0
    agree = sum((r > 1) == (change > 0) for r in ratios)
    if abs(change) <= max(MARGIN, still) or agree < n * 5 / 6:
        return 'none'
    return 'slower' if change > 0 else 'faster'


def table(runs, names):
    """runs: {גרסה: {מדידה: [מספר לכל סבב]}}. names: הקודמת, החדשה, ואולי הרעש."""
    lines = ['| מדידה (אלפיות שנייה, חציון, ובסוגריים מהקטן לגדול) | ' + ' | '.join(names) + ' | החדשה מול הקודמת |', '|---' * (len(names) + 2) + '|']
    for key, title in NAMES.items():
        rows = [runs[n].get(key) or [] for n in names]
        if not all(rows):
            continue
        cells = [f'{statistics.median(r):.0f} ({min(r):.0f}–{max(r):.0f})' for r in rows]
        lines.append(f'| {title} | ' + ' | '.join(cells) + f' | {WORDS[verdict(*rows)]} |')
    return '\n'.join(lines)


def start(root, doc, data, *more):
    python = root / 'python/python.exe'
    env = dict(os.environ, ROSHEM_DATA=str(data), ROSHEM_APP=str(root), ROSHEM_PYTHON=str(python if python.is_file() else sys.executable))
    return env, [env['ROSHEM_PYTHON'], '-X', 'utf8', str(root / 'bridge/main.py'), str(doc), *more]


def window(root, big, tmp):
    """פתיחה, והקלדה בתחילת הספר, באמצעו ובסופו."""
    from channel import Channel, execute
    doc, data = tmp / 'book.docx', tmp / 'data'
    shutil.copy2(big, doc)
    data.mkdir()
    env, cmd = start(root, doc, data, '--no-pane')
    t = time.perf_counter()
    b = subprocess.Popen(cmd, env=env, stdout=subprocess.PIPE, text=True)
    try:
        info = json.loads(b.stdout.readline())
        c = Channel(info['port'], info['token'])
        while True:
            ui = c.many([('ui.inspect', {})], quiet=True)[0]
            if isinstance(ui, dict) and ui.get('documents') and ui.get('pages'):
                break
            if time.perf_counter() - t > 120:
                raise TimeoutError(f'no pages in the window: {str(ui)[:300]}')
            time.sleep(.02)
        opened = (time.perf_counter() - t) * 1000
        blocks = len(c.many([('document.inspect', {'text': False})])[0]['blocks'])
        times = []
        for i in (1, blocks // 2, blocks - 2):
            at = {'story': 'body', 'path': [i], 'off': 0}
            c.run('select.range', anchor=at, focus=at)
            time.sleep(1.5)  # הגשר מסיים לקרוא
            for k in range(8):
                before = time.perf_counter()
                c.many([execute('text.insert', text='אבגדהוזח'[k]), ('ui.inspect', {})])
                if k:  # הראשונה אחרי מעבר מקום כוללת גם את המעבר
                    times.append((time.perf_counter() - before) * 1000)
                time.sleep(.15)
        return {'open': opened, 'type': statistics.median(times)}
    finally:
        subprocess.run(['taskkill', '/T', '/F', '/PID', str(b.pid)], capture_output=True)
        b.wait(20)


def pane(root, big, tmp):
    data = tmp / 'data-pane'
    data.mkdir()
    env, _ = start(root, big, data)
    r = subprocess.run(['node', str(HERE / 'pane.cjs'), str(big), '--times'], env=env, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=300)
    found = [line for line in r.stdout.splitlines() if line.startswith('TIMES ')]
    if not found:
        raise RuntimeError('pane.cjs --times: ' + (r.stdout + r.stderr)[-1500:])
    got = json.loads(found[0][6:])
    typed = [x for x in got['typing'] if x]
    return {'first': got['first'], 'pane': statistics.median(typed)} if typed else {'first': got['first']}


def main():
    args = sys.argv[1:]
    rounds = int(args[args.index('--rounds') + 1]) if '--rounds' in args else 6
    versions = dict(a.split('=', 1) for a in args if '=' in a)
    names = list(versions)
    sys.path.insert(0, str(HERE.parent / 'bridge'))
    OUT.mkdir(parents=True, exist_ok=True)
    runs, failed = {n: {} for n in names}, []
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        tmp = Path(tmp)
        subprocess.run([sys.executable, str(HERE / 'make_docs.py'), str(tmp)], check=True, capture_output=True)
        for r in range(-1, rounds):  # סבב ראשון לחימום, לא נספר
            for name in names if r % 2 else names[::-1]:
                mine = tmp / f'{r}-{names.index(name)}'
                mine.mkdir()
                got = {}
                for measure in (window, pane) if os.environ.get('CHROME') else (window,):
                    try:
                        got |= measure(Path(versions[name]), tmp / 'big.docx', mine)
                    except (OSError, RuntimeError, subprocess.SubprocessError, ValueError, KeyError) as e:
                        failed.append(f'{name}, round {r}, {measure.__name__}: {e}')
                        print('  failed:', failed[-1], flush=True)
                print('warm-up' if r < 0 else f'round {r + 1}', name, {k: round(v) for k, v in got.items()}, flush=True)
                if r >= 0:
                    for k in NAMES:
                        runs[name].setdefault(k, []).append(got.get(k))
    # סבב שמדידה שלו נכשלה באחת הגרסאות לא נספר באף אחת, כדי שהזוגות יישארו זוגות
    for k in NAMES:
        whole = [i for i in range(rounds) if all(runs[n].get(k) and runs[n][k][i] is not None for n in names)]
        for n in names:
            runs[n][k] = [runs[n][k][i] for i in whole] if runs[n].get(k) else []
    text = table(runs, names) + ''.join(f'\n\nנכשל: {f}' for f in failed)
    (OUT / 'runs.json').write_text(json.dumps(runs, ensure_ascii=False, indent=1), encoding='utf-8')
    (OUT / 'table.md').write_text(text + '\n', encoding='utf-8')
    print(text)
    return 0 if any(runs[names[0]].values()) else 1


if __name__ == '__main__':
    sys.exit(main())
