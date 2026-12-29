// SPDX-License-Identifier: AGPL-3.0-only
// מה שהעורך שלח ← החיבור של רושם. צומת של פסקה שלא השתנתה נשאר אותו אובייקט, וכך המנוע לא מודד אותה שוב
import { schema } from 'roshem/doc/schema.js'
import { setZones } from 'roshem/doc/headers.js'
import { markFor, number, withLabels, noteParagraph } from '../features/view-switch/pane/strip.js'
import { mbLayoutLook } from 'roshem/doc/mblook.js'
import { SourceIndex } from '../features/sources/pane/sourceindex.js'
import { columnRules } from '../features/page-edit/pane/columns.js'
import { Folds } from '../features/view-switch/pane/folds.js'
import { roleOf, roleKey, labelOf } from '../features/templates/pane/record.js'
import { newDocMeta, defaultSystems, templateLayout } from 'roshem/doc/model.js'

const N = schema.nodes,
  M = schema.marks

const marksOf = (l, sizeOf) => {
  const m = []
  if (l.b) m.push(M.bold.create())
  if (l.i) m.push(M.italic.create())
  if (l.u) m.push(M.underline.create())
  if (l.s) m.push(M.strike.create())
  if (l.v === 'sup') m.push(M.sup.create())
  if (l.v === 'sub') m.push(M.sub.create())
  if (l.c) m.push(M.color.create({ color: l.c }))
  if (l.h) m.push(M.highlight.create({ color: l.h }))
  if (l.f) m.push(M.font.create({ family: l.f }))
  if (l.z && sizeOf) m.push(M.size.create({ pt: l.z }))
  return m
}

// תמונה בתוך השורה: סמל קטן, ותמונה בהערה או בתא של טבלה
const picture = (r, src) => N.word_object.create({ src, w: r.mm, label: 'תמונה' })

// map – המיפוי של הבלוק הזה: רצפים של [מקום בעורך, מקום בצומת, אורך בעורך, אורך בצומת]
const inline = (runs, inNote, find, book, map) => {
  const out = []
  const add = (units, node) => {
    const size = node?.nodeSize || 0
    map.segs.push([map.unit, map.pos, units, size])
    map.unit += units
    map.pos += size
    if (node) out.push(node)
  }
  for (const r of runs) {
    if (r.t) add(r.t.length, schema.text(r.t, marksOf(r.l, !inNote)))
    else if (r.xe) add(0, N.index_entry.create({ term: r.xe.term, sub: r.xe.sub || null, see: r.xe.see || null }))
    else if (r.br || r.page || r.col) add(1, N.hard_break.create())
    else if (r.img) {
      const src = find(r)
      add(1, src ? picture(r, src) : null)
    } else if (r.missing) add(1, null)
    else if (r.note) {
      const own = { owner: r.note, unit: 0, pos: 0, segs: [] },
        kids = inNoteOf(r, find, book, own)
      if (book.strip) {
        // ההערות הפנימיות כבר נאספו, ובסדר החיבור הן אחרי זו שהן בתוכה
        book.tail.splice(own.first, 0, { id: r.note, sys: r.sys, kids, map: own })
        book.marks.set(r.note, { id: map.owner, unit: map.unit })
        add(1, markFor(r.note))
        continue
      }
      const node = N.note.create({ id: r.note, sys: r.sys }, kids)
      book.made(r.note, node, own)
      book.marks.set(r.note, { id: map.owner, unit: map.unit })
      add(1, node)
    }
  }
  return out
}

/** התוכן של הערה. קטע ששייך למערכת אחרת (addon/word/inner.js) הוא הערה בתוך ההערה: במקומו ציון, והטקסט יוצא לאזור שלה */
function inNoteOf(r, find, book, map) {
  const out = [],
    parts = [[0, r.note]]
  let from = 0,
    k = 0
  map.first = book.tail.length
  while (from < r.runs.length) {
    const sys = r.runs[from].l?.n
    let to = from + 1
    while (to < r.runs.length && r.runs[to].l?.n === sys) to++
    const runs = r.runs.slice(from, to)
    if (sys) {
      const id = r.note + '~' + ++k,
        own = { owner: r.note, unit: map.unit, pos: 0, segs: [] },
        kids = inline(runs, true, find, book, own),
        node = book.strip ? markFor(id) : N.note.create({ id, sys }, kids),
        units = own.unit - map.unit
      if (book.strip) book.tail.push({ id, sys, kids, map: own })
      // המקום שלפני האות הראשונה שייך להערה החיצונית, כמו בהקלדה: מה שנכתב שם ממשיך את מה שלפניו
      parts.push([map.unit + 1, id], [own.unit + 1, r.note])
      map.segs.push([map.unit, map.pos, units, node.nodeSize])
      map.unit += units
      map.pos += node.nodeSize
      if (!book.strip) book.made(id, node, own)
      out.push(node)
    } else out.push(...inline(runs, true, find, book, map))
    from = to
  }
  k ? book.parts.set(r.note, parts) : book.parts.delete(r.note)
  return out
}

