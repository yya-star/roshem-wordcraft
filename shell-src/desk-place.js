// SPDX-License-Identifier: AGPL-3.0-only
// בחירת מקום אחר להערה: הפסקה מוצגת בשולחן, ולוחצים על המילה שההערה תבוא אחריה
const TOKEN = /[\p{L}\p{M}\p{N}"'׳״־]+|\u0002|[^\s\ufffc]/gu

/** המקומות שאפשר להעביר אליהם: אחרי כל מילה, סימן פיסוק או ציון של הערה אחרת
 * @param {string} text @returns {{ text: string, from: number, to: number }[]} */
export const tokensOf = text => [...text.matchAll(TOKEN)].map(m => ({ text: m[0], from: m.index, to: m.index + m[0].length }))

/**
 * @param {{ el: any, blocks: any[], note: any, label: (id: string) => string, move: (to: { id: string, unit: number }) => void, close: () => void }} on
 * blocks – הפסקאות של הגוף לפי הסדר; note – שורה של השולחן; label – הסימן של הערה אחרת
 */
export function placePicker(on) {
  const { el, note } = on,
    blocks = on.blocks.filter(b => !b.sys && b.text.trim())
  let at = blocks.findIndex(b => b.id === note.block),
    word = -1
  const text = el('div', { class: 'desk-text', tabIndex: 0, role: 'listbox', 'aria-label': 'המילה שההערה תבוא אחריה', onkeydown: key }),
    before = el('button', { type: 'button', onclick: () => step(-1) }, 'לפסקה הקודמת'),
    after = el('button', { type: 'button', onclick: () => step(1) }, 'לפסקה הבאה')
  let places = []

  function step(by) {
    if (!blocks[at + by]) return
    at += by
    word = -1
    show()
    text.focus()
  }
  function choose(i) {
    const t = places[i]
    if (t && !t.own) on.move({ id: blocks[at].id, unit: t.to })
  }
  function light(i) {
    word = Math.max(0, Math.min(places.length - 1, i))
    text.querySelector('.here')?.classList.remove('here')
    places[word]?.node.classList.add('here')
    places[word]?.node.scrollIntoView({ block: 'nearest' })
  }
  function key(e) {
    const by = { ArrowLeft: 1, ArrowRight: -1 }[e.key]
    if (by) light(word + by)
    else if (e.key === 'Enter') choose(word)
    else if (e.key === 'Escape') on.close()
    else return
    e.preventDefault()
    e.stopPropagation()
  }
  function show() {
    const b = blocks[at],
      marks = new Map(b.notes),
      nodes = []
    let done = 0
    places = tokensOf(b.text).map((t, i) => {
      const id = t.text === '\u0002' && marks.get(t.from),
        own = id === note.id
      if (t.from > done) nodes.push(b.text.slice(done, t.from).replace(/\ufffc/g, ' '))
      done = t.to
      const node = el('span', { class: id ? (own ? 'mark own' : 'mark') : 'word', role: 'option', title: own ? 'ההערה הזאת' : '', onclick: () => choose(i) }, own ? '●' : id ? on.label(id) : t.text)
      nodes.push(node)
      return { ...t, node, own }
    })
    if (word < 0) word = places.findIndex(t => t.own)
    text.replaceChildren(...nodes)
    before.disabled = !blocks[at - 1]
    after.disabled = !blocks[at + 1]
  }
  show()
  const box = el('div', { class: 'desk-place' },
    el('p', {}, 'לוחצים על מילה, וההערה עוברת אל אחריה. ● – המקום של ההערה עכשיו.'),
    text,
    el('div', { class: 'desk-steps' }, before, after, el('button', { type: 'button', onclick: on.close }, 'ביטול')))
  return { box, focus: () => text.focus() }
}
