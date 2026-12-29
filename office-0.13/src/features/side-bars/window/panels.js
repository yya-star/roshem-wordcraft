// SPDX-License-Identifier: AGPL-3.0-only
// שתי חלוניות בסרגל הצד: רשימת ההערות, ובדיקה לפני הדפסה
import { builder, select } from '../../../shared/dom.js'
import { check } from '../../toolbox/window/tools.js'

const SHOWN = 400
const plain = t => t.replace(/[\u0002\ufffc\r\n\f\v]/g, ' ').trim()

/** @param {any} frame @param {{ editor: any, texts: () => any[], systems: () => any[], label: (s: any) => string, go: (from: any, to?: any) => void, fonts: () => string[], issues: () => string[] }} on */
export function createNotes(frame, on) {
  const el = builder(frame.document)
  let open = false,
    timer = 0
  const o = { sys: '', empty: false, here: false }
  const q = el('input', { type: 'text', class: 'rf-input', placeholder: 'חיפוש בהערות', 'aria-label': 'חיפוש בהערות', oninput: () => later() }),
    systems = el('select', { 'aria-label': 'מערכת', onchange: e => {
      o.sys = e.target.value
      paint()
    } }),
    count = el('span', { class: 'rf-count', role: 'status' }),
    list = el('div', { class: 'rf-list' })
  const tick = (key, text) => el('label', { class: 'rf-tick' }, el('input', { type: 'checkbox', onchange: e => {
    o[key] = e.target.checked
    paint()
  } }), text)
  const box = el('div', { class: 'roshem-panel', dir: 'rtl' }, el('h3', {}, 'רשימת ההערות'), el('div', { class: 'rf-row' }, q), el('div', { class: 'rf-row' }, systems), el('div', { class: 'rf-ticks' }, tick('here', 'רק של הפסקה שבסמן'), tick('empty', 'רק ריקות')), el('div', { class: 'rf-row rf-bar' }, count), list)

  function paint() {
    if (!open) return
    const blocks = on.texts(),
      known = on.systems(),
      options = [['', 'כל המערכות'], ...known.map(s => [s.id, on.label(s)])]
    if (!options.some(x => x[0] === o.sys)) o.sys = ''
    systems.replaceChildren(...select(el, options, o.sys).children)
    systems.value = o.sys
    const at = on.editor.cursor()?.head.id,
      owner = new Map(blocks.flatMap(b => b.notes.map(([, id]) => [id, b.id]))),
      here = owner.get(at) || at,
      words = q.value.trim(),
      numbers = {},
      rows = []
    for (const b of blocks) {
      if (!b.sys) continue
      const n = (numbers[b.sys] = (numbers[b.sys] || 0) + 1),
        text = plain(b.text)
      if ((o.sys && b.sys !== o.sys) || (o.empty && text) || (o.here && owner.get(b.id) !== here) || (words && !text.includes(words))) continue
      rows.push([b, n, text])
    }
    count.textContent = rows.length === 1 ? 'הערה אחת' : `${rows.length} הערות`
    list.replaceChildren(
      ...rows.slice(0, SHOWN).map(([b, n, text]) => {
        const s = known.find(x => x.id === b.sys)
        const e = el('button', { type: 'button', class: 'rf-hit' + (b.id === at ? ' cur' : ''), onclick: () => on.go({ id: b.id, unit: 0 }) }, el('small', {}, `${s ? on.label(s) : 'הערת סיום'} ${n} `), text.slice(0, 160) || el('i', {}, 'ריקה'))
        e.style.borderInlineStart = '3px solid ' + (s?.color || '#888')
        return e
      }),
      ...(rows.length > SHOWN ? [el('p', { class: 'rf-section' }, `מוצגות ${SHOWN} הראשונות. חיפוש יצמצם את הרשימה`)] : [])
    )
  }
  const later = () => {
    clearTimeout(timer)
    timer = setTimeout(paint, 300)
  }
  return {
    box,
    show: () => {
      open = true
      paint()
    },
    hide: () => (open = false),
    changed: () => open && later()
  }
}

export function createCheck(frame, on) {
  const el = builder(frame.document),
    list = el('div', { class: 'rf-list' }),
    count = el('span', { class: 'rf-count', role: 'status' })
  function run() {
    const found = check(on.texts(true), on.fonts()),
      groups = new Map()
    for (const f of found) groups.set(f.name, [...(groups.get(f.name) || []), f])
    const pages = on.issues()
    const total = found.length + pages.length
    count.textContent = !total ? 'הכול תקין' : total === 1 ? 'דבר אחד לבדוק' : `${total} דברים לבדוק`
    list.replaceChildren(
      ...(pages.length ? [el('div', { class: 'rf-section' }, 'בעימוד'), ...pages.map(t => el('p', {}, t))] : []),
      ...[...groups].flatMap(([name, all]) => [
        el('div', { class: 'rf-section' }, `${name} (${all.length})`),
        ...all.slice(0, 60).map(f => el('button', { type: 'button', class: 'rf-hit', onclick: () => on.go({ id: f.id, unit: f.from }, { id: f.id, unit: f.to }) }, f.text.trim() || 'למעבר למקום')),
        ...(all.length > 60 ? [el('p', {}, `ועוד ${all.length - 60}`)] : [])
      ])
    )
  }
  const box = el('div', { class: 'roshem-panel', dir: 'rtl' }, el('h3', {}, 'בדיקה לפני הדפסה'), el('div', { class: 'rf-row rf-bar' }, count, el('button', { type: 'button', class: 'rf-btn', onclick: run }, 'בדיקה מחדש')), list)
  return { box, show: run, hide: () => {}, run }
}
