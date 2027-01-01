// Copyright (C) 2026 YYA_STAR
// הגדרות העימוד: מה שנבחר בחלונית. נשמרות במסמך; מה שנבחר לאחרונה הוא גם נקודת המוצא של מסמך שאין בו הגדרות
import { pref, setPref } from '../shared/prefs.js'
import { systemDefaults } from './book.js'
import { cleanExtra, fontsOf, fromRecord, roleOf, roleKey, toRecord } from '../features/templates/pane/record.js'
import { flowValues } from '../features/view-switch/pane/folds.js'
import { Library, newId } from '../features/templates/pane/library.js'

// אפשרויות של כותרות הצד, ושל כל רמת כותרת
export const SIDE_HEAD = { side: 'right', look: 'plain', align: '', color: '', bold: false, at: 'line' }
export const HEAD = { font: '', size: 0, align: '', deco: '', num: '', numBefore: '', numForm: '', numAfter: '', start: '', drop: 0 }

export const PAPERS = { A4: [210, 297], A5: [148, 210], B5: [176, 250], '17×24': [170, 240], '16×23': [160, 230] }

export const TEMPLATES = {
  regular: 'עימוד רגיל',
  classic: 'ספר קלאסי – הערות בשני טורים',
  mb: 'משנה ברורה',
  'mb:print': 'משנה ברורה – כמו בספר מודפס',
  sa: 'שולחן ערוך',
  gemara: 'דף גמרא',
  parallel: 'טקסט מקביל – הערות מול הפסקה'
}

// מקומות להערות. בצדדים: רק בתבניות שהגוף בהן באמצע
const PLACES = { bottom: 'בתחתית העמוד', margin: 'בשולי העמוד', end: 'בסוף החיבור', inner: 'בצד הפנימי', outer: 'בצד החיצוני' }
export const placesOf = template =>
  (['sa', 'gemara'].includes(template) ? ['inner', 'outer', 'bottom', 'margin', 'end'] : template === 'mb' ? ['bottom', 'margin', 'end'] : ['bottom', 'margin', 'end']).map(k => [k, PLACES[k]])

const DEFAULTS = {
  v: 4, // ברושם אופיס, יישור הטורים שברשומה נקרא רק מ־4
  template: 'regular',
  paper: 'doc', // doc – כמו במסמך
  w: 0, // של דף במידה אחרת
  h: 0,
  margin: 0, // 0 – כמו במסמך; אחרת – של כל צד שלא נקבע לחוד
  top: 0,
  bottom: 0,
  inner: 0,
  outer: 0,
  mirror: true, // הפנימי והחיצוני מתחלפים בין עמוד ימני לשמאלי
  header: 'doc', // מהמסמך; כשאין בו כותרת – הפרק הנוכחי
  pageNum: 'bottom-center',
  pageNumFmt: 'doc',
  cols: 0, // 0 – כמו במסמך, לפי המקטעים
  colRule: false,
  headIn: false, // כותרות בתוך הטור ולא לרוחב כולם
  alignCols: false,
  colGrid: false, // שורות הטורים זו מול זו. משנה את מספר העמודים, ולכן רק למי שבחר
  shrink: false,
  paraNum: '', // מספור של פסקאות הטקסט, מחדש בכל כותרת
  font: '',
  size: 0,
  lh: 1.35,
  gap: 2,
  lastCenter: false,
  noteLh: 0, // של ההערות; 0 – כמו בתבנית
  rule: '', // הקו שבין הגוף להערות; ריק – כמו בתבנית
  deco: '', // עיטור הכותרות
  docHeads: false,
  heads: {}, // רמה → מה שנקבע לה
  side: SIDE_HEAD,
  cover: '', // צורת דף השער
  toc: 'doc',
  tocDepth: 2,
  index: true,
  sources: false, // מפתח מקורות בסוף
  print: false, // משנה ברורה במראה של ספר מודפס
  roles: {}, // תפקיד של מערכת → מה שהתבנית קובעת לה
  extra: null, // מה שבתבנית מרושם, ואין לו שדה בטופס
  systems: {}
}
export const SPACING = {
  tight: ['צפוף', { lh: 1.3, gap: 0, noteLh: 1.25 }],
  sefer: ['ספר תורני', { lh: 1.4, gap: 2, noteLh: 1.32 }],
  airy: ['מרווח לעיון', { lh: 1.55, gap: 4, noteLh: 1.45 }]
}
const KEY = 'roshem-pane',
  OLD = 'roshem-designs' // עד 0.10 העיצובים נשמרו בדפדפן

