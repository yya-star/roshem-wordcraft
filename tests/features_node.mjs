// היכולות מרושם אופיס 0.13 בסרגל הצד, על מה שהגשר שולח, בלי דפדפן: node features_node.mjs <pane> <הודעה.json> [מערכת]
// נתוני החיבור ומראי המקומות (stats.js, sources.js), הערות שהוקלדו ביד (typed-match.js) והפרדת הערות למערכות (split-notes.js).
// העורך (editor.js) קורא את ההודעה כמו בחלונית, ומה שהוא היה שולח לגשר מודפס, כדי להריץ אותו ב־WordCraft
import { readFileSync } from 'node:fs'
import { pathToFileURL } from 'node:url'

const [dir, file, sys = 'main'] = process.argv.slice(2)
const load = name => import(pathToFileURL(`${dir}/${name}`).href)
const { Editor } = await load('editor.js')
const { countAll } = await load('stats.js')
const { collect } = await load('sources.js')
const { valueOf } = await load('hebrew.js')
const { findTyped, typedEdits } = await load('typed-match.js')
const { signsOf, planOf } = await load('split-notes.js')

const sent = []
const editor = new Editor(m => (sent.push(m), Promise.resolve(true)))
editor.read(JSON.parse(readFileSync(file, 'utf8')))
const texts = editor.texts()
/** מה שהעורך שולח לגשר. הוא לא שולח שינוי נוסף לפני שהקודם חזר */
const send = async act => {
  sent.length = 0
  const n = act()
  await new Promise(r => setTimeout(r))
  return { n, message: sent[0] || null }
}

const out = { texts: texts.map(b => ({ id: b.id, sys: b.sys, text: b.text, level: b.level })), systems: editor.systems }
const { all, systems, chapters } = countAll(texts)
out.stats = { all, systems: Object.fromEntries(systems), chapters }
out.sources = collect(texts, valueOf)

const found = findTyped(texts)
out.typed = found && { pairs: found.pairs.length, list: found.list.length, marks: found.marks.length, sample: found.sample, ...(await send(() => editor.change(typedEdits(texts, found, sys)))) }

const signs = signsOf(editor.noteSigns())
out.signs = signs.map(s => ({ key: s.key, groups: s.groups.map(g => ({ value: g.value, notes: g.notes.map(n => n.id) })) }))
if (signs.length) {
  const plan = planOf(signs[0], editor.systems)
  // מערכת שקיימת כבר: הקבוצה השנייה עוברת אליה במקום למערכת חדשה
  if (sys !== 'main' && plan[1]) plan[1].to = sys
  out.split = { plan, ...(await send(() => editor.splitNotes(plan))) }
}

// ---------- החלונות עצמם, על דף מדומה: מה שנלחץ בהם מגיע לעורך ----------
class Node {
  constructor(tag) {
    Object.assign(this, { tag, kids: [], on: {}, attrs: {}, className: '', parent: null })
  }
  append(...k) {
    for (const x of k) {
      if (x instanceof Node) x.parent = this
      this.kids.push(x)
    }
  }
  replaceChildren(...k) {
    this.kids = []
    this.append(...k)
  }
  before(...k) {}
  remove() {
    this.parent && (this.parent.kids = this.parent.kids.filter(x => x !== this))
  }
  addEventListener(type, f) {
    ;(this.on[type] ||= []).push(f)
  }
  setAttribute(k, v) {
    this.attrs[k] = String(v)
  }
  getAttribute(k) {
    return this.attrs[k]
  }
  get textContent() {
    return this.kids.map(x => (x instanceof Node ? x.textContent : String(x))).join('')
  }
  set textContent(t) {
    this.kids = [String(t)]
  }
  fire(type) {
    for (const f of this.on[type] || []) f({ target: this })
  }
  showModal() {}
  close() {
    this.fire('close')
  }
  all(test) {
    return [...(test(this) ? [this] : []), ...this.kids.flatMap(x => (x instanceof Node ? x.all(test) : []))]
  }
  // מה ששולחן ההערות צריך מהדף
  get classList() {
    const own = () => this.className.split(' ').filter(Boolean)
    return { add: c => (this.className = [...own(), c].join(' ')), remove: c => (this.className = own().filter(x => x !== c).join(' ')) }
  }
  matches(sel) {
    const attr = /^\[([\w-]+)="(.*)"\]$/.exec(sel)
    return sel.startsWith('.') ? this.className.split(' ').includes(sel.slice(1)) : attr ? this.attrs[attr[1]] === attr[2] : this.tag === sel
  }
  querySelector(sel) {
    return this.all(n => n !== this && n.matches(sel))[0] || null
  }
  querySelectorAll(sel) {
    return this.all(n => n !== this && n.matches(sel))
  }
  contains(n) {
    return !!n && this.all(x => x === n).length > 0
  }
  scrollIntoView() {}
  focus() {
    page.activeElement = this
  }
  blur() {
    if (page.activeElement === this) page.activeElement = null
    this.fire('blur')
  }
}
const page = { createElement: tag => Object.assign(new Node(tag), /^(input|textarea)$/.test(tag) && { value: '' }), body: new Node('body'), head: new Node('head'), activeElement: null }
globalThis.document = page
const toasts = [],
  frame = { document: page, navigator: { clipboard: { writeText: async () => {} } } }