const HEBREW = /[\u0590-\u05FF]/
const text = runs => runs.map(r => r.t || '').join('')

// תמונה רחבה בגוף עומדת לבדה בין שני חלקי הפסקה; כל השאר בתוך השורה
const BLOCK = 20 // אחוזים מרוחב הטקסט
const WRAPPED = 75 // תמונה רחבה מזה לא משאירה מקום לטקסט לידה

function paragraphs(p, find, book, inCell) {
  // מעבר עמוד באמצע פסקה: ההמשך הוא פסקה שמתחילה בעמוד חדש
  const parts = [Object.assign([], { page: p.page, unit: 0 })]
  const floats = [] // תמונות שהטקסט עוטף: הן לפני הפסקה, והטקסט שלה לא נחלק
  let unit = 0
  for (const r of p.runs) {
    const at = unit
    unit += r.t ? r.t.length : r.xe ? 0 : 1
    if (r.img && r.float && !inCell) {
      floats.push(Object.assign([], { image: r, unit: at }))
      parts.at(-1).push({ missing: true }) // המקום שלה בטקסט
    } else if (r.page || r.col) parts.push(Object.assign([], { page: r.page, col: r.col, unit }))
    else if (r.img && !inCell && (r.w >= BLOCK || p.runs.length === 1)) parts.push(Object.assign([], { image: r, unit: at }), Object.assign([], { unit }))
    else parts.at(-1).push(r)
  }
  const filled = parts.filter((x, i) => x.length || x.image || ((x.page || x.col) && i < parts.length - 1))
  if (!filled.length) filled.push(parts[0])
  if (floats.length && filled.length === 1 && filled[0].every(r => r.missing)) filled.pop()
  filled.unshift(...floats)
  const places = [],
    fix = p.polish || {} // הליטוש של הפסקה (addon/word/marks.js)
  book.parts.set(p.id, places)
  return filled.flatMap((runs, i) => {
    if (runs.image) {
      const src = find(runs.image)
      if (!src) return []
      const [cropT, cropR, cropB, cropL] = runs.image.crop || [0, 0, 0, 0]
      const id = p.id + '/i' + i
      places.push([runs.unit, id])
      const node = N.image.create({
        id,
        src,
        width: Math.min(100, Math.max(5, runs.image.w)),
        ...(/^(left|right)$/.test(runs.image.float) && runs.image.w < WRAPPED ? { wrap: 'around', align: runs.image.float } : runs.image.float ? { align: runs.image.float.replace('alone-', '') } : { align: ['center', 'left', 'right'].includes(p.align) ? p.align : p.rtl ? 'right' : 'left' }),
        cropT, cropR, cropB, cropL
      })
      book.made(id, node, { owner: p.id, segs: [[runs.unit, 0, 1, 1]] })
      return node
    }
    const first = i === floats.length
    const attrs = {
      id: first ? p.id : p.id + '/' + i,
      align: ['center', 'left', 'right'].includes(p.align) ? p.align : null,
      dir: !p.rtl && !HEBREW.test(text(runs)) && text(runs) ? 'ltr' : null,
      breakBefore: runs.page || (fix.b && first) ? 'page' : null,
      track: fix.t || null,
      cols: fix.c || null
    }
    const map = { owner: p.id, unit: runs.unit, pos: 0, segs: [] },
      label = p.label && first ? [schema.text(p.label + ' ')] : []
    // המספר של פסקה ממוספרת הוא חלק מהטקסט בעימוד, אבל לא בעורך
    if (label.length) map.segs.push([0, 0, 0, (map.pos = label[0].nodeSize)])
    const kids = [...label, ...inline(runs, false, find, book, map)]
    const node =
      p.level && text(runs)
        ? N.heading.create({ ...attrs, align: null, level: Math.min(4, p.level), numbered: !p.label }, kids)
        : N.paragraph.create({ ...attrs, ...shapeOf(p.shape, book, first ? 0 : i, i === filled.length - 1), ...polishOf(fix, first, i === filled.length - 1), style: 'body', numbered: !first || p.label || inCell ? false : null }, kids)
    places.push([runs.unit, attrs.id])
    book.made(attrs.id, node, map)
    return runs.col ? [N.column_break.create({ id: attrs.id + '/c' }), node] : node
  })
}

