// SPDX-License-Identifier: AGPL-3.0-only
// גרירת ציון של הערה למקום אחר בטקסט. לחיצה בלי גרירה נשארת מה שהייתה: מעבר להערה, או פתיחה שלה בתצוגה הרציפה
const FAR = 5 // פיקסלים: פחות מזה הוא לחיצה

export class MarkDrag {
  /** @param {HTMLElement} scroll @param {any} cursor @param {(m: any) => void} send */
  constructor(scroll, cursor, send) {
    this.guide = document.createElement('div')
    this.guide.id = 'mark-guide'
    this.guide.hidden = true
    scroll.append(this.guide)
    scroll.addEventListener('pointerdown', e => {
      const mark = e.button === 0 && e.target.closest?.('#pages .nmark[data-nid], #pages .wo-box'),
        id = mark && (mark.dataset.nid || mark.dataset.wordObject)
      if (!id) return
      e.preventDefault()
      e.stopImmediatePropagation()
      let to = null,
        moved = false
      const move = m => {
        moved ||= Math.hypot(m.clientX - e.clientX, m.clientY - e.clientY) > FAR
        // הערה שבתוך הערה היא קטע מהטקסט שלה, ואין לה ציון שזז
        if (!moved || id.includes('~')) return
        document.body.classList.add('moving-mark')
        const at = cursor.hit(m.clientX, m.clientY),
          box = at && cursor.caretBox(at.id, at.index)
        to = box ? cursor.toEditor(at) : null
        this.guide.hidden = !box
        if (!box) return
        const v = scroll.getBoundingClientRect()
        Object.assign(this.guide.style, { left: box.x - v.left - scroll.clientLeft + scroll.scrollLeft + 'px', top: box.top - v.top + scroll.scrollTop + 'px', height: box.bottom - box.top + 'px' })
      }
      const end = u => {
        removeEventListener('pointermove', move, true)
        removeEventListener('pointerup', end, true)
        removeEventListener('pointercancel', end, true)
        this.guide.hidden = true
        document.body.classList.remove('moving-mark')
        if (u.type !== 'pointerup') return
        if (!moved) cursor.press(mark)
        else if (to) send({ type: 'move-mark', note: id, to })
      }
      addEventListener('pointermove', move, true)
      addEventListener('pointerup', end, true)
      addEventListener('pointercancel', end, true)
    }, true)
  }
}
