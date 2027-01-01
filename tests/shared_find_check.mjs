// החיפושים והתוצאות שמשותפים לשלוש התוכנות, דרך החיפוש של החלון ובתווים של הגשר: node shared_find_check.mjs <pane>
import { readFileSync } from 'node:fs'
import { pathToFileURL } from 'node:url'
import { resolve } from 'node:path'

const { search, replaceEdits, replacement, invalid, FIND_SPECIALS, REPLACE_SPECIALS } = await import(pathToFileURL(resolve(process.argv[2], 'match.js')).href)
const cases = JSON.parse(readFileSync(new URL('shared/find-cases.json', import.meta.url), 'utf8'))
let bad = 0
const ok = (name, good, more) => {
  console.log((good ? 'ok   ' : 'FAIL ') + name + (good ? '' : ': ' + JSON.stringify(more).slice(0, 900)))
  if (!good) bad++
}
const put = s => s.replace(/①/g, '\u0002').replace(/②/g, '\ufffc')
/** טקסט רציף כפסקאות של הגשר @param {string} text */
const paras = text => text.split('\r').map((t, i) => ({ id: 'p' + i, box: 'b', text: t, looks: [], style: '' }))
function mark(text, q, o) {
  const list = paras(text),
    starts = []
  list.reduce((n, b) => (starts.push(n), n + b.text.length + 1), 0)
  let out = '',
    at = 0
  for (const h of search(list, q, o)) {
    const [a, z] = [starts[+h.id.slice(1)] + h.from, starts[+(h.last || h.id).slice(1)] + h.to]
    out += text.slice(at, a) + '⟦' + text.slice(a, z) + '⟧'
    at = z
  }
  return out + text.slice(at)
}
for (const [kind, wild] of [['codes', false], ['codes', true], ['search', false], ['wild', true]]) {
  const rows = cases[kind].filter(([text]) => !text.includes('③')),
    wrong = rows.flatMap(([marked, q, o]) => {
      const want = put(marked),
        got = mark(want.replace(/[⟦⟧]/g, ''), put(q), { nikud: true, wild, ...o })
      return got === want ? [] : [[q, o, want, got]]
    })
  ok(`${kind}${wild ? ', as wildcards' : ''}: ${rows.length} searches`, rows.length > 9 && !wrong.length, wrong)
}
const told = cases.problems.filter(([q, want]) => invalid(q, { wild: true }) !== want)
ok('a wrong pattern is explained', !told.length, told)
const doc = [
  { id: 'a', box: 'b', text: 'אב גד', looks: [], style: '' },
  { id: 'n', box: 'x', sys: 'end', text: 'אב', looks: [], style: '' },
  { id: 'c', box: 'b', text: 'אב\u0002 הו', looks: [], style: '' }
]
const ids = (q, o = {}) => search(doc, q, { nikud: true, ...o }).map(h => h.id + (h.last || '')).join()
ok('the whole work, the body and the notes', ids('אב') === 'a,n,c' && ids('אב', { where: 'body' }) === 'a,c' && ids('אב', { where: 'notes' }) === 'n', ids('אב'))
ok('^p goes over the paragraph end', ids('גד^pאב') === 'ac' && ids('גדאב') === '', ids('גד^pאב'))
const re = search(doc, '(א)(ב)', { regex: true, nikud: true, word: true })
ok('an expression: groups, and a whole word', re.length === 3 && ids('א', { regex: true, word: true }) === '' && ids('(', { regex: true }) === '', re)
ok('what is put instead', replaceEdits(re.slice(0, 1), '$2$1^&', { regex: true }, {})[0].text === 'באאב', replaceEdits(re.slice(0, 1), '$2$1^&', { regex: true }, {}))
const swap = (text, q, rv, o = { wild: true }) => replacement(rv, search(paras(text), q, { nikud: true, ...o })[0], o)
const swaps = [swap('אב גד', '(<[א-ת]@>) (<[א-ת]@>)', '\\2 \\1'), swap('אב', 'אב', '[^&]^s^p^l^t^^', {}), swap('אב', 'אב', '^m^c', {})]
ok('groups and codes in what is put instead', swaps[0] === 'גד אב' && swaps[1] === '[אב]\u00a0\r\n\t^' && swaps[2] === '^m^c', swaps)
const codes = list => list.flatMap(([, items]) => items.map(x => x[0]))
ok('only what works here is offered', !codes(FIND_SPECIALS).includes('^d') && !codes(REPLACE_SPECIALS).some(c => ['^m', '^n', '^c', '^d'].includes(c)), codes(REPLACE_SPECIALS))
console.log(bad ? `${bad} failed` : 'all good')
process.exitCode = bad ? 1 : 0
