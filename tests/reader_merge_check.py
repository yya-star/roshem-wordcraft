"""תאים ממוזגים ומקום הסמן לידם (מהמאגר roshem-wordcraft): python reader_merge_check.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'bridge'))
from reader import Reader

SECTION = {'start': 'nextPage', 'pageW': 595, 'pageH': 842, 'marginTop': 72, 'marginBottom': 72, 'marginLeft': 72, 'marginRight': 72, 'columns': {'count': 1}, 'headers': {}, 'footers': {}}
bad = []


def para(text, **props):
    return {'kind': 'para', 'text': text, 'runs': [{'len': len(text.encode()), 'props': {}}], 'props': props, 'objects': []}


def read(*body):
    r = Reader()
    r.whole({'body': list(body), 'lastSection': SECTION, 'parts': {}, 'settings': {}, 'numbering': {},
             'styles': {'defaultPara': {}, 'defaultChr': {'font': 'David', 'size': 12}, 'styles': [{'id': 'Normal', 'name': 'Normal', 'kind': 'paragraph'}]}})
    return r


def check(what, got, want):
    print('ok  ' if got == want else 'FAIL', what, '' if got == want else f'{got} != {want}')
    if got != want:
        bad.append(what)


cell = lambda text, vmerge='none', span=1: {'props': {'vmerge': vmerge, 'span': span}, 'blocks': [para(text)]}
r = read({'kind': 'table', 'rows': [{'cells': [cell('אב', 'restart'), cell('גד')]}, {'cells': [cell('', 'continue'), cell('הו')]}, {'cells': [cell('זח', span=2)]}]})
table = r.items[0][2][0]
check('merged cells', [[(c['span'], c['paras'][0]['runs'][0]['t']) for c in row] for row in table['rows']], [[(1, 'אב'), (1, 'גד')], [(1, 'הו')], [(2, 'זח')]])
at = {'story': 'body', 'path': [0, 1, 1, 0], 'off': 2}
check('a place beside a merged cell', r.place(r.spot(at)), at)
print('FAILED' if bad else 'all good')
sys.exit(bool(bad))
