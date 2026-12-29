// SPDX-License-Identifier: AGPL-3.0-only
// הסמן והסימון של העורך, מצוירים בעמודים המעומדים, ומקום בעמוד ← לחיצה, גרירה וחיצים.
// הטקסט שבעמוד מתאים לטקסט של הפסקה תו מול תו, חוץ ממה שהעימוד לא מצייר: רווחים בסוף שורה ומעברי שורה
import { drawNear } from 'roshem/ui/pages/linepages.js'

const ATOM = '\ufffc',
  BREAK = '\n',
  SKIP = ['hnum', 'sl', 'page-num-tag'],
  SPACE = /\s/

const streams = new WeakMap()
/** התווים של פסקה או הערה, והמקום של כל אחד בצומת */
function streamOf(node) {
  let s = streams.get(node)
  if (s) return s
  s = { ch: [], pos: [], size: node.content.size }
  node.forEach((c, off) => {
    if (c.isText)
      for (let i = 0; i < c.text.length; i++) {
        s.ch.push(c.text[i])
        s.pos.push(off + i)
      }
    // ערך למפתח אינו מצויר, ואי אפשר להעמיד לפניו או אחריו סמן
    else if (c.type.name !== 'index_entry') {
      s.ch.push(c.type.name === 'hard_break' ? BREAK : ATOM)
      s.pos.push(off)
    }
  })
  streams.set(node, s)
  return s
}
const indexAt = (s, pos) => {
  let a = 0,
    z = s.pos.length
  while (a < z) {
    const m = (a + z) >> 1
    if (s.pos[m] < pos) a = m + 1
    else z = m
  }
  return a
}

const range = (n, from, to) => {
  const r = document.createRange()
  r.setStart(n, from)
  r.setEnd(n, to)
  return r
}

export class Cursor {
  /**
   * @param {HTMLElement} scroll @param {HTMLElement} wrap @param {import('./book.js').Book} book
   * @param {() => any} result העימוד המוצג @param {(message: any) => void} send
   */
  constructor(scroll, wrap, book, result, send) {
    Object.assign(this, { scroll, wrap, book, result, send })
    this.sel = null // { anchor, head } כמו שהעורך שלח
    this.shown = new Map() // צמתים שהעמוד מציג עוד כמו שהיו לפני השינוי
    this.maps = new WeakMap()
    this.follow = false
    this.goal = null // המקום לרוחב, בתנועה בין שורות
    this.layer = document.createElement('div')
    this.layer.id = 'cursor'
    this.caret = document.createElement('i')
    this.layer.append(this.caret)
    scroll.append(this.layer)
    this.listen()
  }

  nodeOf(id) {
    return this.shown.get(id) || this.book.byId.get(id)?.node
  }

  // ---------- תווים בעמוד ----------
  /** התאמה של הטקסט באלמנט לתווים של הפסקה: [צומת טקסט, מספר התו של כל אות בו] */
  align(host, id) {
    const known = this.maps.get(host)
    if (known) return known
    const node = this.nodeOf(id),
      out = []
    if (!node) return out
    const s = streamOf(node)
    let i = indexAt(s, +(host.dataset.from || 0))
    const pass = c => {
      while (i < s.ch.length && s.ch[i] !== c && SPACE.test(s.ch[i])) i++
      return i++
    }
    const walk = parent => {
      for (const n of parent.childNodes) {
        if (n.nodeType === 3) {
          const at = new Int32Array(n.data.length)
          for (let k = 0; k < at.length; k++) at[k] = pass(n.data[k])
          if (at.length) out.push([n, at])
        } else if (n.nodeType === 1) {
          if (n.classList.contains('nmark') || n.classList.contains('word-object')) out.push([n, Int32Array.of(pass(ATOM))])
          else if (!SKIP.some(c => n.classList.contains(c))) walk(n)
        }
      }
    }
    walk(host)
    this.maps.set(host, out)
    return out
  }