// המידות של העורך ← אלה של העימוד: הזחות ביחס לגודל האות, ומרווחים בנקודות. פסקה שנחלקה במעבר עמוד מוזחת רק בתחילתה
function shapeOf(s = {}, book, part, last) {
  const size = s.size || book.base.size || 12,
    em = mm => (mm == null ? null : Math.round((mm * 28346) / size / 100) / 100)
  return {
    font: s.font || null,
    size: s.size || null,
    indent: em(s.start),
    indentEnd: em(s.end),
    firstIndent: part ? null : em(s.first),
    spaceBefore: part ? null : (s.before ?? null),
    spaceAfter: last ? (s.after ?? null) : null,
    lineHeight: s.line ? Math.round(s.line * book.lineHeight * 100) / 100 : null,
    shade: s.shade || null,
    keepNext: s.next || null,
    keepTogether: s.whole || null
  }
}

function polishOf(f, first, last) {
  const out = { nudge: f.n || null }
  if (f.k) out.keepTogether = true
  if (f.w) out.keepNext = true
  if (f.x) out.lastCenter = true
  if (f.d && first) out.dropcap = f.d
  if (f.l && first) out.lead = f.l
  if (f.g && last) out.ending = 'goblet'
  return out
}

// WordCraft: עיצוב הטבלה והתאים כפי שהגשר שולח (גבולות, יישור, רקע, יישור אנכי, שורת כותרת, מיזוג לגובה).
// הרוחב בא מהגשר בפיקסלים (colwidth), ונהיה כאן אלפיות מרוחב השורה, כמו c.w של רושם אופיס
const thousandths = row => {
  const all = row.reduce((n, c) => n + (c.colwidth?.reduce((a, b) => a + b, 0) || 0), 0)
  return row.map(c => c.w || (all && c.colwidth ? c.colwidth.map(x => Math.round((1000 * x) / all)) : null))
}
const table = (t, find, book) => {
  const widths = t.rows.map(thousandths)
  columnRules(widths)
  return N.table.create(
    { borders: t.borders || null, align: t.align || null },
    t.rows
      .map((row, r) => [row, widths[r]])
      .filter(([row]) => row.length)
      .map(([row, w]) =>
        N.table_row.create(
          null,
          row.map((c, i) =>
            (c.header ? N.table_header : N.table_cell).create(
              { colspan: c.span || 1, rowspan: c.rowspan || 1, background: c.background || null, valign: c.valign || null, colwidth: w[i]?.length === (c.span || 1) ? w[i] : null },
              c.paras.length ? c.paras.flatMap(q => paragraphs({ ...q, level: 0, page: false }, find, book, true)) : [N.paragraph.create()])
          )
        )
      )
  )
}

// פריטים שהעורך לא הצליח לצייר
const hidden = runs => runs.reduce((n, r) => n + (r.missing ? 1 : r.note ? hidden(r.runs) : 0), 0)

export class Book {
  /** @param {(src: string) => void} ask בקשת תמונה שעוד לא הגיעה @param {Map<string, string>} [images] משותפות לשתי התצוגות */
  constructor(ask, images = new Map()) {
    this.ask = ask
    this.images = images // כתובת במסמך → כתובת מקומית, או ריק כל עוד היא בדרך
    this.raw = new Map() // הנתונים של פסקאות עם תמונות, כדי לבנות אותן שוב כשהתמונה מגיעה
    this.lost = new Map() // כמה פריטים לא מוצגים בכל פסקה
    this.order = []
    this.nodes = new Map() // מזהה של פסקה בעורך → הצמתים שלה
    this.systems = []
    this.base = {}
    this.page = null // הדף של המסמך: מידות, שוליים וכותרות (addon/word/page.js)
    this.heads = [] // העיצוב של הכותרות במסמך
    this.seen = new Map() // מה שהעורך שלח על כל פסקה, בפעם האחרונה
    this.strip = false // התצוגה הרציפה (strip.js)
    this.folds = new Folds() // אילו הערות פתוחות בתצוגה הרציפה
    this.tail = [] // ההערות של הפסקה שנבנית עכשיו
    this.tails = new Map() // מזהה של פסקה בעורך → ההערות שלה, בתצוגה הרציפה
    this.looks = {} // הציון, הגופן והצבע של כל מערכת, בתצוגה הרציפה
    this.sources = new SourceIndex()
    this.wants = {} // תוכן עניינים, מפתח וטורים, כמו שנבחר בטופס
    this.marked = new Set() // פסקאות שיש בהן ערכים למפתח
    this.lineHeight = 1.35 // של הטקסט הרגיל; ריווח של פסקה אחת נקבע ביחס אליו
    // הקשר בין המקומות בעורך למקומות בצמתים, לפסקה, לחלק של פסקה, לפסקה בתא ולהערה
    this.byId = new Map() // מזהה של צומת → { node, map }
    this.parts = new Map() // מזהה של פסקה בעורך → החלקים שלה: [מאיזה תו, מזהה הצומת]
    this.marks = new Map() // הערה → המקום של הציון שלה
    this.replaced = new Map() // צמתים שהוחלפו מאז שהעימוד האחרון התחיל, כמו שהיו אז
    this.fresh = new Map() // וצמתים שהוחלפו בשינוי האחרון
  }

