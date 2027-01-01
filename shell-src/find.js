// חיפוש והחלפה בסרגל הצד. מחליף את find.js של רושם אופיס 0.13: אותו חלון, עם האפשרויות של המנוע המשותף
import { pref, setPref } from './prefs.js'
import { builder, select } from './dom.js'
import { FIND_SPECIALS, REPLACE_SPECIALS, PatternError, isWild, search, invalid, active, replaceEdits } from './match.js'

const SHOWN = 200 // תוצאות ברשימה
const MARKED = 3000 // תוצאות שמסומנות על הדף

/**
 * @param {any} frame החלון של העורך
 * @param {{ editor: any, texts: (look?: boolean) => any[], systems: () => any[], label: (s: any) => string, fonts: () => string[], marked: (hits: any[]) => void, moved: () => void, toast: (t: string) => void, closed: () => void }} on
 */
export function createFind(frame, on) {
  const el = builder(frame.document),
    { editor } = on
  const kept = JSON.parse(pref('roshem-find') || 'null') || {}
  const o = { nikud: true, punct: false, finals: false, word: false, cs: false, prefix: false, suffix: false, space: false, forms: false, sounds: false, wild: false, controls: false, regex: false, ...kept, where: '', fmt: {} }
  const look = {} // העיצוב שההחלפה נותנת
  let hits = [],
    cur = -1,
    open = false,
    timer = 0

  const field = (placeholder, enter) => {
    const i = el('input', { type: 'text', dir: 'auto', placeholder, 'aria-label': placeholder, class: 'rf-input', spellcheck: false, autocomplete: 'off' })
    i.addEventListener('keydown', e => {
      if (e.key === 'Enter') enter(e)
      else if (e.key === 'Escape') on.closed()
      else return
      e.preventDefault()
      e.stopPropagation()
    })
    return i
  }
  const q = field('חיפוש', e => step(e.shiftKey ? -1 : 1)),
    r = field('החלפה ב…', () => replaceOne())
  q.addEventListener('input', () => later(120))

  /** הוספת סימן מיוחד במקום הסמן שבשדה */
  const specials = (input, list) => {
    const s = select(el, [['', 'מיוחד'], ...list.map(([group, items]) => [group, items.map(([code, name]) => [code, `${name}  ${code}`])])], '', null, { class: 'rf-special', title: 'סימנים מיוחדים', 'aria-label': 'סימנים מיוחדים' })
    s.addEventListener('change', () => {
      const code = s.value
      s.value = ''
      if (list === FIND_SPECIALS && isWild(code) && !o.wild) turn('wild', true)
      input.setRangeText(code, input.selectionStart, input.selectionEnd, 'end')
      input.focus()
      input.dispatchEvent(new frame.Event('input'))
    })
    return s
  }
  const button = (text, title, act, more = {}) => el('button', { type: 'button', class: 'rf-btn', title, onclick: act, ...more }, text)
  const ticks = {}
  const tick = (key, text, title) =>
    el('label', { class: 'rf-tick', title }, (ticks[key] = el('input', { type: 'checkbox', onchange: e => {
      turn(key, e.target.checked)
      run()
    } })), text)
  function turn(key, on) {
    o[key] = on
    // שתי שפות של תבניות, ורק אחת מהן פועלת
    if (on && key === 'wild') o.regex = false
    if (on && key === 'regex') o.wild = false
    shownTicks()
    const { where, fmt, ...keep } = o
    setPref('roshem-find', JSON.stringify(keep))
  }
  /** מה שלא פועל בתבנית או בביטוי רגולרי אי אפשר לסמן */
  function shownTicks() {
    for (const k in ticks) {
      ticks[k].checked = o[k]
      ticks[k].disabled = (o.wild && !['nikud', 'wild', 'controls', 'regex'].includes(k)) || (o.regex && !['word', 'cs', 'wild', 'regex'].includes(k))
    }
    // סימני התבנית מתהפכים בשדה מימין לשמאל, וקשה לקרוא את הסדר שלהם
    for (const input of [q, r]) input.dir = o.wild ? 'ltr' : 'auto'
  }

  const count = el('span', { class: 'rf-count', role: 'status' }),
    list = el('div', { class: 'rf-list' }),
    where = el('select', { class: 'rf-where', 'aria-label': 'איפה לחפש', onchange: e => {
      o.where = e.target.value
      run()
    } }),
    format = el('div', { class: 'rf-format', hidden: true }),
    formatButton = button('עיצוב', 'חיפוש לפי עיצוב, והחלפה בעיצוב', () => {
      format.hidden = !format.hidden
      if (!format.hidden) buildFormat()
      shownFormat()
    }, { class: 'rf-btn rf-toggle' })
  const replaceRow = el('div', { class: 'rf-replace' }, el('div', { class: 'rf-row' }, r, specials(r, REPLACE_SPECIALS)), el('div', { class: 'rf-row' }, button('החלפה', 'החלפת התוצאה המסומנת ומעבר לבאה (Enter)', () => replaceOne()), button('החלפת הכול', 'כל התוצאות בפעולה אחת, ש־Ctrl+Z מבטל', () => replaceAll())))
  const tabs = [
    ['חיפוש', false, 'חיפוש (Ctrl+F)'],
    ['החלפה', true, 'חיפוש והחלפה (Ctrl+H)']
  ].map(([name, replace, title]) => el('button', { type: 'button', role: 'tab', class: 'rf-tab', title, onclick: () => {
    setReplace(replace)
    ;(replace && q.value ? r : q).focus()
  } }, name))
  const box = el(
    'div',
    { class: 'roshem-panel rf', role: 'search', dir: 'rtl' },
    el('div', { class: 'rf-head' }, el('span', { role: 'tablist' }, tabs), button('✕', 'סגירה (Esc)', () => on.closed(), { class: 'rf-close' })),
    el('div', { class: 'rf-row' }, q, specials(q, FIND_SPECIALS)),
    replaceRow,
    el('div', { class: 'rf-row' }, where, formatButton),
    format,
    el(
      'div',
      { class: 'rf-ticks' },
      tick('nikud', 'התעלמות מניקוד'),
      tick('punct', 'התעלמות מפיסוק', 'רש"י ימצא גם רשי ורש״י'),
      tick('finals', 'סופיות כרגילות', 'מלך ימצא גם מלכ, ולהפך'),
      tick('word', 'מילה שלמה'),
      tick('cs', 'רישיות באנגלית'),
      tick('prefix', 'תחילת מילה'),
      tick('suffix', 'סוף מילה'),
      tick('space', 'התעלמות מרווחים'),
      tick('forms', 'כל צורות המילה', 'עם אותיות השימוש והסיומות, לפי כללים: תורה – התורה, תורתו, תורות'),
      tick('sounds', 'נשמע דומה', 'אותיות שנשמעות אותו דבר: א–ע, ט–ת, כ–ק, ס–ש. במילים באנגלית – לפי הצליל'),
      tick('controls', 'תווי כיווניות', 'כשלא מסומן, סימני כיוון נסתרים בטקסט לא מפריעים לחיפוש'),
      tick('wild', 'תווים כלליים', 'תבנית כמו ב־Word: ? * [א-ת] {2,} @ < > ( )'),
      tick('regex', 'ביטוי רגולרי', 'למשל: סימן [א-ת]+')
    ),
    el('div', { class: 'rf-row rf-bar' }, count, button('▲', 'הקודם (Shift+Enter)', () => step(-1)), button('▼', 'הבא (Enter)', () => step(1))),
    list
  )
  box.addEventListener('keydown', e => {
    if (e.key === 'Escape') on.closed()
  })

  function setReplace(show) {
    replaceRow.hidden = !show
    tabs.forEach((t, i) => t.setAttribute('aria-selected', String(!!i === show)))
  }
  setReplace(false)
  shownTicks()

  const shownFormat = () => {
    formatButton.setAttribute('aria-expanded', String(!format.hidden))
    formatButton.classList.toggle('on', active(o.fmt) || Object.keys(look).length > 0)
  }
  function buildFormat() {
    const styles = editor.styles(),
      used = new Set(on.texts().map(b => b.style)),
      paras = styles.para.filter(s => s.quick || used.has(s.id)).map(s => [s.id, s.name]),
      chars = styles.char.filter(s => s.quick || /^רושם/.test(s.name)).map(s => [s.id, s.name]),
      fonts = on.fonts().map(f => [f, f])
    const pick = (target, key, name, options, map = v => v) =>
      select(el, options, target[key] ?? '', v => {
        if (v === '') delete target[key]
        else target[key] = map(v)
        shownFormat()
        if (target === o.fmt) run()
      }, { title: name, 'aria-label': name })
    const size = (target, key, name) => el('input', { type: 'number', min: 1, max: 300, step: 0.5, placeholder: target === look ? 'הגודל בלי שינוי' : 'בכל גודל', title: name, 'aria-label': name, value: target[key] || '', onchange: e => {
      if (e.target.value) target[key] = +e.target.value
      else delete target[key]
      shownFormat()
      if (target === o.fmt) run()
    } })
    const bool = v => v === 'true'
    format.replaceChildren(
      el('b', {}, 'לחפש רק טקסט שהוא'),
      pick(o.fmt, 'para', 'סגנון הפסקה', [['', 'בכל סגנון פסקה'], ...paras]),
      pick(o.fmt, 'char', 'סגנון הטקסט', [['', 'בכל סגנון טקסט'], ['none', 'בלי סגנון טקסט'], ...chars]),
      pick(o.fmt, 'font', 'גופן', [['', 'בכל גופן'], ...fonts]),
      size(o.fmt, 'size', 'גודל'),
      el('div', { class: 'rf-row' }, ...[['b', 'מודגש'], ['i', 'נטוי'], ['u', 'עם קו']].map(([k, n]) => pick(o.fmt, k, n, [['', n + '?'], ['yes', n], ['no', 'לא ' + n]]))),
      el('b', {}, 'ובהחלפה לתת לו'),
      pick(look, 'para', 'סגנון פסקה', [['', 'סגנון הפסקה בלי שינוי'], ...paras]),
      pick(look, 'c', 'סגנון טקסט', [['', 'סגנון הטקסט בלי שינוי'], ...chars]),
      pick(look, 'f', 'גופן', [['', 'הגופן בלי שינוי'], ...fonts]),
      size(look, 'z', 'גודל'),
      el('div', { class: 'rf-row' }, ...[['b', 'הדגשה'], ['i', 'נטוי'], ['u', 'קו']].map(([k, n]) => pick(look, k, n, [['', n + '?'], ['true', 'עם ' + n], ['false', 'בלי ' + n]], bool))),
      el('div', { class: 'rf-row' }, button('בלי עיצוב', 'ניקוי כל מה שנבחר כאן', () => {
        for (const t of [o.fmt, look]) for (const k in t) delete t[k]
        buildFormat()
        shownFormat()
        run()
      })),
      el('small', {}, 'שדה חיפוש ריק מוצא כל טקסט בעיצוב הזה. שדה החלפה ריק משנה רק את העיצוב.')
    )
  }

  function places() {
    const options = [['', 'בכל החיבור'], ['body', 'רק בגוף'], ['notes', 'בכל ההערות'], ...on.systems().map(s => [s.id, 'רק ב' + (s.main ? 'הערות השוליים' : '־' + on.label(s))])]
    if (!options.some(x => x[0] === o.where)) o.where = ''
    const state = JSON.stringify(options)
    if (places.shown === state) return
    places.shown = state
    where.replaceChildren(...select(el, options, o.where).children)
    where.value = o.where
  }

  const later = ms => {
    clearTimeout(timer)
    timer = setTimeout(run, ms)
  }
  /** מה שנמצא מחושב מחדש; התוצאה הנוכחית היא הראשונה מהסמן והלאה */
  function run() {
    clearTimeout(timer)
    if (!open) return
    places()
    let wrong = invalid(q.value, o)
    const blocks = on.texts(active(o.fmt))
    try {
      hits = wrong ? [] : search(blocks, q.value, o)
    } catch (e) {
      // תבנית שהחיפוש שלה ארוך מדי נעצרת עם הסבר
      if (!(e instanceof PatternError)) throw e
      hits = []
      wrong = e.message
    }
    q.setAttribute('aria-invalid', String(!!wrong))
    cur = hits.length ? nearest(blocks) : -1
    paint(wrong)
    const marks = hits.slice(0, MARKED)
    editor.highlight(marks)
    on.marked(marks)
  }
  function nearest(blocks) {
    const c = editor.cursor(),
      at = c && [c.anchor, c.head].map(p => [blocks.findIndex(b => b.id === p.id), p.unit]).sort((a, b) => a[0] - b[0] || a[1] - b[1])[0]
    if (!at) return 0
    const i = hits.findIndex(h => h.at > at[0] || (h.at === at[0] && h.from >= at[1]))
    return i < 0 ? 0 : i
  }
  function paint(wrong) {
    count.textContent = wrong || (hits.length ? `${cur + 1} מתוך ${hits.length}` : q.value || active(o.fmt) ? 'לא נמצא' : '')
    const from = Math.max(0, Math.min(cur - SHOWN / 2, hits.length - SHOWN))
    let section = null
    list.replaceChildren(
      ...hits.slice(from, from + SHOWN).flatMap((h, i) => {
        const row = el('button', { type: 'button', class: 'rf-hit' + (from + i === cur ? ' cur' : ''), onclick: () => go(from + i) }, h.sys ? el('small', {}, 'הערה ') : null, h.pre, el('mark', {}, h.match), h.post)
        if (h.section === section) return [row]
        section = h.section
        return section ? [el('div', { class: 'rf-section' }, section), row] : [row]
      }),
      ...(hits.length > SHOWN ? [el('div', { class: 'rf-section' }, `מוצגות ${SHOWN} מתוך ${hits.length}`)] : [])
    )
    list.querySelector('.cur')?.scrollIntoView({ block: 'nearest' })
  }

  function go(i) {
    cur = i
    const h = hits[i],
      had = box.contains(frame.document.activeElement)
    paint()
    editor.place({ id: h.id, unit: h.from }, { id: h.last || h.id, unit: h.to })
    on.moved()
    if (had && !box.contains(frame.document.activeElement)) q.focus()
  }
  /** האם הסמן עומד על התוצאה הנוכחית, או שזו רק הקרובה ביותר */
  const standing = () => {
    const c = editor.cursor(),
      h = hits[cur]
    return !!h && !!c && c.anchor.id === h.id && c.anchor.unit === h.from && c.head.unit === h.to
  }
  function step(way) {
    if (timer) run()
    if (!hits.length) return
    go(way > 0 && !standing() ? cur : (cur + way + hits.length) % hits.length)
  }

  const styling = () => Object.keys(look).length > 0
  function replaceOne() {
    if (!hits.length) return
    if (!standing()) return go(cur)
    const h = hits[cur]
    const [edit] = replaceEdits([h], r.value, o, look)
    if (!editor.change([edit])) return on.toast('ההחלפה לא בוצעה')
    // ממשיכים אחרי מה שהוחלף, גם אם הטקסט החדש עצמו מתאים לחיפוש
    if (!h.last) editor.place({ id: h.id, unit: h.from + (edit.text ?? h.found).length })
    run()
    if (hits.length) go(cur)
  }
  function replaceAll() {
    if (timer) run()
    const edits = replaceEdits(hits, r.value, o, look)
    const n = editor.change(edits)
    run()
    on.toast(n ? `${n} החלפות. Ctrl+Z מבטל את כולן` : 'אין מה להחליף')
  }

  return {
    box,
    /** @param {boolean} replace @param {string} picked הטקסט המסומן */
    show(replace, picked) {
      open = true
      setReplace(replace || (box.isConnected && !replaceRow.hidden && replace !== false))
      if (picked && picked.length < 100 && !/[\r\n]/.test(picked)) q.value = picked
      run()
      const to = replace && q.value ? r : q
      to.focus()
      to.select()
    },
    hide() {
      if (!open) return
      open = false
      clearTimeout(timer)
      hits = []
      cur = -1
      editor.highlight([])
      on.marked([])
    },
    /** הטקסט של החיבור השתנה */
    changed: () => open && later(400),
    step,
    get open() {
      return open
    },
    get state() {
      return { hits, cur, o, look, q, r, run, replaceOne, replaceAll }
    }
  }
}
