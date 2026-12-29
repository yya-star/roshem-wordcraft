// SPDX-License-Identifier: AGPL-3.0-only
// העימוד: מקבל מהעורך את מה שהשתנה, מעמד במנוע של רושם, ומציג את העמודים שליד המסך – לצד הכתיבה, או במקומה
import { openPrefs } from '../shared/prefs.js'
import { Book, buildMeta, looksOf } from './book.js'
import { Settings } from './settings.js'
import { createBar } from '../features/templates/pane/designs.js'
import { buildForm } from '../features/design-form/pane/form.js'
import { Cursor } from './cursor.js'
import { pageHeads } from './heads.js'
import { imposeBooklet } from '../features/print/pane/booklet.js'
import { pressSheets, pressMargin } from '../features/print/pane/press.js'
import { markLoose, clearLoose } from '../features/page-polish/pane/loose.js'
import { pageLabel } from 'roshem/layout/engine/pages.js'
import { MarkDrag } from '../features/page-edit/pane/marks.js'
import { Handles } from '../features/page-edit/pane/handles.js'
import { flowLine } from '../features/view-switch/pane/folds.js'
import { createPicker } from '../shared/fontpicker.js'
import { layoutDocument } from 'roshem/layout/choose.js'
import { mountPages, nearScreen, drawNear, drawAll } from 'roshem/ui/pages/linepages.js'
import { userPrefs } from 'roshem/ctx/prefs.js'
import { MM } from 'roshem/util.js'

userPrefs.prefs = { layoutEngine: 'lines', linesSides: 'on', bookFill: 'on' }

const $ = id => document.getElementById(id)
const HOST = `http://127.0.0.1:${location.port}`
// העימוד יושב בתוך העורך, והחלון של רושם הוא זה שמעל שניהם
const send = message => top.postMessage(message, HOST)

const settings = new Settings((text, quiet) => send({ type: 'settings', text, quiet }), send)
// לכל תצוגה חיבור ומדידות משלה, וכך המעבר ביניהן מחשב רק את מה שהשתנה בינתיים
const ask = src => send({ type: 'image', src })
const paged = { book: new Book(ask), reuse: {}, measure: null },
  strip = { book: new Book(ask, paged.book.images), reuse: {}, measure: null }
strip.book.strip = true
let view = paged,
  book = paged.book
let meta = null,
  result = null,
  running = false,
  again = false,
  awake = true, // כשהחלונית סגורה לא מעמדים; מה שהשתנה נאסף, ומעומד בפתיחה
  turn = 0,
  at = null, // הפסקה של הסמן
  full = false, // העמודים במקום הכתיבה
  flow = false, // תצוגה רציפה, בלי עמודים
  zoom = { type: 1, percent: 100 } // כמו שנבחר בשורת המצב של העורך

const wrap = $('pages'),
  scroll = $('scroll')
let picker = createPicker(window, []),
  fontNames = null // הגופנים שבמחשב
const cursor = new Cursor(scroll, wrap, book, () => result, send)
const handles = new Handles(scroll, cursor, send)
new MarkDrag(scroll, cursor, send)
/** ביאור נפתח או נסגר בתצוגה הרציפה */
function refold() {
  book.join()
  typing = false
  paginate()
}
cursor.fold = id => {
  const open = book.folds.toggle(id),
    note = book.owner(id)
  refold()
  // ביאור שנפתח – הסמן בו; נסגר והסמן היה בתוכו – חוזר אל הציון
  if (open) send({ type: 'place', anchor: note })
  else if (cursor.sel?.head.id === note.id) send({ type: 'place', anchor: book.marks.get(id) || book.marks.get(note.id) })
}

