// SPDX-License-Identifier: AGPL-3.0-only
// כותרות העמוד שהמנוע לא מכיר: עמוד ראשון שונה, וכותרות אחרות בכל מקטע. הן נכנסות אחרי העימוד, למקום שהמנוע השאיר להן
import { fillZone } from 'roshem/doc/headers.js'
import { pageNumText } from 'roshem/layout/engine/pages.js'

const NONE = ['', '', '']
const HEADS = '.flow-piece[data-from="0"] :is(h1, h2)'
const text = h => [h.querySelector('.hnum')?.textContent, h.querySelector('.ht')?.textContent ?? h.textContent].filter(Boolean).join(' ')

/** השם של הפרק והסימן בכל עמוד: הראשון שמתחיל בו, ואם אין – זה שנמשך מהקודם @param {HTMLElement[]} pages */
function chapters(pages) {
  let last = '',
    h1 = '',
    h2 = ''
  return pages.map(p => {
    const all = [...p.querySelectorAll(HEADS)].filter(h => !h.closest('.titlepage')),
      of = tag => all.find(h => h.tagName === tag),
      here = { chapter: all[0] ? text(all[0]) : last, h1: of('H1') ? text(of('H1')) : h1, h2: of('H2') ? text(of('H2')) : h2 }
    for (const h of all) {
      last = text(h)
      if (h.tagName === 'H1') [h1, h2] = [last, '']
      else h2 = last
    }
    return here
  })
}

/** @param {HTMLElement | null} box @param {any} part @param {any} ctx @param {any} base הגופן הרגיל של הכותרות */
function fill(box, part, ctx, base) {
  if (!box) return
  box.style.visibility = part ? '' : 'hidden'
  if (!part) return
  box.classList.add('hfzones')
  const spans = box.querySelectorAll('.hfz')
  const zones = part.zones || NONE
  if (spans.length) spans.forEach((s, i) => (s.textContent = fillZone(zones[i], ctx)))
  else
    box.replaceChildren(...zones.map((t, i) => {
      const s = document.createElement('span')
      s.className = 'hfz hfz' + i
      s.textContent = fillZone(t, ctx)
      return s
    }))
  if (part.look?.font && part.look.font !== base.hfFont) box.style.fontFamily = `"${part.look.font}"`
  if (part.look?.size && part.look.size !== base.hfSize) box.style.fontSize = part.look.size + 'pt'
}

/** באיזה עמוד מתחילות הכותרות של כל מקטע. מקטע שמתחיל באמצע עמוד – מהעמוד הבא, כמו ב־Word
 * @param {any[]} sections @param {(id: string, off?: number) => number | null} pageOf */
export function startsOf(sections, pageOf) {
  let last = 0
  return sections.map((s, i) => {
    if (!i) return 0
    const at = pageOf(s.before),
      end = pageOf(s.after, 1e6)
    if (at === null || at === undefined) return last
    return (last = Math.max(last, s.start === 'continuous' && end === at ? at + 1 : at))
  })
}

/** @param {Iterable<HTMLElement>} list @param {any} meta @param {any} doc הדף של המסמך @param {(id: string, off?: number) => number | null} pageOf */
export function pageHeads(list, meta, doc, pageOf) {
  const P = meta.layout.page,
    pages = [...list],
    several = doc?.sections?.some(s => s.heads)
  if (!P.headsOfDoc || !pages.length || !(several || doc?.first)) return
  const names = chapters(several ? pages : pages.slice(0, 1)),
    starts = several ? startsOf(doc.sections, pageOf) : [0],
    total = pageNumText(meta, pages.length - 1)
  names.forEach((name, k) => {
    // כמה מקטעים יכולים להתחיל באותו עמוד. הקובע הוא האחרון
    const i = starts.findLastIndex(s => s <= k),
      heads = several ? doc.sections[i].heads : doc,
      odd = (k + (P.firstPage || 1)) % 2 === 1,
      part = k === starts[i] && heads.first ? heads.first : heads.even && !odd ? heads.even : heads.odd,
      ctx = { page: pageNumText(meta, k), pages: total, title: meta.title || '', ...name }
    fill(pages[k].querySelector('.phead'), part.top, ctx, P)
    fill(pages[k].querySelector('.pnum'), part.bottom, ctx, P)
    if (part.top) pages[k].querySelector('.phead')?.classList.toggle('rule', !!part.top.rule)
  })
}
