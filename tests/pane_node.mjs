// מה שהגשר שולח ← מה שמגיע למנוע, בלי דפדפן: node pane_node.mjs <pane/pane> <הודעה.json> [מקומות.json|-] [strip|-] [הגדרות.json]
// בונה את Book ואת הגדרות החיבור (buildMeta) כמו החלונית, ומדפיס את הדף, הגוף והצמתים של תמונות, טבלאות, מקטעים והערות.
// מקומות: [{id, unit}] של הגשר – כל אחד עובר לצומת (toNode) ובחזרה (toEditor), כמו הסמן בין WordCraft לעימוד. strip – בתצוגה הרציפה
// הגדרות: ערכים מטופס העיצוב שגוברים על ברירת המחדל, כמו {"sources": true}. מקטעי העימוד שמזהה שלהם מתחיל ב־sources/ יוצאים ב־extra
import { readFileSync } from 'node:fs'
import { register } from 'node:module'
import { pathToFileURL } from 'node:url'

const [dir, file, spotArg, viewArg, wantArg] = process.argv.slice(2),
  spots = spotArg === '-' ? null : spotArg,
  view = viewArg === '-' ? null : viewArg
// בדפדפן הספריות והמנוע ('roshem/...') נמצאים דרך importmap; כאן – דרך אותו מיפוי
const lib = pathToFileURL(dir + '/lib/').href,
  engine = pathToFileURL(dir + '/roshem/').href
const names = ['prosemirror-model', 'prosemirror-tables', 'prosemirror-state', 'prosemirror-transform', 'prosemirror-view', 'prosemirror-history', 'fflate', 'floating-ui']
register(
  'data:text/javascript,' +
    encodeURIComponent(`const names = ${JSON.stringify(names)}, lib = ${JSON.stringify(lib)}, engine = ${JSON.stringify(engine)}
export async function resolve(spec, ctx, next) {
  if (names.includes(spec)) return { url: lib + spec + '.js', shortCircuit: true }
  if (spec.startsWith('roshem/')) return { url: engine + spec.slice(7), shortCircuit: true }
  return next(spec, ctx)
}`)
)
globalThis.window = globalThis
globalThis.localStorage = { getItem: () => null, setItem() {}, removeItem() {} }
;(0, eval)(readFileSync(dir + '/lib/runtime.js', 'utf8'))
// אחרי הספריות, שבודקות אם יש document. רוחב העמודות של טבלה נכתב ככלל עיצוב (features/page-edit/pane/columns.js); כאן נשמרים רק הכללים, כדי לראות אותם
const rules = []
globalThis.document = { head: { appendChild: e => e }, createElement: () => ({ append: t => rules.push(t) }) }
const { Book, buildMeta, looksOf } = await import(pathToFileURL(dir + '/pane/book.js').href)
const { Settings } = await import(pathToFileURL(dir + '/pane/settings.js').href)

const asked = []
const book = new Book(src => asked.push(src))
const settings = new Settings(() => {}, () => {})
const want = wantArg ? JSON.parse(readFileSync(wantArg, 'utf8')) : {},
  // _pages: מזהה של פסקה ← מספר העמוד שלה, כאילו העימוד כבר נגמר (בחלונית: result.pageOf ו־pageLabel)
  fakePages = want._pages
delete want._pages
// _open: הגדרות העימוד ששמורות במסמך עצמו, כמו שהחלונית פותחת אותן
if (want._open) settings.open(want._open)
delete want._open
Object.assign(settings.values, want)
const data = JSON.parse(readFileSync(file, 'utf8'))
// כמו בחלונית: בתצוגה הרציפה ההערות יוצאות לפסקאות משלהן, לפי המראה של כל מערכת
if (view === 'strip') {
  book.strip = true
  book.looks = looksOf({ systems: data.systems }, settings)
}
book.apply(data)
// תמונה קטנה במקום כל תמונה שהחלונית ביקשה, כמו שהמעטפת מחזירה אותה
const dot = 'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8DwHwAFBQIAX8jx0gAAAABJRU5ErkJggg=='
for (const src of asked) book.addImage(src, dot)
view === 'strip' ? book.want(settings.values, true, book.looks) : book.want(settings.values)
const meta = buildMeta(book, settings, view === 'strip')
const nodes = []
book.doc.descendants(n => {
  if (['image', 'word_object', 'table', 'table_cell', 'table_header', 'section_break'].includes(n.type.name)) nodes.push({ type: n.type.name, attrs: n.attrs })
  // הערה: גם הטקסט שלה בלי מה שבהערות שבתוכה
  if (n.type.name === 'note') {
    let own = ''
    n.forEach(k => (own += k.type.name === 'note' ? '' : k.textContent))
    nodes.push({ type: 'note', attrs: n.attrs, text: own })
  }
})
// מה שהעימוד מוסיף בסוף (מפתח מקורות): המזהה והטקסט של כל צומת
const tail = () => {
  const out = []
  book.doc.forEach(n => {
    if (String(n.attrs?.id || '').startsWith('sources/')) out.push({ id: n.attrs.id, type: n.type.name, text: n.textContent })
  })
  return out
}
const extra = tail()
// כמו בחלונית אחרי העימוד: המספרים נכנסים, והמסמך נבנה פעם שנייה
let numbered = null
if (fakePages) {
  const changed = book.sources.number(id => fakePages[id] || '')
  book.join()
  numbered = { changed, extra: tail() }
}
const round = spots ? JSON.parse(readFileSync(spots, 'utf8')).map(s => {
  // כמו בחלונית: ברציף ההערות סגורות, וסמן שנכנס להערה פותח אותה (folds.reveal) לפני שהוא מוצב
  if (view === 'strip' && book.folds?.reveal(s, book)) book.join()
  const node = book.toNode(s)
  return { node, back: node && book.toEditor(node) }
}) : null
process.stdout.write(JSON.stringify({ sections: meta.layout.sections, systems: meta.systems, styles: meta.styles, template: meta.layout.template, page: meta.layout.page, body: meta.layout.body, asked, nodes, ids: [...book.byId.keys()], round, rules, extra, numbered }))
