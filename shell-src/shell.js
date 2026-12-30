// סביב חלונית העימוד: סרגל הצד של רושם, החלוניות והכלים שלו, והקשר לגשר (bridge/main.py).
// החלונית עצמה (pane/) היא זו של רושם אופיס, בלי שינוי, ומדברת עם הדף הזה כמו עם החלון שם
import { builder } from './dom.js'
import { openPrefs } from './prefs.js'
import { createPicker } from './fontpicker.js'
import { createPolish } from './polish.js'
import { createNotes, createCheck } from './panels.js'
import { createFind } from './find.js'
import { createTools } from './toolbox.js'
import { dates } from './tools.js'
import { Editor } from './editor.js'
import { roshemChecks } from './checks.js'
import { createData } from './stats.js'
import { createTyped } from './typed-notes.js'
import { createSplit } from './split-notes.js'
import { createHelp } from './help.js'
import { createDesk } from './desk.js'
import { createVersions } from './versions.js'

const $ = id => document.getElementById(id)
const el = builder(document)
const pane = $('pane')
// אותו שרת בכתובת אחרת, כדי שהדפדפן יריץ את העימוד בתהליך נפרד
const PANE = `http://localhost:${location.port}`

let timer = 0
const toast = text => {
  $('toast').textContent = text
  $('toast').hidden = false
  clearTimeout(timer)
  timer = setTimeout(() => ($('toast').hidden = true), Math.max(3500, text.length * 70))
}
/** @returns {Promise<boolean>} */
const ask = async message => {
  const r = await fetch('do', { method: 'POST', body: JSON.stringify(message) }).catch(() => null)
  if (r?.ok) return true
  toast(r ? await r.text() : 'אין קשר עם WordCraft')
  return false
}
/** המקלדת חוזרת לכתיבה */
const back = () => window.ipc?.postMessage('editor')

// העדפות (office-0.13: src/shared/prefs.js). ברושם אופיס התוכנה שומרת אותן לכל החלונות; כאן – הדף הזה, והחלונית מקבלת אותן
// ממנו ב־'prefs' ומחזירה כל שינוי ב־'pref'. בלי זה מה שהכלים והחלונית שומרים היה נשכח בסגירה
const PREFS = 'roshem-prefs'
const prefs = (() => {
  try {
    return JSON.parse(localStorage.getItem(PREFS)) || {}
  } catch {
    return {}
  }
})()
const keepPref = (key, value) => {
  prefs[key] = value
  localStorage.setItem(PREFS, JSON.stringify(prefs))
}
openPrefs(prefs, keepPref)

const editor = new Editor(ask)
let ready = false,
  waiting = [],
  flow = false,
  designing = false,
  folds = false, // ברציף: כל הביאורים פתוחים. ברירת המחדל של רושם אופיס – סגורים, וביאור נפתח בלחיצה על הציון שלו
  edits = 0, // כמה פעמים המסמך השתנה: החלונית יודעת לפיו אם תצוגה שחוזרים אליה עדיין מעודכנת
  issues = [],
  fonts = [],
  picker = createPicker(window, [])
const toPane = message => {
  if (ready) pane.contentWindow.postMessage(message, PANE)
  else waiting.push(message)
}
const label = s => (!s ? '' : s.main ? 'הערת שוליים' : s.name.replace(/^רושם – /, ''))

// ---------- הכלים ----------
const go = (from, to) => {
  editor.place(from, to)
  back()
}
const on = {
  editor,
  texts: () => editor.texts(),
  systems: () => editor.systems,
  label,
  fonts: () => fonts.map(f => f.name),
  issues: () => issues,
  picker: () => picker,
  toast,
  back,
  go
}
const polish = createPolish(window, {
  ...on,
  fit: (id, dir) => {
    pages(false)
    toast('מחפש ריווח מתאים…')
    toPane({ type: 'fit', id, dir })
  },
  loose: marked => {
    if (marked) pages(false)
    toPane({ type: 'loose', on: marked })
  }
})
const notes = createNotes(window, on),
  check = createCheck(window, on),
  tools = createTools(on),
  // מרושם אופיס 0.13: נתוני החיבור ומראי מקומות, הערות שהוקלדו ביד, הפרדת הערות, מדריך ושולחן ההערות
  data = createData(window, on),
  typed = createTyped(on),
  split = createSplit(on),
  help = createHelp(window),
  desk = createDesk(on),
  versions = createVersions(window, { ask, toast, back, show: d => show(d) })
