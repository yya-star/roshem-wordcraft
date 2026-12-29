// SPDX-License-Identifier: AGPL-3.0-only
// כלי הטקסט: מה ישתנה בכל פסקה והערה. כל פונקציה מקבלת את הטקסט של החיבור (addon/word/text.js) ומחזירה שינויים בשבילו
const HEB = 'א-ת',
  MARKS = '֑-ׇ'
const OBJECT = /[\u0002\ufffc]/

const matches = (text, re, to) => [...text.matchAll(re)].map(m => [m.index, m.index + m[0].length, to])

export const TEXT_RULES = [
  { id: 'taamim', name: 'הסרת טעמי המקרא', hint: 'משאיר את הניקוד, מסיר טעמים ומתג', find: t => matches(t, /[֑-ֽ֯]/g, '') },
  { id: 'nikud', name: 'הסרת ניקוד וטעמים', hint: 'המקף העברי, הפסק וסוף הפסוק נשארים', find: t => matches(t, /[֑-ׇֽֿׁׂׅׄ]/g, '') },
  {
    id: 'gershayim',
    name: 'גרשיים וגרש עבריים',
    hint: 'ר"ת ← ר״ת, ר\' יוסף ← ר׳ יוסף',
    find: t => [
      ...matches(t, new RegExp(`(?<=[${HEB}][${MARKS}]*)["“”„](?=[${HEB}])`, 'g'), '״'),
      ...matches(t, new RegExp(`(?<=[${HEB}][${MARKS}]*)['‘’](?![${HEB}]*['‘’])(?=[\\s.,:;)\\]־]|$|[${HEB}])`, 'g'), '׳')
    ]
  },
  { id: 'maqaf', name: 'מקף עברי', hint: 'מקף רגיל בין שתי מילים עבריות, בלי רווחים ← ־', find: t => matches(t, new RegExp(`(?<=[${HEB}][${MARKS}]*)-(?=[${HEB}])`, 'g'), '־') },
  { id: 'spaces', name: 'ניקוי רווחים', hint: 'רווח כפול ← רווח אחד; בלי רווח לפני פסיק, נקודה ונקודתיים', find: t => [...matches(t, / {2,}/g, ' '), ...matches(t, / +(?=[.,:;!?])/g, '')] },
  { id: 'edges', name: 'רווחים בתחילת פסקה ובסופה', hint: 'רווחים וטאבים לפני המילה הראשונה ואחרי האחרונה', find: t => [...matches(t, /^[ \t\u00a0]+/g, ''), ...matches(t, /[ \t\u00a0]+$/g, '')] },
  { id: 'emptyparas', name: 'פסקאות ריקות כפולות', hint: 'שתי פסקאות ריקות ויותר ברצף ← אחת', find: () => [] }
]

/** הקטע המסומן: מה נכלל בו מכל פסקה והערה. null – לא מסומן כלום
 * @returns {Map<string, [number, number]> | null} */
export function rangeOf(blocks, sel) {
  if (!sel || (sel.anchor.id === sel.head.id && sel.anchor.unit === sel.head.unit)) return null
  const [a, z] = [sel.anchor, sel.head].map(p => [blocks.findIndex(b => b.id === p.id), p.unit]).sort((x, y) => x[0] - y[0] || x[1] - y[1])
  if (a[0] < 0) return null
  const out = new Map(),
    body = !blocks[a[0]].sys,
    inside = new Set()
  blocks.forEach((b, i) => {
    if (b.sys && body ? !inside.has(b.id) : i < a[0] || i > z[0]) return
    const from = i === a[0] ? a[1] : 0,
      to = i === z[0] ? z[1] : b.text.length
    out.set(b.id, [from, to])
    for (const [at, id] of b.notes) if (at >= from && at < to) inside.add(id)
  })
  return out
}
const within = (b, a, z, range) => !range || (range.has(b.id) && a >= range.get(b.id)[0] && z <= range.get(b.id)[1])

export function ruleEdits(blocks, ids, { notes = true, range = null } = {}) {
  const rules = TEXT_RULES.filter(r => ids.includes(r.id)),
    out = []
  blocks.forEach((b, i) => {
    if (b.sys && !notes) return
    // פסקה ריקה נמחקת עם מעבר הפסקה שלפניה
    const before = blocks[i - 1]
    if (ids.includes('emptyparas') && !range && !b.sys && !b.text && before && !before.sys && !before.text && before.box === b.box) return void out.push({ id: before.id, last: b.id, from: 0, to: 0, text: '' })
    let end = -1
    for (const [from, to, text] of rules.flatMap(r => r.find(b.text)).sort((x, y) => x[0] - y[0])) {
      if (from < end || !within(b, from, to, range)) continue
      out.push({ id: b.id, from, to, text })
      end = to
    }
  })
  return out
}

export const BRACKETS = { round: ['(', ')'], square: ['[', ']'], curly: ['{', '}'] }

