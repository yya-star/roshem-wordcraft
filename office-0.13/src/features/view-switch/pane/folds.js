// SPDX-License-Identifier: AGPL-3.0-only
// בתצוגה הרציפה הביאורים סגורים, כמו ברושם: רואים רק ציון, ולחיצה עליו פותחת את הביאור מתחת לפסקה וסוגרת אותו.
// מי שמעדיף אותם פתוחים פותח את כולם, ואז לחיצה סוגרת אחד
export class Folds {
  constructor() {
    this.all = false
    this.other = new Set() // הביאורים שלא כמו כולם
  }
  isOpen(id) {
    return this.all !== this.other.has(id)
  }
  toggle(id) {
    this.other.has(id) ? this.other.delete(id) : this.other.add(id)
    return this.isOpen(id)
  }
  setAll(open) {
    this.all = open
    this.other.clear()
  }
  /** הסמן נכנס לביאור סגור, למשל אחרי חיפוש או בביאור חדש: הוא נפתח, וגם מה שהוא בתוכו
   * @param {{ id: string, unit: number }} at @param {any} book @returns {boolean} משהו נפתח */
  reveal(at, book) {
    if (!at || !book.marks.has(at.id)) return false
    const inner = (book.parts.get(at.id) || []).filter(([unit]) => unit <= at.unit).at(-1)?.[1]
    let some = false
    for (const id of new Set([at.id, inner || at.id])) if (!this.isOpen(id)) some = this.toggle(id)
    return some
  }
}

/** ההגדרות של התצוגה הרציפה: הטקסט כמו במסמך, ולא כמו שנבחר לספר
 * @param {any} values @param {{ line?: number, after?: number }} base הטקסט הרגיל של המסמך */
export function flowValues(values, base) {
  // של "עימוד רגיל", כי התבניות האחרות קובעות מקום וגופן לפי העמוד. מהכותרות נשאר רק המספור
  const heads = Object.fromEntries(Object.entries(values.heads).map(([k, { num, numBefore, numForm, numAfter }]) => [k, { num, numBefore, numForm, numAfter }]))
  return {
    ...values, template: 'regular', cols: 1, header: '', pageNum: '', heads, extra: null, print: false,
    docHeads: true, deco: 'plain', lh: flowLine(base), gap: base?.after ?? 0
  }
}
const NATURAL = 1.15 // הגובה של שורה בריווח בודד ב־Word, ביחס לגודל האות
export const flowLine = base => Math.round(Math.min(3, Math.max(1, (base?.line || 1) * NATURAL)) * 100) / 100