  /** האלמנטים בעמודים המצוירים שיש בהם את הטקסט של פסקה או הערה */
  hosts(id) {
    const key = CSS.escape(id),
      own = [...this.wrap.querySelectorAll(`.flow-piece[data-flow-id="${key}"]`)]
    return own.length ? own : [...this.wrap.querySelectorAll(`[data-bid="${key}"]`)]
  }
  hostOf(n) {
    const e = n.nodeType === 1 ? n : n.parentElement,
      cell = e.closest('td [data-bid], th [data-bid]')
    if (cell) return [cell, cell.dataset.bid]
    const piece = e.closest('.flow-piece')
    return piece ? [piece, piece.dataset.flowId] : [null, null]
  }

  /** התו הראשון שמצויר החל מ־index, או האחרון שלפניו */
  find(id, index, back = false) {
    let best = null
    for (const host of this.hosts(id))
      for (const [n, at] of this.align(host, id)) {
        if (back ? at[0] > index : at.at(-1) < index) continue
        for (let k = 0; k < at.length; k++)
          if (back ? at[k] <= index && (!best || at[k] > best.index) : at[k] >= index && (!best || at[k] < best.index)) best = { n, k, index: at[k], host }
      }
    return best
  }

  /** האות הקרובה שיש לה מקום בעמוד. בתא של טבלה הדפדפן לא מצייר רווח בתחילת שורה ובסופה */
  drawn(id, index, back = false) {
    for (let at = this.find(id, index, back); at; at = this.find(id, at.index + (back ? -1 : 1), back)) {
      const box = this.box(at.n, at.k)
      if (box.height) return { ...at, box }
    }
    return null
  }

  box(n, k) {
    if (n.nodeType === 1) return n.getBoundingClientRect()
    const r = document.createRange()
    r.setStart(n, k)
    r.setEnd(n, k + 1)
    return r.getBoundingClientRect()
  }
  ltr(c) {
    return /[A-Za-z0-9\u00c0-\u024f]/.test(c)
  }

  /** איפה מצויר הסמן שלפני התו index */
  caretBox(id, index) {
    const here = this.drawn(id, index)
    const start = here && { x: here.n.data && this.ltr(here.n.data[here.k]) ? here.box.left : here.box.right, top: here.box.top, bottom: here.box.bottom, line: this.lineOf(here.n) }
    if (here?.index === index) return start
    const before = this.drawn(id, index - 1, true)
    if (before) {
      const r = before.box,
        side = before.n.data && this.ltr(before.n.data[before.k]) ? 1 : -1,
        gap = (index - 1 - before.index) * r.height * 0.18 // רווחים שהוקלדו ועוד לא מצוירים
      return { x: side > 0 ? r.right + gap : r.left - gap, top: r.top, bottom: r.bottom, line: this.lineOf(before.n) }
    }
    if (start) return start // רק רווחים לפני האות הראשונה
    // פסקה ריקה
    const host = this.hosts(id)[0],
      line = host?.querySelector('.ln') || host
    if (!line) return null
    const r = line.getBoundingClientRect(),
      center = getComputedStyle(line).textAlign === 'center'
    return { x: center ? (r.left + r.right) / 2 : getComputedStyle(line).direction === 'ltr' ? r.left : r.right, top: r.top, bottom: r.bottom, line }
  }
  lineOf(n) {
    const e = n.nodeType === 1 ? n : n.parentElement
    return e.closest('.ln.run') || e.closest('.ln')
  }

  // ---------- ציור ----------
  /** מקום של העורך → מזהה ומספר תו */
  spot(at) {
    const to = at && this.book.toNode(at),
      node = to && this.nodeOf(to.id)
    return node ? { id: to.id, index: indexAt(streamOf(node), to.pos), pos: to.pos } : null
  }

  set(sel) {
    this.sel = sel
    this.follow = true
    this.draw()
  }

