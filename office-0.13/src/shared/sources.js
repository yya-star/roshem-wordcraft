// SPDX-License-Identifier: AGPL-3.0-only
// מראי המקומות שכתובים בחיבור: פסוקים, דפים בש"ס, וסימנים בטור ובשולחן ערוך. רק מה שכתוב במפורש; שום דבר לא מושלם מהידע של התוכנה,
// ומה שלא ברור (כמו "שם") נשאר בחוץ
const BIBLE = [
  ['תורה', ['בראשית', 'שמות', 'ויקרא', 'במדבר', 'דברים']],
  ['נביאים', ['יהושע', 'שופטים', 'שמואל א', 'שמואל ב', 'מלכים א', 'מלכים ב', 'ישעיה', 'ירמיה', 'יחזקאל', 'הושע', 'יואל', 'עמוס', 'עובדיה', 'יונה', 'מיכה', 'נחום', 'חבקוק', 'צפניה', 'חגי', 'זכריה', 'מלאכי']],
  ['כתובים', ['תהלים', 'משלי', 'איוב', 'שיר השירים', 'רות', 'איכה', 'קהלת', 'אסתר', 'דניאל', 'עזרא', 'נחמיה', 'דברי הימים א', 'דברי הימים ב']]
]
const SHAS = ['ברכות', 'שבת', 'עירובין', 'פסחים', 'שקלים', 'יומא', 'סוכה', 'ביצה', 'ראש השנה', 'תענית', 'מגילה', 'מועד קטן', 'חגיגה', 'יבמות', 'כתובות', 'נדרים', 'נזיר', 'סוטה', 'גיטין', 'קידושין', 'בבא קמא', 'בבא מציעא', 'בבא בתרא', 'סנהדרין', 'מכות', 'שבועות', 'עבודה זרה', 'הוריות', 'זבחים', 'מנחות', 'חולין', 'בכורות', 'ערכין', 'תמורה', 'כריתות', 'מעילה', 'תמיד', 'נדה']
const TUR = ['אורח חיים', 'יורה דעה', 'אבן העזר', 'חושן משפט']
/** כתיב אחר, וראשי תיבות ← השם שבראש הרשימה */
const ALSO = {
  תהילים: 'תהלים', ישעיהו: 'ישעיה', ירמיהו: 'ירמיה', 'שה״ש': 'שיר השירים', 'דה״י א': 'דברי הימים א', 'דה״י ב': 'דברי הימים ב', 'דהי״א': 'דברי הימים א', 'דהי״ב': 'דברי הימים ב', 'שמו״א': 'שמואל א', 'שמו״ב': 'שמואל ב', 'מל״א': 'מלכים א', 'מל״ב': 'מלכים ב',
  'ר״ה': 'ראש השנה', 'מו״ק': 'מועד קטן', 'ב״ק': 'בבא קמא', 'ב״מ': 'בבא מציעא', 'ב״ב': 'בבא בתרא', 'ע״ז': 'עבודה זרה', קדושין: 'קידושין', ערובין: 'עירובין', 'או״ח': 'אורח חיים', 'יו״ד': 'יורה דעה', 'אה״ע': 'אבן העזר', 'אבהע״ז': 'אבן העזר', 'חו״מ': 'חושן משפט'
}
const QUOTES = `["”״''׳]`
const any = list => list.map(n => n.replace(/״/g, `(?:''|${QUOTES})`).replace(/ /g, '\\s+')).sort((a, b) => b.length - a.length).join('|')
const names = list => any([...list, ...Object.keys(ALSO).filter(k => list.includes(ALSO[k]))])
const NUM = `[א-ת]{1,3}(?:${QUOTES}[א-ת])?${QUOTES}?`
// לפני השם יכולות לבוא אותיות שימוש ("ובתהלים"), ולא מילה אחרת
const START = `(?<![א-ת״"'׳])[ובכלמדש]{0,3}?`
const END = `(?![א-ת״"'׳])`

