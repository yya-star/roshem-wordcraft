// SPDX-License-Identifier: AGPL-3.0-only
// נתוני החיבור: כמה מילים, אותיות והערות, לפי מערכת ולפי פרק; ורשימת מראי המקומות שכתובים בו
import { builder } from './dom.js'
import { valueOf } from './hebrew.js'
import { collect } from './sources.js'

const plain = t => t.replace(/[\u0002\ufffc\r\n\f\v\t]/g, ' ')
// כמו ב־Word: מה שבין רווחים, אם יש בו אות או ספרה
const words = t => (plain(t).match(/\S*[\p{L}\p{N}]\S*/gu) || []).length
const letters = t => (t.match(/\p{L}/gu) || []).length

/** @param {any[]} blocks @returns {{ all: any, systems: Map<string, any>, chapters: any[] }} */
export function countAll(blocks) {
  const zero = () => ({ words: 0, letters: 0, notes: 0 }),
    all = zero(),
    systems = new Map(),
    chapters = []
  const add = (to, t) => {
    to.words += words(t)
    to.letters += letters(t)
  }
  for (const b of blocks) {
    if (b.sys) {
      if (!systems.has(b.sys)) systems.set(b.sys, zero())
      const s = systems.get(b.sys)
      s.notes++
      add(s, b.text)
      if (chapters.length) chapters.at(-1).notes++
      continue
    }
    if (b.level === 1) chapters.push({ id: b.id, name: plain(b.text).trim(), ...zero() })
    add(all, b.text)
    if (chapters.length) add(chapters.at(-1), b.text)
  }
  return { all, systems, chapters }
}

/** @param {any} frame @param {{ texts: () => any[], systems: () => any[], label: (s: any) => string, go: (a: any, b?: any) => void, toast: (t: string) => void }} on */
export function createData(frame, on) {
  const el = builder(frame.document),
    n = x => x.toLocaleString('he-IL'),
    list = el('div', { class: 'rf-list' })
  let tab = 'data',
    copied = '',
    timer = 0,
    open = false
  const tabs = [['data', 'נתונים'], ['sources', 'מראי מקומות']].map(([id, name]) => el('button', { type: 'button', class: 'rf-tab', role: 'tab', id: 'roshem-data-' + id, onclick: () => {
    tab = id
    paint()
  } }, name))
  const copy = el('button', { type: 'button', class: 'rf-btn', onclick: async () => {
    await frame.navigator.clipboard.writeText(copied)
    on.toast('הרשימה הועתקה')
  } }, 'העתקה')

  function data() {
    const { all, systems, chapters } = countAll(on.texts()),
      known = on.systems(),
      name = id => (id === 'end' ? 'הערות סיום' : on.label(known.find(s => s.id === id) || { name: '' })),
      notes = [...systems.values()],
      sum = k => all[k] + notes.reduce((a, s) => a + s[k], 0)
    const table = (head, rows) => el('table', { class: 'data-table' }, el('tr', {}, head.map(h => el('th', {}, h))), rows)
    const row = (...cells) => el('tr', {}, cells.map(c => el('td', {}, typeof c === 'number' ? n(c) : c)))
    copied = [['', 'מילים', 'אותיות', 'הערות'], ['טקסט', all.words, all.letters, ''], ...[...systems].map(([id, s]) => [name(id), s.words, s.letters, s.notes]), ['הכול', sum('words'), sum('letters'), sum('notes')], ...chapters.map(c => [c.name, c.words, c.letters, c.notes])].map(r => r.join('\t')).join('\n')
    return [
      table(['', 'מילים', 'אותיות', 'הערות'], [row('טקסט', all.words, all.letters, ''), ...[...systems].map(([id, s]) => row(name(id), s.words, s.letters, s.notes)), el('tr', { class: 'sum' }, ['הכול', n(sum('words')), n(sum('letters')), n(sum('notes'))].map(c => el('td', {}, c)))]),
      ...(chapters.length > 1 ? [el('div', { class: 'rf-section' }, 'לפי פרקים'), table(['', 'מילים', 'הערות'], chapters.map(c => row(el('button', { type: 'button', class: 'data-link', onclick: () => on.go({ id: c.id, unit: 0 }) }, c.name || 'בלי שם'), c.words, c.notes)))] : [])
    ]
  }
  function sources() {
    const books = collect(on.texts(), valueOf)
    copied = books.map(b => b.name + '\n' + b.places.map(p => '\t' + p.place + (p.at.length > 1 ? ` (${p.at.length})` : '')).join('\n')).join('\n')
    if (!books.length) return [el('p', { class: 'help-none' }, 'לא נמצאו מראי מקומות. נאספים רק כאלה שכתובים במפורש, למשל "בראשית א, ב", "ברכות ב ע״א" או "או״ח סימן א"')]
    let kind = ''
    return books.flatMap(b => [
      ...(b.kind !== kind ? [el('div', { class: 'rf-section' }, (kind = b.kind))] : []),
      el('div', { class: 'data-book' }, el('b', {}, b.name), b.places.map(p => {
        let next = 0 // לחיצה נוספת מביאה למופע הבא
        return el('button', { type: 'button', class: 'data-place', title: p.at.length > 1 ? `${p.at.length} מופעים. כל לחיצה מביאה לבא` : 'למקום בחיבור', onclick: () => {
          const at = p.at[next++ % p.at.length]
          on.go({ id: at.id, unit: at.from }, { id: at.id, unit: at.to })
        } }, p.place, p.at.length > 1 && el('small', {}, ` ×${p.at.length}`))
      }))
    ])
  }
  const paint = () => {
    if (!open) return
    tabs.forEach(t => t.setAttribute('aria-selected', String(t.id.endsWith(tab))))
    list.replaceChildren(...(tab === 'data' ? data() : sources()))
  }
  const style = el('style', {}, `
    .data-table { width: 100%; border-collapse: collapse; margin: 6px 0 12px; }
    .data-table th { font-weight: 600; color: #555; text-align: right; font-size: 12px; }
    .data-table :is(td, th) { padding: 5px 6px; border-bottom: 1px solid #eef0f2; }
    .data-table .sum td { font-weight: 600; border-top: 1px solid #c8ccd2; }
    .data-link { font: inherit; border: 0; background: none; padding: 0; color: #2b4a6f; cursor: pointer; text-align: right; }
    .data-link:hover { text-decoration: underline; }
    .data-book { padding: 7px 6px; border-bottom: 1px solid #eef0f2; line-height: 2; }
    .data-book b { display: block; line-height: 1.4; }
    .data-place { font: inherit; border: 1px solid #dfe2e6; border-radius: 4px; background: #fff; padding: 1px 7px; margin-inline-end: 4px; cursor: pointer; }
    .data-place:hover { border-color: #2b4a6f; background: #f0f4f9; }
    .data-place small { color: #777; }`)
  const box = el('div', { class: 'roshem-panel', dir: 'rtl' }, style, el('div', { class: 'rf-head' }, el('div', { role: 'tablist' }, tabs), copy), list)
  return {
    box,
    show() {
      open = true
      paint()
    },
    hide: () => (open = false),
    // הספירה עוברת על כל החיבור, ולכן רק בהפסקה בכתיבה
    changed() {
      clearTimeout(timer)
      if (open) timer = setTimeout(paint, 900)
    }
  }
}