const parse = text => {
  try {
    const v = JSON.parse(text)
    return v && typeof v === 'object' ? v : null
  } catch {
    return null
  }
}

const pick = (base, v) => Object.fromEntries(Object.keys(base).map(k => [k, typeof v?.[k] === typeof base[k] ? v[k] : base[k]]))

// קובץ יכול להגיע ממקום אחר, ולכן נלקחים ממנו רק ערכים מהסוג הנכון
const primitives = s => Object.fromEntries(Object.entries(s).filter(([, x]) => ['string', 'number', 'boolean'].includes(typeof x)))
const clean = v => {
  const out = { ...DEFAULTS, systems: {}, roles: {}, heads: {}, extra: cleanExtra(v?.extra), side: pick(SIDE_HEAD, v?.side) }
  for (const level of [1, 2, 3, 4]) if (v?.heads?.[level]) out.heads[level] = pick(HEAD, v.heads[level])
  for (const k in DEFAULTS) if (typeof DEFAULTS[k] !== 'object' && typeof v?.[k] === typeof DEFAULTS[k]) out[k] = v[k]
  // עד גרסה 0.5 לא היה "כמו במסמך": מה שנשאר כברירת המחדל של אז לא נבחר על ידי המשתמש
  if (v && !v.v) {
    const old = { paper: 'A4', margin: 20, header: 'auto', pageNumFmt: 'heb' }
    for (const k in old) if (out[k] === old[k]) out[k] = DEFAULTS[k]
  }
  // ועד 0.6 לא היו טורים לפי המסמך
  if (v && (v.v || 0) < 3 && out.cols === 1) out.cols = 0
  out.v = DEFAULTS.v
  if (!TEMPLATES[out.template] || out.template.includes(':')) out.template = DEFAULTS.template
  for (const [k, r] of Object.entries(v?.roles || {})) if (/^[a-z]+\d+$/.test(k) && r && typeof r === 'object') out.roles[k] = primitives(r)
  for (const [k, s] of Object.entries(v?.systems || {})) {
    if (!s || typeof s !== 'object') continue
    out.systems[k] = primitives(s)
  }
  return out
}

/** מה שגרסה אחרת של רושם כתבה במסמך, ואין לו מקום בהגדרות כאן. הגרסה נשארת הגבוהה מבין השתיים */
const strange = own => ({ ...Object.fromEntries(Object.entries(own).filter(([k]) => !Object.hasOwn(DEFAULTS, k))), v: Number.isFinite(own.v) ? Math.max(own.v, DEFAULTS.v) : DEFAULTS.v })

export class Settings {
  /** @param {(text: string, quiet: boolean) => void} store שמירה במסמך @param {(message: any) => void} send אל החלון של התוכנה */
  constructor(store, send) {
    this.store = store
    this.library = new Library(send)
    this.kept = {} // מה שחוזר למסמך הזה כמו שהיה. לא חלק מ־values: משם הוא היה עובר להעדפות, לתבניות ולמסמכים אחרים
    this.recall()
  }

  /** ההגדרות האחרונות: מהן מתחיל מסמך שאין בו הגדרות */
  recall() {
    this.values = clean(parse(pref(KEY)))
  }

  /** ההגדרות של המסמך שנפתח; מסמך בלי הגדרות מקבל את האחרונות */
  open(text) {
    const own = parse(text)
    this.kept = own ? strange(own) : {}
    if (own) this.values = clean(own)
    else this.save(true)
  }

  save(quiet = false) {
    if (!quiet) setPref(KEY, JSON.stringify(this.values))
    this.store(JSON.stringify({ ...this.values, ...this.kept }), quiet)
  }

  set(k, v) {
    this.values[k] = v
    this.save()
  }

  /** כמה הגדרות יחד */
  assign(values) {
    Object.assign(this.values, values)
    this.save()
  }

