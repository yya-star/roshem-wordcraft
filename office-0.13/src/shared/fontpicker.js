// SPDX-License-Identifier: AGPL-3.0-only
// בורר הגופנים, בכל מקום שהעורך מציג את שלו: קודם הגופנים שיש בהם עברית, וכל אחד בדוגמה עברית שלו
import { pref, setPref } from './prefs.js'
import { builder } from './dom.js'

const SAMPLE = 'אבגד הוזח טיכל',
  FOREIGN = 'AaBbCc 123'

const STYLE = `
.fp-box { position: fixed; z-index: 10000; width: 340px; max-width: calc(100vw - 8px); display: flex; flex-direction: column; box-sizing: border-box; background: #fff; border: 1px solid #c8ccd2; border-radius: 6px; box-shadow: 0 8px 26px #0003; font: 13px 'Segoe UI', Arial, sans-serif; color: #222; overflow: hidden; }
.fp-box .fp-search { margin: 8px; padding: 5px 9px; font: inherit; border: 1px solid #c8ccd2; border-radius: 4px; width: auto; height: auto; box-sizing: border-box; outline-color: #2b4a6f; }
.fp-list { flex: 1; overflow-y: auto; padding-bottom: 6px; }
.fp-group { position: sticky; top: 0; background: #f3f5f8; color: #555; font-size: 12px; font-weight: 600; padding: 4px 10px; }
.fp-row { display: flex; align-items: center; justify-content: space-between; gap: 10px; padding: 0 10px; height: 32px; cursor: pointer; }
.fp-row:hover, .fp-row.at { background: #e8eff8; }
.fp-row.cur { box-shadow: inset -3px 0 #2b4a6f; }
.fp-name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.fp-sample { flex: none; font-size: 19px; line-height: 30px; height: 30px; overflow: hidden; white-space: nowrap; }
.fp-empty { padding: 12px; margin: 0; color: #777; }
.fp-field { cursor: pointer; }
`

const recent = () => {
  try {
    return JSON.parse(pref('roshem-fonts')) || []
  } catch {
    return []
  }
}

/** @param {any} win החלון שבו הבורר נפתח @param {{ name: string, he: boolean, own: boolean, title: string }[]} fonts */
export function createPicker(win, fonts) {
  const { document } = win,
    el = builder(document)
  document.head.append(el('style', {}, STYLE))
  let open = null
  function close(cancelled) {
    if (!open) return
    const { box, io, cancel } = open
    open = null
    io.disconnect()
    box.remove()
    win.removeEventListener('mousedown', outside, true)
    win.removeEventListener('blur', gone)
    if (cancelled) cancel?.()
  }
  const gone = () => close()
  const outside = e => open && !open.box.contains(e.target) && !open.host.contains(e.target) && close()

  /** @param {HTMLElement} host @param {string} now @param {(name: string) => void} on @param {() => void} [cancel]
   * @param {string} [empty] הכיתוב של הבחירה בלי גופן */
  function show(host, now, on, cancel, empty) {
    if (open) return close()
    const choose = name => {
      close()
      if (name) setPref('roshem-fonts', JSON.stringify([name, ...recent().filter(n => n !== name)].slice(0, 6)))
      on(name)
    }
    const list = el('div', { class: 'fp-list', role: 'listbox' }),
      search = el('input', { type: 'text', class: 'fp-search', placeholder: 'חיפוש גופן', 'aria-label': 'חיפוש גופן', spellcheck: false }),
      box = el('div', { class: 'fp-box', dir: 'rtl' }, search, list)
    // הדוגמה נטענת רק כשהשורה נראית: במחשב יכולים להיות מאות גופנים
    const io = new win.IntersectionObserver(
      rows => {
        for (const { isIntersecting, target } of rows) {
          if (!isIntersecting) continue
          if (target.dataset.f) target.lastElementChild.style.fontFamily = `"${target.dataset.f}", "Segoe UI"`
          io.unobserve(target)
        }
      },
      { root: list, rootMargin: '120px' }
    )
    let at = -1
    const rows = () => [...list.querySelectorAll('.fp-row')]
    const mark = i => {
      const all = rows()
      all[at]?.classList.remove('at')
      at = Math.max(0, Math.min(all.length - 1, i))
      all[at]?.classList.add('at')
      all[at]?.scrollIntoView({ block: 'nearest' })
    }
    const row = f => {
      const e = el('div', { class: 'fp-row' + (f.name === now ? ' cur' : ''), role: 'option', 'data-f': f.name, title: f.he ? f.name : 'בגופן הזה אין אותיות עבריות', onclick: () => choose(f.name) }, el('span', { class: 'fp-name', dir: 'auto' }, f.title), el('span', { class: 'fp-sample' }, f.he ? SAMPLE : FOREIGN))
      io.observe(e)
      return e
    }
    const paint = () => {
      const words = search.value.trim().toLowerCase().split(/\s+/),
        ok = f => words.every(w => (f.name + ' ' + f.title).toLowerCase().includes(w))
      const last = recent().flatMap(n => fonts.find(f => f.name === n) || []),
        groups = [
          ['האחרונים שבחרתם', search.value ? [] : last],
          ['מצורפים לרושם', fonts.filter(f => f.own)],
          ['עברית', fonts.filter(f => f.he && !f.own)],
          ['בלי אותיות עבריות', fonts.filter(f => !f.he)]
        ]
      io.disconnect()
      list.replaceChildren(
        ...groups.flatMap(([name, all]) => {
          const shown = all.filter(ok)
          return shown.length ? [el('div', { class: 'fp-group' }, name), ...shown.map(row)] : []
        })
      )
      if (empty && !search.value) list.prepend(el('div', { class: 'fp-row', role: 'option', 'data-f': '', onclick: () => choose('') }, empty, el('span')))
      if (!list.children.length) list.append(el('p', { class: 'fp-empty' }, 'לא נמצא גופן בשם הזה'))
      at = -1
      if (search.value) mark(0)
    }
    search.addEventListener('input', paint)
    search.addEventListener('keydown', e => {
      const act = {
        Escape: () => close(true),
        Enter: () => rows()[at] && choose(rows()[at].dataset.f),
        ArrowDown: () => mark(at + 1),
        ArrowUp: () => mark(at - 1),
        PageDown: () => mark(at + 10),
        PageUp: () => mark(at - 10)
      }[e.key]
      e.stopPropagation()
      if (!act) return
      e.preventDefault()
      act()
    })
    const parent = host.closest('dialog') || document.body
    parent.append(box)
    open = { box, io, host, cancel }
    paint()
    const r = host.getBoundingClientRect(),
      w = box.offsetWidth,
      below = win.innerHeight - r.bottom - 8
    const h = Math.min(520, Math.max(below, r.top - 8))
    Object.assign(box.style, {
      left: Math.max(4, Math.min(win.innerWidth - w - 4, r.right - w)) + 'px',
      height: h + 'px',
      top: (h <= below ? r.bottom + 2 : r.top - h - 2) + 'px'
    })
    const current = rows().findIndex(x => x.dataset.f === now)
    if (current >= 0) mark(current)
    search.focus()
    win.addEventListener('mousedown', outside, true)
    win.addEventListener('blur', gone)
  }

  /** שדה של גופן בטופס: לחיצה או Enter פותחים את הבורר; ריק – empty */
  function field(value, empty, on) {
    const titleOf = v => fonts.find(f => f.name === v)?.title || v
    const i = el('input', { type: 'text', readOnly: true, class: 'fp-field', placeholder: empty || '', value: titleOf(value) })
    const set = v => {
      i.dataset.font = v || ''
      i.value = titleOf(v || '')
    }
    const start = () =>
      show(i, i.dataset.font, v => {
        set(v)
        i.focus()
        on?.(v)
      }, () => i.focus(), empty)
    set(value)
    i.addEventListener('mousedown', e => {
      e.preventDefault()
      start()
    })
    i.addEventListener('keydown', e => {
      if (['Enter', ' ', 'ArrowDown'].includes(e.key)) start()
      else if (['Delete', 'Backspace'].includes(e.key) && empty) {
        set('')
        on?.('')
      } else return
      e.preventDefault()
    })
    return Object.assign(i, { setFont: set })
  }
  return { show, field, get open() { return !!open } }
}

