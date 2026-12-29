// SPDX-License-Identifier: AGPL-3.0-only
// החלונות של כלי הטקסט: ניקוי, סוגריים, מילים ראשונות ותווים מיוחדים
import { pref, setPref } from '../../../shared/prefs.js'
import { builder, select } from '../../../shared/dom.js'
import { TEXT_RULES, SPECIAL_CHARS, ruleEdits, bracketEdits, toNoteEdits, toBracketEdits, leadEdits, rangeOf } from './tools.js'

const el = builder(document)
const KINDS = [
  ['round', 'עגולים ( )'],
  ['square', 'מרובעים [ ]'],
  ['curly', 'מסולסלים { }']
]

const kept = (key, base) => ({ ...base, ...JSON.parse(pref('roshem-tool-' + key) || '{}') })
const keep = (key, o) => setPref('roshem-tool-' + key, JSON.stringify(o))

/** @param {{ editor: any, texts: (look?: boolean) => any[], systems: () => any[], label: (s: any) => string, picker: () => any, toast: (t: string) => void, back: () => void, smart: (on?: boolean) => boolean }} on */
export function createTools(on) {
  const { editor } = on
  function modal(title, content, ends) {
    const d = el('dialog', { class: 'tool' }, el('h2', {}, title), content, el('div', { class: 'ends' }, ends, el('button', { type: 'button', onclick: () => d.close() }, 'סגירה')))
    d.addEventListener('close', () => {
      d.remove()
      on.back()
    })
    document.body.append(d)
    d.showModal()
    return d
  }
  const row = (name, input) => el('label', {}, name, input)
  const tick = (name, value, set, hint) => el('label', { class: 'tick' }, el('input', { type: 'checkbox', checked: value, onchange: e => set(e.target.checked) }), el('span', {}, name, hint ? el('small', {}, hint) : null))
  const main = (text, act) => el('button', { type: 'button', value: 'ok', onclick: act }, text)
  const done = (n, what) => on.toast(n ? `${what}: ${n}. Ctrl+Z מבטל הכול` : 'אין מה לשנות')
  /** רק בקטע המסומן, אם סומן קטע */
  const scoped = () => {
    const range = rangeOf(on.texts(), editor.cursor())
    return { range, note: el('p', { class: 'scope' }, range ? 'רק בקטע המסומן' : 'בכל החיבור. לקטע אחד – יש לסמן אותו קודם') }
  }

  function clean() {
    const o = kept('clean', { rules: ['gershayim', 'maqaf', 'spaces'], notes: true }),
      { range, note } = scoped()
    const edits = ids => ruleEdits(on.texts(), ids, { notes: o.notes, range })
    const counts = {}
    const paint = () => {
      keep('clean', o)
      for (const r of TEXT_RULES) counts[r.id].textContent = String(edits([r.id]).length || '–')
    }
    const lines = TEXT_RULES.filter(r => !(range && r.id === 'emptyparas')).map(r =>
      el('label', { class: 'tick' }, el('input', { type: 'checkbox', checked: o.rules.includes(r.id), onchange: e => {
        o.rules = e.target.checked ? [...o.rules, r.id] : o.rules.filter(x => x !== r.id)
        paint()
      } }), el('span', {}, r.name, el('small', {}, r.hint)), (counts[r.id] = el('b', { title: 'כמה נמצאו' })))
    )
    if (range) counts.emptyparas = el('b')
    modal(
      'ניקוי הטקסט',
      [
        note,
        ...lines,
        el('hr'),
        tick('גם בהערות', o.notes, v => {
          o.notes = v
          paint()
        }),
        on.smart && tick('גרש וגרשיים עבריים תוך כדי הכתיבה', on.smart(), on.smart, 'ר"ת הופך לבד ל־ר״ת, כשממשיכים להקליד')
      ],
      main('ניקוי', () => {
        done(editor.change(edits(o.rules)), 'תיקונים')
        paint()
      })
    )
    paint()
  }

  const look = o => {
    const size = el('input', { type: 'number', min: 30, max: 300, step: 5, value: o.pct, onchange: () => size.validity.valid && size.value && (o.pct = +size.value) })
    return [
      row('גודל באחוזים', size),
      row('גופן', on.picker().field(o.f || '', 'בלי שינוי', v => (o.f = v))),
      row('הדגשה', select(el, [['', 'בלי שינוי'], ['true', 'מודגש'], ['false', 'לא מודגש']], o.b ?? '', v => (o.b = v))),
      row('סגנון טקסט', select(el, [['', 'בלי שינוי'], ...editor.styles().char.filter(s => s.quick).map(s => [s.id, s.name])], o.c || '', v => (o.c = v)))
    ]
  }
  const lookOf = o => ({ pct: o.pct, f: o.f || undefined, b: o.b === '' || o.b === undefined ? undefined : o.b === 'true', c: o.c || undefined })

  function brackets() {
    const o = kept('brackets', { kind: 'round', act: 'look', what: 'all', notes: true, pct: 85 }),
      { range, note } = scoped(),
      systems = on.systems()
    if (!systems.some(s => s.id === o.sys)) o.sys = (systems.find(s => !s.main) || systems[0])?.id
    const body = el('div'),
      count = el('p', { role: 'status' })
    const edits = () => {
      const all = on.texts(true)
      if (o.act === 'look') return bracketEdits(all, o.kind, o.what, lookOf(o), { notes: o.notes, range })
      const list = o.act === 'note' ? toNoteEdits(all, o.kind, o.sys, { range }) : toBracketEdits(all, o.kind, o.sys, { range })
      return { edits: list, count: list.length }
    }
    const tell = () => {
      keep('brackets', o)
      count.textContent = o.act === 'text' ? `${edits().count} הערות יהפכו לסוגריים` : `נמצאו ${edits().count} זוגות`
    }
    const paint = () => {
      body.replaceChildren(
        ...(o.act === 'look'
          ? [
              row('על מה', select(el, [['all', 'הסוגריים ומה שבתוכם'], ['inside', 'רק מה שבתוכם'], ['brackets', 'רק הסוגריים עצמם']], o.what, v => (o.what = v))),
              ...look(o),
              tick('גם בהערות', o.notes, v => {
                o.notes = v
                tell()
              })
            ]
          : [
              row(o.act === 'note' ? 'לאיזו מערכת' : 'מאיזו מערכת', select(el, systems.map(s => [s.id, on.label(s)]), o.sys, v => {
                o.sys = v
                tell()
              })),
              el('p', { class: 'scope' }, o.act === 'note' ? 'סוגריים בתחילת פסקה, כמו (א), נשארים במקומם' : 'הערה ריקה, או הערה עם תמונה, נשארת')
            ])
      )
      tell()
    }
    modal(
      'סוגריים',
      [
        note,
        row('מה לעשות', select(el, [['look', 'לעצב את הסוגריים'], ['note', 'להפוך סוגריים להערות'], ['text', 'להחזיר הערות לסוגריים בטקסט']], o.act, v => {
          o.act = v
          paint()
        })),
        row('סוג', select(el, KINDS, o.kind, v => {
          o.kind = v
          tell()
        })),
        body,
        count
      ],
      main('ביצוע', () => {
        done(editor.change(edits().edits), 'שינויים')
        tell()
      })
    )
    paint()
  }

  function lead() {
    const o = kept('lead', { choice: '1', where: 'style', pct: 120, b: 'true' }),
      { range, note } = scoped(),
      all = on.texts(true),
      cursor = editor.cursor()?.head,
      style = all.find(b => b.id === cursor?.id && !b.sys)?.style,
      name = editor.styles().para.find(s => s.id === style)?.name
    const places = [...(style ? [['style', `הפסקאות בסגנון "${name || 'רגיל'}"`]] : []), ['body', 'כל הפסקאות שבגוף, בלי כותרות'], ...on.systems().map(s => [s.id, 'ההערות של ' + on.label(s)])]
    if (!places.some(p => p[0] === o.where)) o.where = places[0][0]
    const of = b => (!range || range.has(b.id)) && (o.where === 'style' || o.where === 'body' ? !b.sys && !b.level && !b.center && (o.where === 'body' || b.style === style) : b.sys === o.where)
    modal(
      'מילים ראשונות',
      [
        note,
        row('איפה', select(el, places, o.where, v => (o.where = v))),
        row('כמה', select(el, [['1', 'מילה אחת'], ['2', 'שתי מילים'], ['3', 'שלוש מילים'], ['4', 'ארבע מילים'], ['until', 'עד הנקודה או הנקודתיים']], o.choice, v => (o.choice = v))),
        ...look(o)
      ],
      main('עיצוב', () => {
        keep('lead', o)
        done(editor.change(leadEdits(on.texts(true), of, o.choice, lookOf(o))), 'פסקאות')
      })
    )
  }

  function chars() {
    const d = modal(
      'תווים מיוחדים',
      SPECIAL_CHARS.map(([group, list]) =>
        el('div', { class: 'chars' }, el('b', {}, group), el('div', {}, list.map(([c, title]) => el('button', { type: 'button', title, onclick: () => {
          d.close()
          if (!editor.insert(c)) on.toast('אי אפשר להוסיף כאן')
        } }, /^[\u00a0\u2009\u200e\u200f]$/.test(c) ? title : c))))
      ),
      null
    )
  }
  /** ערך למפתח: במקום הסמן, או בכל פסקה שהמילים נמצאות בה */
  function terms() {
    const known = el('div', { class: 'terms' }),
      at = editor.cursor()?.head
    const term = el('input', { value: editor.picked().replace(/[\u0002\ufffc\r\n\f\v]/g, ' ').trim(), maxLength: 120, required: true }),
      sub = el('input', { maxLength: 120 }),
      see = el('input', { maxLength: 120 })
    const add = places => {
      const t = { term: term.value.trim(), sub: sub.value.trim(), see: see.value.trim() }
      if (!t.term) return term.focus()
      if (!places.length) return on.toast('המילים לא נמצאו בחיבור')
      editor.addTerm(places, t)
      on.toast(places.length === 1 ? 'הערך סומן' : `הערך סומן ב־${places.length} פסקאות`)
      paint()
    }
    const everywhere = () => {
      const words = term.value.trim()
      return words ? on.texts().flatMap(b => (b.text.includes(words) ? [{ id: b.id, unit: b.text.indexOf(words) }] : [])) : []
    }
    function paint() {
      const groups = new Map()
      for (const t of editor.terms()) {
        const key = t.term + '\n' + t.sub
        groups.set(key, { ...t, n: (groups.get(key)?.n || 0) + 1 })
      }
      known.replaceChildren(
        ...[...groups.values()]
          .sort((a, b) => (a.term + a.sub).localeCompare(b.term + b.sub, 'he'))
          .map(t =>
            el('div', {}, el('span', {}, t.term + (t.sub ? ' – ' + t.sub : ''), el('small', {}, t.see ? ` ראה ${t.see}` : ` (${t.n})`)), el('button', { type: 'button', onclick: () => {
              editor.removeTerm(t)
              paint()
            } }, 'מחיקה'))
          )
      )
    }
    paint()
    modal(
      'ערך למפתח העניינים',
      [
        el('p', { class: 'scope' }, 'המפתח נבנה בסוף העימוד, עם מספרי העמודים. גם Word מכיר את הסימונים'),
        row('ערך', term),
        row('ערך משנה', sub),
        row('ראה (במקום מספר עמוד)', see),
        known
      ],
      [main('סימון כאן', () => add(at ? [at] : [])), el('button', { type: 'button', onclick: () => add(everywhere()) }, 'סימון בכל מקום')]
    )
  }

  /** @param {{ id: string }} doc @param {(address: string) => void} open */
  async function versions(doc, open) {
    const list = await (await fetch(`/api/doc/${doc.id}/versions`)).json(),
      day = t => new Date(t).toLocaleString('he-IL', { dateStyle: 'full', timeStyle: 'short' })
    const d = modal(
      'גרסאות קודמות',
      [
        el('p', { class: 'scope' }, list.length ? 'גרסה נפתחת כמסמך חדש, והקובץ שלכם לא משתנה. נשמרות 15 האחרונות, ואחת לכל יום שלפניהן, במחשב הזה בלבד' : 'עוד אין גרסאות. מהשמירה הראשונה והלאה כל שמירה תופיע כאן'),
        el('div', { class: 'terms' }, list.map((v, i) =>
          el('div', {}, el('span', {}, day(v.time), el('small', {}, i ? '' : ' – השמירה האחרונה')), el('button', { type: 'button', onclick: () => {
            d.close()
            open(`/api/doc/${doc.id}/versions/${v.name}`)
          } }, 'פתיחה'))
        ))
      ],
      null
    )
  }

  async function file(title, address) {
    const text = await (await fetch(address)).text()
    modal(title, el('pre', { dir: 'ltr', tabIndex: 0 }, text), null)
  }
  return { file, versions, terms, clean, brackets, lead, chars }
}