const find = createFind(window, {
  ...on,
  marked: hits => toPane({ type: 'found', hits: hits.map(({ id, last, from, to }) => ({ id, last, from, to })) }),
  moved: () => {},
  closed: () => {
    openSide(null)
    back()
  }
})
// לסימון בדפי הכתיבה: כל התוצאות. לעימוד חלון החיפוש מוסר רק את הראשונות
editor.allHits = () => find.state.hits

/** לבדיקה של רושם אופיס נוספות כאן בדיקות מרושם, עם תיקון */
const more = el('div')
check.box.querySelector('.rf-list').before(more)
const runCheck = () => {
  check.run()
  more.replaceChildren(
    ...roshemChecks(editor.texts()).flatMap(g => [
      el('div', { class: 'rf-section' }, el('button', { type: 'button', class: 'rf-btn rf-fix', onclick: () => fix(g.edits) }, g.label), `${g.name} (${g.found.length})`),
      ...g.found.slice(0, 30).map(f => el('button', { type: 'button', class: 'rf-hit', onclick: () => go({ id: f.id, unit: f.from }, { id: f.id, unit: f.to }) }, f.text.trim()))
    ])
  )
}
const fix = edits => {
  const n = editor.change(edits)
  toast(n ? `תיקונים: ${n}. Ctrl+Z מבטל הכול` : 'אין מה לשנות')
}

// ---------- חלוניות ----------
const sides = {
  polish: { box: polish.box, show: polish.show, hide: polish.hide },
  notes: { box: notes.box, show: notes.show, hide: notes.hide },
  find: { box: find.box, show: () => find.show(false, editor.picked()), hide: find.hide },
  check: { box: check.box, show: runCheck, hide: () => {} },
  data: { box: data.box, show: data.show, hide: data.hide },
  versions: { box: versions.box, show: versions.show, hide: versions.hide },
  help: { box: help.box, show: help.show, hide: help.hide }
}
let side = null
function openSide(name) {
  if (side) sides[side].hide()
  side = name === side ? null : name
  $('side').hidden = !side
  $('side').replaceChildren(...(side ? [sides[side].box] : []))
  if (side) sides[side].show()
  paint()
}