/** הבורר במקום רשימת הגופנים של העורך, בסרגל ובכל חלון שלו @param {any} frame */
export function installFontPicker(frame, fonts) {
  const { $, Common } = frame,
    picker = createPicker(frame, fonts),
    Combo = Common.UI.ComboBoxFonts.prototype
  const combos = new WeakMap()
  // הרשימה שבסרגל כבר בנויה; אלה שבחלונות נבנות כשהם נפתחים
  const known = frame.DE.getController('Toolbar').toolbar.cmbFontName
  combos.set($(known.el)[0], known)
  const render = Combo.render
  Combo.render = function () {
    const out = render.apply(this, arguments)
    combos.set($(this.el)[0], this)
    return out
  }
  const comboOf = node => {
    for (let n = node; n; n = n.parentElement) if (combos.has(n)) return combos.get(n)
    return null
  }
  const show = combo =>
    picker.show(
      $(combo.el)[0],
      combo.getRawValue(),
      name => {
        const record = combo.store.findWhere({ name })
        combo.setRawValue(name)
        if (!record) return
        combo.selectRecord(record)
        combo.trigger('selected', combo, record.toJSON(), {})
      },
      () => combo.trigger('hide:after', combo)
    )

  // הרשימה של העורך לא נפתחת ולא מצוירת, ובמקומה הבורר
  Combo.updateVisibleFontsTiles = () => {}
  $(frame.document).on('show.bs.dropdown', e => {
    const combo = comboOf(e.target)
    if (!combo) return
    e.preventDefault()
    show(combo)
  })
  const take = e => {
    const toggle = e.target.closest?.('.dropdown-toggle'),
      typed = e.target.tagName === 'INPUT'
    if (e.button || !(typed || toggle)) return
    const combo = comboOf(e.target)
    if (!combo) return
    e.preventDefault()
    e.stopImmediatePropagation()
    if (e.type === 'mousedown' && !combo.isDisabled()) show(combo)
  }
  for (const type of ['mousedown', 'mouseup', 'click']) frame.document.addEventListener(type, take, true)
  return picker
}