  made(id, node, map) {
    const old = this.byId.get(id)?.node
    if (old && !old.eq(node)) for (const m of [this.replaced, this.fresh]) if (!m.has(id)) m.set(id, old)
    this.byId.set(id, { node, map })
  }

  takeReplaced() {
    const out = this.replaced
    this.replaced = new Map()
    return out
  }

  /** התחילה של הערה בעורך. הערה שבתוך הערה היא קטע ממנה */
  owner(id) {
    const { owner, unit, segs } = [...this.tails.values()].flat().find(n => n.id === id).map
    return { id: owner, unit: segs[0]?.[0] ?? unit }
  }

  /** מקום בעורך → מזהה של צומת ומקום בתוכו */
  toNode({ id, unit }) {
    const parts = this.parts.get(id)
    if (parts) id = (parts.findLast(p => p[0] <= unit) || parts[0])?.[1]
    const at = this.byId.get(id)
    if (!at) return null
    let pos = at.map.segs.at(-1) ? at.map.segs.at(-1)[1] + at.map.segs.at(-1)[3] : 0
    for (const [u, p, units, size] of at.map.segs)
      if (units && unit < u + units) {
        pos = p + (units === size ? Math.max(0, unit - u) : 0)
        break
      }
    return { id, pos }
  }

  /** מקום בצומת → מקום בעורך */
  toEditor({ id, pos }) {
    const at = this.byId.get(id)
    if (!at) return null
    const { segs, owner } = at.map
    let unit = segs.length ? segs.at(-1)[0] + segs.at(-1)[2] : this.parts.get(owner)?.find(p => p[1] === id)?.[0] || 0
    for (const [u, p, units, size] of segs)
      if (pos < p + size) {
        unit = u + (units === size ? pos - p : 0)
        break
      }
    return { id: owner, unit }
  }

  /** הפסקאות וההערות לפי הסדר. לכל אחת: המקום שלה בסדר, והזרם שהיא חלק ממנו – הגוף, או מערכת של הערות */
  get flow() {
    if (this.flowOf === this.doc) return this.flowNow
    const all = new Map(),
      streams = new Map()
    const add = (id, stream) => {
      if (!streams.has(stream)) streams.set(stream, [])
      streams.get(stream).push(id)
      all.set(id, { stream, order: all.size, index: streams.get(stream).length - 1 })
    }
    this.doc.descendants(n => {
      if (n.type.name === 'note') add(n.attrs.id, n.attrs.sys)
      else if (n.isTextblock) add(n.attrs.id, '')
    })
    this.flowOf = this.doc
    return (this.flowNow = { all, streams })
  }

  apply(data) {
    this.fresh.clear()
    // המסמך נשלח שוב בגלל מעבר בין תצוגות: מה שלא השתנה מאז נשאר, עם כל מה שכבר נמדד
    const base = JSON.stringify(data.base),
      again = data.again && data.whole && this.doc && base === this.baseKey
    this.baseKey = base
    if (data.whole && !again) this.seen.clear()
    if (data.whole && !again) for (const m of [this.nodes, this.raw, this.lost, this.byId, this.parts, this.marks, this.marked, this.tails]) m.clear()
    this.systems = data.systems
    this.base = data.base
    this.page = data.page
    this.heads = data.heads
    for (const [id, blocks] of Object.entries(data.blocks)) {
      const key = JSON.stringify(blocks)
      if (this.seen.get(id) === key && this.nodes.has(id)) continue
      this.seen.set(id, key)
      this.put(id, blocks)
    }
    if (data.order) {
      this.order = data.order
      const alive = new Set(data.order)
      for (const id of this.nodes.keys()) if (!alive.has(id)) for (const m of [this.nodes, this.raw, this.lost, this.marked, this.tails, this.seen]) m.delete(id)
    }
    this.join()
  }

