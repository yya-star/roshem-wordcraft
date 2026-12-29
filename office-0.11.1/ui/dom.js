// SPDX-License-Identifier: AGPL-3.0-only
// בניית אלמנטים. החלק שבתוך העורך יושב במסמך אחר, ולכן כל בונה קשור למסמך שלו
export const builder = document => {
  /** @param {string} tag @param {any} [props] on… – מאזין; שם עם מקף, class ו־role – מאפיין; השאר – תכונה של האלמנט */
  const el = (tag, props, ...kids) => {
    const e = document.createElement(tag)
    for (const [k, v] of Object.entries(props || {})) {
      if (v === undefined || v === null) continue
      if (k.startsWith('on')) e.addEventListener(k.slice(2), v)
      else if (k === 'class') e.className = v
      else if (k.includes('-') || k === 'role' || k === 'for' || k === 'list') e.setAttribute(k, v)
      else e[k] = v
    }
    e.append(...kids.flat().filter(x => x !== null && x !== undefined && x !== false && x !== ''))
    return e
  }
  return el
}

export const select = (el, options, value, on, props = {}) => {
  const s = el('select', props)
  const add = (host, [v, name, more]) => (Array.isArray(name) ? host.append(name.reduce((g, o) => (add(g, o), g), el('optgroup', { label: v }))) : host.append(el('option', { value: v, title: more }, name)))
  for (const o of options) add(s, o)
  s.value = String(value)
  if (on) s.addEventListener('change', () => on(s.value))
  return s
}

export const icon = (el, paths) => {
  const i = el('i', { class: 'roshem-icon', 'aria-hidden': 'true' })
  i.innerHTML = `<svg viewBox="0 0 20 20" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.2">${paths}</svg>`
  return i
}
