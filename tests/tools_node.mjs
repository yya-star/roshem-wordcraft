// כלי הטקסט על מה שהגשר שולח, בלי דפדפן: node tools_node.mjs <pane> <הודעה.json>
// העורך (editor.js) קורא את ההודעה כמו בחלונית; כל כלי מחשב את השינויים שלו (tools.js, checks.js), והם נשלחים דרך editor.change –
// בדיוק מה שהגשר היה מקבל. מודפס גם הטקסט שאמור להיות אחרי השינויים, כדי להשוות לתוצאה ב־WordCraft
import { readFileSync } from 'node:fs'
import { pathToFileURL } from 'node:url'

const [dir, file] = process.argv.slice(2)
const load = name => import(pathToFileURL(`${dir}/${name}`).href)
const { Editor } = await load('editor.js')
const { TEXT_RULES, ruleEdits, leadEdits } = await load('tools.js')
const { roshemChecks } = await load('checks.js')
const { search, replaceEdits } = await load('match.js')

const sent = []
const editor = new Editor(m => (sent.push(m), Promise.resolve(true)))
editor.read(JSON.parse(readFileSync(file, 'utf8')))
const texts = editor.texts()

/** הטקסט אחרי השינויים: מהסוף להתחלה בכל פסקה; שינוי עם last מוחק עד תחילת הפסקה ההיא ומחבר אותן */
function after(edits) {
  const out = texts.map(b => ({ id: b.id, sys: b.sys, text: b.text, gone: false }))
  const at = new Map(out.map((b, i) => [b.id, i]))
  for (const e of [...edits].sort((a, b) => at.get(b.id) - at.get(a.id) || b.from - a.from)) {
    const b = out[at.get(e.id)]
    if (e.last) {
      const z = out[at.get(e.last)]
      b.text = b.text.slice(0, e.from) + (e.text || '') + z.text.slice(e.to)
      z.gone = true
    } else if (e.text != null) b.text = b.text.slice(0, e.from) + e.text + b.text.slice(e.to)
  }
  return out.filter(b => !b.gone).map(({ sys, text }) => ({ sys, text }))
}

/** מה שהכלי שולח לגשר, ומה שאמור לצאת. העורך לא שולח שינוי נוסף לפני שהקודם חזר */
async function send(edits) {
  sent.length = 0
  editor.change(edits)
  await new Promise(r => setTimeout(r))
  return { edits: sent[0]?.edits || [], want: after(edits) }
}

const out = { texts: texts.map(b => ({ id: b.id, sys: b.sys, text: b.text, looks: b.looks })) }
// ניקוי: כל הכללים, גם בהערות
out.clean = await send(ruleEdits(texts, TEXT_RULES.map(r => r.id), { notes: true }))
// בדיקה לפני הדפסה: התיקונים שהיא מציעה (גרש וגרשיים בשתי צורות)
out.checks = await send(roshemChecks(texts).flatMap(g => g.edits))
// מילים ראשונות: שתי מילים מודגשות בכל פסקה שבגוף
out.lead = await send(leadEdits(texts, b => !b.sys && !b.level && !b.center, '2', { pct: 100, b: true }))
// חיפוש והחלפה שעוברים מפסקה לפסקה, ורצף מודגש בהערה של שתי פסקאות: בשניהם הסוף בפסקה אחרת ב־WordCraft
out.joined = await send(replaceEdits(search(texts, '^p', { where: 'body' }).slice(0, 1), ' ', {}, null))
out.styled = await send(replaceEdits(search(texts, '', { where: 'notes', fmt: { b: 'yes' } }).slice(0, 1), 'חדש', {}, null))
process.stdout.write(JSON.stringify(out))
