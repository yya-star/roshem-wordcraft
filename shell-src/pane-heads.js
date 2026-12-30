// תמונות וצורות בכותרת העליונה והתחתונה של העמוד המעומד. רץ בתוך החלונית (build-pane.py מוסיף אותו לדף שלה), כי שם העמודים.
// הכותרות של המנוע הן טקסט, והגשר (bridge/pages.py) שם במקום כל תמונה סימן: "[לא מוצג: תמונה]". כאן, אחרי כל עימוד, הסימן
// מתחלף בתמונה עצמה. כשאין לה מקום, או שהיא לא הגיעה – הסימן נשאר. סימן המים של המסמך לא מוצג, ובמקומו כיתוב בשוליים.
// מסמך שאין בו כל אלה לא נוגעים בו בכלל
const HOST = `http://127.0.0.1:${location.port}`,
  MARK = /([\u2061-\u2064]+)\[[^\]]*\]\u2060/g, // לפני הסימן: המספר של התמונה ב־pics, בבסיס 4
  PT = 96 / 72,
  MM = 96 / 25.4,
  GAP = 8, // הרווח שבין שלושת האזורים של הכותרת (hfzones בעיצוב של המנוע)
  LEAST = 1 / 3 // תמונה שצריך להקטין יותר מזה כבר לא נראית, והסימן עדיף
const pane = window.RoshemPane,
  got = new Map() // כתובת ← { url, place }, או null כל עוד היא בדרך
let shown = false

/** המידות של העמוד בפיקסלים, מהעיצוב שהמנוע כתב עליו: בלי למדוד, כדי שגם ספר ארוך לא יתעכב */
function sizes(page) {
  const f = page.querySelector(':scope > .flow-frame')?.style,
    n = parseFloat
  if (!f) return null
  const s = { w: n(page.style.width), h: n(page.style.height), right: n(f.right), top: n(f.top), wide: n(f.width), high: n(f.height) }
  s.left = s.w - s.right - s.wide
  return Object.values(s).every(Number.isFinite) ? s : null
}

const image = (url, style) => {
  const box = document.createElement('span'),
    img = document.createElement('img')
  box.className = 'head-picture'
  box.style.pointerEvents = 'none' // לחיצה מגיעה לעמוד, כאילו התמונה לא שם
  img.src = url
  img.alt = ''
  Object.assign(img.style, { display: 'inline-block', verticalAlign: 'baseline' }, style)
  box.append(img)
  return box
}

/** צפה: במקום שלה בעמוד של WordCraft. false – היא נכנסת לשטח של הטקסט, או שהמקום לא ידוע, ואז נשאר הסימן: במקום אחר או בגודל אחר היא הייתה מטעה */
function float(pic, { url, place }, page, s) {
  if (!place?.pageWidth || place.x == null) return false
  const w = place.width * PT,
    h = place.height * PT,
    top = (place.y / place.pageHeight) * s.h
  let left = (place.x / place.pageWidth) * s.w
  if (pic.moves) {
    // המקום נמדד בעמוד אחד; בעמוד שהשוליים שלו הפוכים היא זזה איתם
    const same = pane.result.pages[(place.page - 1) % 2],
      there = same && sizes(same)
    if (there) left += s.left - there.left
  }
  const over = left < s.w - s.right - 1 && left + w > s.left + 1 && top < s.top + s.high - 1 && top + h > s.top + 1
  if (over && !pic.behind) return false
  const box = image(url, { display: 'block', width: w + 'px', height: h + 'px' })
  Object.assign(box.style, { position: 'absolute', left: left + 'px', top: top + 'px' })
  page.prepend(box) // ראשונה, ולכן מתחת לטקסט
  return true
}

/** בתוך הכותרת עצמה: המידות שלה, מוקטנות אם היא גבוהה מהמקום שמעל הטקסט. null – גם כך אין לה מקום */
function sized(pic, box, s) {
  const text = (parseFloat(box.style.fontSize) || 10.5) * PT * 0.4, // מה שמתחת לשורת הבסיס
    room = box.classList.contains('phead') ? s.top - parseFloat(box.style.top) - text - 3 : s.h - s.top - s.high - parseFloat(box.style.bottom) - text,
    scale = Math.min(1, room / (pic.high * MM))
  return scale >= LEAST ? { w: pic.mm * MM * scale, h: pic.high * MM * scale, scale } : null
}

