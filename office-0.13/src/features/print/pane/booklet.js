// SPDX-License-Identifier: AGPL-3.0-only
// הדפסה כחוברת: שני עמודים על כל צד של דף רחב, בסדר שמתאים לקיפול באמצע. הכריכה בימין
/** @returns {[number, number][]} לכל צד: העמוד השמאלי והימני; 0 – צד ריק */
export function bookletOrder(n) {
  const all = Math.ceil(n / 4) * 4,
    page = k => (k <= n ? k : 0),
    out = []
  for (let s = 0; s < all / 4; s++) {
    const a = 2 * s + 1,
      b = all - 2 * s
    out.push([page(a), page(b)], [page(b - 1), page(a + 1)])
  }
  return out
}

/** @param {HTMLElement} root @param {HTMLElement[]} shells @param {number} w @param {number} h מידות של עמוד אחד במ״מ */
export function imposeBooklet(root, shells, w, h) {
  root.style.cssText = shells[0].parentElement.style.cssText
  root.replaceChildren(
    ...bookletOrder(shells.length).map(sides => {
      const sheet = document.createElement('div')
      sheet.className = 'booklet-side'
      sheet.style.cssText = `width:${2 * w}mm;height:${h}mm`
      sides.forEach((k, i) => {
        if (!k) return
        const page = shells[k - 1].cloneNode(true)
        page.style.left = i * w + 'mm'
        sheet.append(page)
      })
      return sheet
    })
  )
}