  /** הגובה של הסמן בתוך מה שרואים, או null כשהוא לא נראה */
  height() {
    return this.sel && this.inView() ? this.caret.getBoundingClientRect().top - this.scroll.getBoundingClientRect().top : null
  }

  /** גולל כך שהסמן יעמוד בגובה הזה */
  toHeight(y) {
    const head = this.spot(this.sel?.head)
    if (!head || !this.result()) return
    for (let i = 0; i < 2; i++) {
      // אחרי הגלילה מצוירים עמודים נוספים, והמידות יכולות לזוז מעט
      this.reveal(head)
      const c = this.caretBox(head.id, head.index)
      if (!c) return
      this.scroll.scrollTop += c.top - this.scroll.getBoundingClientRect().top - y
      drawNear(this.scroll, this.wrap, this.result())
    }
    this.follow = false
    this.draw()
  }

  inView() {
    const c = this.caret.getBoundingClientRect(),
      v = this.scroll.getBoundingClientRect()
    return !this.caret.hidden && c.bottom > v.top && c.top < v.bottom
  }

  /** העמוד שהסמן בו מצויר גם כשהוא רחוק מהמסך */
  reveal(at) {
    const r = this.result(),
      page = r?.pageOf?.(at.id, at.pos)
    if (page != null) r.draw?.(page)
    return page
  }

  draw() {
    for (const e of this.layer.querySelectorAll('b')) e.remove()
    this.caret.hidden = true
    const head = this.spot(this.sel?.head),
      anchor = this.spot(this.sel?.anchor)
    if (!head || !this.result()) return
    if (this.follow) this.reveal(head)
    let c = this.caretBox(head.id, head.index)
    if (!c) return
    if (this.follow) {
      this.follow = false
      const view = this.scroll.getBoundingClientRect()
      if (c.top < view.top + 12 || c.bottom > view.bottom - 12) {
        this.scroll.scrollTop += c.top - view.top - view.height * (c.top < view.top ? 0.25 : 0.6)
        drawNear(this.scroll, this.wrap, this.result())
        c = this.caretBox(head.id, head.index) || c
      }
    }
    // בכיוון ימין לשמאל פס הגלילה בצד שמאל, והמיקום בתוך האזור נמדד אחריו
    const { left, top } = this.scroll.getBoundingClientRect(),
      x0 = this.scroll.scrollLeft - left - this.scroll.clientLeft,
      y0 = this.scroll.scrollTop - top
    if (anchor.id !== head.id || anchor.index !== head.index) {
      const marked = this.selected(anchor, head)
      for (const r of marked) {
        const b = document.createElement('b')
        Object.assign(b.style, { left: r.left + x0 + 'px', top: r.top + y0 + 'px', width: r.width + 'px', height: r.height + 'px' })
        this.layer.append(b)
      }
      if (marked.length) return // בסימון של תאים ריקים אין מה לצבוע, ומוצג הסמן
    }
    this.caret.hidden = false
    Object.assign(this.caret.style, { left: c.x + x0 + 'px', top: c.top + y0 + 'px', height: c.bottom - c.top + 'px' })
    // הבהוב שמתחיל מחדש אחרי כל תזוזה
    for (const a of this.caret.getAnimations()) a.currentTime = 0
  }

  selected(a, b) {
    const out = []
    for (const [n, x, y] of this.pieces(a, b)) {
      if (n.nodeType === 1) out.push(n.getBoundingClientRect())
      else out.push(...range(n, x, y).getClientRects())
    }
    return out.filter(r => r.width > 0.5)
  }

