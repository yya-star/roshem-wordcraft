// העורך של החלונית (shell-src/editor.js) כשלוחצים בזמן שהוא עסוק בשינוי: node busy_click_node.mjs <pane> <הודעה.json> <מקרים.json>
// מקרה: { edits, clicks: [{ anchor, head? }] }. לכל מקרה: מה נשלח לגשר, לפי הסדר, ומה כבר נשלח לפני שהשינוי חזר
import { readFileSync } from 'node:fs'
import { pathToFileURL } from 'node:url'

const [dir, file, cases] = process.argv.slice(2)
const { Editor } = await import(pathToFileURL(`${dir}/editor.js`).href)
const data = JSON.parse(readFileSync(file, 'utf8'))
const turn = () => new Promise(r => setTimeout(r, 2))

const out = []
for (const { edits, clicks } of JSON.parse(readFileSync(cases, 'utf8'))) {
  const sent = [],
    waits = []
  let going = 0,
    together = 0
  const editor = new Editor(m => {
    sent.push(m)
    together = Math.max(together, ++going)
    return new Promise(r => waits.push(() => (going--, r(true))))
  })
  editor.read(data)
  if (edits.length) editor.change(edits)
  for (const c of clicks) {
    editor.place(c.anchor, c.head)
    await turn()
  }
  const early = sent.length
  // הגשר עונה, בקשה אחרי בקשה
  while (waits.length) {
    waits.shift()()
    await turn()
  }
  out.push({ sent, early, together })
}
process.stdout.write(JSON.stringify(out))
