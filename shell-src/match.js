// החיפוש של החלון, על המנוע המשותף לשלוש התוכנות (lib/findtext.js). מחליף את match.js של רושם אופיס 0.13, ומוסר לחלון שלו בדיוק אותו ממשק.
// כאן נשאר מה ששייך למסמך של הגשר: היקף, עיצוב, ביטוי רגולרי, מעבר בין פסקאות והטקסט שנכנס בהחלפה
import { edgesOk, patternProblem, textFinder } from './lib/findtext.js'
import { FULL_FIND_CODES, FULL_REPLACE_CODES, PatternError, WILD_CODES, readCode, replacementParts } from './lib/findcodes.js'

export { PatternError }

/** הסימנים שהגשר שם בטקסט במקום הערה ובמקום תמונה */
const CHARS = { note: '\u0002', graphic: '\ufffc' }

// מה שאין בטקסט שהגשר מוסר: מעבר מקטע, הערת מגיה ושדה. בהחלפה גם הלוח, ומעברי עמוד וטור, שהגשר לא יודע לכתוב
const NOT_HERE = ['^b', '^a', '^d']
const NOT_WRITTEN = [...NOT_HERE, '^c', '^m', '^n']
const NAMES = { ביאורים: 'הערות', '^f': 'סימן של הערה' }
const without = (list, no) =>
  list
    .map(([group, items]) => [NAMES[group] || group, items.filter(([code]) => !no.includes(code)).map(([code, name]) => [code, NAMES[code] || name])])
    .filter(([, items]) => items.length)
export const FIND_SPECIALS = [...without(FULL_FIND_CODES, NOT_HERE), ...WILD_CODES]
export const REPLACE_SPECIALS = without(FULL_REPLACE_CODES, NOT_WRITTEN)
export const isWild = code => WILD_CODES.some(([, items]) => items.some(x => x[0] === code))

