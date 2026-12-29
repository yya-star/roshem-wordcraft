// SPDX-License-Identifier: AGPL-3.0-only
// הסרגל של החלונית: בחירה של תבנית מוכנה או שמורה, ושני תפריטים – לתבניות השמורות ולהדפסה.
// החלונית יושבת בתוך חלון ממקור אחר, והדפדפן חוסם בה חלונות של prompt ו־confirm. לכן השם והאישור נכתבים בתפריט עצמו
import { TEMPLATES } from '../../../pane/settings.js'
import { builder, select } from '../../../shared/dom.js'

const el = builder(document),
  $ = id => document.getElementById(id)
const MINE = 'my:'

/** תפריט שנפתח מתחת לכפתור, ונסגר בלחיצה מחוץ לו או ב־Esc */
function menu(button, fill) {
  const box = el('div', { class: 'menu', hidden: true })
  button.after(box)
  button.setAttribute('aria-haspopup', 'true')
  const show = on => {
    if (on) fill(box, () => show(false))
    box.hidden = !on
    button.setAttribute('aria-expanded', String(on))
    if (!on) return
    // לא יוצא מהחלונית גם כשהיא צרה
    box.style.left = '0'
    const b = box.getBoundingClientRect(),
      at = button.getBoundingClientRect()
    box.style.left = Math.max(4, Math.min(at.right - b.width, innerWidth - b.width - 4)) + 'px'
    box.style.top = at.bottom + 3 + 'px'
    box.querySelector('input, button')?.focus()
  }
  button.onclick = () => show(box.hidden)
  addEventListener('pointerdown', e => !box.hidden && !box.contains(e.target) && !button.contains(e.target) && show(false))
  addEventListener('blur', () => show(false))
  box.onkeydown = e => {
    if (e.key !== 'Escape') return
    e.stopPropagation()
    show(false)
    button.focus()
  }
}

/**
 * @param {import('../../../pane/settings.js').Settings} settings
 * @param {{ template: (value: string) => void, keep: (name: string) => void, add: (file: string) => any[], hasFont: (name: string) => boolean, used: () => void, share: (name: string, text: string) => void, say: (text: string) => void, print: () => void, booklet: () => void, press: (bleed: number) => void }} on
 */
export function createBar(settings, on) {
  const list = $('template')
  function paint() {
    const mine = settings.library.records
    const groups = [['תבניות', Object.entries(TEMPLATES)], ...(mine.length ? [['התבניות שלי', mine.map(r => [MINE + r.id, r.name])]] : [])],
      now = settings.current
    list.replaceChildren(...select(el, groups, '').children)
    list.value = now ? MINE + now : settings.picked
  }
  const use = id => {
    const missing = settings.use(id).filter(f => !on.hasFont(f))
    on.used()
    if (missing.length) on.say(`בתבנית יש גופן שלא מותקן במחשב הזה, ובמקומו מוצג גופן אחר: ${missing.join(', ')}`)
    return missing
  }
  list.onchange = () => (list.value.startsWith(MINE) ? use(list.value.slice(MINE.length)) : on.template(list.value))

  const file = el('input', { type: 'file', accept: '.ktlayout,.json' })
  file.onchange = async () => {
    if (!file.files[0]) return
    try {
      const added = on.add(await file.files[0].text())
      paint()
      if (!use(added[0].id).length) on.say(added.length > 1 ? `נוספו ${added.length} תבניות` : `התבנית "${added[0].name}" נוספה`)
    } catch (e) {
      on.say(e.message)
    }
    file.value = ''
  }

  menu($('designs'), (box, close) => {
    const name = el('input', { maxLength: 60, placeholder: 'שם לתבנית חדשה', 'aria-label': 'שם לתבנית חדשה' }),
      save = el('button', { type: 'button' }, 'שמירה')
    name.oninput = () => (save.textContent = settings.library.byName(name.value.trim()) ? 'החלפה' : 'שמירה')
    save.onclick = () => {
      const text = name.value.trim()
      if (!text) return name.focus()
      on.keep(text)
      paint()
      close()
      on.say('התבנית נשמרה, ואפשר לבחור אותה בכל מסמך')
    }
    name.onkeydown = e => {
      if (e.key === 'Enter') save.onclick()
    }
    const open = el('button', { type: 'button', class: 'item' }, 'פתיחת תבנית מקובץ…')
    open.onclick = () => {
      close()
      file.click()
    }
    const rows = settings.library.records.map(r => {
      const out = el('button', { type: 'button', title: 'להעברה למחשב אחר' }, 'לקובץ'),
        drop = el('button', { type: 'button' }, 'מחיקה'),
        row = el('div', { class: 'row' }, el('span', { title: r.name }, r.name), out, drop)
      out.onclick = () => {
        close()
        on.share(r.name, JSON.stringify(r, null, 1))
      }
      drop.onclick = () => {
        if (drop.dataset.sure) {
          settings.library.remove(r.id)
          row.remove()
          paint()
        } else {
          drop.dataset.sure = '1'
          drop.textContent = 'למחוק?'
        }
      }
      return row
    })
    box.replaceChildren(el('h3', {}, 'התבניות שלי'), el('div', { class: 'row' }, name, save), ...rows, open)
  })
  menu($('prints'), (box, close) => {
    const item = (text, hint, act) => {
      const b = el('button', { type: 'button', class: 'item' }, text, el('small', {}, hint))
      b.onclick = () => {
        close()
        act()
      }
      return b
    }
    const bleed = el('input', { type: 'number', min: 0, max: 10, step: 0.5, value: 3, title: 'כמה הרקע ממשיך מעבר לקו החיתוך' }),
      press = item('לבית דפוס', 'במידה המדויקת, עם סימני חיתוך', () => bleed.validity.valid && on.press(+bleed.value || 0))
    box.replaceChildren(item('עמודים רגילים', 'עמוד על כל צד של הדף', on.print), item('חוברת', 'שני עמודים על כל צד, לקיפול באמצע', on.booklet), press, el('label', { class: 'row' }, el('span', {}, 'גלישה לדפוס, במ״מ'), bleed))
  })
  $('print').onclick = on.print
  paint()
  return { paint }
}
