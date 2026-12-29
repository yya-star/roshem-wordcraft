// SPDX-License-Identifier: AGPL-3.0-only
// הפרדת הערות השוליים של מסמך Word רגיל למערכות, לפי מה שרואים בהן
import { builder, select } from './dom.js'

const MOST = 6, // יותר קבוצות מזה הן כבר לא מערכות
  LEAST = 2 // הערה בודדת במראה אחר היא בדרך כלל טעות

/** "(ב)" ו"(יא)" הם אותו סימן, וגם "*" ו"**" */
const shape = t => t.replace(/[א-ת]+/g, 'א').replace(/\d+/g, '1').replace(/[a-z]+/gi, 'a').replace(/([*†‡])\1+/g, '$1').replace(/[׳״'"]/g, '')
const lead = t => /^([([{<]?(?:[א-ת]{1,3}[׳״'"]?[א-ת]?|\d{1,4}|[*†‡]{1,4})[)\]}>.])/.exec(t)?.[1] || /^[*†‡]{1,4}/.exec(t)?.[0] || ''

const SIGNS = [
  ['style', 'הסגנון של ההערה', n => n.style],
  ['mark', 'הציון', n => shape(n.mark)],
  ['lead', 'תחילת ההערה', n => shape(lead(n.text))],
  ['markColor', 'צבע הציון', n => n.markColor],
  ['color', 'צבע ההערה', n => n.color],
  ['font', 'גופן ההערה', n => n.font],
  ['size', 'גודל האותיות', n => String(n.size || '')]
]
/** הסימנים שמבדילים בין מערכות. הראשון הוא הטוב ביותר
 * @param {any[]} notes מה ש־noteSigns מחזיר @returns {{ key: string, name: string, groups: { value: string, notes: any[] }[] }[]} */
export function signsOf(notes) {
  const free = notes.filter(n => !n.style.startsWith('רושם – ')),
    found = []
  for (const [key, name, of] of SIGNS) {
    const by = new Map()
    for (const n of free) by.set(of(n), [...(by.get(of(n)) || []), n])
    const groups = [...by].map(([value, notes]) => ({ value, notes })).sort((a, b) => b.notes.length - a.notes.length)
    if (groups.length < 2 || groups.length > MOST || groups.some(g => g.notes.length < LEAST)) continue
    // שני סימנים שמחלקים אותו דבר הם אחד
    const same = found.some(f => f.groups.length === groups.length && f.groups.every(g => groups.some(h => h.notes.length === g.notes.length && h.notes.every(n => g.notes.includes(n)))))
    if (!same) found.push({ key, name, groups })
  }
  return found
}

const LETTERS = 'אבגדהו'
const COLORS = ['#1f6f5c', '#8a4b12', '#2b4a9f', '#8a2454', '#5d6b1c', '#6a3d9a']

/** מה שהחלון מציע: הקבוצה הגדולה נשארת בהערות השוליים, וכל קבוצה אחרת – מערכת חדשה בצבע משלה
 * @param {{ groups: { notes: any[] }[] }} sign @param {any[]} systems @returns {{ to: string, name: string, color: string, notes: string[] }[]} */
export const planOf = (sign, systems) =>
  sign.groups.map((g, i) => ({ to: i ? 'new' : systems.find(s => s.main).id, name: i ? 'מערכת ' + LETTERS[i] + '׳' : '', color: COLORS[(i - 1 + COLORS.length) % COLORS.length], notes: g.notes.map(n => n.id) }))

/** @param {{ editor: any, systems: () => any[], label: (s: any) => string, toast: (t: string) => void, back: () => void }} on */
export function createSplit(on) {
  const el = builder(document)
  function open() {
    const signs = signsOf(on.editor.noteSigns())
    if (!signs.length) return on.toast('לא נמצא בהערות סימן שמבדיל בין מערכות. אפשר להעביר הערה למערכת אחרת בלשונית רושם, ב"העברת ההערה אל"')
    const list = el('div', { class: 'split' }),
      systems = on.systems()
    let sign = signs[0],
      plan = []
    const paint = () => {
      plan = planOf(sign, systems)
      list.replaceChildren(...sign.groups.map((g, i) => {
        const p = plan[i]
        const name = el('input', { value: p.name, maxLength: 40, 'aria-label': 'שם המערכת', hidden: !i, oninput: e => (p.name = e.target.value) }),
          to = select(el, [...systems.map(s => [s.id, on.label(s)]), ['new', 'מערכת חדשה']], p.to, v => {
            p.to = v
            name.hidden = v !== 'new'
            if (v === 'new' && !p.name) name.value = p.name = 'מערכת ' + LETTERS[i] + '׳'
          }, { 'aria-label': 'לאן' }),
          first = g.notes[0]
        return el('div', { class: 'split-row' }, el('b', {}, g.notes.length === 1 ? 'הערה אחת' : `${g.notes.length} הערות`), el('q', {}, [first.mark, first.text.slice(0, 40)].filter(Boolean).join(' ')), to, name)
      }))
    }
    const by = select(el, signs.map((s, i) => [i, `${s.name} – ${s.groups.length} קבוצות`]), 0, v => {
      sign = signs[+v]
      paint()
    })
    const go = el('button', { type: 'button', value: 'ok', onclick: () => {
      const jobs = plan.map(p => ({ ...p, name: p.name.trim() }))
      if (jobs.some(p => p.to === 'new' && !p.name)) return on.toast('חסר שם למערכת')
      const n = on.editor.splitNotes(jobs)
      dialog.close()
      on.toast(n ? `${n} הערות עברו למערכת שלהן. Ctrl+Z מבטל הכול` : 'אין מה לשנות')
    } }, 'הפרדה')
    const dialog = el('dialog', { class: 'tool' }, el('h2', {}, 'הפרדת ההערות למערכות'), el('label', {}, 'לפי', by), list, el('div', { class: 'ends' }, go, el('button', { type: 'button', onclick: () => dialog.close() }, 'סגירה')))
    dialog.addEventListener('close', () => {
      dialog.remove()
      on.back()
    })
    paint()
    document.body.append(dialog)
    dialog.showModal()
  }
  /** מסמך שנפתח עכשיו: כל ההערות במערכת אחת, אבל סימן ברור אומר שהן יותר */
  const hint = () => {
    if (on.systems().length > 1) return ''
    const sign = signsOf(on.editor.noteSigns()).find(s => ['style', 'mark', 'lead', 'markColor'].includes(s.key))
    return sign ? `נראה שיש כאן ${sign.groups.length} מערכות של הערות (לפי ${sign.name}). להפרדה: כלי טקסט › הפרדת ההערות למערכות` : ''
  }
  return { open, hint }
}
