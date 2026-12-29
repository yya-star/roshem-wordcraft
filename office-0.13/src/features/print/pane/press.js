// SPDX-License-Identifier: AGPL-3.0-only
// הדפסה לבית דפוס: כל עמוד במידה המדויקת שלו, באמצע דף גדול יותר, עם שטח גלישה וסימני חיתוך בפינות
const MARK = 5, // אורך של סימן חיתוך במ״מ
  AWAY = 2 // המרחק שלו מקו החיתוך, מעבר לגלישה

export const pressMargin = bleed => bleed + AWAY + MARK

/** @param {HTMLElement} root @param {HTMLElement[]} shells @param {number} w @param {number} h מידות העמוד במ״מ @param {number} bleed */
export function pressSheets(root, shells, w, h, bleed) {
  const m = pressMargin(bleed)
  root.style.cssText = shells[0].parentElement.style.cssText
  const line = (left, top, width, height) => {
    const e = document.createElement('div')
    e.className = 'crop'
    e.style.cssText = `left:${left}mm;top:${top}mm;width:${width}mm;height:${height}mm`
    return e
  }
  root.replaceChildren(
    ...shells.map(shell => {
      const sheet = document.createElement('div'),
        page = shell.cloneNode(true)
      sheet.className = 'press-side'
      sheet.style.cssText = `width:${w + 2 * m}mm;height:${h + 2 * m}mm`
      page.style.left = page.style.top = m + 'mm'
      sheet.append(page)
      for (const x of [m, m + w]) for (const y of [0, 2 * m + h - MARK]) sheet.append(line(x, y, 0, MARK))
      for (const y of [m, m + h]) for (const x of [0, 2 * m + w - MARK]) sheet.append(line(x, y, MARK, 0))
      return sheet
    })
  )
}
