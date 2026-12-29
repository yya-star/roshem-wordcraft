// SPDX-License-Identifier: AGPL-3.0-only
// מפתח מקורות בסוף העימוד, לפי סדר הספרים. מספרי העמודים ידועים רק אחרי שהחיבור עומד, ולכן הוא נבנה פעמיים:
// המפתח מתחיל בעמוד משלו אחרי הכול, והוספת המספרים אליו לא מזיזה את העמודים שלפניו
import { schema } from 'roshem/doc/schema.js'
import { collect, sourcesIn } from '../../../shared/sources.js'
import { valueOf } from '../../../shared/hebrew.js'

const N = schema.nodes,
  M = schema.marks
const known = new WeakMap()

/** הטקסט של כל פסקה והערה, עם המזהה שלפיו נמצא העמוד שלה */
function textsOf(node) {
  let out = known.get(node)
  if (out) return out
  out = []
  const read = (n, id) => {
    let text = ''
    n.forEach(k => {
      if (k.isText) text += k.text
      else if (k.type === N.note) read(k, k.attrs.id)
      else if (k.isTextblock) read(k, k.attrs.id || id)
      else if (k.childCount) read(k, id)
      else text += ' '
    })
    if (text) out.push({ id, text, found: sourcesIn(text) })
  }
  read(node, node.attrs.id)
  known.set(node, out)
  return out
}

export class SourceIndex {
  constructor() {
    this.pages = new Map() // מזהה של פסקה או הערה ← מספר העמוד, כמו שהוא מודפס
    this.ids = new Set()
    this.made = new Map()
  }

  /** @param {any[]} list הפסקאות של החיבור @returns {any[]} הפסקאות של המפתח, או ריק כשאין מקורות */
  nodes(list) {
    const blocks = list.flatMap(textsOf).filter(b => b.found.length)
    const books = collect(blocks, valueOf, b => b.found)
    this.ids = new Set(blocks.map(b => b.id))
    if (!books.length) return []
    const old = this.made
    this.made = new Map()
    // אותו תוכן – אותו צומת, כדי שהמנוע לא ימדוד שוב
    const para = (id, key, attrs, kids) => {
      const node = old.get(id)?.key === key ? old.get(id).node : N.paragraph.create({ id: 'sources/' + id, style: 'body', numbered: false, lastCenter: false, ...attrs }, kids())
      this.made.set(id, { key, node })
      return node
    }
    const bold = t => schema.text(t, [M.bold.create()])
    let kind = ''
    return [
      para('title', '', { align: 'center', size: 16, spaceAfter: 2 }, () => [bold('מפתח מקורות')]),
      para('how', '', { align: 'center', size: 9, spaceAfter: 6 }, () => [schema.text('המספרים שבסוגריים הם מספרי העמודים')]),
      ...books.flatMap((b, i) => {
        const head = b.kind !== kind ? [para('k' + i, b.kind, { align: 'center', spaceBefore: 8, spaceAfter: 3, keepNext: true }, () => [bold((kind = b.kind))])] : []
        kind = b.kind
        const line = b.places.map(p => `${p.place} (${[...new Set(p.at.map(a => this.pages.get(a.id) || '…'))].join(', ')})`).join(' · ')
        return [...head, para('b' + i, b.name + line, { spaceAfter: 2 }, () => [bold(b.name + ': '), schema.text(line)])]
      })
    ]
  }

  /** @param {(id: string) => string} labelOf המספר של העמוד שהמזהה בו @returns {boolean} משהו השתנה, וצריך לבנות שוב */
  number(labelOf) {
    let some = false
    const now = new Map()
    for (const id of this.ids) {
      const label = labelOf(id)
      now.set(id, label)
      some ||= this.pages.get(id) !== label
    }
    this.pages = now
    return some
  }
}
