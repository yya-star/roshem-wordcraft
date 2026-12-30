// תמונות, צורות ותרשימים לחלונית העימוד: מה שיש בקובץ (media/), ומה ש־WordCraft מצייר (object/).
// פריט שאי אפשר להציג לא נעלם: במקומו מצויר סימן – מסגרת מקווקוות וכיתוב
const PX = 8 // פיקסלים למילימטר (כ־200 לאינץ׳), שהסימן ייראה נקי גם בהדפסה

/** @param {string} name מה חסר, כמו "תרשים" @param {number} w @param {number} h במילימטרים @returns {Promise<Blob>} PNG, כי בתוך שורה המנוע מציג רק תמונת פיקסלים */
export function lostMark(name, w = 40, h = 12) {
  ;[w, h] = [Math.min(400, Math.max(4, w)), Math.min(400, Math.max(4, h))]
  const c = document.createElement('canvas'),
    g = c.getContext('2d'),
    line = 0.35 * PX
  c.width = Math.round(w * PX)
  c.height = Math.round(h * PX)
  g.fillStyle = '#f4f4f4'
  g.fillRect(0, 0, c.width, c.height)
  g.strokeStyle = '#8a8a8a'
  g.lineWidth = line
  g.setLineDash([1.6 * PX, PX])
  g.strokeRect(line / 2, line / 2, c.width - line, c.height - line)
  const text = 'לא מוצג: ' + name,
    room = c.width - 2 * PX,
    font = size => `${size}px "Segoe UI", Arial, sans-serif`
  let size = Math.min(3.6 * PX, c.height * 0.55)
  g.font = font(size)
  size *= Math.min(1, room / g.measureText(text).width)
  if (size >= 1.5 * PX) {
    g.font = font(size)
    g.fillStyle = '#555'
    g.direction = 'rtl'
    g.textAlign = 'center'
    g.textBaseline = 'middle'
    g.fillText(text, c.width / 2, c.height / 2)
  } else {
    // קטן מכדי לכתוב בו: שני קווים באלכסון, שלא ייראה כמו מסגרת של המסמך
    g.setLineDash([])
    g.beginPath()
    g.moveTo(0, 0)
    g.lineTo(c.width, c.height)
    g.moveTo(c.width, 0)
    g.lineTo(0, c.height)
    g.stroke()
  }
  return new Promise(done => c.toBlob(done, 'image/png'))
}

/** קובץ פגום או סוג שהדפדפן לא מכיר @param {Blob} blob */
async function readable(blob) {
  const img = new Image(),
    url = URL.createObjectURL(blob)
  img.src = url
  try {
    await img.decode()
    return true
  } catch {
    return false
  } finally {
    URL.revokeObjectURL(url)
  }
}

// פריט שלא הגיע מבוקש שוב אחרי זמן שהולך וגדל: הכותרות נשלחות עם כל הקלדה, וכל בקשה מעסיקה את החלון של WordCraft
const WAIT = 10_000,
  LONGEST = 300_000
const KIND = /^(media|object)\/([^/]+)$/
/** @param {string} src @returns {Promise<{ blob?: Blob, place?: any, gone?: boolean }>} gone – הפריט כבר לא במסמך */
async function load(src) {
  const [, kind, name] = src.match(KIND),
    r = await fetch(kind + '/' + encodeURIComponent(name)).catch(() => null)
  if (r?.status === 410) return { gone: true }
  const blob = r?.ok ? await r.blob().catch(() => null) : null
  if (!blob || !(await readable(blob))) return {}
  return { blob, place: JSON.parse(r.headers.get('X-Place') || 'null') }
}

/** @param {(message: any) => void} toPane */
export function createPictures(toPane) {
  let turn = Promise.resolve()
  /** מה שלא הגיע: מבוקש שוב כשהמסמך נשלח איתו (אחרי ביטול, או כשהחלון חזר לצייר), אם הגיע הזמן
   * @type {Map<string, { type: string, tries: number, due: number }>} */
  const failed = new Map()
  /** @param {string} src */
  async function give(src, type) {
    const lost = src.match(/^lost\/([^/]+)\/(\d+)x(\d+)$/)
    if (lost) return toPane({ type, src, blob: await lostMark(lost[1], +lost[2], +lost[3]) })
    if (!KIND.test(src)) return // פריט מוסתר: לא נראה בעמוד, כמו ב־Word
    const got = await load(src)
    if (got.blob) failed.delete(src)
    else {
      const tries = failed.get(src)?.tries || 0
      // פריט שנמחק: אם הוא חוזר בביטול, מבקשים מיד
      failed.set(src, { type, tries: tries + 1, due: got.gone && !tries ? 0 : Date.now() + Math.min(LONGEST, WAIT * 2 ** tries) })
    }
    if (got.gone) return
    // בכותרת העמוד כבר יש סימן בכתב, והוא נשאר
    if (type === 'head-picture') toPane({ type, src, blob: got.blob || null, place: got.place || null })
    else toPane({ type, src, blob: got.blob || (await lostMark(src.startsWith('media/') ? 'תמונה' : 'צורה או תמונה')) })
  }
  /** מה ש־WordCraft מצייר מבוקש אחד אחד: כל אחד יכול להימשך, והדפדפן מחזיק מעט חיבורים לשרת – גם הלחיצות וההקלדה עוברות בהם */
  const ask = (src, type = 'image') => {
    const now = (src.startsWith('object/') ? turn : Promise.resolve()).then(() => give(src, type)).catch(e => console.error(e))
    if (src.startsWith('object/')) turn = now
    return now
  }
  return {
    ask,
    /** @param {any} data המסמך או מה שהשתנה בו @param {boolean} whole כל המסמך נשלח: מנסים שוב הכול */
    sent(data, whole) {
      if (!failed.size) return
      const text = JSON.stringify(data)
      for (const [src, one] of failed) {
        if (one.due === Infinity || (!whole && Date.now() < one.due) || !text.includes(JSON.stringify(src))) continue
        if (whole) one.tries = 0
        one.due = Infinity // בדרך
        ask(src, one.type)
      }
    }
  }
}