function fit() {
  if (!meta) return
  // ברציף האותיות באותו גודל כמו בעמודים, ולא לפי הרוחב של הרצועה
  const wide = (scroll.clientWidth - 30) / ((flow ? settings.paper(book.page)[0] : meta.layout.page.w) * MM),
    high = (scroll.clientHeight - 30) / (meta.layout.page.h * MM)
  const scale = !full ? Math.min(1.6, wide) : zoom.type === 1 ? Math.min(3, wide) : zoom.type === 2 ? high : zoom.percent / 100
  wrap.style.setProperty('--zoom', Math.max(0.2, scale))
  // העמוד ממוקם בתוך המסגרת שלו ולא מותח אותה, ולכן המידה שלה נקבעת כאן
  wrap.style.setProperty('--w', meta.layout.page.w * MM + 'px')
  wrap.style.setProperty('--h', meta.layout.page.h * MM + 'px')
}

/** תוצאה של המנוע הקודם באותה צורה של מנוע השורות: כל העמודים כבר מצוירים */
function previousResult(r, stage) {
  const style = document.createElement('style')
  style.textContent = [...stage.querySelectorAll('style')].map(x => x.textContent).join('\n')
  const pages = [...stage.querySelectorAll('.page')]
  return {
    ...r,
    engine: 'previous',
    style,
    pages,
    draw: () => false,
    pageOf: id => {
      const i = pages.findIndex(p => p.querySelector(`[data-bid="${CSS.escape(id)}"]`))
      return i < 0 ? null : i
    }
  }
}

let hold = null // הגובה שהסמן היה בו לפני מעבר בין תצוגות
let numbered = 0 // העימוד שהמפתח שלו כבר קיבל מספרים
let retried = 0 // העימוד שכבר נוסה פעם שנייה
let typing = false // השינוי האחרון הוא רק בטקסט של פסקאות קיימות
async function paginate() {
  again = true
  // בהקלדה רצופה עימוד שהתחיל מסיים, והבא מתחיל אחריו; אחרת בחיבור ארוך העמוד היה מתעדכן רק בהפסקה
  if (!running || !typing) turn++
  typing = false
  if (running || !awake || !book.doc) return
  running = true
  while (again) {
    again = false
    const mine = turn,
      start = performance.now()
    $('state').textContent = 'מעמד…'
    try {
      fit()
      // מה שמנוע השורות לא מכיר עובר למנוע הקודם, שמעמד הכול מחדש ומודד בתוך הדף. בחיבור ארוך עדיף להתחיל אותו
      // רק כשיש הפסקה בהקלדה
      if (result?.engine === 'previous' && result.ms > 300) {
        await new Promise(done => setTimeout(done, Math.min(1500, result.ms)))
        if (mine !== turn) continue
      }
      const stage = document.createElement('div')
      for (const other of [paged, strip]) if (other !== view) other.measure?.remove()
      if (view.measure) $('measure').append(view.measure)
      $('measure').append(stage)
      book.takeReplaced()
      const r = await layoutDocument(book.doc, meta, (view.measure ||= $('measure').appendChild(document.createElement('div'))), stage, {
        reuse: view.reuse,
        stale: () => mine !== turn,
        progress: n => mine === turn && typeof n === 'number' && ($('state').textContent = `מעמד… ${n} עמ׳`),
        lazy: nearScreen(scroll, wrap, (meta.layout.page.h * MM * scroll.clientWidth) / (meta.layout.page.w * MM))
      })
      if (mine !== turn) {
        stage.remove()
        continue
      }
      result = r.engine === 'lines' ? r : previousResult(r, stage)
      pageHeads(result.pages, meta, book.page, result.pageOf)
      stage.remove()
      result.ms = performance.now() - start
      const follow = cursor.inView() // השורה שכותבים בה יכולה לעבור לעמוד אחר. מי שגלל ממנה נשאר במקומו
      mountPages(wrap, result)
      drawNear(scroll, wrap, result)
      cursor.mounted(book.takeReplaced(), follow)
      trim()
      handles.mounted()
      if (hold !== null) cursor.toHeight(hold)
      hold = null
      if (loose) markLoose(wrap)
      mark()
      // מספרי העמודים במפתח המקורות ידועים רק עכשיו. הוא בסוף, ולכן פעם שנייה מספיקה
      if (!flow && book.wants.sources && numbered !== mine && book.sources.number(id => {
        const p = result.pageOf(id)
        return p == null ? '' : pageLabel(meta, p)
      })) {
        numbered = mine
        book.join()
        again = true
        continue
      }
      const notes = [`${result.pages.length} עמ׳`]
      if (book.missing) notes.push(book.missing === 1 ? 'פריט אחד לא מוצג' : `${book.missing} פריטים לא מוצגים`)
      $('state').textContent = notes.join(' · ')
      send({ type: 'pages', count: result.pages.length, page: page < 0 ? 0 : page, flow, issues: flow ? null : (r.issues || []).map(i => `עמ׳ ${i.page + 1}: ${i.msg}`) })
      $('state').title = (book.missing ? 'צורה או תמונה שהעורך לא הצליח לצייר\n' : '') + (r.issues?.map(i => `עמ׳ ${i.page + 1}: ${i.msg}`).join('\n') || '')
      window.RoshemPane.last = { ms: Math.round(performance.now() - start), at: performance.timeOrigin + performance.now(), turn: mine, pages: result.pages.length, reused: r.timing?.reused, second: retried === mine }
    } catch (e) {
      if (mine !== turn) continue
      // עימוד שנקטע באמצע המדידה יכול להשאיר מדידה חלקית, והבא אחריו נכשל עליה. אחרי תקלה המנוע מודד הכול מחדש, ולכן מנסים פעם שנייה
      if (retried !== mine) {
        retried = mine
        again = true
        continue
      }
      console.error(e)
      $('state').textContent = 'העימוד נכשל: ' + e.message
    }
  }
  running = false
}

