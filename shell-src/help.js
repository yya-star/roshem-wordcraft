// SPDX-License-Identifier: AGPL-3.0-only
// המדריך בסרגל הצד, עם חיפוש
import { builder } from './dom.js'
import { TOPICS } from './help-topics.js'

/** בלי ניקוד, גרשיים ומקפים: מי שמחפש לא יודע איך זה כתוב */
const simple = t => t.normalize('NFKD').replace(/[\u0591-\u05c7"'׳״\u05be-]/g, '').toLowerCase()

/** @param {string} words @returns {any[]} הפרקים, ובכל אחד מה שמתאים לכל המילים */
export function lookup(words) {
  const all = simple(words).split(/\s+/).filter(Boolean)
  return TOPICS.map(([name, list]) => [name, list.filter(t => all.every(w => simple([name, ...t].join(' ')).includes(w)))]).filter(([, list]) => list.length)
}

export function createHelp(frame) {
  const el = builder(frame.document),
    q = el('input', { type: 'text', class: 'rf-input', placeholder: 'איך עושים…', 'aria-label': 'חיפוש במדריך', oninput: () => paint() }),
    list = el('div', { class: 'rf-list' })
  const paint = () => {
    const found = lookup(q.value)
    list.replaceChildren(
      ...found.flatMap(([name, topics]) => [
        el('div', { class: 'rf-section' }, name),
        ...topics.map(([title, text, key]) => el('div', { class: 'help-topic' }, el('b', {}, title), key && el('kbd', { dir: 'ltr' }, key), el('p', {}, text)))
      ]),
      ...(found.length ? [] : [el('p', { class: 'help-none' }, 'לא נמצא. אפשר לנסות מילה אחרת, למשל "הערה", "טורים" או "שמירה"')])
    )
  }
  const style = el('style', {}, `
    .help-topic { padding: 7px 8px; border-bottom: 1px solid #eef0f2; line-height: 1.5; }
    .help-topic kbd { float: left; font: 11px 'Segoe UI', Arial, sans-serif; border: 1px solid #c8ccd2; border-radius: 3px; background: #f5f7fa; padding: 0 5px; }
    .help-topic p { margin: 2px 0 0; color: #444; }
    .help-none { padding: 10px 8px; color: #666; }`)
  const box = el('div', { class: 'roshem-panel', dir: 'rtl' }, style, el('h3', {}, 'מדריך'), el('div', { class: 'rf-row' }, q), list)
  return {
    box,
    show() {
      paint()
      // אחרי שהסרגל סיים לפתוח את החלונית: הוא מחזיר את המקלדת למסמך
      setTimeout(() => q.focus(), 60)
    },
    hide: () => {}
  }
}
