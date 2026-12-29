// SPDX-License-Identifier: AGPL-3.0-only
// עמוד ראשון שונה: המנוע משאיר אותו בלי כותרות, וכאן נכנס אליו מה שנכתב בשבילו במסמך
import { fillZone } from './roshem/doc/headers.js'
import { pageNumText } from './roshem/layout/engine/pages.js'

/** @param {Iterable<HTMLElement>} pages @param {any} meta @param {any} doc הדף של המסמך */
export function firstPages(pages, meta, doc) {
  const P = meta.layout.page
  if (!P.hfZones || !doc?.first) return
  const all = [...pages],
    page = all[0]
  if (!page) return
  const chapter = page.querySelector('.flow-piece :is(h1, h2)')?.textContent || ''
  const ctx = { page: pageNumText(meta, 0), pages: pageNumText(meta, all.length - 1), chapter, h1: chapter, title: meta.title }
  for (const [box, part] of [[page.querySelector('.phead'), doc.first.top], [page.querySelector('.pnum'), doc.first.bottom]]) {
    if (!box || !part) continue
    box.style.visibility = ''
    box.classList.add('hfzones')
    box.querySelectorAll('.hfz').forEach((s, i) => (s.textContent = fillZone(part.zones[i], ctx)))
  }
}
