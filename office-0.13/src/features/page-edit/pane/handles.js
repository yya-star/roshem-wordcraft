// SPDX-License-Identifier: AGPL-3.0-only
// בעמוד המעומד: לחיצה על תמונה מציגה ידיות לשינוי הגודל, וקו בין שתי עמודות של טבלה נגרר. השינוי עצמו נעשה בעורך
const NEAR = 4 // פיקסלים מהקו של העמודה

export class Handles {
  /** @param {HTMLElement} scroll @param {any} cursor @param {(m: any) => void} send */
  constructor(scroll, cursor, send) {
    Object.assign(this, { scroll, cursor, send })
    this.at = null // המקום בעורך של התמונה המסומנת
    this.frame = document.createElement('div')
    this.frame.id = 'handles'
    this.frame.hidden = true
    this.frame.innerHTML = '<i data-x="-1" data-y="-1"></i><i data-x="1" data-y="-1"></i><i data-x="-1" data-y="1"></i><i data-x="1" data-y="1"></i><output></output>'
    this.guide = document.createElement('div')
    this.guide.id = 'column-guide'
    this.guide.hidden = true
    scroll.append(this.frame, this.guide)
    this.listen()
  }

  /** @returns {{ id: string, unit: number } | null} */
  placeOf(img) {
    const [host, id] = this.cursor.hostOf(img)
    if (host) {
      const box = img.closest('.word-object') || img,
        found = this.cursor.align(host, id).find(([n]) => n === box)
      if (found) return this.cursor.toEditor({ id, index: found[1][0] })
    }
    const own = img.closest('[data-bid]')?.dataset.bid
    return own ? this.cursor.book.toEditor({ id: own, pos: 0 }) : null
  }
  images() {
    return [...this.scroll.querySelectorAll('#pages img')]
  }
  put(e, r) {
    const v = this.scroll.getBoundingClientRect()
    Object.assign(e.style, { left: r.left - v.left - this.scroll.clientLeft + this.scroll.scrollLeft + 'px', top: r.top - v.top + this.scroll.scrollTop + 'px', width: r.width + 'px', height: r.height + 'px' })
  }
  select(img) {
    this.at = img && this.placeOf(img)
    this.frame.hidden = !this.at
    if (this.at) this.put(this.frame, img.getBoundingClientRect())
  }
  /** העמודים צוירו מחדש: המסגרת חוזרת אל אותה תמונה */
  mounted() {
    if (!this.at) return
    const { id, unit } = this.at,
      img = this.images().find(i => {
        const p = this.placeOf(i)
        return p && p.id === id && p.unit === unit
      })
    this.select(img)
  }

  listen() {
    const { scroll } = this
    scroll.addEventListener('pointerdown', e => {
      if (e.button !== 0) return
      if (e.target.closest('#handles i')) return this.dragImage(e)
      const line = this.lineAt(e)
      if (line) return this.dragLine(e, line)
      const img = e.target.closest('#pages') && (e.target.closest('img') || e.target.querySelector?.(':scope > img'))
      this.select(img || null)
    }, true)
    scroll.addEventListener('click', e => {
      // הלחיצה נתפסה בשביל הסימון בעכבר, ולכן היעד שלה הוא כל האזור
      const part = e.detail === 2 && document.elementFromPoint(e.clientX, e.clientY)?.closest('#pages :is(.phead, .pnum)')
      if (!part) return
      e.stopImmediatePropagation()
      this.send({ type: 'header', top: part.classList.contains('phead') })
    }, true)
    scroll.addEventListener('pointermove', e => {
      if (!e.buttons) scroll.classList.toggle('on-line', !!this.lineAt(e))
    })
  }
  drag(e, move, done) {
    e.preventDefault()
    e.stopImmediatePropagation()
    const end = u => {
      removeEventListener('pointermove', move, true)
      removeEventListener('pointerup', end, true)
      removeEventListener('pointercancel', end, true)
      done(u.type === 'pointerup' ? u : null)
    }
    addEventListener('pointermove', move, true)
    addEventListener('pointerup', end, true)
    addEventListener('pointercancel', end, true)
  }

  dragImage(e) {
    const { x: side } = e.target.dataset,
      was = this.frame.getBoundingClientRect(),
      label = this.frame.querySelector('output'),
      // הקצה שמול הידית לא זז
      fixed = +side > 0 ? was.left : was.right,
      scale = m => Math.max(12, Math.abs(m.clientX - fixed)) / was.width
    const move = m => {
      const k = scale(m),
        w = was.width * k
      this.put(this.frame, { left: +side > 0 ? fixed : fixed - w, top: was.top, width: w, height: was.height * k })
      label.textContent = Math.round(k * 100) + '%'
    }
    this.drag(e, move, u => {
      label.textContent = ''
      if (!u || Math.abs(scale(u) - 1) < 0.01) return this.put(this.frame, was)
      this.send({ type: 'resize-image', at: this.at, by: scale(u) })
    })
  }

  /** הקו שבין שני תאים, מתחת לסמן העכבר */
  lineAt(e) {
    const cell = e.target.closest?.('#pages td, #pages th'),
      row = cell?.parentElement
    if (!row) return null
    const rtl = getComputedStyle(cell.closest('table')).direction === 'rtl',
      r = cell.getBoundingClientRect(),
      left = Math.abs(e.clientX - r.left) <= NEAR,
      right = Math.abs(e.clientX - r.right) <= NEAR
    if (!left && !right) return null
    // התא שהקו בסופו; הקו החיצוני של הטבלה לא נגרר
    const own = left === rtl ? cell : cell.previousElementSibling
    return own?.nextElementSibling ? { cell: own, rtl } : null
  }
  dragLine(e, { cell, rtl }) {
    const table = cell.closest('table').getBoundingClientRect(),
      id = cell.querySelector('[data-bid]')?.dataset.bid,
      at = id && this.cursor.book.toEditor({ id, pos: 0 })
    if (!at) return
    const show = x => this.put(this.guide, { left: x, top: table.top, width: 0, height: table.height })
    this.guide.hidden = false
    show(e.clientX)
    this.drag(e, m => show(m.clientX), u => {
      this.guide.hidden = true
      const by = u ? ((u.clientX - e.clientX) * (rtl ? -1 : 1)) / table.width : 0
      if (Math.abs(by) > 0.004) this.send({ type: 'resize-columns', at, by })
    })
  }
}