  /** מה שמצויר בין שני מקומות: [צומת, מהתו, עד התו] */
  pieces(a, b) {
    const { all } = this.book.flow,
      A = all.get(a.id),
      B = all.get(b.id)
    if (!A || !B || A.stream !== B.stream) return []
    if (A.order > B.order || (a.id === b.id && a.index > b.index)) [a, b] = [b, a]
    const from = all.get(a.id).order,
      to = all.get(b.id).order,
      out = [],
      seen = new Set()
    const hosts = a.id === b.id ? this.hosts(a.id) : this.wrap.querySelectorAll('.flow-piece, td [data-bid], th [data-bid]')
    for (const e of hosts) {
      if (e.querySelector('td, th')) continue
      const [own, ownId] = this.hostOf(e),
        [host, id] = own ? [own, ownId] : [e, a.id],
        at = all.get(id)
      if (!at || at.stream !== A.stream || at.order < from || at.order > to || seen.has(host)) continue
      seen.add(host)
      for (const [n, map] of this.align(host, id)) {
        let x = 0,
          y = map.length
        if (id === a.id) while (x < y && map[x] < a.index) x++
        if (id === b.id) while (y > x && map[y - 1] >= b.index) y--
        if (x < y) out.push([n, x, y])
      }
    }
    return out
  }

  /** תוצאות החיפוש, בצבע משלהן */
  found(hits) {
    this.hits = hits
    const ranges = []
    for (const h of hits) {
      const a = this.spot({ id: h.id, unit: h.from }),
        b = a && this.spot({ id: h.last || h.id, unit: h.to })
      if (b) for (const [n, x, y] of this.pieces(a, b)) if (n.nodeType === 3) ranges.push(range(n, x, y))
    }
    if (ranges.length) CSS.highlights.set('roshem-found', new Highlight(...ranges))
    else CSS.highlights.delete('roshem-found')
  }

  // ---------- לחיצה וחיצים ----------
  /** התו הקרוב ביותר לנקודה, בתוך אלמנט: { id, index } */
  nearest(root, x, y) {
    let best = null,
      far = Infinity
    const seen = new Set()
    const test = (host, id) => {
      if (!host || seen.has(host)) return
      seen.add(host)
      for (const [n, at] of this.align(host, id)) {
        if (!root.contains(n)) continue
        const all = n.nodeType === 1 ? [n.getBoundingClientRect()] : rects(n)
        const dist = r => Math.max(0, r.top - y, y - r.bottom) * 50 + Math.max(0, r.left - x, x - r.right)
        if (!all.some(r => dist(r) < far)) continue
        for (let k = 0; k < at.length; k++) {
          const r = this.box(n, k)
          if (!r.width) continue
          const d = dist(r)
          if (d >= far) continue
          far = d
          const right = x > (r.left + r.right) / 2,
            ltr = n.nodeType === 3 && this.ltr(n.data[k])
          best = { id, index: at[k] + (right === ltr ? 1 : 0) }
        }
      }
    }
    for (const e of [root, ...root.querySelectorAll('.flow-piece, td [data-bid], th [data-bid]')]) if (!e.querySelector?.('td, th')) test(...this.hostOf(e))
    if (best) return best
    const [host, id] = this.hostOf(root.querySelector('.flow-piece') || root)
    return host ? { id, index: 0 } : null
  }

  hit(x, y) {
    const shells = [...this.wrap.querySelectorAll(':scope > .sheet-shell')]
    let page = null,
      far = Infinity
    for (const s of shells) {
      const r = s.getBoundingClientRect(),
        d = Math.max(0, r.top - y, y - r.bottom)
      if (d < far) [page, far] = [s, d]
    }
    if (!page) return null
    this.result().draw?.(shells.indexOf(page))
    // השורה הקרובה: קודם לגובה, ובין טורים – לרוחב
    let line = null
    far = Infinity
    for (const e of page.querySelectorAll('.ln, td, th, .flow-piece')) {
      if ((e.classList.contains('flow-piece') || /^T[DH]$/.test(e.tagName)) && e.querySelector('.ln')) continue
      if (e.classList.contains('flow-piece') && (e.closest('.ln') || e.querySelector('td, th'))) continue
      // לפי הטקסט ולא לפי האלמנט: שורה של הגוף נמשכת גם מתחת לטור שבצידה
      const text = document.createRange()
      text.selectNodeContents(e)
      const own = text.getBoundingClientRect(),
        r = own.width ? own : e.getBoundingClientRect(),
        d = Math.max(0, r.left - x, x - r.right) * 3 + Math.max(0, r.top - y, y - r.bottom) * 4
      if (d < far) [line, far] = [e, d]
    }
    return line && this.nearest(line, x, y)
  }

