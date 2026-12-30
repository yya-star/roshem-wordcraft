// בדיקות מרושם שפועלות על הטקסט בלבד: שמות קדושים, ואותו סימן בשתי צורות
const HEB = '\u05D0-\u05EA',
  NQ = '[\u0591-\u05C7]*'
const word = s => [...s].map(c => c + NQ).join('')
const plain = m => m.replace(/[\u0591-\u05C7]/g, '')
const names = list => new RegExp(`(?<![${HEB}])([ובלמהכש]${NQ})?(${list.map(word).join('|')})(?![${HEB}])`, 'g')

// בספרים נהוג לכתוב ה׳ או אלקים. הבדיקה רק מציגה, והמחבר מחליט
const DIVINE = [
  { re: names(['יהוה']), to: () => 'ה׳' },
  { re: names(['אלהים', 'אלוהים', 'אלהי', 'אלוהי', 'אלהינו', 'אלוהינו', 'אלהיך', 'אלהיכם', 'אלהיהם']), to: m => plain(m).replace('ה', 'ק') }
]
const PAIRS = [
  { name: 'גרשיים', signs: ['"', '״'], re: new RegExp(`(?<=[${HEB}]${NQ})("|״)(?=[${HEB}])`, 'g') },
  { name: 'גרש', signs: ["'", '׳'], re: new RegExp(`(?<=[${HEB}]${NQ})('|׳)(?![${HEB}])`, 'g') }
]

const around = (b, from, to) => b.text.slice(Math.max(0, from - 18), to + 18).replace(/[\u0002\ufffc\r\n\f\v]/g, ' ')

/** @param {any[]} blocks @returns {{ name: string, label: string, found: { id: string, from: number, to: number, text: string }[], edits: any[] }[]} */
export function roshemChecks(blocks) {
  const out = []
  const divine = blocks.flatMap(b =>
    DIVINE.flatMap(({ re, to }) =>
      [...b.text.matchAll(re)].map(m => {
        const from = m.index + (m[1] || '').length,
          end = from + m[2].length
        return { id: b.id, from, to: end, text: around(b, from, end), edit: { id: b.id, from, to: end, text: to(m[2]) } }
      })
    )
  )
  if (divine.length) out.push({ name: 'שמות קדושים שכתובים במלואם', label: 'החלפה', each: true, found: divine, edits: divine.map(f => f.edit) })
  for (const { name, signs, re } of PAIRS) {
    const by = { [signs[0]]: [], [signs[1]]: [] }
    for (const b of blocks) for (const m of b.text.matchAll(re)) by[m[1]].push({ id: b.id, from: m.index, to: m.index + 1, text: around(b, m.index, m.index + 1) })
    const [typed, hebrew] = signs.map(s => by[s])
    if (!typed.length || !hebrew.length) continue
    const [few, sign] = hebrew.length >= typed.length ? [typed, signs[1]] : [hebrew, signs[0]]
    out.push({ name: `${name} בשתי צורות: ${hebrew.length} עבריים (${signs[1]}) ו־${typed.length} מהמקלדת (${signs[0]})`, label: `הכול ב־${sign}`, found: few, edits: few.map(f => ({ id: f.id, from: f.from, to: f.to, text: sign })) })
  }
  return out
}
