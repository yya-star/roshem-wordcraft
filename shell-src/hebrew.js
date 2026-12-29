// SPDX-License-Identifier: AGPL-3.0-only
const VALUE = Object.fromEntries([...'אבגדהוזחטיכלמנסעפצקרשת'].map((c, i) => [c, i < 10 ? i + 1 : i < 19 ? (i - 8) * 10 : (i - 17) * 100]))
const FINAL = { ך: 'כ', ם: 'מ', ן: 'נ', ף: 'פ', ץ: 'צ' }

/** "יא", "ט״ו", "11" ← המספר; מה שאינו מספר ← 0 */
export function valueOf(t) {
  if (/^\d+$/.test(t)) return +t
  let sum = 0,
    last = 1000
  for (const c of t.replace(/["'׳״]/g, '')) {
    const v = VALUE[FINAL[c] || c]
    // במספר האותיות יורדות. "אב" היא מילה
    if (!v || v > last) return 0
    sum += v
    last = v
  }
  return sum
}
