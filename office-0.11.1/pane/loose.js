// SPDX-License-Identifier: AGPL-3.0-only
// סימון על המסך של שורות מיושרות שהרווחים בהן רחבים מדי: ככל שהצבע חזק יותר, השורה מרווחת יותר
import { lineStats, looseLevel } from './roshem/layout/justify.js'

export const clearLoose = wrap => wrap.querySelectorAll('.loose').forEach(e => e.remove())

/** @param {HTMLElement} wrap העמודים המצוירים @returns {number} כמה שורות סומנו */
export function markLoose(wrap) {
  clearLoose(wrap)
  let found = 0
  for (const page of wrap.querySelectorAll('.page')) {
    const box = page.getBoundingClientRect(),
      zoom = box.width / page.offsetWidth || 1,
      marks = []
    for (const line of page.querySelectorAll('.ln')) {
      if (line.style.textAlignLast !== 'justify' || line.querySelector('.ln') || line.closest('table, .titlepage')) continue
      for (const l of lineStats(line, zoom)) {
        const level = looseLevel(l.ratio)
        if (!level) continue
        const e = document.createElement('div')
        e.className = 'loose loose-' + level
        e.style.cssText = `left:${(l.left - box.left) / zoom}px;top:${(l.top - box.top) / zoom}px;width:${(l.right - l.left) / zoom}px;height:${(l.bottom - l.top) / zoom}px`
        marks.push(e)
      }
    }
    page.append(...marks)
    found += marks.length
  }
  return found
}