const BOOKS = BIBLE.flatMap(([, l]) => l)
const RULES = [
  // בראשית א, ב · תהלים קיט, א-ח · שמות פרק כ פסוק ב
  { kind: 'תנ״ך', re: new RegExp(`${START}(${names(BOOKS)})${QUOTES}?,?\\s+(?:פרק\\s+)?(${NUM})\\s*[,:\\s]\\s*(?:פסוק(?:ים)?\\s+)?(${NUM})(?:\\s*[-–־]\\s*(${NUM}))?${END}`, 'g'), sure: m => /[,:]|פרק|פסוק/.test(m[0]) },
  // ברכות ב ע"א · שבת דף ל, ב · ב"מ נט:  · חולין ק.
  { kind: 'ש״ס', re: new RegExp(`${START}(${names(SHAS)}),?\\s+(?:דף\\s+)?(${NUM})\\s*(?:([.:])(?=[\\s,;)\\]]|$)|,?\\s*(?:ע${QUOTES}?|עמוד\\s+)([אב])${QUOTES}?${END}|,\\s*([אב])${QUOTES}?${END})`, 'g'), sure: () => true },
  // או"ח סימן שכח סעיף ב · יו"ד סי' א ס"ב
  { kind: 'טור ושו״ע', re: new RegExp(`${START}(${names(TUR)}),?\\s+(?:סימן\\s+|סי${QUOTES}?\\s*)(${NUM})(?:,?\\s+(?:סעיף\\s+|סעי?${QUOTES}?\\s+|ס${QUOTES})(${NUM}))?${END}`, 'g'), sure: () => true }
]
const plain = t => t.replace(/["”''׳״]/g, '')
const standard = name => {
  const n = name.replace(/\s+/g, ' ').replace(/''|["”]/g, '״').replace(/['׳]/g, '׳')
  return ALSO[n] || n
}
const ORDER = [...BOOKS, ...SHAS, ...TUR]

/** @param {string} text @returns {{ from: number, to: number, kind: string, name: string, place: string, a: string, b: string }[]} */
export function sourcesIn(text) {
  const out = []
  for (const { kind, re, sure } of RULES)
    for (const m of text.matchAll(re)) {
      if (!sure(m)) continue
      const name = standard(m[1]),
        a = plain(m[2]),
        b = kind === 'ש״ס' ? (m[3] ? { '.': 'א', ':': 'ב' }[m[3]] : m[4] || m[5]) : plain(m[3] || '')
      const place = kind === 'ש״ס' ? `${a} ע״${b}` : kind === 'תנ״ך' ? `${a}, ${b}${m[4] ? '–' + plain(m[4]) : ''}` : `סימן ${a}${b ? ' סעיף ' + b : ''}`
      out.push({ from: m.index, to: m.index + m[0].length, kind, name, place, a, b })
    }
  return out.sort((x, y) => x.from - y.from)
}

/** לפי סדר הספרים, ובתוכם לפי המספר
 * @param {any[]} blocks @param {(t: string) => number} valueOf @param {(block: any) => any[]} [find] מה שכבר נמצא בו @returns {{ kind: string, name: string, places: { place: string, at: any[] }[] }[]} */
export function collect(blocks, valueOf, find = b => sourcesIn(b.text)) {
  const all = new Map()
  for (const block of blocks)
    for (const s of find(block)) {
      const key = s.name + '|' + s.place
      if (!all.has(key)) all.set(key, { ...s, at: [] })
      all.get(key).at.push({ id: block.id, from: s.from, to: s.to, note: !!block.sys })
    }
  const list = [...all.values()].sort((x, y) => ORDER.indexOf(x.name) - ORDER.indexOf(y.name) || valueOf(x.a) - valueOf(y.a) || valueOf(x.b) - valueOf(y.b))
  const books = []
  for (const s of list) {
    if (books.at(-1)?.name !== s.name) books.push({ kind: s.kind, name: s.name, places: [] })
    books.at(-1).places.push({ place: s.place, at: s.at })
  }
  return books
}