  get missing() {
    return [...this.lost.values()].reduce((a, b) => a + b, 0)
  }

  put(id, blocks) {
    let has = false
    const find = ({ img: src, drawn }) => {
      if (drawn) return src
      has = true
      if (!this.images.has(src)) {
        this.images.set(src, '')
        this.ask(src)
      }
      return this.images.get(src)
    }
    this.tail = []
    this.nodes.set(
      id,
      blocks.flatMap(b => (b.kind === 'table' ? (b.rows.some(r => r.length) ? [table(b, find, this)] : []) : b.kind === 'toc' ? [N.toc.create({ id: b.id, depth: b.level })] : paragraphs(b, find, this)))
    )
    // גם פסקה שריווח השורות שלה נקבע ביחס לרגיל נבנית שוב, כשהוא משתנה
    has || blocks.some(b => b.shape?.line) ? this.raw.set(id, blocks) : this.raw.delete(id)
    this.tail.length ? this.tails.set(id, this.tail) : this.tails.delete(id)
    // הטקסט של המסמך יכול להכיל כל דבר, ולכן מחפשים את הצומת ולא את המילה
    let marked = false
    for (const n of this.nodes.get(id))
      n.descendants(x => {
        marked ||= x.type === N.index_entry
        return !marked
      })
    marked ? this.marked.add(id) : this.marked.delete(id)
    const lost = blocks.filter(b => b.kind !== 'toc').reduce((n, b) => n + (b.kind === 'table' ? b.rows.flat().flatMap(c => c.paras) : [b]).reduce((k, p) => k + hidden(p.runs), 0), 0)
    lost ? this.lost.set(id, lost) : this.lost.delete(id)
  }

  setLineHeight(v) {
    if (v === this.lineHeight) return
    this.lineHeight = v
    let any = false
    for (const [id, blocks] of [...this.raw]) if (blocks.some(b => b.shape?.line)) any = !this.put(id, blocks)
    if (any) this.join()
  }

  addImage(src, url) {
    this.images.set(src, url)
    for (const [id, blocks] of [...this.raw]) if (JSON.stringify(blocks).includes(JSON.stringify(src))) this.put(id, blocks)
    this.join()
  }

  /** צומת שלא בא מפסקה. כל עוד הוא לא השתנה הוא אותו אובייקט, כדי שלא יימדד שוב */
  fixed(type, attrs) {
    const key = JSON.stringify([type.name, attrs])
    this.still ||= new Map()
    if (!this.still.has(key)) this.still.set(key, type.create(attrs))
    return this.still.get(key)
  }

  /** מה שנבחר בטופס ומשנה את התוכן עצמו */
  want(v, flow = false, looks = {}) {
    if (flow && JSON.stringify(looks) !== JSON.stringify(this.looks)) {
      this.looks = looks
      this.wants = {}
    }
    const next = flow ? { flow, toc: 'doc' } : { toc: v.toc, depth: v.tocDepth, index: v.index, sources: v.sources, cover: v.cover, docCols: !v.cols && ['regular', 'classic'].includes(v.template) }
    if (JSON.stringify(next) === JSON.stringify(this.wants)) return
    this.wants = next
    if (this.doc) this.join()
  }

  numbers() {
    const blocks = this.order.map(id => ({ level: this.nodes.get(id)?.[0]?.type === N.heading ? this.nodes.get(id)[0].attrs.level : 0, notes: this.tails.get(id) || [] })),
      labels = number(blocks, this.looks)
    labels.system = new Map(blocks.flatMap(b => b.notes.map(n => [n.id, n.sys])))
    return labels
  }

  /** דף השער: מה שלפני מעבר העמוד הראשון, כשכולו טקסט */
  cover(list) {
    const end = list.findIndex((n, i) => i && (n.attrs.breakBefore === 'page' || (n.type === N.section_break && n.attrs.start !== 'continuous')))
    if (end < 1 || end > 40 || !list.slice(0, end).every(n => n.type === N.paragraph || n.type === N.heading)) return
    const paras = list.slice(0, end).map(n => {
      if (n.type === N.paragraph) return n
      const { id, level } = n.attrs,
        look = this.heads[level - 1] || {}
      return N.paragraph.create({ id, style: 'body', align: 'center', numbered: false, font: look.font || null, size: look.size || [26, 20, 16, 14][level - 1] }, n.content, n.marks)
    })
    const rest = list[end]
    list.splice(0, end, N.title_page.create({ id: 'cover', look: this.wants.cover }, paras))
    // העמוד שאחרי השער מתחיל לבד
    if (rest.attrs.breakBefore) list[1] = rest.type.create({ ...rest.attrs, breakBefore: null }, rest.content, rest.marks)
  }