// ---------- סרגל הצד ----------
const page = '<rect x="3.5" y="2.5" width="13" height="15"/>'
const ICONS = {
  pages: page + '<path d="M6 5.5h8M6 7.5h8M6 9.5h8"/><path d="M6 12.5h3.2M6 14.5h3.2M10.8 12.5H14M10.8 14.5H14"/>',
  flow: '<path d="M3.5 4h13M3.5 7h13M6 9.6h10.5M6 12h10.5M3.5 15h13M3.5 18h9"/>',
  design: '<path d="M3.5 5.5h13M3.5 10.5h13M3.5 15.5h13"/><circle cx="7" cy="5.5" r="1.8" fill="#fff"/><circle cx="13" cy="10.5" r="1.8" fill="#fff"/><circle cx="8.5" cy="15.5" r="1.8" fill="#fff"/>',
  polish: page + '<path d="M6 6h8M6 14.5h8"/><path d="M10 8v4.5M8.4 9.4L10 7.8l1.6 1.6M8.4 11.2L10 12.8l1.6-1.6"/>',
  notes: page + '<path d="M6 5.5h8M6 8h8"/><path d="M6 11.5h4"/><circle cx="12.8" cy="13.2" r="2.1"/>',
  find: '<circle cx="8.8" cy="8.8" r="5"/><path d="M12.6 12.6l4.4 4.4"/>',
  check: page + '<path d="M6.5 10l2.3 2.6L13.8 7"/>',
  data: page + '<path d="M6 14.5v-3M8.7 14.5V8M11.3 14.5v-5M14 14.5V6"/>',
  desk: '<path d="M3.5 5h13M3.5 10h13M3.5 15h8"/><circle cx="14.5" cy="15" r="1.6"/>',
  versions: '<path d="M4.2 6.6A7 7 0 1 1 3 10.4"/><path d="M3.6 3.4l.5 3.5 3.5-.5"/><path d="M10 6.2V10l2.8 1.8"/>',
  help: '<circle cx="10" cy="10" r="7"/><path d="M7.8 8a2.2 2.2 0 1 1 3.2 2c-.7.4-1 .9-1 1.6v.6"/><path d="M10 14.6v.4"/>',
  tools: '<path d="M12.8 3.2a4 4 0 0 0-4.2 5.3L3.4 13.7a1.7 1.7 0 0 0 2.5 2.5l5.2-5.2a4 4 0 0 0 5.2-4.4l-2.4 2-2.1-.5-.6-2.1z"/>',
  folds: '<path d="M3.5 4h13M3.5 7h13"/><path d="M6.5 10.5h10M6.5 13.5h10M6.5 16.5h6"/><path d="M3.3 11.2l1.4 1.4 1.4-1.4"/>',
  close: '<path d="M5 5l10 10M15 5L5 15"/>'
}
const buttons = {}
const button = (name, title, act, state) => {
  const b = el('button', { type: 'button', id: 'strip-' + name, title, 'aria-label': title, ...(state && { [state]: 'false' }), onclick: act })
  b.innerHTML = `<svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.3" aria-hidden="true">${ICONS[name]}</svg>`
  return (buttons[name] = b)
}
/** דפים או רציף @param {boolean} next */
function pages(next) {
  if (next === flow) return
  flow = next
  localStorage.setItem('roshem-shell-flow', flow ? '1' : '')
  toPane({ type: 'mode', full: false, flow, leave: false, y: null, edits })
  paint()
}
/** ברציף: כל הביאורים פתוחים, או כולם סגורים */
function allFolds() {
  folds = !folds
  localStorage.setItem('roshem-shell-folds', folds ? '1' : '')
  toPane({ type: 'notes', open: folds })
  paint()
}
const paint = () => {
  buttons.pages.setAttribute('aria-pressed', String(!flow))
  buttons.flow.setAttribute('aria-pressed', String(flow))
  buttons.folds.setAttribute('aria-pressed', String(folds))
  buttons.folds.hidden = !flow
  buttons.design.setAttribute('aria-expanded', String(designing))
  for (const name in sides) buttons[name].setAttribute('aria-expanded', String(side === name))
}
const design = () => {
  const open = !designing || flow
  pages(false)
  toPane({ type: 'design', on: open })
}
function menu() {
  const d = el('dialog', { class: 'tool' }, el('h2', {}, 'כלי טקסט'))
  const list = [
    ['ניקוי הטקסט', 'גרשיים, מקפים, רווחים, ניקוד וטעמים', tools.clean],
    ['סוגריים', 'עיצוב, הפיכה להערות ובחזרה', tools.brackets],
    ['מילים ראשונות', 'הדגשה והגדלה של תחילת הפסקאות', tools.lead],
    ['ערך למפתח העניינים', 'סימון מילים למפתח שבסוף', tools.terms],
    ['תווים מיוחדים', 'פיסוק עברי, סימנים ורווחים', tools.chars],
    ['תאריך ושעה', 'עברי ולועזי, במקום הסמן', dateMenu],
    ['הערות שהוקלדו ביד', 'סימנים כמו (א) בטקסט ורשימה בהמשך – להערות במקומן', typed.open],
    ['הפרדת ההערות למערכות', 'מסמך Word רגיל: לפי הציון, הצבע, הגופן או תחילת ההערה', split.open]
  ]
  d.append(
    el('div', { class: 'menu' }, list.map(([name, hint, act]) => el('button', { type: 'button', onclick: () => {
      d.close()
      act()
    } }, name, el('small', {}, hint)))),
    el('div', { class: 'ends' }, el('button', { type: 'button', onclick: () => d.close() }, 'סגירה'))
  )
  show(d)
}
function dateMenu() {
  const d = el('dialog', { class: 'tool' }, el('h2', {}, 'תאריך ושעה'), el('p', { class: 'scope' }, 'התאריך העברי הוא של היום האזרחי, בלי התחשבות בשקיעה'))
  d.append(
    el('div', { class: 'menu' }, dates().map(t => el('button', { type: 'button', onclick: () => {
      d.close()
      if (!editor.insert(t)) toast('יש להעמיד את הסמן במקום שבו התאריך ייכתב')
      back()
    } }, t))),
    el('div', { class: 'ends' }, el('button', { type: 'button', onclick: () => d.close() }, 'סגירה'))
  )
  show(d)
}
const show = d => {
  d.addEventListener('close', () => d.remove())
  document.body.append(d)
  d.showModal()
}
$('strip').append(
  button('pages', 'עמודים, כמו שיודפסו', () => pages(false), 'aria-pressed'),
  button('flow', 'רציף: בלי עמודים, וכל ביאור נפתח בלחיצה על הציון (Ctrl+F8)', () => pages(true), 'aria-pressed'),
  button('folds', 'ביאורים פתוחים: לפתוח את כל הביאורים ברציף, או לסגור אותם', allFolds, 'aria-pressed'),
  button('design', 'עיצוב העימוד', design, 'aria-expanded'),
  el('hr'),
  button('polish', 'ליטוש העמוד: פסקאות, שורות ואותיות פתיחה', () => openSide('polish'), 'aria-expanded'),
  button('notes', 'רשימת ההערות', () => openSide('notes'), 'aria-expanded'),
  button('find', 'חיפוש והחלפה, גם בהתעלמות מניקוד', () => openSide('find'), 'aria-expanded'),
  button('check', 'בדיקה לפני הדפסה', () => openSide('check'), 'aria-expanded'),
  button('data', 'נתוני החיבור ומראי מקומות', () => openSide('data'), 'aria-expanded'),
  button('desk', 'שולחן ההערות', desk.open),
  button('tools', 'כלי טקסט', menu),
  button('versions', 'גרסאות קודמות של המסמך', () => openSide('versions'), 'aria-expanded'),
  button('help', 'מדריך (F1)', () => openSide('help'), 'aria-expanded')
)
flow = !!localStorage.getItem('roshem-shell-flow')
folds = !!localStorage.getItem('roshem-shell-folds')
paint()
new ResizeObserver(() => document.body.classList.toggle('narrow', document.body.clientWidth < 760)).observe(document.body)