// ציון של הערה או שבירת שורה מפסיקים את הטקסט, אבל לא מתחילים פסקה: שם ^ ו־$ לא מתאימים
function anchored(re, first, last) {
  const src = re.source
  if ((first || !src.includes('^')) && (last || !src.includes('$'))) return re
  let out = '',
    inSet = false
  for (let i = 0; i < src.length; i++) {
    const c = src[i],
      name = !inSet && src.slice(i).match(/^(?:\(\?<|\\k<)[\p{ID_Start}$_][\p{ID_Continue}$]*>/u)
    if (name) {
      out += name[0]
      i += name[0].length - 1
      continue
    }
    if (c === '\\') {
      out += c + src[++i]
      continue
    }
    if (c === '[') inSet = true
    if (c === ']') inSet = false
    out += !inSet && ((c === '^' && !first) || (c === '$' && !last)) ? '(?!)' : c
  }
  return new RegExp(out, re.flags)
}

/** @returns {string} מה לא תקין בביטוי, או ריק */
export function invalid(q, o) {
  if (!o.regex) return patternProblem(q, o, CHARS)
  try {
    new RegExp(q, 'u')
    return ''
  } catch {
    return 'ביטוי רגולרי לא תקין'
  }
}

const inScope = (b, where) => !where || (where === 'body' ? !b.sys : where === 'notes' ? !!b.sys : b.sys === where)

/** הטקסט לחיפוש: כל פסקה לחוד, או פסקאות סמוכות ברצף כשמחפשים גם את המעבר ביניהן */
function streams(blocks, o, join) {
  const out = []
  let last = null
  blocks.forEach((b, i) => {
    if (!inScope(b, o.where)) return
    if (join && last && !b.sys && last.box === b.box) {
      last.text += '\r'
      last.parts.push([last.text.length, b, i])
      last.text += b.text
      return
    }
    const s = { text: b.text, box: b.box, parts: [[0, b, i]] }
    out.push(s)
    if (!b.sys) last = s
  })
  return out
}

const lookOk = (l, f) =>
  (!f.char || (f.char === 'none' ? !l.c : l.c === f.char)) &&
  ['b', 'i', 'u'].every(k => !f[k] || l[k] === (f[k] === 'yes')) &&
  (!f.font || l.f.toLowerCase() === f.font.toLowerCase()) &&
  (!f.size || l.z === f.size)
export const active = f => !!f && Object.values(f).some(Boolean)
const formatOk = (b, from, to, f) => (!f.para || b.style === f.para) && (from === to || b.looks.every(([at, l], i) => at >= to || (b.looks[i + 1]?.[0] ?? b.text.length) <= from || lookOk(l, f)))

const SHOW = { '\u0002': '*', '\ufffc': '▣', '\r': ' ¶ ', '\n': ' ↵ ', '\f': ' ⤓ מעבר עמוד ', '\v': ' ⤓ מעבר טור ' }
const show = s => s.replace(/[\u0002\ufffc\r\n\f\v]/g, c => SHOW[c])

/**
 * @param {any[]} blocks
 * @param {{ nikud?: boolean, punct?: boolean, finals?: boolean, word?: boolean, cs?: boolean, regex?: boolean, where?: string, fmt?: any }} o
 * @returns {any[]} לפי סדר החיבור: id, from, to, ו־last כשהסוף בפסקה אחרת
 */
export function search(blocks, q, o) {
  const fmt = active(o.fmt) ? o.fmt : null
  if (!q) return fmt ? finish(blocks, formatted(blocks, o, fmt)) : []
  const hits = [],
    find = o.regex ? expressions(q, o) : textFinder(q, options(o), CHARS)
  if (!find) return []
  for (const s of streams(blocks, o, !o.regex && (o.wild || crosses(q)))) {
    for (const { from: a, to: z, groups } of find(s.text)) {
      const start = s.parts.findLast(p => p[0] <= a),
        end = s.parts.findLast(p => p[0] <= z),
        [from, to] = [a - start[0], z - end[0]]
      if (fmt && (start !== end || !formatOk(start[1], from, to, fmt))) continue
      hits.push({ id: start[1].id, ...(start !== end && { last: end[1].id }), from, to, sys: start[1].sys, at: start[2], found: s.text.slice(a, z), groups: o.wild && !o.regex ? [s.text.slice(a, z), ...groups.map(g => g && s.text.slice(...g))] : groups, pre: show(s.text.slice(Math.max(0, a - 25), a)), match: show(s.text.slice(a, Math.min(z, a + 200))), post: show(s.text.slice(z, z + 25)) })
    }
  }
  return finish(blocks, hits)
}

const options = ({ nikud, punct, finals, word, cs, prefix, suffix, space, forms, sounds, wild, controls }) => ({ nikud, punct, finals, word, cs, prefix, suffix, space, forms, sounds, wild, controls: !!controls })

/** האם מחפשים גם את המעבר בין פסקאות: ‎^p או ‎^13 */
function crosses(q) {
  for (let i = 0; i < q.length; i++) {
    const c = readCode(q, i)
    if (!c) continue
    if (c.key === 'p' || c.num === 13) return true
    i += c.len - 1
  }
  return false
}

/** ביטוי רגולרי, שהמנוע המשותף לא מכיר, באותו מבנה של תוצאות */
function expressions(q, o) {
  if (invalid(q, o)) return null
  const re = new RegExp(q, 'gu' + (o.cs ? '' : 'i'))
  return text =>
    expression(text, re)
      .map(([from, to, groups]) => ({ from, to, groups }))
      .filter(h => edgesOk(text, h.from, h.to, { word: o.word }))
}

function expression(text, re) {
  const out = []
  let at = 0
  for (const part of text.split(/([\u0002\ufffc\r\n\f\v])/)) {
    const first = !at || text[at - 1] === '\r',
      last = at + part.length === text.length || text[at + part.length] === '\r'
    if (!/^[\u0002\ufffc\r\n\f\v]$/.test(part)) for (const m of part.matchAll(anchored(re, first, last))) if (m[0]) out.push([at + m.index, at + m.index + m[0].length, [...m]])
    at += part.length
  }
  return out
}

/** בלי טקסט לחיפוש: רצפים של טקסט בעיצוב המבוקש */
function formatted(blocks, o, f) {
  const hits = []
  blocks.forEach((b, at) => {
    if (!inScope(b, o.where) || (f.para && b.style !== f.para) || !b.text) return
    const add = (from, to) => hits.push({ id: b.id, from, to, sys: b.sys, at, found: b.text.slice(from, to), pre: '', match: show(b.text.slice(from, to)).slice(0, 60), post: '' })
    let from = -1
    b.looks.forEach(([unit, l]) => {
      const ok = lookOk(l, f)
      if (ok && from < 0) from = unit
      if (!ok && from >= 0) {
        add(from, unit)
        from = -1
      }
    })
    if (from >= 0) add(from, b.text.length)
  })
  return hits
}

function finish(blocks, hits) {
  const heads = blocks.flatMap((b, i) => (b.level ? [[i, b.text]] : []))
  hits.sort((x, y) => x.at - y.at || x.from - y.from)
  let n = -1
  for (const h of hits) {
    while (n + 1 < heads.length && heads[n + 1][0] <= h.at) n++
    h.section = n >= 0 ? show(heads[n][1]) : ''
  }
  return hits
}

const BREAKS = { p: '\r', l: '\n' }
/** הטקסט שנכנס במקום מה שנמצא: סימנים מיוחדים, קבוצות של תבנית (‎\1), ובביטוי רגולרי גם ‎$1. קוד שהגשר לא יודע לכתוב נשאר כמו שהוקלד */
export function replacement(rv, hit, o) {
  const group = (all, n) => hit.groups?.[n] ?? (n < (hit.groups?.length || 0) ? '' : all)
  return replacementParts(rv, !!o.wild && !o.regex)
    .map(p => (p.group === 0 ? hit.found : p.group ? group('', p.group) : p.code ? BREAKS[p.code] || '^' + p.code : o.regex ? p.text.replace(/\$(\d)/g, group) : p.text))
    .join('')
}

/** @returns {any[]} השינויים להחלפה. שדה ריק עם עיצוב – הטקסט נשאר, ורק העיצוב משתנה */
export function replaceEdits(hits, rv, o, look) {
  const { para, ...own } = look || {},
    styled = Object.keys(own).length > 0
  return hits.map(h => ({
    id: h.id,
    ...(h.last && { last: h.last }),
    from: h.from,
    to: h.to,
    ...((rv || !(styled || para)) && { text: replacement(rv, h, o) }),
    ...(para && { para }),
    ...(styled && { look: own })
  }))
}