  /** ריווח אותיות לניסיון, לפני שהוא נרשם במסמך */
  track(id, value) {
    const list = this.nodes.get(id)
    if (!list) return
    this.nodes.set(id, list.map(n => {
      if (!n.isTextblock) return n
      const node = n.type.create({ ...n.attrs, track: value || null }, n.content)
      this.made(n.attrs.id, node, this.byId.get(n.attrs.id).map)
      return node
    }))
    this.join()
  }

  join() {
    const breaks = new Map((this.page?.sections || []).slice(1).map(s => [s.before, s])),
      list = [],
      labels = this.strip && this.numbers()
    for (const id of this.order) {
      const s = breaks.get(id)
      if (s && !this.wants.flow) list.push(this.fixed(N.section_break, { id: id + '/s', start: s.start, ...(this.wants.docCols && { cols: s.cols, colGap: s.gap, colRule: s.rule }) }))
      for (const n of this.nodes.get(id) || []) {
        if (n.type !== N.toc) list.push(labels ? withLabels(unbroken(n), labels, this.looks) : n)
        // כל שורה של תוכן העניינים שבמסמך היא פסקה, וכולן יחד הן תוכן עניינים אחד
        else if (this.wants.toc === 'doc') {
          const last = list.at(-1)
          if (last?.type !== N.toc) list.push(this.fixed(N.toc, { id: n.attrs.id, depth: n.attrs.depth }))
          else if (last.attrs.depth < n.attrs.depth) list[list.length - 1] = this.fixed(N.toc, { id: last.attrs.id, depth: n.attrs.depth })
        }
      }
      if (labels)
        for (const note of this.tails.get(id) || []) {
          const look = this.looks[note.sys] || {}
          if (look.show === false || !this.folds.isOpen(note.id)) continue
          const { node, map } = noteParagraph(note, labels.get(note.id), look)
          this.made(note.id, node, map)
          list.push(withLabels(node, labels, this.looks))
        }
    }
    // פסקאות ריקות בסוף המסמך לא פותחות עמוד
    while (list.length > 1 && list.at(-1).isTextblock && !list.at(-1).childCount) list.pop()
    if (this.wants.cover) this.cover(list)
    const { toc, depth, index, sources } = this.wants,
      page = id => this.fixed(N.page_break, { id })
    if (toc === 'start') list.unshift(this.fixed(N.toc, { id: 'toc', depth }), page('toc/p'))
    if (toc === 'end') list.push(page('toc/p'), this.fixed(N.toc, { id: 'toc', depth }))
    const found = sources ? this.sources.nodes(list) : []
    if (index && this.marked.size) list.push(page('index/p'), this.fixed(N.index_block, { id: 'index' }))
    if (found.length) list.push(page('sources/p'), ...found)
    this.doc = N.doc.create(null, list.length ? list : [N.paragraph.create({ style: 'body' })])
  }
}

/** השם של מערכת כותרות הצד */
export const SIDE_SYSTEM = 'רושם – כותרות צד'
/** אותה פסקה בלי מעבר עמוד לפניה. נשמרת, כדי שהמנוע לא ימדוד אותה שוב */
const whole = new WeakMap()
const unbroken = n => {
  if (!n.attrs.breakBefore && n.type !== N.column_break) return n
  if (!whole.has(n)) whole.set(n, n.type === N.column_break ? N.paragraph.create({ id: n.attrs.id, style: 'body' }) : n.type.create({ ...n.attrs, breakBefore: null }, n.content, n.marks))
  return whole.get(n)
}
const SIGNS = ['paren-heb', 'bracket-heb', 'star', 'heb']

/** ההגדרות של מערכת כל עוד המשתמש לא שינה אותן */
export function systemDefaults(sys, index, template) {
  const beside = sys.name === SIDE_SYSTEM
  return {
    mark: beside ? 'none' : sys.main ? 'num' : SIGNS[index % SIGNS.length],
    place: beside ? 'margin' : !sys.main && index < 2 && ['sa', 'gemara'].includes(template) ? ['inner', 'outer'][index] : 'bottom',
    cols: template === 'classic' ? 2 : 1,
    runIn: !['regular', 'parallel'].includes(template),
    font: sys.font || '',
    size: sys.size || 10,
    title: ['mb', 'sa'].includes(template) && !sys.main,
    ink: false,
    lead: '',
    rule: '',
    reset: 'none',
    show: true
  }
}

