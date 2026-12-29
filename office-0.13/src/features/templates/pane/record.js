// SPDX-License-Identifier: AGPL-3.0-only
// תבנית של רושם (‎.ktlayout) ← הגדרות החלונית, ובחזרה. מבנה הקובץ: docs/KTLAYOUT-FORMAT.md.
// מערכת מזוהה לפי התפקיד שלה ולא לפי השם, כדי שהתבנית תתאים גם למסמך שהמערכות בו נקראות אחרת
import { checkRecord as check, layoutsInFile, RECORD_KIND } from 'roshem/doc/mylayout.js'
import { MARK_FORMATS, HEADING_FORMATS, NUMBER_FORMS, PARA_NUM_FORMATS } from 'roshem/util.js'
import { HEADING_DECOS } from 'roshem/doc/model.js'
import { RULE_STYLES } from 'roshem/doc/notelook.js'

const APP = 'roshem-office'
export const STYLE_KEYS = ['v', 'body', 'headings', 'marks', 'rule', 'cover']
export const SIDE = 'רושם – כותרות צד'

/** התפקיד של כל מערכת, לפי הסדר שלה בעימוד @returns {{ role: string, n: number }} */
export const roleOf = (s, i) => (s.main ? { role: 'foot', n: 0 } : s.name === SIDE ? { role: 'side', n: 0 } : i < 3 ? { role: ['main', 'ext', 'source'][i], n: 0 } : { role: 'main', n: i - 2 })
/** הצורה של הסימן ליד הביאור עצמו. תבנית יכולה לקבוע אותה אחרת מהציון שבטקסט; מי שבחר כאן ציון בעצמו מקבל אותו בשני המקומות */
export function labelOf(settings, s, i) {
  const { mark, label } = settings.of(s, i)
  return label && !settings.values.systems[settings.key(s)]?.mark ? label : mark
}
export const roleKey = r => r.role + r.n

