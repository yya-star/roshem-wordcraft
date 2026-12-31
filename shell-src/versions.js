// Copyright (C) 2026 YYA_STAR
// גרסאות קודמות: העותקים שהגשר שמר למסמך הפתוח (bridge/versions.py). פתיחה לצפייה, או שחזור למסמך הפתוח
import { builder } from './dom.js'

const REASONS = { open: 'כמו שהיה בפתיחה', 'before-restore': 'נשמר לפני שחזור' }

/** @param {string} when 2026-12-30 14-05-00 @param {Date} [now] */
export function dayAndTime(when, now = new Date()) {
  const [y, m, d, h, min] = when.split(/\D/).map(Number),
    days = Math.round((new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime() - new Date(y, m - 1, d).getTime()) / 864e5),
    time = `${h}:${String(min).padStart(2, '0')}`
  return `${days === 0 ? 'היום' : days === 1 ? 'אתמול' : `${d}.${m}.${y}`}, ${time}`
}
/** @param {number} bytes */
export const weight = bytes => (bytes < 1e6 ? `${Math.max(1, Math.round(bytes / 1e3))} ק״ב` : `${(bytes / 1e6).toFixed(1)} מ״ב`)

/** @param {any} frame @param {{ ask: (m: any) => Promise<boolean>, toast: (t: string) => void, back: () => void, show: (d: any) => void }} on */
export function createVersions(frame, on) {
  const el = builder(frame.document),
    list = el('div', { class: 'rf-list' })
  let open = false,
    busy = false,
    got = /** @type {any} */ (null)
  const load = () => on.ask({ type: 'versions' })
  /** בזמן פעולה כל הכפתורים כבויים: שחזור של מסמך גדול לוקח זמן, ולחיצה שנייה הייתה משחזרת שוב */
  const act = async (message, done) => {
    if (busy) return
    busy = true
    paint()
    const ok = await on.ask(message)
    busy = false
    if (ok) on.toast(done)
    // גם אחרי כישלון: אולי נוסף עותק של המצב הנוכחי, או שזה כבר מסמך אחר
    if (open) await load()
    paint()
    if (ok) on.back()
  }
  const view = v => act({ type: 'version-view', id: v.id, document: got.document }, 'הגרסה נפתחת כמסמך נפרד, והמסמך שלכם לא השתנה. אם היא שמורה עם סיסמה, WordCraft יבקש אותה')
  const restore = v => {
    const at = got.document,
      d = el('dialog', { class: 'tool' })
    d.append(...[
      el('h2', {}, 'שחזור גרסה'),
      el('p', {}, `המסמך הפתוח יחזור להיות כמו שהיה: ${dayAndTime(v.when)}.`),
      !v.sure && el('p', { class: 'versions-warn' }, 'העותק הזה זוהה רק לפי השם, ואולי הוא של מסמך אחר באותו שם. כדאי לפתוח אותו קודם לצפייה.'),
      el('p', {}, 'לפני השחזור נשמר עותק של המצב הנוכחי, גם של מה שעוד לא שמרתם, והוא יופיע ברשימה. Ctrl+Z מבטל את השחזור.'),
      el('p', {}, 'הקובץ עצמו ישתנה בשמירה הבאה, וגם השמירה האוטומטית של WordCraft נחשבת: כשהיא פועלת, הוא ישתנה כמה שניות אחרי השחזור.'),
      el('div', { class: 'ends' },
        el('button', { type: 'button', value: 'ok', id: 'versions-go', onclick: () => {
          d.close()
          act({ type: 'version-restore', id: v.id, document: at }, 'הגרסה שוחזרה. Ctrl+Z מבטל')
        } }, 'שחזור'),
        el('button', { type: 'button', onclick: () => d.close() }, 'ביטול'))
    ].filter(Boolean))
    on.show(d)
  }
  const row = v => el('div', { class: 'versions-row' },
    el('b', {}, dayAndTime(v.when)),
    el('small', {}, `${REASONS[v.reason] || ''} · ${weight(v.size)}`),
    !v.sure && el('small', { class: 'versions-warn' }, 'זוהה רק לפי השם: אולי של מסמך אחר באותו שם'),
    el('div', { class: 'versions-acts' },
      el('button', { type: 'button', class: 'rf-btn', disabled: busy, title: 'פתיחת הגרסה כמסמך נפרד, בלי לגעת במסמך שלכם', onclick: () => view(v) }, 'לצפייה'),
      got.restore && el('button', { type: 'button', class: 'rf-btn', disabled: busy, title: 'החזרת המסמך הפתוח לגרסה הזאת', onclick: () => restore(v) }, 'שחזור')))
  function paint() {
    if (!open) return
    const none = t => [el('p', { class: 'help-none' }, t)]
    list.replaceChildren(...(!got
      ? none('קורא את רשימת הגרסאות…')
      : !got.saved
        ? none('המסמך הזה עוד לא נשמר כקובץ, ולכן אין לו גרסאות קודמות. הן מתחילות להישמר מהפתיחה הבאה שלו.')
        : [
            ...(busy ? none('רגע, הפעולה מתבצעת…') : []),
            ...(got.list.length ? got.list.map(row) : none('עוד אין גרסאות קודמות למסמך הזה.')),
            ...(got.restore ? [] : none('בגרסה הזאת של WordCraft אפשר רק לפתוח גרסה לצפייה, ולשמור אותה בשם אחר.')),
            el('p', { class: 'versions-note' }, `עותק נשמר בכל פתיחה של מסמך שהשתנה מאז העותק הקודם. עותקים לא נמחקים לבד; כל העותקים של כל המסמכים תופסים עכשיו ${weight(got.total)}, בתיקייה:`, el('br'), el('bdi', { dir: 'ltr' }, got.folder))
          ]))
  }
  const style = el('style', {}, `
    .versions-row { padding: 9px 8px; border-bottom: 1px solid #eef0f2; line-height: 1.5; }
    .versions-row b, .versions-row small { display: block; }
    .versions-row small { color: #666; }
    .roshem-panel .versions-warn, dialog .versions-warn { color: #8a4b00; }
    .versions-acts { display: flex; gap: 6px; margin-top: 5px; }
    .versions-note { padding: 10px 8px; color: #666; font-size: 12px; line-height: 1.5; overflow-wrap: anywhere; }`)
  const box = el('div', { class: 'roshem-panel', dir: 'rtl' }, style, el('h3', {}, 'גרסאות קודמות'), list)
  return {
    box,
    show() {
      open = true
      got = null
      paint()
      load()
    },
    hide: () => (open = false),
    /** התשובה של הגשר */
    fill(m) {
      got = m
      paint()
    },
    /** מסמך אחר בחלון: הרשימה הקודמת כבר לא שלו. בזמן פעולה – היא תיטען בסופה */
    changed: () => open && !busy && load()
  }
}
