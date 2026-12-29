// SPDX-License-Identifier: AGPL-3.0-only
// שולחן הערות: כל ההערות ברצף, כל אחת עם המילים שהיא עליהן, ועורכים אותה במקום. אפשר לסמן כמה ולהעביר אותן יחד למערכת אחרת
import { builder, select } from './dom.js'
import { difference, rowsOf } from './desk-edit.js'
import { placePicker } from './desk-place.js'

const PAGE = 60 // שורות שמוצגות בכל פעם
const STYLE = `
  dialog.desk { width: min(1080px, 95vw); height: 90vh; max-height: none; box-sizing: border-box; padding: 14px 18px; flex-direction: column; gap: 10px; }
  dialog.desk[open] { display: flex; }
  .desk-bar { display: flex; align-items: center; gap: 10px; }
  .desk-bar h2 { margin: 0; flex: 1; }
  .desk-bar :is(input, select) { width: 170px; }
  .desk-bar button { font: inherit; padding: 5px 14px; border: 1px solid #c8ccd2; border-radius: 4px; background: #fff; cursor: pointer; }
  .desk-list { flex: 1; overflow: auto; border-top: 1px solid #d5d8dc; }
  .desk-row { display: grid; grid-template-columns: 22px 92px minmax(0, 2fr) minmax(0, 3fr); gap: 10px; padding: 8px 4px; border-bottom: 1px solid #eceef1; align-items: start; }
  .desk-row > input { width: auto; margin: 5px 0; }
  .desk-row .who { font-size: 12px; color: #555; border-inline-start: 3px solid; padding-inline-start: 6px; line-height: 1.5; }
  .desk-row .where { font: inherit; text-align: right; border: 0; background: none; color: #555; cursor: pointer; line-height: 1.55; padding: 2px 0; }
  .desk-row .where:hover { color: #2b4a6f; text-decoration: underline; }
  .desk-row .where b { color: #a13d00; }
  .desk-row textarea { font: 15px/1.5 'David', 'Frank Ruhl Libre', serif; width: 100%; box-sizing: border-box; resize: none; field-sizing: content; min-height: 32px; border: 1px solid transparent; border-radius: 4px; background: #f7f8fa; padding: 3px 8px; }
  .desk-row textarea:focus { background: #fff; border-color: #2b4a6f; outline: 0; }
  .desk-row .move { font: inherit; font-size: 12px; margin-top: 4px; padding: 1px 8px; border: 1px solid #c8ccd2; border-radius: 4px; background: #fff; color: #2b4a6f; cursor: pointer; }
  .desk-place { grid-column: 1 / -1; background: #f3f5f8; border-radius: 6px; padding: 8px 12px; }
  .desk-place p { margin: 0 0 6px; font-size: 12px; color: #555; }
  .desk-text { font: 16px/1.8 'David', 'Frank Ruhl Libre', serif; max-height: 220px; overflow: auto; background: #fff; border: 1px solid #d5d8dc; border-radius: 4px; padding: 6px 10px; }
  .desk-text .word { cursor: pointer; border-radius: 3px; }
  .desk-text :is(.word, .mark:not(.own)):hover, .desk-text:focus .here { background: #dbe6f3; box-shadow: -2px 0 0 #2b4a6f; }
  .desk-text .mark { font-size: 11px; vertical-align: super; color: #2b4a6f; cursor: pointer; padding: 0 1px; }
  .desk-text .own { color: #a13d00; cursor: default; }
  .desk-steps { display: flex; gap: 8px; margin-top: 8px; }
  .desk-steps button { font: inherit; padding: 3px 12px; border: 1px solid #c8ccd2; border-radius: 4px; background: #fff; cursor: pointer; }
  .desk-steps button:last-child { margin-inline-start: auto; }
  .desk-chapter { position: sticky; top: 0; background: #f3f5f8; font-weight: 600; font-size: 13px; padding: 4px 8px; z-index: 1; }
  .desk-more { margin: 12px auto; display: block; }`