const STRIP = 12 // השוליים של התצוגה הרציפה, במ״מ
const NONE = ['', '', '']
/** כל הכותרות שבמסמך, גם של מקטעים שהכותרות שלהם אחרות */
const headsOf = d => [d, ...(d.sections || []).map(s => s.heads)].flatMap(h => (h ? [h.odd, h.even, h.first] : [])).filter(Boolean)
const hasNumber = d => headsOf(d).some(x => x && [x.top, x.bottom].some(z => z?.zones.some(t => t.includes('{עמוד}'))))

/** הדף: מהמסמך, ומעליו מה שנבחר בטופס */
function setPage(P, doc, settings) {
  const v = settings.values,
    [w, h] = settings.paper(doc)
  const m = v.margin
  Object.assign(P, { w, h, size: 'custom', top: v.top || m, bottom: v.bottom || m, inner: v.inner || m, outer: v.outer || m, mirror: v.mirror, header: !!v.header, headerText: v.header === 'title' ? 'title' : 'auto', pageNum: v.pageNum })
  P.pageNumFmt = v.pageNumFmt !== 'doc' ? v.pageNumFmt : doc && hasNumber(doc) && !doc.letters ? 'num' : 'heb'
  if (!doc) return
  P.firstPage = doc.start
  if (!m) {
    // בעמוד אי־זוגי השוליים הפנימיים בימין
    Object.assign(P, { top: doc.top, bottom: doc.bottom, inner: doc.right, outer: doc.left, gutter: doc.gutter, mirror: doc.mirror })
    // הכותרת מתחילה במקום שלה במסמך, ולא נכנסת לתוך הטקסט
    P.headerGap = Math.max(5, doc.top - doc.head)
    P.footerGap = Math.max(2, Math.min(doc.foot, doc.bottom - 5))
  }
  if (v.header === 'zones') return // נקבעות מתוך התבנית, אחרי הכול
  const all = headsOf(doc),
    own = v.header === 'doc' && all.some(x => x.top || x.bottom)
  if (!own) return
  P.hdrDiffOddEven = !!doc.even
  P.hdrFirst = !!doc.first
  P.headsOfDoc = true // הכותרות של המסמך עצמו, ולא של תבנית
  const zones = part => ({ odd: doc.odd[part]?.zones || NONE, even: doc.even?.[part]?.zones || NONE })
  setZones(P, { top: zones('top'), bottom: zones('bottom') })
  P.header = P.header || all.some(x => x.top)
  if (all.some(x => x.bottom)) P.pageNum = 'bottom-center'
  const look = all.map(x => x.top?.look || x.bottom?.look).find(Boolean)
  P.headerRule = all.some(x => x.top?.rule)
  P.hfFont = look?.font || ''
  P.hfSize = look?.size || 0
}

/** מה שהתצוגה הרציפה צריכה לדעת על כל מערכת */
export function looksOf(book, settings) {
  const flat = settings.flowing(book.base),
    looks = { end: { mark: 'bracket-num', reset: 'none', font: '', size: 10, show: true } }
  const list = [...book.systems].sort((a, b) => a.main - b.main)
  list.forEach((s, i) => {
    const { mark, reset, font, size, show } = flat.of(s, i)
    looks[s.id] = { mark, reset, font, size, show, raise: mark === 'num', color: s.color || '' }
  })
  return looks
}

/** הגדרות החיבור למנוע, מתוך מה שנבחר בחלונית ומערכות ההערות של המסמך
 * @param {Book} book @param {import('./settings.js').Settings} settings @param {boolean} [flow] תצוגה רציפה, בלי עמודים */
