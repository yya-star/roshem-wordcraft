// SPDX-License-Identifier: AGPL-3.0-only
import { builder, select } from './dom.js'
import { findTyped, typedEdits } from './typed-match.js'

/** @param {{ editor: any, systems: () => any[], label: (s: any) => string, toast: (t: string) => void, back: () => void }} on */
export function createTyped(on) {
  const el = builder(document)
  return {
    open() {
      const blocks = on.editor.texts(true),
        found = findTyped(blocks)
      if (!found) return on.toast('לא נמצאה רשימה של הערות שמתאימה לסימנים בטקסט, כמו (א) או [1]')
      const systems = on.systems(),
        { list, marks, pairs } = found
      let sys = systems.find(s => s.main).id
      const lone = (n, one, many) => n && (n === 1 ? one : `${n} ${many}`)
      const left = [lone(list.length - pairs.length, 'הערה אחת בלי סימן בטקסט', 'הערות בלי סימן בטקסט'), lone(marks.length - pairs.length, 'סימן אחד בלי הערה', 'סימנים בלי הערה')].filter(Boolean)
      const row = ([item, mark]) => el('div', { class: 'split-row' }, el('b', {}, mark.b.text.slice(mark.from, mark.to)), el('q', {}, item.paras[0].text.slice(item.from, item.from + 60)))
      const go = el('button', { type: 'button', value: 'ok', onclick: () => {
        const n = on.editor.change(typedEdits(blocks, found, sys))
        dialog.close()
        on.toast(n ? `${pairs.length} הערות. Ctrl+Z מבטל הכול` : 'המסמך לא השתנה')
      } }, 'להפוך להערות')
      const dialog = el('dialog', { class: 'tool' },
        el('h2', {}, 'הערות שהוקלדו ביד'),
        el('p', {}, `נמצאו ${pairs.length} סימנים בטקסט, כמו ${found.sample}, שלכל אחד יש הערה ברשימה. כל הערה תעבור למקום הסימן שלה.`),
        ...pairs.slice(0, 3).map(row),
        left.length && el('p', { class: 'scope' }, 'יישארו כמו שהם: ' + left.join(', ')),
        el('label', {}, 'לאיזו מערכת', select(el, systems.map(s => [s.id, on.label(s)]), sys, v => (sys = v))),
        el('div', { class: 'ends' }, go, el('button', { type: 'button', onclick: () => dialog.close() }, 'סגירה'))
      )
      dialog.addEventListener('close', () => {
        dialog.remove()
        on.back()
      })
      document.body.append(dialog)
      dialog.showModal()
    }
  }
}