// ---------- מהחלונית ----------
addEventListener('message', async e => {
  if (e.origin !== PANE || e.source !== pane.contentWindow) return
  const m = e.data
  if (m.type === 'ready') {
    ready = true
    toPane({ type: 'prefs', all: prefs })
    toPane({ type: 'mode', full: false, flow, leave: false, y: null, edits })
    if (folds) toPane({ type: 'notes', open: true })
    waiting.splice(0).forEach(toPane)
  } else if (m.type === 'pref') {
    openPrefs({ [m.key]: m.value }, keepPref)
    keepPref(m.key, m.value)
  } else if (m.type === 'move-mark') {
    // עריכה בעמוד המעומד (features/page-edit): הציון של הערה נגרר למקום אחר
    if (!editor.moveMarkTo(m.note, m.to)) toast('אפשר לגרור כאן רק ציון של הערה')
  } else if (m.type === 'resize-image' || m.type === 'resize-columns') {
    // ידית של תמונה, או קו בין עמודות בטבלה: הגשר הופך את זה לפקודה אחת של WordCraft
    if (!editor.busy) editor.act({ type: m.type, at: m.at, by: m.by })
  } else if (m.type === 'header') {
    editor.act({ type: 'header', top: !!m.top })
    back()
  } else if (m.type === 'template' || m.type === 'left') {
    // התבנית שנבחרה נשמרת בהגדרות (settings), והגובה של הסמן שייך לחלון של רושם אופיס – אין כאן מה לעשות
  } else if (m.type === 'place') go(m.anchor, m.head)
  else if (m.type === 'menu') {
    if (m.anchor) go(m.anchor)
  } else if (m.type === 'pages') {
    if (m.issues) issues = m.issues
  } else if (m.type === 'image') {
    // לחלונית אין גישה לקובצי המסמך, ולכן התמונה נשלחת אליה
    // תמונה מהמסמך (media/), או פריט ש־WordCraft מצייר בשבילה (object/: צורה, תרשים, EMF)
    const [, kind, name] = m.src.match(/^(media|object)\/([^/]+)$/) || [],
      r = kind && (await fetch(kind + '/' + encodeURIComponent(name)).catch(() => null))
    if (r?.ok) toPane({ type: 'image', src: m.src, blob: await r.blob() })
  } else if (m.type === 'settings') ask({ type: 'settings', text: m.text, quiet: !!m.quiet })
  else if (m.type === 'resend') ask({ type: 'resend' })
  else if (m.type === 'save') ask({ type: 'save' })
  else if (m.type === 'close') ask({ type: 'hide' })
  else if (m.type === 'toggle') m.mode === 'kind' ? pages(!flow) : ask({ type: 'hide' })
  else if (m.type === 'form') {
    designing = m.on
    paint()
  } else if (m.type === 'say') toast(m.text)
  else if (m.type === 'fitted') polish.fitted(m)
  else if (m.type === 'find') {
    if (side !== 'find') openSide('find')
    find.show(m.replace, editor.picked())
  } else if (m.type === 'template-save' || m.type === 'template-drop') ask(m)
  else if (m.type === 'share') (await ask(m)) && toast('התבנית נשמרה בתיקיית ההורדות')
})