const pen = document.createElement('canvas').getContext('2d'),
  fonts = new Map()
/** רוחב של מילים בגופן של הכותרת. בקנבס, כי מדידה בעמוד עצמו הייתה מחשבת את כל הספר מחדש בכל עמוד */
function wide(box, words) {
  if (!words) return 0
  const key = [box.className, box.style.fontFamily, box.style.fontSize].join()
  if (!fonts.has(key)) {
    const c = getComputedStyle(box)
    fonts.set(key, `${c.fontStyle} ${c.fontWeight} ${c.fontSize} ${c.fontFamily}`)
  }
  pen.font = fonts.get(key)
  return pen.measureText(words).width + 1
}

/** שורת כותרת אחת. אזור בצד מקבל מהמנוע רק חצי מהרוחב, ומה שלא נכנס בו נחתך בלי סימן. לכן אזור שלידו ריק נותן לו את המקום,
 * ואם גם זה לא מספיק – התמונות של השורה מוקטנות, או שהסימן נשאר
 * @returns {string[]} סימנים שנחתכו, כי המילים עצמן ארוכות מהשורה */
function line(box, page, pics, s) {
  const zones = [...box.querySelectorAll('.hfz')],
    // כל אזור: מילים, ובמקום סימן שיש לו תמונה – { mark, w, h, scale, url }. צפה יוצאת מהשורה, ולכן הרוחב שלה 0
    parts = zones.map(zone => {
      const text = zone.textContent,
        out = []
      let from = 0
      for (const m of text.matchAll(MARK)) {
        const pic = pics[[...m[1]].reduce((n, ch) => n * 4 + ch.charCodeAt(0) - 0x2061, 0)],
          ready = pic && picture(pic.img),
          size = ready && (pic.inline ? sized(pic, box, s) : float(pic, ready, page, s) && { w: 0, h: 0, scale: 1 })
        if (!size) continue
        out.push(text.slice(from, m.index), { mark: m[0], url: ready.url, ...size })
        from = m.index + m[0].length
      }
      return [...out, text.slice(from)]
    })
  if (!zones.some(z => z.textContent.search(MARK) >= 0)) return []
  const full = (box.style.width.endsWith('%') ? s.w : parseFloat(box.style.width)) - 1
  let share, words, drawn, gap
  for (;;) {
    const sum = f => parts.map(list => list.reduce((n, p) => n + f(p), 0))
    words = sum(p => (p.mark ? 0 : wide(box, p)))
    drawn = sum(p => p.w || 0)
    gap = words.filter((w, i) => w + drawn[i]).length > 1 ? GAP : 0
    // כשיש משהו באמצע הוא נשאר באמצע העמוד, ולכל צד נשאר חצי ממה שמסביבו
    const need = words[1] + drawn[1] ? [0, 2].map(i => [words[1] + 2 * words[i], drawn[1] + 2 * drawn[i]]) : [[words[0] + words[2], drawn[0] + drawn[2]]]
    share = Math.min(1, ...need.filter(([, d]) => d).map(([w, d]) => (full - 2 * gap - w) / d))
    const small = parts.flat().filter(p => p.w && p.scale * share < LEAST)
    if (!small.length) break
    // הרחבה ביותר חוזרת לסימן שלה, ובודקים שוב: אולי לאחרות יש עכשיו מקום
    const widest = small.reduce((a, b) => (b.w > a.w ? b : a))
    for (const list of parts) if (list.includes(widest)) list[list.indexOf(widest)] = widest.mark
  }
  const [right, middle, left] = words.map((w, i) => w + drawn[i] * share)
  if (middle ? !gap && middle > full - 2 * GAP : 2 * Math.max(right, left) > full - 2 * GAP) {
    box.dataset.headWide = ''
    box.style.columnGap = gap + 'px'
    if (!middle) box.style.gridTemplateColumns = 'auto 1fr auto'
  }
  parts.forEach((list, i) => {
    if (!list.some(p => p.mark)) return
    zones[i].replaceChildren(
      ...list.map(p => {
        if (!p.mark) return p
        const own = p.w ? image(p.url, { width: p.w * share + 'px', height: p.h * share + 'px' }) : document.createElement('span')
        own.className = ''
        own.dataset.headMark = p.mark
        return own
      })
    )
  })
  shown = true
  const side = middle ? (full - 2 * gap - middle) / 2 : full - 2 * gap - Math.min(right, left),
    dots = wide(box, '…')
  return parts.flatMap((list, i) => {
    const room = i === 1 ? full - 2 * gap : side
    if ([right, middle, left][i] <= room) return []
    let used = 0
    return list.flatMap(p => {
      if (p.mark) return []
      const before = used
      used += wide(box, p)
      return [...p.matchAll(MARK)].filter(m => before + wide(box, p.slice(0, m.index + m[0].length)) > room - dots).map(m => m[0].replace(/[\u2060-\u2064]/g, ''))
    })
  })
}

