// בדיקה מרושם שפועלת על הטקסט בלבד: אותו סימן בשתי צורות
const HEB = '\u05D0-\u05EA',
  NQ = '[\u0591-\u05C7]*'
const PAIRS = [
  { name: 'גרשיים', signs: ['"', '״'], re: new RegExp(`(?<=[${HEB}]${NQ})("|״)(?=[${HEB}])`, 'g') },
  { name: 'גרש', signs: ["'", '׳'], re: new RegExp(`(?<=[${HEB}]${NQ})('|׳)(?![${HEB}])`, 'g') }
]

const around = (b, from, to) => b.text.slice(Math.max(0, from - 18), to + 18).replace(/[\u0002\ufffc\r\n\f\v]/g, ' ')

/** @param {any[]} blocks @returns {{ name: string, label: string, found: { id: string, from: number, to: number, text: string }[], edits: any[] }[]} */
export function roshemChecks(blocks) {
  const out = []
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
