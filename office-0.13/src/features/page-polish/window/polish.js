// SPDX-License-Identifier: AGPL-3.0-only
// חלונית הליטוש: התאמות של פסקה אחת לעימוד. הן נשמרות במסמך, ולא משנות את דפי הכתיבה ואת Word
import { builder, select } from '../../../shared/dom.js'

const NAMES = { b: 'עמוד חדש', k: 'לא מתחלקת', w: 'צמודה לבאה', n: 'שורות לעמוד הבא', t: 'ריווח אותיות', d: 'אות פתיחה', g: 'גביע', x: 'סוף במרכז', l: 'מילים מודגשות', c: 'טורים' }
const describe = v =>
  Object.keys(NAMES)
    .filter(k => v[k])
    .map(k => NAMES[k] + ('ntdlc'.includes(k) ? ' ' + v[k] : ''))
    .join(', ')

/** @param {any} frame @param {{ editor: any, go: (from: any) => void, toast: (t: string) => void, back: () => void, fit: (id: string, dir: number) => void, loose: (on: boolean) => void }} on */
export function createPolish(frame, on) {
  const el = builder(frame.document),
    { editor } = on
  let open = false,
    now = null,
    timer = 0
  const set = values => {
    if (!editor.polish(values)) on.toast('הליטוש פועל על פסקה או כותרת בגוף החיבור')
    paint()
    on.back()
  }
  let marked = false
  const spaced = el('input', { type: 'checkbox', onchange: e => on.loose((marked = e.target.checked)) }),
    name = el('p', { class: 'rf-scope' }),
    body = el('div', { class: 'rf-form' }),
    list = el('div', { class: 'rf-list' })
  const tick = (key, text) => el('label', { class: 'rf-tick' }, el('input', { type: 'checkbox', checked: !!now.values[key], onchange: e => set({ [key]: e.target.checked ? 1 : 0 }) }), text)
  const button = (text, act, title, disabled = false) => el('button', { type: 'button', class: 'rf-btn', title, disabled, onclick: act }, text)
  const step = (key, text, by, min, max, show = v => v) => {
    const v = now.values[key] || 0,
      to = d => set({ [key]: Math.max(min, Math.min(max, v + d)) })
    return el('div', { class: 'rf-row' }, el('span', { class: 'rf-name' }, text), button('−', () => to(-by), 'פחות', v <= min), el('b', { class: 'rf-value', dir: 'ltr' }, String(show(v))), button('+', () => to(by), 'יותר', v >= max))
  }
  const choice = (key, text, options) => el('label', { class: 'rf-row' }, el('span', { class: 'rf-name' }, text), select(el, options, now.values[key] || 0, v => set({ [key]: +v })))

  function paint() {
    if (!open) return
    now = editor.polished()
    const all = editor.polishes()
    spaced.checked = marked
    name.textContent = !now ? 'יש להעמיד את הסמן בפסקה של גוף החיבור' : now.count > 1 ? `${now.count} פסקאות מסומנות` : now.text.replace(/[\u0002\ufffc\r\n\f\v]/g, ' ').trim() || 'פסקה ריקה'
    body.replaceChildren(
      ...(now
        ? [
            el('h4', {}, 'בין העמודים'),
            tick('b', 'מתחילה בעמוד חדש'),
            tick('k', 'לא מתחלקת בין עמודים'),
            tick('w', 'צמודה לפסקה שאחריה'),
            step('n', 'שורות שעוברות לעמוד הבא', 1, 0, 20),
            el('h4', {}, 'התאמת השורות'),
            el('div', { class: 'rf-row' }, button('לקצר בשורה', () => on.fit(now.id, -1), 'מצמצם מעט את האותיות, עד שנחסכת שורה', now.count > 1), button('להאריך בשורה', () => on.fit(now.id, 1), 'מרווח מעט את האותיות, עד שנוספת שורה', now.count > 1)),
            step('t', 'ריווח אותיות', 3, -42, 42),
            el('h4', {}, 'צורה'),
            choice('d', 'אות פתיחה', [[0, 'בלי'], [2, 'שתי שורות'], [3, 'שלוש שורות'], [4, 'ארבע שורות']]),
            choice('l', 'מילים ראשונות מודגשות', [[0, 'בלי'], [1, 'אחת'], [2, 'שתיים'], [3, 'שלוש'], [4, 'ארבע']]),
            choice('c', 'טורים', [[0, 'כמו בחיבור'], [1, 'טור אחד'], [2, 'שניים'], [3, 'שלושה']]),
            tick('x', 'שורה אחרונה במרכז'),
            tick('g', 'סיום בצורת גביע'),
            button('בלי ליטוש לפסקה הזו', () => set(Object.fromEntries(Object.keys(NAMES).map(k => [k, 0]))), '', !Object.keys(now.values).length)
          ]
        : [])
    )
    list.replaceChildren(
      ...(all.length
        ? [
            el('div', { class: 'rf-section rf-row' }, el('span', { class: 'rf-name' }, all.length === 1 ? 'פסקה אחת עם ליטוש' : `${all.length} פסקאות עם ליטוש`), button('ניקוי הכול', clear, 'הסרת הליטוש מכל החיבור')),
            ...all.map(p => el('button', { type: 'button', class: 'rf-hit' + (p.id === now?.id ? ' cur' : ''), onclick: () => on.go({ id: p.id, unit: 0 }) }, p.text.slice(0, 50) || 'פסקה ריקה', el('br'), el('small', {}, describe(p.values))))
          ]
        : [])
    )
  }
  function clear() {
    editor.polishClear()
    paint()
    on.toast('הליטוש הוסר. Ctrl+Z מחזיר אותו')
    on.back()
  }
  const later = () => {
    if (!open) return
    clearTimeout(timer)
    timer = setTimeout(paint, 120)
  }
  return {
    box: el('div', { class: 'roshem-panel', dir: 'rtl' }, el('h3', {}, 'ליטוש העמוד'), el('label', { class: 'rf-tick', title: 'ככל שהצבע חזק יותר, הרווחים בשורה גדולים יותר. לא מודפס' }, spaced, 'סימון שורות מרווחות בעימוד'), name, body, list),
    show: () => {
      open = true
      paint()
    },
    hide: () => (open = false),
    changed: later,
    /** מה שהעימוד מצא: הריווח שמוסיף או חוסך שורה */
    fitted({ id, dir, track }) {
      if (track === null) return on.toast(dir < 0 ? 'גם צמצום גדול לא חוסך שורה בפסקה הזו' : 'גם ריווח גדול לא מוסיף שורה')
      editor.polish({ t: track }, id)
      on.toast(dir < 0 ? 'הפסקה קצרה בשורה' : 'הפסקה ארוכה בשורה')
      paint()
    }
  }
}