/** זוגות סוגריים, כולל זוג שבתוך זוג */
export function pairs(text, kind) {
  const [open, close] = BRACKETS[kind],
    stack = [],
    out = []
  for (let i = 0; i < text.length; i++)
    if (text[i] === open) stack.push(i)
    else if (text[i] === close && stack.length) out.push([stack.pop(), i])
  return out.sort((a, b) => a[0] - b[0])
}

/** עיצוב לפי קטעים: גודל באחוזים נקבע מהגודל שיש לכל קטע עכשיו */
export function styled(b, from, to, { pct, ...look }) {
  const own = Object.fromEntries(Object.entries(look).filter(([, v]) => v !== '' && v !== undefined))
  if (!pct || pct === 100) return Object.keys(own).length ? [{ id: b.id, from, to, look: own }] : []
  return b.looks.flatMap(([at, l], i) => {
    const a = Math.max(from, at),
      z = Math.min(to, b.looks[i + 1]?.[0] ?? b.text.length)
    return a < z ? [{ id: b.id, from: a, to: z, look: { ...own, z: Math.round((l.z * pct) / 50) / 2 } }] : []
  })
}

/** what: all – הסוגריים והתוכן, inside – התוכן, brackets – הסוגריים עצמם */
export function bracketEdits(blocks, kind, what, look, { notes = true, range = null } = {}) {
  const out = []
  let count = 0
  for (const b of blocks) {
    if (b.sys && !notes) continue
    let end = -1
    for (const [a, z] of pairs(b.text, kind)) {
      if (a < end || !within(b, a, z + 1, range)) continue
      count++
      end = z
      const spans = { all: [[a, z + 1]], inside: [[a + 1, z]], brackets: [[a, a + 1], [z, z + 1]] }[what]
      for (const [from, to] of spans) if (from < to) out.push(...styled(b, from, to, look))
    }
  }
  return { edits: out, count }
}

/** הקטע מפוצל לפי העיצוב שלו: רק מה שהיה הדגשה של הכותב, ולא הגופן והגודל של המקום */
const partsOf = (b, from, to) =>
  b.looks.flatMap(([at, l], i) => {
    const a = Math.max(from, at),
      z = Math.min(to, b.looks[i + 1]?.[0] ?? b.text.length)
    return a < z ? [{ t: b.text.slice(a, z).replace(/\r/g, ' '), l: { b: l.b, i: l.i, u: l.u } }] : []
  })

