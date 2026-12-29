// SPDX-License-Identifier: AGPL-3.0-only
// התצוגה הרציפה: רצועה אחת בלי עמודים, וכל הערה היא פסקה קטנה מתחת לפסקה שהיא מסומנת בה.
// המנוע יודע לשים הערות רק באזור משלהן, ולכן כאן ההערה כבר אינה הערה: בגוף נשאר ציון, והטקסט שלה הוא פסקה רגילה
import { Fragment } from 'prosemirror-model'
import { schema } from './roshem/doc/schema.js'
import { formatNumber } from './roshem/util.js'

const N = schema.nodes,
  M = schema.marks
const EMPTY = '\u200b' // כותרת צד היא בלי מספר

/** הציון שבמקום ההערה. המספר נקבע ב־number, אחרי שיודעים את כל הסדר */
export const markFor = id => N.word_object.create({ key: id, label: EMPTY })

/** המספר של כל הערה, לפי המערכת שלה, ומתי הוא מתחיל מחדש
 * @param {{ level: number, notes: any[] }[]} blocks @param {Record<string, any>} looks @returns {Map<string, string>} */
export function number(blocks, looks) {
  const counts = {},
    labels = new Map()
  for (const { level, notes } of blocks) {
    if (level) for (const sys in looks) if (looks[sys].reset?.startsWith('h') && level <= +looks[sys].reset.slice(1)) counts[sys] = 0
    for (const { id, sys } of notes) {
      const n = (counts[sys] = (counts[sys] || 0) + 1)
      labels.set(id, formatNumber(looks[sys]?.mark || 'num', n) || EMPTY)
    }
  }
  return labels
}

const marked = new WeakMap()
/** אותו צומת, עם המספרים. כשהם לא השתנו חוזר אותו אובייקט, כדי שלא יימדד שוב */
export function withLabels(node, labels, looks) {
  const used = []
  node.descendants(n => {
    if (n.type === N.word_object && labels.has(n.attrs.key)) used.push(labels.get(n.attrs.key))
    return true
  })
  if (!used.length) return node
  const key = used.join('|') + JSON.stringify(looks),
    known = marked.get(node)
  if (known?.key === key) return known.out
  const walk = parent => {
    const kids = []
    parent.forEach(n => {
      if (n.type === N.word_object && labels.has(n.attrs.key)) {
        const look = looks[labels.system.get(n.attrs.key)] || {}
        kids.push(n.type.create({ ...n.attrs, label: labels.get(n.attrs.key) }, null, [...(look.raise ? [M.sup.create()] : []), M.color.create({ color: look.color || '#555555' })]))
      } else kids.push(n.childCount ? n.copy(walk(n)) : n)
    })
    return Fragment.from(kids)
  }
  const out = node.copy(walk(node))
  marked.set(node, { key, out })
  return out
}

const paras = new WeakMap()
/** ההערה כפסקה: מוזחת, בגופן ובגודל שלה, והמספר לפניה. @returns {{ node: any, map: any }} */
export function noteParagraph(note, label, look) {
  const key = label + JSON.stringify(look),
    known = paras.get(note)
  if (known?.key === key) return known.out
  const head = label === EMPTY ? [] : [schema.text(label + '\u00a0', [M.bold.create(), M.color.create({ color: look.color || '#555555' })])],
    shift = head[0]?.nodeSize || 0,
    node = N.paragraph.create({ id: note.id, style: 'body', font: look.font || null, size: look.size || null, indent: 2, spaceBefore: 0, spaceAfter: 1, lineHeight: 1.3, numbered: false, lastCenter: false }, [...head, ...note.kids]),
    segs = note.map.segs.map(([unit, pos, units, size]) => [unit, pos + shift, units, size])
  if (shift) segs.unshift([note.map.segs[0]?.[0] || 0, 0, 0, shift])
  const out = { node, map: { ...note.map, segs } }
  paras.set(note, { key, out })
  return out
}
