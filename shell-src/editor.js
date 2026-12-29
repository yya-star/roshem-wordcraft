// העורך כמו שהכלים של רושם אופיס מכירים אותו: הטקסט נקרא ממה שהגשר שלח לעימוד, ושינויים נשלחים אליו

const SIGN = { br: '\n', page: '\f', col: '\v' },
  NOTE = '\u0002',
  PICTURE = '\ufffc'

export class Editor {
  /** @param {(message: any) => Promise<boolean>} send */
  constructor(send) {
    this.send = send
    this.blocks = new Map()
    this.order = []
    this.systems = []
    this.names = { para: [], char: [] }
    this.sel = null
    this.version = 0
    this.busy = 0 // שינויים שעוד לא חזרו: עד אז המקומות שהכלים מכירים אינם נכונים
    this.cache = null
  }

  /** מה שהגשר שלח @param {any} data */
  read(data) {
    if (data.whole) this.blocks.clear()
    for (const [id, list] of Object.entries(data.blocks)) this.blocks.set(id, list)
    if (data.order) {
      this.order = data.order
      const alive = new Set(data.order)
      for (const id of this.blocks.keys()) if (!alive.has(id)) this.blocks.delete(id)
    }
    this.systems = data.systems
    if (data.names) this.names = data.names
    this.version++
    this.cache = null
  }

  edits() {
    return this.version
  }
  cursor() {
    return this.sel
  }
  styles() {
    return this.names
  }

  textOf(runs, own, seen) {
    let text = ''
    const looks = [],
      notes = []
    for (const r of runs) {
      if (r.t) {
        const l = r.l || {}
        looks.push([text.length, { b: l.b ?? own.b, i: l.i ?? own.i, u: !!l.u, f: l.f || own.f, z: l.z || own.z, k: l.c || own.k, c: l.cs || '' }])
        text += r.t
      } else if (r.note) {
        notes.push([text.length, r.note])
        text += NOTE
        seen?.push(r)
      } else if (r.img || r.missing) text += PICTURE
      else for (const k in SIGN) if (r[k]) text += SIGN[k]
    }
    return { text, looks, notes }
  }

  /** כל הפסקאות וההערות, לפי סדר החיבור */
  texts() {
    if (this.cache) return this.cache
    const out = []
    const add = (p, box) => {
      if (p.kind !== 'p') return
      const seen = []
      out.push({ id: p.id, box, sys: '', style: p.style, level: p.level, center: p.align === 'center', ...this.textOf(p.runs, p.own, seen) })
      for (const n of seen) out.push({ id: n.note, box: n.note, sys: n.sys, style: this.systems.find(s => s.id === n.sys)?.name || '', ...this.textOf(n.runs, n.own), notes: [] })
    }
    for (const id of this.order)
      for (const b of this.blocks.get(id) || [])
        if (b.kind === 'table') b.rows.forEach((row, r) => row.forEach((cell, c) => cell.paras.forEach(p => add(p, `${id}-${r}-${c}`))))
        else add(b, 'body')
    return (this.cache = out)
  }

  /** הטקסט המסומן, אם הוא בתוך פסקה אחת */
  picked() {
    const c = this.sel
    if (!c || c.anchor.id !== c.head.id) return ''
    const [a, z] = [c.anchor.unit, c.head.unit].sort((x, y) => x - y)
    return this.texts().find(b => b.id === c.head.id)?.text.slice(a, z) || ''
  }

  place(anchor, head) {
    if (!this.busy) this.send({ type: 'place', anchor, head })
  }

  /** @returns {boolean} אם יש איפה להוסיף */
  insert(text) {
    if (!this.sel) return false
    this.act({ type: 'insert', text })
    return true
  }

  act(message) {
    this.busy++
    return this.send(message).finally(() => this.busy--)
  }

  /** כמה שינויים כפעולה אחת @param {any[]} list @returns {number} */
  change(list) {
    if (!list.length || this.busy) return 0
    const texts = new Map(this.texts().map(b => [b.id, b.text]))
    // מה שהיה במקום, כדי שהגשר לא ישנה דבר אחר אם המסמך השתנה בינתיים
    this.act({ type: 'change', edits: list.map(e => ({ ...e, ...(!e.last && { was: texts.get(e.id)?.slice(e.from, e.to) ?? '' }) })) })
    return list.length
  }

  // ---------- ליטוש ----------
  /** הפסקאות בגוף שבסמן או בסימון */
  chosen() {
    if (!this.sel) return []
    const [a, z] = [this.sel.anchor, this.sel.head].map(p => this.order.indexOf(p.id)).sort((x, y) => x - y)
    if (a < 0) return []
    return this.order.slice(a, z + 1).flatMap(id => (this.blocks.get(id) || []).filter(b => b.kind === 'p' && b.id === id))
  }
  short(p) {
    return this.textOf(p.runs, p.own).text.slice(0, 80)
  }
  polished() {
    const list = this.chosen()
    if (!list.length) return null
    const all = list.map(p => p.polish || {}),
      values = Object.fromEntries(Object.entries(all[0]).filter(([k, v]) => all.every(x => x[k] === v)))
    return { id: list[0].id, count: list.length, values, text: this.short(list[0]) }
  }
  polishes() {
    return this.order.flatMap(id => (this.blocks.get(id) || []).filter(b => b.polish && b.id === id).map(p => ({ id, values: p.polish, text: this.short(p) })))
  }
  polish(values, id) {
    const ids = id ? [id] : this.chosen().map(p => p.id)
    if (!ids.length || this.busy) return false
    this.act({ type: 'polish', items: ids.map(id => ({ id, values })) })
    return true
  }
  polishClear() {
    const items = this.polishes().map(p => ({ id: p.id, values: Object.fromEntries(Object.keys(p.values).map(k => [k, 0])) }))
    if (items.length) this.act({ type: 'polish', items })
  }

  // ---------- מפתח ----------
  terms() {
    const out = []
    const from = (runs, id) => {
      for (const r of runs)
        if (r.xe) out.push({ ...r.xe, id })
        else if (r.note) from(r.runs, r.note)
    }
    for (const id of this.order) for (const b of this.blocks.get(id) || []) for (const p of b.kind === 'table' ? b.rows.flat().flatMap(c => c.paras) : [b]) if (p.runs) from(p.runs, p.id)
    return out
  }
  addTerm(places, term) {
    return this.act({ type: 'term-add', places, term })
  }
  removeTerm(term) {
    return this.act({ type: 'term-drop', term })
  }

  highlight() {}
}
