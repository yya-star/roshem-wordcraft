// החיפוש של רושם אופיס על מה שהגשר שולח, בלי דפדפן: node find_marks_node.mjs <pane> <הודעה.json> <חיפושים.json>
// לכל חיפוש: התוצאות, ומה שהעורך (editor.js) שולח לגשר כדי לסמן אותן בדפי הכתיבה
import { readFileSync } from 'node:fs'
import { pathToFileURL } from 'node:url'

const [dir, file, asks] = process.argv.slice(2)
const load = name => import(pathToFileURL(`${dir}/${name}`).href)
const { Editor } = await load('editor.js')
const { search } = await load('match.js')
const wait = () => new Promise(r => setTimeout(r, 5))

const sent = []
let going = 0,
  together = 0
const editor = new Editor(async m => {
  together = Math.max(together, ++going)
  await wait()
  going--
  sent.push(m)
  return true
})
editor.read(JSON.parse(readFileSync(file, 'utf8')))
const texts = editor.texts()
const settle = async () => {
  do await wait()
  while (going)
  await wait()
}

const out = { searches: [] }
for (const [q, o] of JSON.parse(readFileSync(asks, 'utf8'))) {
  const hits = search(texts, q, o)
  sent.length = 0
  editor.allHits = () => hits
  // חלון החיפוש מוסר רק את התוצאות הראשונות
  editor.highlight(hits.slice(0, 2))
  await settle()
  out.searches.push({ q, hits: hits.map(({ id, last, from, to, found }) => ({ id, last, from, to, found })), sent: sent.filter(m => m.type === 'found') })
}
// סגירת החיפוש מוחקת את הסימון, ופעם שנייה אין מה למחוק
sent.length = 0
editor.highlight([])
await settle()
editor.highlight([])
await settle()
out.closed = [...sent]
// הקלדה מהירה בחיפוש: הבקשות אינן יוצאות יחד, והאחרונה היא של מה שבחיפוש עכשיו
sent.length = together = 0
const some = out.searches[0].hits
for (let n = 1; n <= 5; n++) {
  editor.allHits = () => some.slice(0, n)
  editor.highlight(some.slice(0, 1))
}
await settle()
out.fast = { together, last: sent.at(-1)?.hits?.length, count: sent.length }
process.stdout.write(JSON.stringify(out))