const AFTER_NOTE = /^[\s.,:;!?״"׳')\]}־–-]?$/
/** סוגריים שבגוף ← הערות. סוגריים בתחילת פסקה הם בדרך כלל מספור, כמו (א), ולכן נשארים */
export function toNoteEdits(blocks, kind, sys, { range = null } = {}) {
  const out = []
  for (const b of blocks) {
    if (b.sys) continue
    let end = -1
    for (const [a, z] of pairs(b.text, kind)) {
      const inner = b.text.slice(a + 1, z)
      if (a < end || !within(b, a, z + 1, range) || !inner.trim() || !b.text.slice(0, a).trim() || OBJECT.test(inner)) continue
      end = z
      const spaced = b.text[a - 1] === ' ' && AFTER_NOTE.test(b.text[z + 1] || '')
      out.push({ id: b.id, from: spaced ? a - 1 : a, to: z + 1, note: sys, parts: partsOf(b, a + 1, z) })
    }
  }
  return out
}

/** הערות ← סוגריים במקום הסימן. הערה ריקה, או עם תמונה, נשארת */
export function toBracketEdits(blocks, kind, sys, { range = null } = {}) {
  const notes = new Map(blocks.filter(b => b.sys === sys && b.text.trim() && !OBJECT.test(b.text)).map(b => [b.id, b])),
    [open, close] = BRACKETS[kind],
    out = []
  for (const b of blocks)
    for (const [at, id] of b.notes) {
      const note = notes.get(id)
      if (!note || !within(b, at, at + 1, range)) continue
      const lead = at && !/\s/.test(b.text[at - 1]) ? ' ' : '',
        trail = AFTER_NOTE.test(b.text[at + 1] || '') ? '' : ' '
      out.push({ id: b.id, from: at, to: at + 1, parts: [{ t: lead + open }, ...partsOf(note, 0, note.text.length), { t: close + trail }] })
    }
  return out
}

/** איפה נגמרות המילים הראשונות: אחרי כמה מילים, או בסימן הפיסוק הראשון */
export function leadEnd(text, choice) {
  if (choice === 'until') {
    const i = text.search(/[.:]/)
    return i > 0 && i < 160 ? i + 1 : 0
  }
  const m = text.match(new RegExp(`^\\s*(?:[^\\s\\u0002\\ufffc]+\\s*){${+choice}}`))
  return m ? m[0].trimEnd().length : 0
}
/** @param {(b: any) => boolean} of באילו פסקאות */
export function leadEdits(blocks, of, choice, look) {
  return blocks.flatMap(b => {
    const end = of(b) ? leadEnd(b.text, choice) : 0
    return end ? styled(b, 0, end, look) : []
  })
}

const NAMES = { round: 'עגולים', square: 'מרובעים', curly: 'מסולסלים' }
/** מה כדאי לראות לפני ההדפסה: @returns {{ name: string, id: string, from: number, to: number, text: string }[]} */
export function check(blocks, fonts) {
  const out = [],
    known = new Set(fonts.map(f => f.toLowerCase())),
    missing = new Set()
  const add = (name, b, from, to) => out.push({ name, id: b.id, from, to, text: b.text.slice(Math.max(0, from - 18), to + 18).replace(/[\u0002\ufffc\r\n\f\v]/g, ' ') })
  for (const b of blocks) {
    if (b.sys && !b.text.trim()) add('הערה ריקה', b, 0, 0)
    for (const m of b.text.matchAll(/\S( {2,})(?=\S)/g)) add('רווח כפול', b, m.index + 1, m.index + m[0].length)
    for (const m of b.text.matchAll(/ +(?=[.,:;!?])/g)) add('רווח לפני סימן פיסוק', b, m.index, m.index + m[0].length)
    for (const m of b.text.matchAll(/(?<![\p{L}\p{M}\p{N}״"'׳־])([\p{L}\p{M}]{2,}) \1(?![\p{L}\p{M}\p{N}״"'׳־])/gu)) add('מילה כתובה פעמיים', b, m.index, m.index + m[0].length)
    for (const kind in BRACKETS) {
      const [open, close] = BRACKETS[kind],
        paired = new Set(pairs(b.text, kind).flat())
      for (let i = 0; i < b.text.length; i++)
        // סוגר בלי פותח בתחילת פסקה הוא מספור: א)
        if ((b.text[i] === open || (b.text[i] === close && i > 3)) && !paired.has(i)) add(`סוגריים ${NAMES[kind]} בלי בן זוג`, b, i, i + 1)
    }
    b.looks.forEach(([at, l], i) => {
      const key = l.f.toLowerCase()
      if (!l.f || known.has(key) || missing.has(key)) return
      missing.add(key)
      add(`הגופן ${l.f} לא מותקן`, b, at, b.looks[i + 1]?.[0] ?? b.text.length)
    })
  }
  return out
}

export const SPECIAL_CHARS = [
  ['פיסוק עברי', [['־', 'מקף'], ['׳', 'גרש'], ['״', 'גרשיים'], ['׀', 'פסק'], ['׃', 'סוף פסוק'], ['׆', 'נון הפוכה'], ['–', 'קו מפריד'], ['—', 'קו ארוך'], ['…', 'שלוש נקודות']]],
  ['מירכאות וסימנים', [['„', 'פתיחה'], ['”', 'סגירה'], ['«', 'פתיחה כפולה'], ['»', 'סגירה כפולה'], ['§', 'סעיף'], ['¶', 'פסקה'], ['※', 'הפניה'], ['❖', 'יהלומים'], ['✡', 'מגן דוד'], ['·', 'נקודה אמצעית'], ['◆', 'יהלום'], ['❦', 'עלה']]],
  ['שמות', [['ה׳', 'ה׳'], ['ד׳', 'ד׳'], ['אלקים', ''], ['אלקינו', ''], ['יקוק', '']]],
  ['רווחים', [['\u00a0', 'רווח קשיח'], ['\u2009', 'רווח דק'], ['\u200f', 'סימן ימין לשמאל'], ['\u200e', 'סימן שמאל לימין']]]
]

/** מספר באותיות, עם גרש או גרשיים */
export function letters(n) {
  const table = [[400, 'ת'], [300, 'ש'], [200, 'ר'], [100, 'ק'], [90, 'צ'], [80, 'פ'], [70, 'ע'], [60, 'ס'], [50, 'נ'], [40, 'מ'], [30, 'ל'], [20, 'כ'], [10, 'י'], [9, 'ט'], [8, 'ח'], [7, 'ז'], [6, 'ו'], [5, 'ה'], [4, 'ד'], [3, 'ג'], [2, 'ב'], [1, 'א']]
  // ט״ו וט״ז, ולא צירוף של השם
  const last = { 15: 'טו', 16: 'טז' }[n % 100] || ''
  let out = ''
  if (last) n -= n % 100
  for (const [value, c] of table)
    while (n >= value) {
      out += c
      n -= value
    }
  out += last
  return out.length > 1 ? out.slice(0, -1) + '״' + out.at(-1) : out + '׳'
}

/** התאריך של היום בכמה נוסחים; העברי בלי שעת השקיעה, לפי היום האזרחי */
export function dates(now = new Date()) {
  const part = Object.fromEntries(new Intl.DateTimeFormat('he-IL-u-ca-hebrew', { day: 'numeric', month: 'long', year: 'numeric' }).formatToParts(now).map(p => [p.type, p.value]))
  const day = letters(+part.day),
    hebrew = `${day} ב${part.month} ${letters(+part.year % 1000)}`
  const week = new Intl.DateTimeFormat('he-IL', { weekday: 'long' }).format(now)
  return [hebrew, `${week}, ${hebrew}`, ...[{ dateStyle: 'long' }, { dateStyle: 'short' }, { timeStyle: 'short' }].map(o => new Intl.DateTimeFormat('he-IL', o).format(now))]
}
