// SPDX-License-Identifier: AGPL-3.0-only
// רוחב העמודות של טבלה, כמו במסמך. המנוע מוסר את הרוחב כמאפיין של התא (data-colwidth) ולא מציג אותו,
// ולכן לכל ערך יש כאן כלל עיצוב. הערכים הם אלפיות מרוחב הטבלה, והכלל תלוי רק בהם: אותה טבלה תימדד תמיד אותו דבר
const known = new Set()
let sheet = null

/** @param {number[][]} rows לכל תא: האלפיות של העמודות שהוא תופס */
export function columnRules(rows) {
  let more = ''
  for (const w of rows.flat()) {
    if (!w) continue
    const key = w.join(',')
    if (known.has(key)) continue
    known.add(key)
    more += `:is(td, th)[data-colwidth="${key}"] { width: ${w.reduce((a, b) => a + b, 0) / 10}%; }\n`
  }
  if (!more) return
  if (!sheet) {
    sheet = document.head.appendChild(document.createElement('style'))
    // בפריסה קבועה השורה הראשונה לבדה קובעת, ותא ממוזג בה היה משווה את העמודות
    sheet.append(':is(#pages, #sheets, #measure) table:has([data-colwidth]) { table-layout: auto; }\n')
  }
  sheet.append(more)
}
