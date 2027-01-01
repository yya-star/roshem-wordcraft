// רשומת העימוד שבמסמך, כשרושם אופיס כתב אותה ומשנים כאן הגדרה: node settings_check.mjs <pane/pane>
// מה שהחלונית הזאת לא מכירה חוזר למסמך שלם, ולא עובר למקום אחר
import { readFileSync } from 'node:fs'
import { register } from 'node:module'
import { pathToFileURL } from 'node:url'

const dir = process.argv[2],
  at = name => pathToFileURL(dir + name).href
const names = ['prosemirror-model', 'prosemirror-tables', 'prosemirror-state', 'prosemirror-transform', 'prosemirror-view', 'prosemirror-history', 'fflate', 'floating-ui']
// כמו ה־importmap של הדף (ראו pane_node.mjs)
register(
  'data:text/javascript,' +
    encodeURIComponent(`export async function resolve(spec, ctx, next) {
  if (${JSON.stringify(names)}.includes(spec)) return { url: ${JSON.stringify(at('/lib/'))} + spec + '.js', shortCircuit: true }
  if (spec.startsWith('roshem/')) return { url: ${JSON.stringify(at('/roshem/'))} + spec.slice(7), shortCircuit: true }
  return next(spec, ctx)
}`)
)
globalThis.window = globalThis
globalThis.localStorage = { getItem: () => null, setItem() {}, removeItem() {} }
;(0, eval)(readFileSync(dir + '/lib/runtime.js', 'utf8'))
globalThis.document = { head: { appendChild: e => e }, createElement: () => ({ append() {} }) }
const { Settings } = await import(at('/pane/settings.js'))
const { openPrefs } = await import(at('/shared/prefs.js'))
const { Book, buildMeta } = await import(at('/pane/book.js'))

let bad = 0
const ok = (text, yes, got = '') => {
  console.log((yes ? 'ok    ' : 'FAIL  ') + text + (yes ? '' : ' ' + JSON.stringify(got)))
  if (!yes) bad++
}
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b)

const prefs = {},
  sent = []
let doc = null
openPrefs({}, (key, value) => (prefs[key] = value))
const settings = new Settings(text => (doc = text), m => sent.push(m))
const read = () => JSON.parse(doc)
const open = record => {
  doc = typeof record === 'string' ? record : JSON.stringify(record)
  settings.open(doc)
}

// מה שרושם אופיס 0.14 כותב, ושדה של גרסה שעוד לא יצאה
const theirs = {
  ready: 'mb1',
  before: { v: 4, template: 'regular', alignCols: true, systems: { 'regular|': { size: 9 } } },
  pages: { mb: { order: ['main0'], pairs: [['main0', 'ext0']], sides: {} } },
  firstDaf: 7,
  engine: '0.4.0',
  later: { deep: [1, { two: 'ב' }] }
}
const office = { v: 4, template: 'mb', alignCols: false, lh: 1.5, ...theirs }
const carries = (record, want = theirs) => Object.keys(want).every(k => same(record[k], want[k]))

open(office)
ok('opening a document writes nothing to it', doc === JSON.stringify(office), doc)
settings.set('lh', 1.6)
ok('the setting that was changed is in the document', read().lh === 1.6, read().lh)
ok('column alignment that was turned off in Roshem Office stays off there: v is 4 and it is written', read().v === 4 && read().alignCols === false, [read().v, read().alignCols])
ok('what this pane does not know comes back whole', carries(read()), read())
settings.set('alignCols', true)
settings.pick('sa')
settings.setHead(1, 'size', 20)
settings.setSystem({ name: 'א' }, 'size', 9)
settings.rename('א', 'ב')
settings.reset()
ok('and after every other kind of change', carries(read()) && read().v === 4 && read().template === 'sa', read())

ok('it is not in the preferences', prefs['roshem-pane'] && !Object.keys(theirs).some(k => k in JSON.parse(prefs['roshem-pane'])), prefs['roshem-pane'])
ok('nor among the settings themselves, which the page is built from', !Object.keys(theirs).some(k => k in settings.values), settings.values)
const book = new Book(() => {})
// מה שהגשר שולח על מסמך של פסקה אחת
const font = { font: 'David', size: 12 }
const page = { sections: [{ before: '', start: 'page', cols: 1, gap: 0, rule: false }], w: 210, h: 297, top: 25, bottom: 25, left: 25, right: 25, gutter: 0, head: 0, foot: 0, mirror: false, start: 1, letters: false, odd: { top: null, bottom: null }, even: null, first: null }
const para = { id: 'b1', kind: 'p', style: 'Normal', level: 0, align: '', shape: {}, rtl: true, page: false, label: '', polish: null, own: {}, runs: [{ t: 'אב', l: {} }] }
book.apply({ whole: true, blocks: { b1: [para] }, order: ['b1'], systems: [{ id: 'main', name: 'הערת שוליים', main: true, color: null, ...font }], base: font, heads: [1, 2, 3, 4].map(() => ({ ...font, align: 'right' })), page })
const rec = settings.saveAs('תבנית', buildMeta(book, settings, false), [])
ok('nor in a saved template', !/firstDaf|"ready"|"before"|"later"|"pages"|0\.4\.0/.test(JSON.stringify(rec)), rec)
ok('and a template that is applied leaves it in the document', carries(read()), read())

open('')
ok('nor in another document, without settings of its own', read().v === 4 && !Object.keys(theirs).some(k => k in read()), read())
open(office)
open({ v: 4, template: 'mb' })
settings.set('lh', 1.7)
ok('nor in one that has its own', !Object.keys(theirs).some(k => k in read()), read())
open({ ...office, v: 6 })
settings.set('lh', 1.7)
ok('a record of a later version keeps its number', read().v === 6, read().v)
ok('which does not reach the preferences', JSON.parse(prefs['roshem-pane']).v === 4, prefs['roshem-pane'])
open({ template: 'mb', v: 'x' })
settings.set('lh', 1.7)
ok('a number that is not one is replaced', read().v === 4, read().v)

const old = '{"v":3,"template":"classic","ready":"","cols":2}'
open(old)
ok('a record with v 3 that was not changed here stays as it was', doc === old, doc)
settings.set('lh', 1.7)
ok('and once it is changed, what was seen here is what is written', read().v === 4 && read().alignCols === false && read().cols === 2, read())

console.log(bad ? `${bad} failed` : 'all good')
process.exit(bad ? 1 : 0)