// מה שהחלונית מציגה בטופס בעצמה. כל שאר השדות של התבנית נשמרים בצד ונמסרים למנוע כמו שהם
const PAGE = new Set(['size', 'w', 'h', 'top', 'bottom', 'inner', 'outer', 'mirror', 'header', 'headerText', 'pageNum', 'pageNumFmt', 'firstPage', 'gutter', 'hfZones', 'hfPrev'])
const BODY = new Set(['columns', 'colRule', 'headInCols', 'alignCols', 'laneBySection', 'engine', 'notesPlace'])
const SECTION = new Set(['id', 'title', 'systems', 'roles', 'position', 'columns', 'runIn', 'showTitle', 'lead', 'leadN', 'fontSize', 'font'])
const SAFE = /^[\p{L}\p{N}\p{M} .,#%'"׳״()_-]{0,80}$/u // ערכים מקובץ נכנסים לעיצוב של הדף

const plain = v => typeof v === 'boolean' || (typeof v === 'number' && Number.isFinite(v)) || (typeof v === 'string' && SAFE.test(v))
const rest = (o, known) => Object.fromEntries(Object.entries(o || {}).filter(([k, v]) => /^\w{1,30}$/.test(k) && !known.has(k) && plain(v)))
const zone = z => (Array.isArray(z) && z.length === 3 ? z.map(t => String(t ?? '').slice(0, 200)) : ['', '', ''])
const zones = Z => (Z && typeof Z === 'object' ? Object.fromEntries(['top', 'bottom'].map(k => [k, { odd: zone(Z[k]?.odd), even: zone(Z[k]?.even) }])) : null)

/** מה שמתוך תבנית אחרת, ואין לו שדה בטופס. נבדק גם כשהוא מגיע מתוך מסמך */
export function cleanExtra(x) {
  if (!x || typeof x !== 'object' || typeof x.base !== 'string') return null
  const out = { base: x.base.slice(0, 20), page: rest(x.page, PAGE), body: rest(x.body, BODY), top: rest(x.top, new Set()), sections: {} }
  for (const [k, s] of Object.entries(x.sections || {})) if (/^[a-z]+\d+$/.test(k)) out.sections[k] = rest(s, SECTION)
  const Z = zones(x.zones)
  if (Z) out.zones = Z
  return out
}

const text = v => (typeof v === 'string' && SAFE.test(v) ? v : '')
// הטווחים שבמסמך הפורמט
const RANGE = { size: [5, 96], lh: [0.8, 4], spaceAfter: [0, 100], dropTop: [0, 200] },
  APP_MAX = 20000
const num = (v, min, max) => (typeof v === 'number' && v >= min && v <= max ? v : undefined)
const label = v => (typeof v === 'string' ? v.slice(0, 40) : undefined)
const among = (list, v) => (Object.hasOwn(list, v) ? v : undefined)
const set = o => Object.fromEntries(Object.entries(o).filter(([, v]) => v !== undefined))

/** @param {any} meta מה שנמסר למנוע @param {any} settings @param {any[]} systems המערכות של המסמך, לפי הסדר בעימוד */
export function toRecord(meta, settings, systems, { id, name, base }) {
  const v = settings.values,
    roles = new Map(systems.map((s, i) => [s.id, roleOf(s, i)]))
  roles.set('end', { role: 'end', n: 0 })
  const layout = JSON.parse(JSON.stringify(meta.layout))
  for (const s of layout.sections) {
    s.roles = s.systems.map(x => roles.get(x)).filter(Boolean)
    delete s.systems
  }
  const own = Object.fromEntries(systems.map((s, i) => [roleKey(roleOf(s, i)), settings.of(s, i)]))
  const { systems: _, ...values } = v
  const headings = {}
  for (const [level, h] of Object.entries(meta.styles.heading)) headings[level] = set({ font: h.font, size: h.size, align: h.align, deco: h.deco, num: h.num, ...(h.num === 'custom' && { numBefore: h.numBefore, numForm: h.numForm, numAfter: h.numAfter }), startOn: h.startOn, dropTop: h.dropTop })
  const body = meta.styles.para.body,
    saved = new Date().toISOString(),
    mine = { v: v.v, saved, values: { ...values, roles: own } }
  return {
    kind: RECORD_KIND,
    v: 1,
    id,
    name,
    desc: '',
    saved,
    base,
    layout,
    style: {
      v: 1,
      body: { font: body.font, size: body.size, lh: body.lh, spaceAfter: body.spaceAfter, lastCenter: !!body.lastCenter, num: body.num },
      headings,
      marks: systems.map((s, i) => ({ ...roleOf(s, i), mark: own[roleKey(roleOf(s, i))].mark, reset: own[roleKey(roleOf(s, i))].reset, ink: own[roleKey(roleOf(s, i))].ink, ...(labelOf(settings, s, i) !== own[roleKey(roleOf(s, i))].mark && { label: labelOf(settings, s, i) }) })),
      ...(v.rule && { rule: v.rule }),
      ...(v.cover && { cover: v.cover })
    },
    ...(JSON.stringify(mine).length <= APP_MAX && { app: { [APP]: mine } })
  }
}

/** תבנית שנבנתה בתוכנה אחרת ← ההגדרות של החלונית. מה שחסר בה נשאר כמו במסמך */
export function fromRecord(rec) {
  // תאריך אחר: תוכנה אחרת שינתה את התבנית מאז, והערכים ששמרנו לעצמנו כבר לא נכונים
  const mine = rec.app?.[APP]
  if (mine?.saved === rec.saved && mine.values && typeof mine.values === 'object') return mine.values
  const { page: P, body: B, sections } = rec.layout,
    S = rec.style && typeof rec.style === 'object' ? rec.style : {},
    regular = rec.base === 'regular' || rec.base === 'parallel'
  const roles = {},
    extra = { base: rec.base, page: P, body: B, top: rec.layout, sections: {}, zones: P.hfZones }
  for (const s of sections)
    for (const r of s.roles || []) {
      const key = roleKey(r)
      roles[key] = set({
        show: s.position !== 'hidden',
        place: { right: 'inner', left: 'outer', top: 'bottom', hidden: 'bottom' }[s.position] || s.position,
        cols: num(s.columns, 1, 3),
        runIn: !!s.runIn,
        title: !!s.showTitle,
        font: text(s.font),
        size: num(s.fontSize, 4, 96),
        lead: s.lead === 'until' ? 'until' : s.lead === 'words' && s.leadN ? String(Math.min(3, s.leadN)) : ''
      })
      extra.sections[key] = s
    }
  for (const m of Array.isArray(S.marks) ? S.marks : [])
    if (m && roles[roleKey(m)]) Object.assign(roles[roleKey(m)], set({ mark: among(MARK_FORMATS, m.mark), label: among(MARK_FORMATS, m.label), reset: /^(none|h[1-4])$/.test(m.reset) ? m.reset : undefined, ink: typeof m.ink === 'boolean' ? m.ink : undefined }))
  const heads = {}
  for (const level of [1, 2, 3, 4]) {
    const h = S.headings?.[level]
    if (h) heads[level] = set({ font: text(h.font), size: num(h.size, ...RANGE.size), align: /^(right|center|left)$/.test(h.align) ? h.align : undefined, deco: among(HEADING_DECOS, h.deco), num: h.num === 'none' ? '' : among(HEADING_FORMATS, h.num), start: /^(page|odd|even)$/.test(h.startOn) ? h.startOn : undefined, drop: num(h.dropTop, ...RANGE.dropTop), ...(h.num === 'custom' && { numBefore: label(h.numBefore), numForm: among(NUMBER_FORMS, h.numForm), numAfter: label(h.numAfter) }) })
  }
  const b = S.body || {},
    M = rec.layout.marks || {},
    rules = [M.toraniRule, S.rule]
  return set({
    v: 3,
    template: rec.base,
    paper: 'own',
    w: P.w,
    h: P.h,
    margin: 20,
    top: P.top,
    bottom: P.bottom,
    inner: P.inner,
    outer: P.outer,
    mirror: !!P.mirror,
    header: extra.zones ? 'zones' : !P.header ? '' : P.headerText === 'title' ? 'title' : 'auto',
    pageNum: /^(bottom-center|bottom-outer|top-outer|)$/.test(P.pageNum ?? '') ? P.pageNum || '' : 'bottom-center',
    pageNumFmt: P.pageNumFmt === 'num' ? 'num' : 'heb',
    cols: regular ? num(B.columns, 1, 3) : undefined,
    colRule: !!B.colRule,
    headIn: !!B.headInCols,
    alignCols: !!B.alignCols,
    print: !!B.print,
    font: text(b.font),
    size: num(b.size, ...RANGE.size),
    lh: num(b.lh, ...RANGE.lh),
    gap: num(b.spaceAfter, ...RANGE.spaceAfter),
    lastCenter: typeof b.lastCenter === 'boolean' ? b.lastCenter : undefined,
    paraNum: b.num === 'none' ? '' : among(PARA_NUM_FORMATS, b.num),
    rule: rules.find(r => RULE_STYLES.some(([k]) => k === r)),
    side: M.sideHead,
    cover: text(S.cover),
    heads,
    roles,
    extra
  })
}

/** הגופנים שהתבנית מבקשת @param {any} values ההגדרות שיצאו ממנה @returns {string[]} */
export const fontsOf = values => [...new Set([values.font, ...Object.values(values.heads || {}).map(h => h.font), ...Object.values(values.roles || {}).map(r => r.font)].filter(Boolean))]

/** קובץ אחד, עם תבנית אחת או יותר. זורק שגיאה בעברית */
export function recordsIn(file) {
  const old = (() => {
    try {
      return JSON.parse(file)
    } catch {
      return null
    }
  })()
  return old?.kind === 'roshem-design' ? [old] : layoutsInFile(file)
}

/** תבנית תקינה, או שגיאה. המנוע משאיר במראה רק שדות שהוא מכיר; שדה של גרסה חדשה יותר נשאר בקובץ */
export function checkRecord(rec) {
  const out = check(rec),
    later = Object.entries(rec.style || {}).filter(([k]) => !STYLE_KEYS.includes(k))
  if (out.style && later.length) out.style = { ...Object.fromEntries(later), ...out.style }
  return out
}