const label = s => (!s ? '' : s.main ? 'הערת שוליים' : s.name.replace(/^רושם – /, ''))
const on = { editor, texts: () => editor.texts(), systems: () => editor.systems, label, toast: t => toasts.push(t), back: () => {}, go: (a, b) => editor.place(a, b) }
const button = (root, text) => root.all(n => n.tag === 'button' && n.textContent.startsWith(text))[0]
const panels = (out.panels = {})

const { createData } = await load('stats.js')
const data = createData(frame, on)
data.show()
panels.rows = data.box.all(n => n.tag === 'tr').map(r => r.kids.map(c => c.textContent).join('|'))
button(data.box, 'מראי מקומות')?.fire('click')
const places = data.box.all(n => n.className === 'data-place')
panels.places = places.map(p => p.textContent)
panels.jump = places.length ? (await send(() => places[0].fire('click'))).message : null

const { createTyped } = await load('typed-notes.js')
createTyped(on).open()
const typedOk = button(page.body, 'להפוך להערות')
// ילדים של החלון שאינם אלמנטים: מילה תועה כמו 0 או false
panels.typedStray = page.body.all(n => n.tag === 'dialog').flatMap(d => d.kids.filter(k => !(k instanceof Node)))
panels.typed = typedOk ? (await send(() => typedOk.fire('click'))).message : null
panels.typedToast = toasts.at(-1) || ''

const { createSplit } = await load('split-notes.js')
createSplit(on).open()
const splitOk = button(page.body, 'הפרדה')
panels.split = splitOk ? (await send(() => splitOk.fire('click'))).message : null
panels.splitToast = toasts.at(-1) || ''

// ---------- המדריך ----------
const { lookup } = await load('help.js')
const { TOPICS } = await load('help-topics.js')
out.help = { topics: TOPICS, some: lookup('הערה').length, pointed: JSON.stringify(lookup('הֶעָרָה')) === JSON.stringify(lookup('הערה')), none: lookup('קקקקק').length, both: lookup('הערה מערכת').flatMap(([name, l]) => l.map(t => [name, ...t].join(' '))), one: lookup('הערה').flatMap(([, l]) => l).length }

const { createHelp } = await load('help.js')
const guide = createHelp(frame)
guide.show()
out.help.shown = guide.box.all(n => n.className === 'help-topic').length
const q = guide.box.all(n => n.tag === 'input')[0]
q.value = 'הֶעָרָה מערכת'
q.fire('input')
out.help.searched = guide.box.all(n => n.className === 'help-topic').length

// ---------- שולחן ההערות: השורות, עריכה במקום, העברת ציון והעברה למערכת אחרת ----------
const { rowsOf, difference } = await load('desk-edit.js')
const { tokensOf } = await load('desk-place.js')
const rows = rowsOf(texts)
out.desk = { rows }
if (rows.length > 1) {
  const r = rows[1],
    d = difference(r.text, r.text + ' סוף')
  out.desk.edit = { d, ...(await send(() => editor.change([{ id: r.id, ...d }]))) }
  // הערה ראשונה עוברת אל אחרי המילה הראשונה של הפסקה האחרונה שיש בה הערות
  const last = texts.filter(b => !b.sys && b.notes.length).at(-1),
    word = tokensOf(last.text)[0]
  out.desk.move = { to: { id: last.id, unit: word.to }, ...(await send(() => editor.moveMarkTo(rows[0].id, { id: last.id, unit: word.to }))) }
  out.desk.system = await send(() => editor.splitNotes([{ to: 'w-NoteB', notes: [rows[0].id, rows[1].id] }]))

  // החלון עצמו: שורה לכל הערה; כתיבה בשדה נשלחת כשיוצאים ממנו; "שינוי מקום" ולחיצה על מילה מעבירים את הציון
  const { createDesk } = await load('desk.js')
  createDesk(on).open()
  const lines = page.body.all(n => n.className === 'desk-row')
  const area = lines[1]?.querySelector('textarea')
  out.desk.window = { rows: lines.length }
  if (area) {
    area.focus()
    area.value += ' סוף'
    out.desk.window.edit = (await send(() => area.blur())).message
    button(lines[0], 'שינוי מקום').fire('click')
    const picker = lines[0].querySelector('.desk-place')
    // עד הפסקה האחרונה שיש בה הערות, ושם המילה הראשונה
    for (let i = 0; i < 9 && picker && !picker.querySelector('.desk-text').all(n => n.className === 'word')[0]?.textContent.startsWith(last.text.split(' ')[0]); i++) button(picker, 'לפסקה הבאה').fire('click')
    const first = picker?.querySelector('.desk-text').all(n => n.className === 'word')[0]
    out.desk.window.move = first ? (await send(() => first.fire('click'))).message : null
  }
}
process.stdout.write(JSON.stringify(out))