// ---------- מהגשר ----------
let names = new Map()
/** מערכת שקיבלה שם אחר ב־WordCraft: ההגדרות שלה בעימוד שמורות לפי השם */
const renamed = systems => {
  const next = new Map(systems.map(s => [s.id, s.name]))
  for (const [id, name] of next) if (names.has(id) && names.get(id) !== name) toPane({ type: 'renamed', from: names.get(id), to: name })
  names = next
}
const events = new EventSource('events')
events.onmessage = e => {
  const m = JSON.parse(e.data)
  if (m.type === 'document') {
    window.RoshemShell.sent = m.at
    if (m.data.whole && !m.again) names = new Map()
    if (!m.again) edits++ // שליחה חוזרת (resend) היא אותו מסמך
    renamed(m.data.systems)
    editor.read(m.data)
    editor.edition = m.edition
    toPane({ type: 'document', data: { ...m.data, flow, again: !!m.again, edits } })
    notes.changed()
    polish.changed()
    find.changed()
    data.changed()
    desk.changed()
    // מסמך Word שנפתח עכשיו, וההערות שלו נראות כמו כמה מערכות
    if (m.data.whole && !m.again) {
      versions.changed()
      const hint = split.hint()
      if (hint) toast(hint)
    }
  } else if (m.type === 'caret') {
    editor.sel = m.sel
    toPane(m)
    notes.changed()
    polish.changed()
  } else if (m.type === 'settings' || m.type === 'templates') toPane(m)
  else if (m.type === 'versions') versions.fill(m)
  else if (m.type === 'fonts') {
    fonts = m.list
    picker = createPicker(window, fonts)
    toPane(m)
  } else if (m.type === 'error') toast(m.text)
  else if (m.type === 'closed') events.close()
}
// תבנית שנשמרה בינתיים בתוכנה אחרת של רושם
addEventListener('focus', () => ask({ type: 'templates' }))
// חלונית סגורה לא מעמדת; תפריט שמסתיר אותה לרגע לא עוצר עימוד
let hidden = 0
document.addEventListener('visibilitychange', () => {
  clearTimeout(hidden)
  if (document.hidden) hidden = setTimeout(() => toPane({ type: 'awake', on: false }), 2000)
  else toPane({ type: 'awake', on: true })
})
addEventListener('keydown', e => {
  if (e.code === 'F1') {
    e.preventDefault()
    openSide('help')
  } else if (e.code === 'F8') {
    e.preventDefault()
    e.ctrlKey ? pages(!flow) : ask({ type: 'hide' })
  } else if ((e.ctrlKey || e.metaKey) && e.code === 'KeyS' && !e.altKey && !e.shiftKey) {
    e.preventDefault()
    ask({ type: 'save' })
  }
})

window.RoshemShell = { editor, find, sent: 0, pages, openSide }
pane.src = PANE + location.pathname.replace(/[^/]*$/, '') + 'pane/index.html'
