// SPDX-License-Identifier: AGPL-3.0-only
// חיפוש בטקסט של החיבור, עם התעלמות מניקוד, מפיסוק ומאותיות סופיות, עם סימנים מיוחדים כמו ב־Word, ולפי עיצוב.
// מקבל את הפסקאות וההערות כמו שהעורך מוסר אותן (addon/word/text.js), ומחזיר מקומות באותה ספירה

export const FIND_SPECIALS = [
  ['סימני פסקה', [['^p', 'מעבר פסקה'], ['^l', 'שבירת שורה'], ['^t', 'טאב'], ['^w', 'רווח (אחד או יותר)']]],
  ['מעברים', [['^m', 'מעבר עמוד'], ['^n', 'מעבר טור']]],
  ['הערות ותמונות', [['^f', 'סימן של הערה'], ['^g', 'תמונה']]],
  ['תווים כלליים', [['^?', 'תו כלשהו'], ['^#', 'ספרה כלשהי'], ['^$', 'אות כלשהי'], ['^^', 'התו ^']]]
]
export const REPLACE_SPECIALS = [
  ['סימני פסקה', [['^p', 'מעבר פסקה'], ['^l', 'שבירת שורה'], ['^t', 'טאב']]],
  ['אחר', [['^&', 'הטקסט שנמצא'], ['^^', 'התו ^']]]
]

const CODE = { p: '\\r', l: '\\n', t: '\\t', w: '[ \\t\\u00a0]+', '?': '[^\\r\\n\\f\\v\\u0002\\ufffc]', '#': '\\d', $: '\\p{L}', '^': '\\^', m: '\\f', n: '\\v', f: '\\u0002', g: '\\ufffc' }
const NIKUD = /[֑-ׇֽֿׁׂׅׄ]/
const FINALS = { ך: 'כ', ם: 'מ', ן: 'נ', ף: 'פ', ץ: 'צ' }
const PUNCT = /[.,;:!?()[\]{}"'״׳\-–—־…]/
const LETTER = /[\p{L}\p{M}\p{N}_]/u
const special = q => /\^[pltw?#$^mnfg]/.test(q)

export function normalize(text, o) {
  let out = ''
  const map = []
  for (let i = 0; i < text.length; i++) {
    let c = text[i]
    if ((o.nikud && NIKUD.test(c)) || (o.punct && PUNCT.test(c))) continue
    if (!o.cs) c = c.toLowerCase()
    if (o.finals) c = FINALS[c] || c
    out += c
    for (let j = 0; j < c.length; j++) map.push(i)
  }
  return { out, map }
}

const quote = s => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
/** הטקסט הרגיל עובר את הנרמול של החיפוש, והסימנים המיוחדים הופכים לביטוי */
function pattern(q, o) {
  let src = '',
    plain = ''
  const flush = () => {
    src += quote(normalize(plain, o).out)
    plain = ''
  }
  for (let i = 0; i < q.length; i++)
    if (q[i] === '^' && CODE[q[i + 1]]) {
      flush()
      src += CODE[q[++i]]
    } else plain += q[i]
  flush()
  return src && new RegExp(src, 'gu' + (o.cs ? '' : 'i'))
}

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
  if (!o.regex) return ''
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
    codes = !o.regex && special(q)
  let re = null
  if (o.regex) {
    if (invalid(q, o)) return []
    re = new RegExp(q, 'gu' + (o.cs ? '' : 'i'))
  } else if (codes) re = pattern(q, o)
  const wanted = re ? null : normalize(q, o).out
  if (!re && !wanted) return []
  for (const s of streams(blocks, o, codes && q.includes('^p'))) {
    for (const [a, z, groups] of o.regex ? expression(s.text, re) : literal(s.text, re, wanted, o)) {
      if (o.word && (LETTER.test(s.text[a - 1] || '') || LETTER.test(s.text[z] || ''))) continue
      const start = s.parts.findLast(p => p[0] <= a),
        end = s.parts.findLast(p => p[0] <= z),
        [from, to] = [a - start[0], z - end[0]]
      if (fmt && (start !== end || !formatOk(start[1], from, to, fmt))) continue
      hits.push({ id: start[1].id, ...(start !== end && { last: end[1].id }), from, to, sys: start[1].sys, at: start[2], found: s.text.slice(a, z), groups, pre: show(s.text.slice(Math.max(0, a - 25), a)), match: show(s.text.slice(a, z)), post: show(s.text.slice(z, z + 25)) })
    }
  }
  return finish(blocks, hits)
}

function literal(text, re, wanted, o) {
  const n = normalize(text, o),
    out = []
  const add = (a, z) => {
    let end = n.map[z - 1] + 1
    // ניקוד שאחרי האות האחרונה שייך למה שנמצא
    while (o.nikud && end < text.length && NIKUD.test(text[end])) end++
    out.push([n.map[a], end])
  }
  if (re) {
    for (const m of n.out.matchAll(re)) if (m[0]) add(m.index, m.index + m[0].length)
  } else for (let i = n.out.indexOf(wanted); i >= 0; i = n.out.indexOf(wanted, i + wanted.length)) add(i, i + wanted.length)
  return out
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

/** הטקסט שנכנס במקום מה שנמצא: סימנים מיוחדים, ובביטוי רגולרי גם ‎$1 */
export function replacement(rv, hit, o) {
  if (o.regex) rv = rv.replace(/\$(\d)/g, (all, n) => hit.groups?.[n] ?? (n < (hit.groups?.length || 0) ? '' : all))
  return rv.replace(/\^([plt&^])/g, (all, c) => ({ p: '\r', l: '\n', t: '\t', '&': hit.found, '^': '^' })[c])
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