/** מה שאין לו מקום משלו בעמוד המעומד (סימן המים, סימן שנחתך): כיתוב קטן בקצה העליון של הדף, מחוץ לטקסט ולכותרת */
function note(page, signs) {
  const box = document.createElement('div')
  box.className = 'head-picture'
  box.textContent = signs.join(' ')
  Object.assign(box.style, { position: 'absolute', top: '2mm', left: 0, right: 0, textAlign: 'center', font: '8pt "Segoe UI", Arial, sans-serif', color: '#666', pointerEvents: 'none' })
  page.prepend(box)
  shown = true
}

/** מחזיר את הסימנים למקומם, כדי להתחיל מחדש */
function clear() {
  for (const e of document.querySelectorAll('#pages .head-picture, #pages [data-head-mark]')) {
    const mark = e.dataset.headMark,
      parent = e.parentElement
    mark ? e.replaceWith(mark) : e.remove()
    if (mark) parent.normalize()
  }
  for (const box of document.querySelectorAll('#pages [data-head-wide]')) {
    delete box.dataset.headWide
    box.style.columnGap = box.style.gridTemplateColumns = ''
  }
}

function put() {
  const { pics = [], lost = [] } = pane.book?.page || {}
  if (!shown && !pics.length && !lost.length) return
  clear()
  shown = false
  fonts.clear()
  for (const page of pics.length || lost.length ? pane.result?.pages || [] : []) {
    const signs = lost.map(name => `[לא מוצג: ${name}]`),
      boxes = [...page.querySelectorAll(':scope > .phead, :scope > .pnum')].filter(b => b.style.visibility !== 'hidden'),
      s = pics.length && boxes.length && sizes(page)
    if (s) for (const box of boxes) signs.push(...line(box, page, pics, s))
    if (signs.length) note(page, signs)
  }
}

/** @param {string} src */
function picture(src) {
  if (!got.has(src)) {
    got.set(src, null)
    top.postMessage({ type: 'head-picture', src }, HOST)
  }
  return got.get(src)
}

const safely = () => {
  try {
    put()
  } catch (e) {
    console.error(e) // העמודים עצמם כבר מוכנים; הסימנים נשארים
  }
}

if (pane) {
  // החלונית רושמת ב־last כל עימוד שנגמר, באותו רגע שהעמודים מוצגים ולפני שהם מצוירים על המסך
  let last = pane.last
  Object.defineProperty(pane, 'last', {
    configurable: true,
    enumerable: true,
    get: () => last,
    set(v) {
      last = v
      safely()
    }
  })
  addEventListener('message', async e => {
    if (e.origin !== HOST || e.source !== top || e.data.type !== 'head-picture' || !e.data.blob) return
    const { src, blob, place } = e.data,
      url = URL.createObjectURL(blob),
      img = new Image()
    img.src = url
    await img.decode().catch(() => {}) // קודם נטענת, כדי שתהיה גם בהדפסה שמתחילה מיד
    if (got.get(src)) URL.revokeObjectURL(got.get(src).url)
    got.set(src, { url, place })
    safely()
  })
}