/** @param {{ editor: any, systems: () => any[], label: (s: any) => string, go: (at: any) => void, toast: (t: string) => void, back: () => void }} on */
export function createDesk(on) {
  const el = builder(document)
  let styled = false,
    again = null // כשהשולחן פתוח: קריאה וציור מחדש
  function open() {
    if (!styled) document.head.append(el('style', {}, STYLE))
    styled = true
    const o = { sys: '', words: '' },
      marked = new Set()
    let rows = [],
      blocks = [],
      shown = PAGE
    const list = el('div', { class: 'desk-list' }),
      count = el('span', { role: 'status' }),
      systems = () => on.systems(),
      name = id => (id === 'end' ? 'הערת סיום' : on.label(systems().find(s => s.id === id) || { name: '' })),
      color = id => systems().find(s => s.id === id)?.color || '#888'
    const read = () => {
      blocks = on.editor.texts(false)
      rows = rowsOf(blocks)
    }
    const wanted = () => rows.filter(r => (!o.sys || r.sys === o.sys) && (!o.words || r.text.includes(o.words) || r.before.includes(o.words)))

    /** @returns {boolean} */
    function commit(r, area) {
      const now = area.value.replace(/\n/g, '\r'),
        d = difference(r.text, now)
      if (!d) return true
      if (d === 'object') {
        on.toast('בהערה יש תמונה, או הערה אחרת, ואת אלה מוחקים בדף עצמו')
        area.value = r.text.replace(/\r/g, '\n')
        return false
      }
      if (!on.editor.change([{ id: r.id, ...d }])) {
        on.toast('ההערה לא השתנתה')
        area.value = r.text.replace(/\r/g, '\n')
        return false
      }
      r.text = now
      return true
    }
    /** הפסקה נפתחת מתחת לשורה, ורק אחת בכל פעם */
    function place(r, line) {
      const open = line.querySelector('.desk-place')
      list.querySelector('.desk-place')?.remove()
      if (open) return
      const picker = placePicker({
        el, blocks, note: r,
        label: id => String(rows.find(x => x.id === id)?.n ?? '●'),
        close: () => {
          picker.box.remove()
          line.querySelector('.move').focus()
        },
        move: to => {
          if (!on.editor.moveMarkTo(r.id, to)) return on.toast('ההערה נשארה במקומה: שינוי קודם עוד לא חזר מ־WordCraft. אפשר לנסות שוב בעוד רגע')
          read()
          const i = wanted().findIndex(x => x.id === r.id)
          if (i >= shown) shown = i + 1
          paint()
          const now = list.querySelector(`[data-note="${r.id}"]`)
          now?.scrollIntoView({ block: 'center' })
          now?.querySelector('.move').focus()
          on.toast('ההערה עברה. Ctrl+Z בחיבור מחזיר אותה')
        }
      })
      line.append(picker.box)
      picker.focus()
      picker.box.scrollIntoView({ block: 'nearest' })
    }
    function row(r) {
      const area = el('textarea', { value: r.text.replace(/\r/g, '\n'), rows: 1, spellcheck: false, dir: 'rtl', 'aria-label': `${name(r.sys)} ${r.n}`, onblur: () => commit(r, area), onkeydown: e => {
        // Ctrl+חץ – להערה הבאה או הקודמת
        if (!e.ctrlKey || !/^Arrow(Up|Down)$/.test(e.key)) return
        e.preventDefault()
        const all = [...list.querySelectorAll('textarea')]
        all[all.indexOf(area) + (e.key === 'ArrowDown' ? 1 : -1)]?.focus()
      } })
      const line = el('div', { class: 'desk-row', 'data-note': r.id },
        el('input', { type: 'checkbox', checked: marked.has(r.id), 'aria-label': 'סימון', onchange: e => {
          e.target.checked ? marked.add(r.id) : marked.delete(r.id)
          bar()
        } }),
        el('span', { class: 'who', style: `border-color: ${color(r.sys)}` }, `${name(r.sys)} ${r.n}`, el('br'),
          el('button', { type: 'button', class: 'move', title: 'לבחור מילה אחרת שההערה תהיה עליה', onclick: () => place(r, line) }, 'שינוי מקום')),
        el('button', { type: 'button', class: 'where', title: 'למקום בחיבור', onclick: () => {
          dialog.close()
          on.go({ id: r.id, unit: 0 })
        } }, '…' + r.before, el('b', {}, ' ● '), r.after),
        area
      )
      return line
    }
    function paint() {
      const all = wanted()
      let chapter = null
      list.replaceChildren(
        ...all.slice(0, shown).flatMap(r => {
          const head = r.chapter !== chapter && r.chapter ? [el('div', { class: 'desk-chapter' }, r.chapter)] : []
          chapter = r.chapter
          return [...head, row(r)]
        }),
        ...(all.length > shown ? [el('button', { type: 'button', class: 'desk-more', onclick: () => {
          shown += PAGE
          paint()
        } }, `עוד ${all.length - shown} הערות`)] : [])
      )
      count.textContent = all.length === 1 ? 'הערה אחת' : `${all.length} הערות`
      bar()
    }
    const move = el('span', {})
    function bar() {
      if (!marked.size) return move.replaceChildren()
      move.replaceChildren(select(el, [['', `העברת ${marked.size} המסומנות אל…`], ...systems().map(s => [s.id, on.label(s)])], '', to => {
        const n = on.editor.splitNotes([{ to, notes: [...marked] }])
        marked.clear()
        read()
        paint()
        on.toast(n ? `${n} הערות עברו ל"${name(to)}". Ctrl+Z מבטל` : 'ההערות כבר שם')
      }))
    }
    const dialog = el('dialog', { class: 'desk' },
      el('div', { class: 'desk-bar' }, el('h2', {}, 'שולחן ההערות'), move, count,
        select(el, [['', 'כל המערכות'], ...systems().map(s => [s.id, on.label(s)])], '', v => {
          o.sys = v
          shown = PAGE
          paint()
        }, { 'aria-label': 'מערכת' }),
        el('input', { type: 'search', placeholder: 'חיפוש', 'aria-label': 'חיפוש בהערות ובמילים שלפניהן', oninput: e => {
          o.words = e.target.value.trim()
          shown = PAGE
          paint()
        } }),
        el('button', { type: 'button', onclick: () => dialog.close() }, 'סגירה')),
      list)
    dialog.addEventListener('close', () => {
      again = null
      // מה שנכתב בשדה שעדיין פתוח
      const area = list.contains(document.activeElement) && document.activeElement
      if (area) area.blur()
      dialog.remove()
      on.back()
    })
    // Esc באמצע כתיבה: קודם נשמר מה שנכתב
    dialog.addEventListener('cancel', () => document.activeElement?.blur?.())
    read()
    if (!rows.length) return on.toast('אין עדיין הערות בחיבור')
    paint()
    // שינוי שנשלח ל־WordCraft חוזר אחרי רגע; לא באמצע כתיבה בשדה
    again = () => {
      if (document.activeElement?.tagName === 'TEXTAREA' && list.contains(document.activeElement)) return
      read()
      paint()
    }
    document.body.append(dialog)
    dialog.showModal()
  }
  return { open, changed: () => again?.() }
}