  toEditor({ id, index }) {
    const node = this.nodeOf(id)
    if (!node) return null
    const s = streamOf(node)
    return this.book.toEditor({ id, pos: index < s.pos.length ? s.pos[index] : s.size })
  }

  /** @param {any} at המקום החדש @param {boolean} extend להרחיב את הסימון */
  go(at, extend) {
    const head = at && this.toEditor(at)
    if (!head) return
    // דפדוף מהשורה האחרונה נשאר באותו מקום, והעורך לא מודיע על שינוי: התצוגה חוזרת אל הסמן כאן
    if (!extend && this.sel && [this.sel.head, this.sel.anchor].every(e => e.id === head.id && e.unit === head.unit)) this.set(this.sel)
    this.send(extend && this.sel ? { type: 'place', anchor: this.sel.anchor, head } : { type: 'place', anchor: head })
  }

  word({ id, index }) {
    const { ch } = streamOf(this.nodeOf(id)),
      part = i => i >= 0 && i < ch.length && /[\p{L}\p{N}\p{M}"'׳״]/u.test(ch[i])
    let a = index,
      z = index
    while (part(a - 1)) a--
    while (part(z)) z++
    return [
      { id, index: a },
      { id, index: z }
    ]
  }

  /** לחיצה על ציון. בתצוגה הרציפה הוא פותח וסוגר את ההערה; בעמוד ציון בגוף מביא אל ההערה, והציון שבראש ההערה מחזיר אל הגוף
   * @returns {boolean} הלחיצה טופלה */
  press(mark) {
    if (mark.dataset.wordObject) {
      if (this.book.strip) this.fold(mark.dataset.wordObject)
      return this.book.strip
    }
    const to = mark.dataset.nid ? { id: mark.dataset.nid, unit: 0 } : this.book.marks.get(this.hostOf(mark)[1])
    if (to) this.send({ type: 'place', anchor: to })
    return !!to
  }

  listen() {
    let from = null
    const pages = e => e.target.closest?.('#pages')
    this.scroll.addEventListener('pointerdown', e => {
      if (!pages(e) || (e.button !== 0 && e.button !== 2)) return
      this.goal = null
      const mark = e.target.closest('.nmark, .sl, .wo-box'),
        at = this.hit(e.clientX, e.clientY)
      if (mark && e.button === 0 && this.press(mark)) return
      if (!at) return
      if (e.button === 2) return
      from = at
      this.scroll.setPointerCapture(e.pointerId)
      this.go(at, e.shiftKey)
    })
    this.scroll.addEventListener('pointermove', e => {
      if (!from || !(e.buttons & 1)) return
      const view = this.scroll.getBoundingClientRect()
      if (e.clientY < view.top + 10 || e.clientY > view.bottom - 10) this.scroll.scrollTop += e.clientY < view.top + 10 ? -30 : 30
      if (this.dragging) return
      this.dragging = requestAnimationFrame(() => {
        this.dragging = 0
        const to = this.hit(e.clientX, e.clientY)
        if (!to || !from || (to.id === from.id && to.index === from.index)) return
        const a = this.toEditor(from),
          b = this.toEditor(to)
        if (a && b) this.send({ type: 'place', anchor: a, head: b })
      })
    })
    this.scroll.addEventListener('pointerup', () => (from = null))
    this.scroll.addEventListener('mousedown', e => pages(e) && e.preventDefault())
    this.scroll.addEventListener('click', e => {
      if (!pages(e) || e.detail < 2 || e.target.closest('.nmark, .sl')) return
      const at = this.hit(e.clientX, e.clientY)
      if (!at) return
      const [a, b] = e.detail === 2 ? this.word(at) : [{ id: at.id, index: 0 }, { id: at.id, index: streamOf(this.nodeOf(at.id)).ch.length }]
      this.send({ type: 'place', anchor: this.toEditor(a), head: this.toEditor(b) })
    })
    this.scroll.addEventListener('contextmenu', e => {
      if (!pages(e)) return
      e.preventDefault()
      // לחיצה ימנית על מה שמסומן משאירה את הסימון, כמו בעורך
      const inside = [...this.layer.querySelectorAll('b')].some(b => {
        const r = b.getBoundingClientRect()
        return e.clientX >= r.left && e.clientX <= r.right && e.clientY >= r.top && e.clientY <= r.bottom
      })
      const at = inside ? null : this.hit(e.clientX, e.clientY)
      this.send({ type: 'menu', anchor: at && this.toEditor(at), x: e.clientX, y: e.clientY })
    })
  }

  /** חץ למעלה ולמטה, Home, End, ודפדוף – לפי השורות של העמוד ולא לפי אלה של העורך */
  move(key, extend) {
    const head = this.spot(this.sel?.head)
    if (!head) return
    this.reveal(head)
    const c = this.caretBox(head.id, head.index)
    if (!c) return
    if (key === 'Home' || key === 'End') {
      this.goal = null
      const ends = c.line ? this.ends(c.line) : [{ id: head.id, index: 0 }, { id: head.id, index: streamOf(this.nodeOf(head.id)).ch.length }]
      return this.go(ends[key === 'Home' ? 0 : 1], extend)
    }
    const base = this.scroll.getBoundingClientRect().left - this.scroll.scrollLeft,
      x = base + (this.goal ??= c.x - base),
      y = (c.top + c.bottom) / 2
    if (key === 'PageUp' || key === 'PageDown') {
      const step = this.scroll.clientHeight * 0.85 * (key === 'PageUp' ? -1 : 1),
        was = this.scroll.scrollTop
      this.scroll.scrollTop += step
      drawNear(this.scroll, this.wrap, this.result())
      const moved = Math.abs(this.scroll.scrollTop - was) > 1
      return this.go(this.hit(x, moved ? y : y + step), extend)
    }
    const down = key === 'ArrowDown'
    // בתא של טבלה השורות מצוירות בידי הדפדפן, ולכן לפי המקום בעמוד
    if (!c.line) return this.go(this.hit(x, down ? c.bottom + (c.bottom - c.top) * 0.6 : c.top - (c.bottom - c.top) * 0.6), extend)
    const [first, last] = this.ends(c.line),
      next = down ? this.line(last.id, last.index, 1) : this.line(first.id, first.index - 1, -1)
    if (!next) return this.go(down ? last : first, extend)
    const r = next.getBoundingClientRect()
    this.go(this.nearest(next, x, (r.top + r.bottom) / 2), extend)
  }

  /** התו הראשון של שורה, והמקום שאחרי האחרון */
  ends(line) {
    let a = null,
      z = null
    const pieces = line.classList.contains('run') ? line.querySelectorAll('.flow-piece') : [line]
    for (const e of pieces) {
      const [host, id] = this.hostOf(e)
      for (const [n, at] of this.align(host, id)) {
        if (!line.contains(n)) continue
        a ||= { id, index: at[0] }
        z = { id, index: at.at(-1) + 1 }
      }
    }
    if (a) {
      // המקום שאחרי הרווח שבסוף השורה הוא כבר תחילת השורה הבאה
      const { ch } = streamOf(this.nodeOf(z.id))
      if (z.index < ch.length) while (z.index > 0 && ch[z.index - 1] === ' ') z.index--
      return [a, z]
    }
    const id = this.hostOf(line)[1]
    return [
      { id, index: 0 },
      { id, index: 0 }
    ]
  }

  /** השורה שבה נמצא התו index; כשהוא מעבר לקצה הפסקה – השורה הקרובה של הפסקה הסמוכה */
  line(id, index, way) {
    const s = streamOf(this.nodeOf(id))
    while (index >= 0 && index < s.ch.length && SPACE.test(s.ch[index])) index += way
    if (index < 0 || index >= s.ch.length) {
      const { all, streams } = this.book.flow,
        at = all.get(id)
      id = at && streams.get(at.stream)[at.index + way]
      if (!id) return null
      index = way > 0 ? 0 : Math.max(0, streamOf(this.nodeOf(id)).ch.length - 1)
    }
    const node = streamOf(this.nodeOf(id))
    this.reveal({ id, pos: node.pos[index] ?? 0 })
    const c = this.find(id, index, way < 0) || this.find(id, index, way > 0)
    if (c) return this.lineOf(c.n) || c.host
    const host = this.hosts(id)[0]
    return host?.querySelector('.ln') || host || null
  }

  // ---------- הקלדה מיידית ----------
  /** העימוד החדש מוצג. changed – מה שהשתנה מאז שהוא התחיל, כמו שהיה אז */
  mounted(changed, follow) {
    this.follow ||= follow
    this.maps = new WeakMap()
    this.shown = new Map()
    this.changed(changed)
    if (this.hits?.length) this.found(this.hits)
  }

  /** שינוי בטקסט נראה מיד בשורה, עוד לפני שהעימוד מתעדכן */
  changed(replaced) {
    for (const [id, old] of replaced) {
      const from = this.shown.get(id) || old,
        now = this.book.byId.get(id)?.node
      if (!now) continue
      this.shown.set(id, from)
      if (this.patch(id, streamOf(from), streamOf(now))) {
        this.shown.delete(id)
        for (const h of this.hosts(id)) this.maps.delete(h)
      }
    }
    this.draw()
  }

  patch(id, old, now) {
    const hosts = this.hosts(id)
    if (!hosts.length) return true
    let a = 0,
      z = 0
    const most = Math.min(old.ch.length, now.ch.length)
    while (a < most && old.ch[a] === now.ch[a]) a++
    while (z < most - a && old.ch[old.ch.length - 1 - z] === now.ch[now.ch.length - 1 - z]) z++
    const gone = old.ch.length - z - a
    let text = now.ch.slice(a, now.ch.length - z).join('')
    if (!gone && !text) return true
    if (gone > 200 || text.length > 200 || /[\ufffc\n]/.test(text + old.ch.slice(a, a + gone).join(''))) return false
    // קודם המקום להוספה, כל עוד המספור מתאים למה שמצויר
    const next = this.find(id, a),
      prev = next?.index === a ? null : this.find(id, a - 1, true)
    if (next?.index !== a && !prev) return false
    if (prev) text = old.ch.slice(prev.index + 1, a).join('') + text
    const cuts = []
    for (const h of hosts)
      for (const [n, at] of this.align(h, id))
        if (n.nodeType === 3) {
          const x = at.findIndex(i => i >= a),
            y = at.findLastIndex(i => i < a + gone)
          if (x >= 0 && y >= x) cuts.push([n, x, y - x + 1])
        }
    const at = prev || next
    let place = at.n,
      off = at.k + (prev ? 1 : 0)
    if (place.nodeType === 1) {
      const t = document.createTextNode('')
      prev ? place.after(t) : place.before(t)
      place = t
      off = 0
    }
    for (const [n, x, count] of cuts) n.deleteData(x, count)
    place.insertData(Math.min(off, place.length), text)
    return true
  }
}

const rects = n => {
  const r = document.createRange()
  r.selectNodeContents(n)
  return [...r.getClientRects()]
}
