// SPDX-License-Identifier: AGPL-3.0-only
const OBJECT = /[\u0002\ufffc]/

/** רק מה שהשתנה באמצע, כדי שהעיצוב של שאר ההערה יישאר
 * @param {string} was @param {string} now @returns {{ from: number, to: number, text: string } | null | 'object'} object – נמחקה תמונה */
export function difference(was, now) {
  if (was === now) return null
  let from = 0
  while (from < was.length && from < now.length && was[from] === now[from]) from++
  let end = 0
  while (end < was.length - from && end < now.length - from && was[was.length - 1 - end] === now[now.length - 1 - end]) end++
  const gone = was.slice(from, was.length - end)
  return OBJECT.test(gone) ? 'object' : { from, to: was.length - end, text: now.slice(from, now.length - end) }
}

/** ההערות לפי הסדר, עם המספר במערכת ועם המילים שלפני הציון ואחריו @param {any[]} blocks */
export function rowsOf(blocks) {
  const text = new Map(blocks.filter(b => b.sys).map(b => [b.id, b])),
    counts = {},
    out = []
  let chapter = ''
  for (const b of blocks) {
    if (b.sys) continue
    if (b.level && b.level <= 2) chapter = b.text.replace(/[\u0002\ufffc]/g, '').trim()
    for (const [unit, id] of b.notes) {
      const n = text.get(id)
      if (!n) continue
      counts[n.sys] = (counts[n.sys] || 0) + 1
      const clean = t => t.replace(/[\u0002\ufffc]/g, '').replace(/[\r\n\f\v\t]+/g, ' ')
      out.push({ id, block: b.id, sys: n.sys, n: counts[n.sys], text: n.text, chapter, before: clean(b.text.slice(0, unit)).slice(-60), after: clean(b.text.slice(unit + 1)).slice(0, 25) })
    }
  }
  return out
}