/** העמוד של הסמן: מסומן, ונגלל לתוך המסך רק כשעברו עמוד */
let page = -1
function mark() {
  if (!at || !result?.pageOf) return
  const spot = cursor.spot(cursor.sel?.head),
    to = (spot && result.pageOf(spot.id, spot.pos)) ?? result.pageOf(at)
  if (to == null || to === page) return
  page = to
  send({ type: 'pages', count: result.pages.length, page })
  if (cursor.sel) return // הסמן עצמו מצויר, והגלילה הולכת אחריו
  const shell = wrap.querySelectorAll(':scope > .sheet-shell')[to]
  const box = shell?.getBoundingClientRect(),
    view = scroll.getBoundingClientRect()
  if (box && (box.bottom < view.top + 80 || box.top > view.bottom - 80)) shell.scrollIntoView({ block: 'start' })
}

const rebuild = () => {
  book.setLineHeight(flow ? flowLine(book.base) : settings.values.lh)
  book.want(settings.values, flow, flow ? looksOf(book, settings) : {})
  userPrefs.prefs.spaceShrink = settings.values.shrink ? 'on' : 'off'
  userPrefs.prefs.colGrid = settings.values.colGrid ? 'on' : 'off'
  if (book.doc) meta = buildMeta(book, settings, flow)
}
const form = () => buildForm($('form'), settings, book, picker, { changed, close: () => toggle(false) })
function changed(again) {
  rebuild()
  bar.paint()
  paginate()
  if (again) form()
}

// ריווח האותיות שמקצר או מאריך את הפסקה בשורה, לפי העימוד עצמו
const STEP = 3,
  MOST = 42
async function fitLine(id, dir) {
  const rest = async () => {
    do await new Promise(done => setTimeout(done, 15))
    while (running)
  }
  const lines = () => {
    const parts = (book.nodes.get(id) || []).filter(n => n.isTextblock)
    return parts.reduce((sum, n) => {
      const from = result.pageOf(n.attrs.id, 0),
        to = result.pageOf(n.attrs.id, n.content.size) ?? from
      for (let i = from; from != null && i <= to; i++) result.draw(i)
      return sum + wrap.querySelectorAll(`.flow-piece[data-flow-id="${CSS.escape(n.attrs.id)}"] .ln`).length
    }, 0)
  }
  await rest()
  const start = book.nodes.get(id)?.find(n => n.isTextblock)?.attrs.track || 0,
    base = result?.pageOf ? lines() : 0
  let found = null
  for (let t = start + dir * STEP; base && found === null && Math.abs(t) <= MOST; t += dir * STEP) {
    book.track(id, t)
    await paginate()
    await rest()
    if (dir < 0 ? lines() < base : lines() > base) found = t
  }
  if (found === null && base) {
    book.track(id, start)
    paginate()
  }
  send({ type: 'fitted', id, dir, track: found })
}