export function buildMeta(book, settings, flow = false) {
  if (flow) settings = settings.flowing(book.base)
  const v = settings.values,
    meta = newDocMeta(book.title || '')
  // המנוע מודד הכול מחדש כשמשהו כאן שונה, ולכן אותן הגדרות צריכות להיראות תמיד אותו דבר
  meta.created = ''
  const foot = defaultSystems().find(s => s.role === 'foot'),
    side = defaultSystems().find(s => s.role === 'side'),
    note = defaultSystems().find(s => s.role === 'main'),
    end = defaultSystems().find(s => s.role === 'end')
  // קודם המערכות שהמשתמש הוסיף ואחריהן הערות השוליים הרגילות, מתחת לכולן
  const list = [...book.systems].sort((a, b) => a.main - b.main)
  const wide = []
  meta.systems = list.map((s, i) => {
    const c = settings.of(s, i)
    const base = s.main ? foot : s.name === SIDE_SYSTEM ? side : note
    wide.push([s, c])
    return {
      ...base,
      id: s.id,
      // השם מודפס ככותרת של המדור, ולכן הוא ריק כשלא רוצים כותרת
      name: c.title ? (s.main ? 'הערות שוליים' : s.name.replace(/^רושם – /, '')) : '',
      markFmt: c.mark,
      labelFmt: labelOf(settings, s, i),
      reset: c.reset,
      raise: c.mark === 'num',
      color: c.ink && s.color ? s.color : '#111111',
      ...(c.rule && { separator: c.rule }),
      key: ''
    }
  })
  // סימון אחר מהערות השוליים, שגם הן ממוספרות בדרך כלל בספרות
  meta.systems.push({ ...end, id: 'end', markFmt: 'bracket-num', labelFmt: 'bracket-num' })
  if (v.rule) meta.settings.noteRule = meta.settings.toraniRule = v.rule
  for (const level of [1, 2, 3, 4]) {
    const h = meta.styles.heading[level],
      own = v.heads[level] || {},
      doc = v.docHeads && book.heads?.[level - 1]
    if (doc) for (const k of ['font', 'size', 'align']) if (doc[k]) h[k] = doc[k]
    if (v.deco) h.deco = v.deco
    h.num = own.num || 'none'
    if (h.num === 'custom') Object.assign(h, { numBefore: own.numBefore, numForm: own.numForm || 'heb-g', numAfter: own.numAfter })
    for (const k of ['font', 'size', 'align', 'deco']) if (own[k]) h[k] = own[k]
    if (own.start) h.startOn = own.start
    if (own.drop) h.dropTop = own.drop
  }
  meta.settings.sideHead = { ...v.side }
  const L = templateLayout(v.template === 'classic' ? 'regular' : v.template, meta.systems)
  const model = L.sections[0]
  L.sections = [
    ...wide.map(([s, c], i) => ({
      ...model,
      id: 'x' + (i + 1),
      title: meta.systems[i].name,
      systems: [s.id],
      position: c.show ? c.place : 'hidden',
      columns: c.cols,
      runIn: c.runIn,
      showTitle: c.title,
      lead: c.lead === 'until' ? 'until' : +c.lead ? 'words' : 'none',
      leadN: +c.lead || 0,
      lh: v.noteLh || model.lh,
      fontSize: c.size,
      font: c.font || model.font
    })),
    { ...L.sections.find(s => s.position === 'end'), id: 'xe', systems: ['end'] }
  ]
  setPage(L.page, book.page, settings)
  const first = book.page?.sections?.[0],
    free = ['regular', 'classic'].includes(v.template)
  L.body.columns = !free ? 1 : v.cols || first?.cols || 1
  L.body.colGap = (free && !v.cols && first?.cols > 1 && first.gap) || 8
  L.body.colRule = v.colRule || (free && !v.cols && !!first?.rule)
  L.body.headInCols = v.headIn
  if (free) L.body.alignCols = v.alignCols
  // לכל מערכת מדור משלה בתחתית העמוד. במשנה ברורה המנוע מסדר בעצמו: שני הראשונים זה לצד זה, והשאר מתחתם
  L.body.laneBySection = ['regular', 'classic'].includes(v.template)
  // מראה הדפוס של רושם למשנה ברורה: שמות גדולים למדורים, שורה אחרונה במרכז וכותרת עליונה משלה
  if (v.template === 'mb' && v.print) mbLayoutLook(L)
  if (v.extra?.base === v.template) {
    Object.assign(L.page, v.extra.page)
    Object.assign(L.body, v.extra.body)
    Object.assign(L, v.extra.top)
    list.forEach((s, i) => Object.assign(L.sections[i], v.extra.sections[roleKey(roleOf(s, i))]))
    if (v.header === 'zones' && v.extra.zones) setZones(L.page, v.extra.zones)
  }
  if (flow) {
    // המנוע מחלק את הרצועה לקטעים גבוהים, שמוצגים בלי רווח ביניהם
    const { w, inner, outer } = L.page
    Object.assign(L.page, { w: Math.max(80, w - inner - outer) + 2 * STRIP, h: 420, top: 0, bottom: 0, inner: STRIP, outer: STRIP, gutter: 0, mirror: false, header: false, pageNum: '', hfZones: null })
  }
  meta.layout = L
  const body = meta.styles.para.body
  body.font = v.font || book.base.font || body.font
  body.size = v.size || book.base.size || body.size
  body.lh = v.lh
  body.spaceAfter = v.gap
  body.lastCenter = v.lastCenter
  body.num = v.paraNum || 'none'
  return meta
}
