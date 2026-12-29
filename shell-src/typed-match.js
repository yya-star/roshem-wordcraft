// SPDX-License-Identifier: AGPL-3.0-only
// הערות שהוקלדו ביד: סימן בתוך הטקסט, כמו (א) או [1], ורשימה של אותם סימנים בהמשך. כאן מוצאים מה שייך למה
import { valueOf } from './hebrew.js'

const NUM = `(?:[א-ת]{1,3}["'׳״]?[א-ת]?|\\d{1,4})`
const KIND = t => (/\d/.test(t) ? '1' : 'א')
const OBJECT = /[\u0002\ufffc]/
const FEW = 2

/** הסימנים בראש הפסקאות: [פתיחה, מספר, סגירה] */
const HEAD = new RegExp(`^\\s*([(\\[{]?)(${NUM})([)\\]}.]{1,2})\\s*(?=\\S)`)
/** הצורות שהסימן יכול להופיע בהן בגוף, לפי הסימן שברשימה */
const IN_BODY = [
  ['(', ')'],
  ['[', ']'],
  ['{', '}']
]

/** התאמה לפי הסדר: הרצף הארוך ביותר של אותם מספרים בשני הצדדים. מספור שמתחיל מחדש בכל פרק עובד כמו שהוא
 * @param {number[]} a @param {number[]} b @returns {[number, number][]} */
export function align(a, b) {
  const w = b.length + 1,
    best = new Uint16Array((a.length + 1) * w)
  for (let i = a.length - 1; i >= 0; i--) for (let j = b.length - 1; j >= 0; j--) best[i * w + j] = a[i] === b[j] ? best[(i + 1) * w + j + 1] + 1 : Math.max(best[(i + 1) * w + j], best[i * w + j + 1])
  const out = []
  for (let i = 0, j = 0; i < a.length && j < b.length; )
    if (a[i] === b[j] && best[i * w + j] === best[(i + 1) * w + j + 1] + 1) out.push([i++, j++])
    else if (best[(i + 1) * w + j] >= best[i * w + j + 1]) i++
    else j++
  return out
}

/** @param {any[]} blocks כמו texts(true) של העורך
 * @returns {{ list: any[], marks: any[], pairs: [any, any][], sample: string } | null} list – ההערות שברשימה; marks – הסימנים שבגוף */
export function findTyped(blocks) {
  const body = blocks.filter(b => !b.sys)
  const heads = body.map(b => {
    const m = HEAD.exec(b.text)
    return m && valueOf(m[2]) ? { shape: m[1] + KIND(m[2]) + m[3], value: valueOf(m[2]), from: m[0].length } : null
  })
  let found = null
  for (const shape of new Set(heads.filter(Boolean).map(h => h.shape))) {
    const at = heads.flatMap((h, i) => (h?.shape === shape ? [i] : []))
    if (at.length < FEW) continue
    const kind = shape.includes('1') ? '1' : 'א'
    // כל פסקה נמשכת עד הבאה ברשימה, אם ביניהן אין כותרת ואין יותר משתי פסקאות
    const items = at.map((i, n) => {
      const paras = [body[i]]
      for (let k = i + 1; k < (at[n + 1] ?? 0) && k <= i + 2 && !body[k].level; k++) paras.push(body[k])
      const whole = at[n + 1] === undefined || at[n + 1] === i + paras.length
      return { value: heads[i].value, index: i, from: heads[i].from, paras: whole ? paras : [body[i]] }
    })
    const own = new Set(at)
    const candidates = IN_BODY.map(([open, close]) => {
      const re = new RegExp(`\\${open}(${NUM})\\${close}`, 'g')
      return body.flatMap((b, i) => (own.has(i) ? [] : [...b.text.matchAll(re)].filter(m => KIND(m[1]) === kind && valueOf(m[1])).map(m => ({ b, index: i, from: m.index, to: m.index + m[0].length, value: valueOf(m[1]) }))))
    })
    // מספר עילי בלי סוגריים
    candidates.push(body.flatMap((b, i) => (own.has(i) ? [] : (b.looks || []).flatMap(([from, l], k) => {
      const to = b.looks[k + 1]?.[0] ?? b.text.length,
        t = b.text.slice(from, to).trim()
      return l.v === 'sup' && t && KIND(t) === kind && valueOf(t) ? [{ b, index: i, from, to, value: valueOf(t) }] : []
    }))))
    for (const marks of candidates) {
      if (marks.length < FEW) continue
      const pairs = align(items.map(x => x.value), marks.map(x => x.value))
        .map(([i, j]) => [items[i], marks[j]])
        // הסימן קודם להערה, ובהערה אין הערות או תמונות שהיו אובדות
        .filter(([item, mark]) => mark.index < item.index && !item.paras.some(p => OBJECT.test(p.text)))
      if (pairs.length < FEW || pairs.length < items.length * 0.6 || pairs.length <= (found?.pairs.length || 0)) continue
      found = { list: items, marks, pairs, sample: marks[0].b.text.slice(marks[0].from, marks[0].to) }
    }
  }
  return found
}

/** @param {any[]} blocks @param {NonNullable<ReturnType<typeof findTyped>>} found @param {string} sys @returns {any[]} שינויים לעורך, לפי סדר החיבור */
export function typedEdits(blocks, found, sys) {
  const body = blocks.filter(b => !b.sys),
    order = new Map(body.map((b, i) => [b.id, i])),
    gone = new Set(),
    out = []
  const partsOf = (p, from) =>
    (p.looks || [[0, {}]]).flatMap(([at, l], i) => {
      const a = Math.max(from, at),
        z = p.looks?.[i + 1]?.[0] ?? p.text.length
      return a < z ? [{ t: p.text.slice(a, z).replace(/\r/g, ' '), l: { b: l.b, i: l.i, u: l.u } }] : []
    })
  for (const [item, mark] of found.pairs) {
    // הרווח שלפני הסימן היה בשביל הסוגריים
    const from = mark.b.text[mark.from - 1] === ' ' && /[\s.,:;]|^$/.test(mark.b.text[mark.to] || '') ? mark.from - 1 : mark.from
    out.push({ at: mark.index, id: mark.b.id, from, to: mark.to, note: sys, parts: item.paras.flatMap((p, i) => [...(i ? [{ t: ' ' }] : []), ...partsOf(p, i ? 0 : item.from)]) })
    for (const p of item.paras) gone.add(p.id)
  }
  // הפסקאות של הרשימה יורדות, כל רצף בפעולה אחת, מסוף הפסקה שלפניו
  for (let i = 0; i < body.length; i++) {
    if (!gone.has(body[i].id)) continue
    let z = i
    while (z + 1 < body.length && gone.has(body[z + 1].id)) z++
    const before = body[i - 1]
    if (before && before.box === body[z].box) out.push({ at: i - 0.5, id: before.id, from: before.text.length, last: body[z].id, to: body[z].text.length, text: '' })
    i = z
  }
  return out.sort((a, b) => a.at - b.at || a.from - b.from).map(({ at, ...e }) => e)
}