let shown = ''
function systems() {
  const state = JSON.stringify([book.page, book.heads, ...book.systems.map(s => [s.id, s.name, s.color, s.font, s.size])])
  if (state === shown) return
  shown = state
  rebuild()
  if (!$('form').hidden) form()
}
let waiting = null // הטופס מחכה שהחלונית תשנה את הרוחב
function toggle(on) {
  $('design').setAttribute('aria-expanded', String(on))
  const show = () => {
    if (waiting) {
      clearTimeout(waiting.timer)
      removeEventListener('resize', waiting.show)
      waiting = null
    }
    $('form').hidden = !on
    document.body.classList.toggle('designing', on)
  }
  if (waiting) waiting.show()
  send({ type: 'form', on })
  if (full) return show()
  // הטופס והרוחב של החלונית מתחלפים באותו רגע, וכך העמוד לא קופץ לגודל אחר ובחזרה
  waiting = { show, timer: setTimeout(show, 150) }
  addEventListener('resize', show)
}

const template = value => {
  settings.pick(value)
  send({ type: 'template', value: settings.picked })
  changed(!$('form').hidden)
}
const design = on => {
  if (on === ($('design').getAttribute('aria-expanded') === 'true')) return
  if (on) form()
  toggle(on)
}
$('design').onclick = () => design($('design').getAttribute('aria-expanded') !== 'true')
$('close').onclick = () => send({ type: 'close' })
const printOn = (w, h) => {
  const s = document.createElement('style')
  s.textContent = `@page { size: ${w}mm ${h}mm; margin: 0 }`
  document.head.append(s)
  print()
  s.remove()
}
/** בתצוגה רציפה: כל קטע נגמר איפה שהטקסט שלו נגמר, ולא נשאר רווח לפני הבא */
function trim() {
  for (const shell of wrap.querySelectorAll(':scope > .sheet-shell')) {
    const page = flow && shell.querySelector('.page'),
      parts = page ? [...page.querySelectorAll('.ln, table, figure, .divider, hr')] : []
    if (!parts.length) {
      shell.style.height = ''
      continue
    }
    const top = page.getBoundingClientRect().top,
      zoom = page.getBoundingClientRect().width / page.offsetWidth || 1
    shell.style.height = Math.ceil((Math.max(...parts.map(e => e.getBoundingClientRect().bottom)) - top) / zoom) + 6 + 'px'
  }
}