  /** התבנית שבחרו ברשימה. צורה של אותה תבנית כתובה אחרי נקודתיים @param {string} value */
  pick(value) {
    const [template, look] = value.split(':')
    this.assign({ template, print: look === 'print', roles: {}, extra: null, ...(this.values.header === 'zones' && { header: 'doc' }) })
  }
  get picked() {
    return this.values.template + (this.values.template === 'mb' && this.values.print ? ':print' : '')
  }

  /** שמירת מה שרואים כתבנית @param {string} name @param {any} meta @param {any[]} systems לפי הסדר בעימוד */
  saveAs(name, meta, systems) {
    const { template } = this.values
    const rec = this.library.save(toRecord(meta, this, systems, { id: this.library.byName(name)?.id || newId(), name, base: template === 'classic' ? 'regular' : template }))
    // מכאן החיבור משתמש בתבנית ששמרו, והיא מוצגת כבחירה
    this.use(rec.id)
    return rec
  }
  /** עיצובים מהגרסאות הקודמות נכנסים לתיקייה המשותפת, פעם אחת */
  moveOld(meta, systems) {
    const old = parse(localStorage.getItem(OLD))
    if (!old) return
    for (const [name, values] of Object.entries(old)) if (!this.library.byName(name)) this.keep({ kind: 'roshem-design', name, values }, meta, systems)
    localStorage.removeItem(OLD)
  }
  /** תבנית מקובץ @returns {any} */
  keep(rec, meta, systems) {
    if (rec.kind !== 'roshem-design') return this.library.save(rec)
    // עיצוב מגרסה קודמת: ההגדרות בלבד, לפי שמות המערכות
    const values = clean(rec.values),
      now = Object.create(this, { values: { value: values } })
    return this.library.save(toRecord(meta(now), now, systems, { id: newId(), name: String(rec.name).trim().slice(0, 60), base: values.template === 'classic' ? 'regular' : values.template }))
  }
  /** @returns {string[]} הגופנים שהתבנית מבקשת */
  use(id) {
    const rec = this.library.byId(id)
    if (!rec) return []
    this.values = clean(fromRecord(rec))
    this.save()
    return fontsOf(this.values)
  }
  /** התבנית השמורה שהחיבור נראה בדיוק כמוה, או ריק */
  get current() {
    const now = JSON.stringify(clean(this.values))
    return this.library.records.find(r => JSON.stringify(clean(fromRecord(r))) === now)?.id || ''
  }

  reset() {
    this.values = { ...clean(null), template: this.values.template, print: this.values.print }
    this.save()
  }

  /** מידות הדף במ״מ @param {any} page הדף של המסמך */
  paper(page) {
    const { paper, w, h } = this.values
    if (paper === 'own' && w >= 50 && h >= 50) return [w, h]
    return PAPERS[paper] || (page ? [page.w, page.h] : PAPERS.A4)
  }

  /** אותן הגדרות לתצוגה רציפה: הגופנים, הריווח והציונים נשארים, ומה ששייך לעמודים יורד */
  flowing(base) {
    return Object.create(this, { values: { value: flowValues(this.values, base) } })
  }

  key(s) {
    return this.values.template + '|' + (s.main ? '' : s.name)
  }

  /** ההגדרות של מערכת אחת: ברירת המחדל שלה בתבנית הזו, ומעליה מה שהמשתמש שינה */
  of(s, i) {
    return { ...systemDefaults(s, i, this.values.template), ...this.values.roles[roleKey(roleOf(s, i))], ...this.values.systems[this.key(s)] }
  }

  setHead(level, k, v) {
    this.values.heads = { ...this.values.heads, [level]: { ...HEAD, ...this.values.heads[level], [k]: v } }
    this.save()
  }

  setSide(k, v) {
    this.values.side = { ...this.values.side, [k]: v }
    this.save()
  }

  setSystem(s, k, v) {
    this.values.systems[this.key(s)] = { ...this.values.systems[this.key(s)], [k]: v }
    this.save()
  }

  /** ההגדרות שמורות לפי שם המערכת, ועוברות יחד איתו */
  rename(from, to) {
    for (const k of Object.keys(this.values.systems)) {
      const [template, name] = k.split('|')
      if (name === from) this.values.systems[template + '|' + to] = this.values.systems[k]
    }
    this.save()
  }
}
