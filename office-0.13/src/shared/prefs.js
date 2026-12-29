// SPDX-License-Identifier: AGPL-3.0-only
// העדפות שנשמרות אצל התוכנה, ומשותפות לכל החלונות. הדפדפן שומר לפי כתובת, ולכל חלון יציאה אחרת.
// מה שנשמר בדפדפן לפני כן נשאר בתוקף עד שמשנים אותו
const values = new Map()
let store = () => {}

/** @param {Record<string, string>} all מה ששמור אצל התוכנה @param {(key: string, value: string) => void} save */
export function openPrefs(all, save) {
  for (const key in all) values.set(key, all[key])
  store = save
}
export const pref = key => {
  if (values.has(key)) return values.get(key)
  try {
    return localStorage.getItem(key)
  } catch {
    return null
  }
}
export function setPref(key, value) {
  if (values.get(key) === value) return
  values.set(key, value)
  store(key, value)
}