/** מחכה שהעימוד יהיה מעודכן */
const settled = async () => {
  do await new Promise(done => setTimeout(done, 30))
  while (running || again)
}
const printPages = async () => {
  await settled()
  if (!result) return
  drawAll(result)
  printOn(...settings.paper(book.page))
}
const printBooklet = async () => {
  await settled()
  if (!result) return
  drawAll(result)
  const [w, h] = settings.paper(book.page)
  imposeBooklet($('sheets'), [...wrap.querySelectorAll(':scope > .sheet-shell')], w, h)
  document.body.classList.add('booklet')
  printOn(w * 2, h)
  document.body.classList.remove('booklet')
  $('sheets').replaceChildren()
}
const printPress = async bleed => {
  await settled()
  if (!result) return
  drawAll(result)
  const [w, h] = settings.paper(book.page),
    m = 2 * pressMargin(bleed)
  pressSheets($('sheets'), [...wrap.querySelectorAll(':scope > .sheet-shell')], w, h, bleed)
  document.body.classList.add('booklet')
  printOn(w + m, h + m)
  document.body.classList.remove('booklet')
  $('sheets').replaceChildren()
}
let loose = false // שורות מרווחות מסומנות
// תבנית נשמרת תמיד לפי העמודים, גם כשרואים את התצוגה הרציפה
const inOrder = () => [...paged.book.systems].sort((a, b) => a.main - b.main)
const metaOf = s => buildMeta(paged.book, s)
const bar = createBar(settings, {
  template,
  keep: name => settings.saveAs(name, metaOf(settings), inOrder()),
  add: file => settings.library.add(file).map(r => settings.keep(r, metaOf, inOrder())),
  hasFont: name => !fontNames || fontNames.has(name) || [...document.fonts].some(f => f.family.replace(/["']/g, '') === name),
  used() {
    send({ type: 'template', value: settings.picked })
    changed(!$('form').hidden)
  },
  share: (name, text) => send({ type: 'share', name, text }),
  say: text => send({ type: 'say', text }),
  print: printPages,
  booklet: printBooklet,
  press: printPress
})
scroll.onscroll = () => {
  if (!drawNear(scroll, wrap, result)) return
  trim()
  if (loose) markLoose(wrap)
  if (cursor.sel) cursor.draw()
  if (cursor.hits?.length) cursor.found(cursor.hits)
}
new ResizeObserver(() => {
  resized()
}).observe(scroll)

function resized() {
  fit()
  drawNear(scroll, wrap, result)
  cursor.draw()
}

window.RoshemPane = { last: null, get book() { return book }, cursor, get result() { return result }, get at() { return [at, page] }, settings }

/** התמונה ככתובת שהמנוע מקבל. בתוך שורה הוא מקבל רק תמונת פיקסלים, ולכן תמונה וקטורית מצוירת */
async function dataUrl(blob) {
  if (/^image\/(png|jpe?g|gif|webp)$/.test(blob.type))
    return new Promise(done => {
      const reader = new FileReader()
      reader.onload = () => done(reader.result)
      reader.readAsDataURL(blob)
    })
  const img = new Image(),
    from = URL.createObjectURL(blob)
  img.src = from
  try {
    await img.decode()
    const c = document.createElement('canvas'),
      grow = Math.max(1, 1600 / (img.naturalWidth || 1600))
    c.width = (img.naturalWidth || 1600) * grow
    c.height = (img.naturalHeight || 1600) * grow
    c.getContext('2d').drawImage(img, 0, 0, c.width, c.height)
    return c.toDataURL('image/png')
  } catch {
    return null
  } finally {
    URL.revokeObjectURL(from)
  }
}

addEventListener('message', e => {
  if (e.origin !== HOST || e.source !== top) return
  const m = e.data
  if (m.type === 'prefs') {
    openPrefs(m.all, (key, value) => send({ type: 'pref', key, value }))
    settings.recall()
    return
  }
  if (m.type === 'to-file') {
    // נטען רק כשצריך: הקריאה של Word גדולה
    import('../features/roshem-files/pane/export.js')
      .then(x => x.toFile(m.kind, m.docx, { title: m.title, look: metaOf(settings), settings, systems: inOrder() }))
      .then(r => send({ type: 'made-file', id: m.id, ...r }), e => {
        console.error(e)
        send({ type: 'made-file', id: m.id, error: e.message })
      })
    return
  }
  if (m.type === 'settings') {
    settings.open(m.text)
    for (const v of [paged, strip]) {
      if (v === paged) v.book.setLineHeight(settings.values.lh)
      v.book.title = m.title
    }
    bar.paint()
    send({ type: 'template', value: settings.picked })
  } else if (m.type === 'templates') {
    settings.library.load(m.list)
    if (book.doc) settings.moveOld(metaOf, inOrder())
    bar.paint()
  } else if (m.type === 'fonts') {
    picker = createPicker(window, m.list)
    fontNames = new Set(m.list.map(f => f.name || f))
  } else if (m.type === 'document') {
    if (m.data.flow !== flow) return // נשלח לפני שהתצוגה התחלפה
    view.edits = m.data.edits // עד איזה שינוי במסמך התצוגה הזו מעודכנת
    if (flow) book.looks = looksOf({ systems: m.data.systems }, settings)
    book.apply(m.data)
    // עברו לרציף כשהסמן בתוך ביאור: הוא נפתח
    if (flow && m.data.whole && book.folds.reveal(cursor.sel?.head, book)) book.join()
    typing = !m.data.whole && !m.data.order
    systems()
    if (m.data.whole) rebuild()
    if (awake && !m.data.whole) cursor.changed(book.fresh)
    paginate()
  } else if (m.type === 'caret') {
    at = m.id
    cursor.sel = m.sel
    if (!awake) return
    if (flow && book.folds.reveal(m.sel?.head, book)) refold()
    if (m.sel) cursor.set(m.sel)
    else cursor.draw()
    mark()
  } else if (m.type === 'move') {
    if (awake) cursor.move(m.key, m.shift)
    return
  } else if (m.type === 'notes') {
    strip.book.folds.setAll(m.open)
    if (flow && book.doc) refold()
    return
  } else if (m.type === 'goal') cursor.goal = null
  else if (m.type === 'mode') {
    const y = m.y ?? cursor.height()
    full = m.full
    document.body.classList.toggle('full', full)
    const other = flow !== !!m.flow
    let same = false // במסמך לא השתנה כלום מאז שהתצוגה הזו הוצגה, ואין צורך לקרוא אותו שוב
    if (other) {
      // הפסקאות עצמן נבנות אחרת, ולכן המסמך נשלח שוב ומעומד כשהוא מגיע
      flow = !!m.flow
      view = flow ? strip : paged
      cursor.book = book = view.book
      document.body.classList.toggle('flow', flow)
      turn++
      again = false
      if (book.doc && view.edits === m.edits) same = true
      else send({ type: 'resend' })
    }
    if (same) {
      book.fresh.clear()
      if (flow) {
        book.looks = looksOf(book, settings)
        book.folds.reveal(cursor.sel?.head, book)
        book.join()
      }
      typing = false
      systems()
      rebuild()
      paginate()
    }
    // יוצאים אל דפי הכתיבה: הסמן שם יעמוד באותו גובה
    if (m.leave) send({ type: 'left', y })
    resized()
    cursor.follow = true
    if (other || !awake) hold = y
    else if (y !== null) cursor.toHeight(y)
    cursor.draw()
  } else if (m.type === 'zoom') {
    zoom = { type: m.zoom, percent: m.percent }
    if (full) resized()
  } else if (m.type === 'template') template(m.value)
  else if (m.type === 'design') design(m.on)
  else if (m.type === 'print') printPages()
  else if (m.type === 'booklet') printBooklet()
  else if (m.type === 'loose') {
    loose = m.on
    if (loose && result) drawAll(result)
    const n = loose ? markLoose(wrap) : clearLoose(wrap)
    if (loose) send({ type: 'say', text: !n ? 'אין שורות מרווחות מדי' : n === 1 ? 'סומנה שורה מרווחת אחת' : `סומנו ${n} שורות מרווחות` })
  } else if (m.type === 'fit') fitLine(m.id, m.dir)
  else if (m.type === 'found') cursor.found(m.hits)
  else if (m.type === 'awake') {
    if (m.on === awake) return
    awake = m.on
    if (awake) paginate()
    else turn++ // עימוד שרץ עכשיו נעצר
  } else if (m.type === 'image') {
    // המנוע מקבל רק תמונה שמוטמעת בכתובת עצמה
    dataUrl(m.blob).then(url => {
      for (const v of [paged, strip]) if (v.book.doc) v.book.addImage(m.src, url)
      paginate()
    })
  } else if (m.type === 'renamed') {
    settings.rename(m.from, m.to)
  }
})
send({ type: 'ready' })

addEventListener('keydown', e => {
  if (e.code === 'F8') {
    e.preventDefault()
    return send({ type: 'toggle', mode: e.ctrlKey ? 'kind' : e.shiftKey ? 'side' : 'view' })
  }
  if ((e.ctrlKey || e.metaKey) && !e.altKey && !e.shiftKey && ['KeyF', 'KeyH'].includes(e.code)) {
    e.preventDefault()
    return send({ type: 'find', replace: e.code === 'KeyH' })
  }
  if (e.code !== 'KeyS' || !(e.ctrlKey || e.metaKey) || e.altKey || e.shiftKey) return
  e.preventDefault()
  send({ type: 'save' })
})
