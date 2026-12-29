// SPDX-License-Identifier: AGPL-3.0-only
// התבניות ששמר המשתמש. הן קבצים בתיקייה שמשותפת לתוכנות של רושם, והחלון של התוכנה הוא שקורא וכותב אותם
import { checkRecord, recordsIn, STYLE_KEYS } from './record.js'

const newId = () => Math.random().toString(36).slice(2, 10).padEnd(8, '0')

export class Library {
  /** @param {(message: any) => void} send */
  constructor(send) {
    this.send = send
    this.records = []
  }

  /** @param {string[]} files הטקסט של כל קובץ. קובץ פגום לא מפיל את האחרים */
  load(files) {
    this.records = files
      .flatMap(text => {
        try {
          return [checkRecord(JSON.parse(text))]
        } catch {
          return []
        }
      })
      .sort((a, b) => a.name.localeCompare(b.name, 'he'))
  }

  byId(id) {
    return this.records.find(r => r.id === id)
  }
  byName(name) {
    return this.records.find(r => r.name === name)
  }

  /** @param {any} rec @returns {any} התבנית כמו שנשמרה */
  save(rec) {
    const known = this.byId(rec.id)
    // מה שתוכנה אחרת שמרה בקובץ נשאר בו: המפתח שלה ב־app, ושדות של style שלא מוכרים כאן
    const later = Object.fromEntries(Object.entries(known?.style || {}).filter(([k]) => !STYLE_KEYS.includes(k)))
    const out = checkRecord({
      ...known,
      ...rec,
      ...((known?.app || rec.app) && { app: { ...known?.app, ...rec.app } }),
      ...((known?.style || rec.style) && { style: { ...later, ...rec.style } })
    })
    this.records = [...this.records.filter(r => r.id !== out.id), out].sort((a, b) => a.name.localeCompare(b.name, 'he'))
    this.send({ type: 'template-save', id: out.id, name: out.name, text: JSON.stringify(out, null, 1) })
    return out
  }
  remove(id) {
    this.records = this.records.filter(r => r.id !== id)
    this.send({ type: 'template-drop', id })
  }

  freeName(base) {
    let name = base
    for (let i = 2; this.byName(name); i++) name = `${base} (${i})`
    return name
  }

  /** תבניות מקובץ שהמשתמש בחר. @returns {any[]} */
  add(file) {
    return recordsIn(file).map(r => ({ ...r, id: r.id && !this.byId(r.id) ? r.id : newId(), name: this.freeName(r.name.trim().slice(0, 60)) }))
  }
}
export { newId }
