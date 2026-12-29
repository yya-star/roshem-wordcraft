// SPDX-License-Identifier: AGPL-3.0-only
// טופס העיצוב, לצד העמודים: לשונית לכל נושא, ובכל אחת מה שמשתמשים בו הרבה, והשאר תחת "עוד אפשרויות".
// מה שאין לו משמעות בתבנית הנוכחית לא מוצג
import { PAPERS, SPACING, HEAD, placesOf } from '../../../pane/settings.js'
import { MARK_FORMATS, HEADING_FORMATS, PARA_NUM_FORMATS } from 'roshem/util.js'
import { HEADING_DECOS } from 'roshem/doc/model.js'
import { RULE_STYLES, SIDE_PLACES, SIDE_LOOKS, SIDE_ALIGN, SIDE_COLORS, SIDE_HEIGHTS } from 'roshem/doc/notelook.js'
import { START_ON } from 'roshem/doc/pagerules.js'
import { builder, select as choice } from '../../../shared/dom.js'

const el = builder(document)
const field = (label, input) => el('label', { class: input.type === 'checkbox' ? 'check' : '' }, el('span', {}, label), input)
const select = (value, options, on) => {
  const s = choice(el, options, value)
  s.onchange = () => on(s.value)
  return s
}
const number = (value, min, max, step, on) => {
  const i = el('input', { type: 'number', min, max, step, value })
  i.onchange = () => {
    // שדה ריק או מחוץ לתחום חוזר למה שהיה
    if (i.value !== '' && i.validity.valid) on(+i.value)
    else i.value = String(value)
  }
  return i
}
const check = (value, on) => {
  const i = el('input', { type: 'checkbox', checked: value })
  i.onchange = () => on(i.checked)
  return i
}
const pairs = (...fields) => el('div', { class: 'pairs' }, fields.flat())
const part = (name, ...fields) => el('section', {}, el('h3', {}, name), fields)

const COLS = [
  [1, 'טור אחד'],
  [2, 'שני טורים'],
  [3, 'שלושה טורים']
]
const LEADS = [
  ['', 'בלי הדגשה'],
  ['1', 'מילה ראשונה'],
  ['2', 'שתי מילים'],
  ['3', 'שלוש מילים'],
  ['until', 'עד הנקודה או הנקודתיים']
]
const RESETS = [
  ['none', 'ברצף בכל החיבור'],
  ['h1', 'מחדש בכל כותרת ראשית'],
  ['h2', 'מחדש גם בכותרת משנה'],
  ['h3', 'מחדש גם ברמה 3']
]
const ALIGNS = [['', 'כמו בתבנית'], ['right', 'בימין'], ['center', 'במרכז'], ['left', 'בשמאל']]
const DECOS = Object.entries(HEADING_DECOS)
const COVERS = [
  ['', 'בלי'],
  ['plain', 'פשוט'],
  ['frame', 'במסגרת'],
  ['gate', 'שער מצויר'],
  ['full', 'שער מלא'],
  ['dedication', 'הקדשה'],
  ['memorial', 'לעילוי נשמת']
]
const HEAD_NUMS = [['', 'בלי'], ...Object.entries(HEADING_FORMATS).filter(([k]) => !['none', 'custom'].includes(k)).map(([k, f]) => [k, f.name])]
const PARA_NUMS = [['', 'בלי'], ...Object.entries(PARA_NUM_FORMATS).filter(([k]) => k !== 'none').map(([k, f]) => [k, f.name])]
const TABS = [
  ['page', 'דף'],
  ['text', 'טקסט'],
  ['heads', 'כותרות'],
  ['notes', 'הערות'],
  ['refs', 'תוכן ומפתח']
]

export const title = s => (s.main ? 'הערות שוליים' : s.name.replace(/^רושם – /, ''))

// מה שפתוח בטופס נשאר פתוח גם כשהוא נבנה שוב
let tab = 'page',
  level = 1,
  system = ''
const opened = new Set()

/**
 * @param {HTMLElement} root @param {import('../../../pane/settings.js').Settings} settings @param {import('../../../pane/book.js').Book} book @param {any} picker בורר הגופנים
 * @param {{ changed: (again?: boolean) => void, close: () => void }} on changed(true) – גם הטופס עצמו השתנה
 */
export function buildForm(root, settings, book, picker, { changed, close }) {
  const v = settings.values,
    free = ['regular', 'classic'].includes(v.template)
  const set = (k, again) => x => {
    settings.set(k, x)
    changed(again)
  }
  const font = (value, empty, on) => picker.field(value, empty, on)
  const redraw = () => buildForm(root, settings, book, picker, { changed, close })
  const more = (...fields) => {
    const own = fields.flat().filter(Boolean)
    if (!own.length) return null
    const d = el('details', { open: opened.has(tab) }, el('summary', {}, 'עוד אפשרויות'), own)
    d.ontoggle = () => (d.open ? opened.add(tab) : opened.delete(tab))
    return d
  }
  /** כפתורי בחירה של מה שמוצג: רמת כותרת, או מערכת */
  const pick = (name, options, value, on) =>
    el(
      'div',
      { class: 'pick', role: 'group', 'aria-label': name },
      options.map(([k, text, color]) => {
        const b = el('button', { type: 'button', 'aria-pressed': String(k === value) }, text)
        if (color) b.style.boxShadow = 'inset 0 -3px ' + color
        b.onclick = () => {
          on(k)
          redraw()
        }
        return b
      })
    )

  const page = () => [
    field('גודל', select(v.paper, [['doc', 'כמו במסמך'], ...Object.keys(PAPERS).map(p => [p, p]), ['own', 'מידה אחרת']], x => {
      const [w, h] = settings.paper(book.page)
      settings.assign({ paper: x, ...(x === 'own' && { w, h }) })
      changed(true)
    })),
    v.paper === 'own' && pairs(field('רוחב', number(v.w, 50, 600, 1, set('w'))), field('גובה', number(v.h, 50, 900, 1, set('h')))),
    field('שוליים', select(v.margin ? 'own' : 'doc', [['doc', 'כמו במסמך'], ['own', 'לפי מידה']], x => {
      const p = book.page,
        own = x === 'own'
      settings.assign({ margin: own ? 20 : 0, top: own && p ? p.top : 0, bottom: own && p ? p.bottom : 0, inner: own && p ? p.right : 0, outer: own && p ? p.left : 0 })
      changed(true)
    })),
    v.margin > 0 && [
      pairs([['top', 'למעלה'], ['bottom', 'למטה'], ['inner', v.mirror ? 'בפנים' : 'בימין'], ['outer', v.mirror ? 'בחוץ' : 'בשמאל']].map(([k, name]) => field(name, number(v[k] || v.margin, 5, 90, 1, set(k))))),
      field('מתחלפים בין ימין לשמאל', check(v.mirror, set('mirror', true)))
    ],
    field('כותרת עליונה', select(v.header, [['doc', 'מהמסמך'], ...(v.extra?.zones && v.extra.base === v.template ? [['zones', 'של התבנית']] : []), ['auto', 'הפרק הנוכחי'], ['title', 'שם המסמך'], ['', 'בלי']], set('header'))),
    field('מספר העמוד', select(v.pageNum, [['bottom-center', 'למטה במרכז'], ['bottom-outer', 'למטה בצד החיצוני'], ['top-outer', 'למעלה'], ['', 'בלי']], set('pageNum'))),
    field('צורת המספר', select(v.pageNumFmt, [['doc', 'כמו במסמך'], ['heb', 'אותיות'], ['num', 'ספרות']], set('pageNumFmt'))),
    field('דף שער', select(v.cover, COVERS, set('cover', true))),
    v.cover && el('p', { class: 'hint' }, 'השער הוא מה שכתוב לפני מעבר העמוד הראשון במסמך')
  ]

  const text = () => {
    const spacing = Object.keys(SPACING).find(k => Object.entries(SPACING[k][1]).every(([x, y]) => v[x] === y)) || '',
      several = free && (v.cols || Math.max(1, ...(book.page?.sections || []).map(s => s.cols))) > 1
    return [
      field('גופן', font(v.font, 'כמו בכתיבה', set('font'))),
      field('גודל', number(v.size || book.base.size || 12, 6, 40, 0.5, set('size'))),
      field('צפיפות', select(spacing, [...(spacing ? [] : [['', 'לפי מידה']]), ...Object.entries(SPACING).map(([k, x]) => [k, x[0]])], k => {
        if (SPACING[k]) settings.assign(SPACING[k][1])
        changed(true)
      })),
      free && field('טורים', select(v.cols, [[0, 'כמו במסמך'], ...COLS], x => set('cols', true)(+x))),
      several && field('שורות הטורים זו מול זו', check(v.colGrid, set('colGrid'))),
      more(
        field('ריווח שורות', number(v.lh, 0.8, 3, 0.05, set('lh', true))),
        field('רווח בין פסקאות', number(v.gap, 0, 40, 1, set('gap', true))),
        field('מספור הפסקאות', select(v.paraNum, PARA_NUMS, set('paraNum'))),
        field('שורה אחרונה במרכז', check(v.lastCenter, set('lastCenter'))),
        field('להצר רווחים כשמילה כמעט נכנסת', check(v.shrink, set('shrink'))),
        several && field('קו בין הטורים', check(v.colRule, set('colRule'))),
        several && field('סוף הטורים באותו גובה', check(v.alignCols, set('alignCols'))),
        several && field('כותרות בתוך הטור', check(v.headIn, set('headIn')))
      )
    ]
  }

  const heads = () => {
    const h = { ...HEAD, ...v.heads[level] }
    const own = (k, again) => x => {
      settings.setHead(level, k, x)
      changed(again)
    }
    return [
      part(
        'כל הכותרות',
        field('עיטור', select(v.deco, [['', 'כמו בתבנית'], ...DECOS], set('deco'))),
        field('גופן, גודל ויישור כמו במסמך', check(v.docHeads, set('docHeads')))
      ),
      part(
        'רמה אחת',
        pick('רמת כותרת', [1, 2, 3, 4].map(n => [n, 'כותרת ' + n]), level, n => (level = n)),
        field('גופן', font(h.font, 'כמו בתבנית', own('font'))),
        field('גודל', number(h.size || '', 6, 60, 0.5, own('size'))),
        field('מספור', select(h.num, h.num === 'custom' ? [...HEAD_NUMS, ['custom', 'מהתבנית']] : HEAD_NUMS, own('num'))),
        field('עיטור', select(h.deco, [['', 'כמו בכולן'], ...DECOS], own('deco'))),
        more(
          field('יישור', select(h.align, ALIGNS, own('align'))),
          field('מתחילה', select(h.start, [['', 'בהמשך העמוד'], ...START_ON.slice(2)], own('start', true))),
          h.start && field('נמוך מראש העמוד במ״מ', number(h.drop, 0, 150, 5, own('drop')))
        )
      )
    ]
  }

  const notes = () => {
    // המקום ברשימה קובע את ברירת המחדל של המערכת, ולכן הסדר כאן זהה לזה של buildMeta
    const list = [...book.systems].sort((a, b) => a.main - b.main)
    if (!list.some(s => s.id === system)) system = (list.find(s => s.count) || list[0])?.id
    const i = list.findIndex(s => s.id === system),
      s = list[i]
    if (!s) return []
    const c = settings.of(s, i)
    const own = (k, again) => x => {
      settings.setSystem(s, k, x)
      changed(again)
    }
    const beside = (name, k, options) => field(name, select(v.side[k], options, x => {
      settings.setSide(k, x)
      changed()
    }))
    const margin = c.place === 'margin',
      bottom = c.place === 'bottom'
    return [
      list.length > 1 && pick('מערכת', list.map(x => [x.id, title(x), x.color]), system, id => (system = id)),
      field('מוצגת בעימוד', check(c.show, own('show', true))),
      c.show && [
        field('מקום', select(c.place, placesOf(v.template), own('place', true))),
        field('ציון', select(c.mark, Object.entries(MARK_FORMATS).map(([k, m]) => [k, m.name]), own('mark', true))),
        field('גופן', font(c.font, 'כמו בכתיבה', own('font'))),
        field('גודל', number(c.size, 5, 30, 0.5, own('size'))),
        bottom && v.template !== 'mb' && field('טורים', select(c.cols, COLS, x => own('cols')(+x))),
        margin && [beside('צד', 'side', SIDE_PLACES), beside('מראה', 'look', SIDE_LOOKS)],
        more(
          c.mark !== 'none' && [field('מספור', select(c.reset, RESETS, own('reset'))), field('ציון בצבע המערכת', check(c.ink, own('ink')))],
          field('תחילת ההערה', select(c.lead, LEADS, own('lead'))),
          margin
            ? [
                beside('יישור', 'align', SIDE_ALIGN),
                beside('צבע', 'color', SIDE_COLORS),
                beside('גובה', 'at', SIDE_HEIGHTS),
                field('מודגש', check(v.side.bold, x => {
                  settings.setSide('bold', x)
                  changed()
                }))
              ]
            : [field('הערות זו אחר זו באותה שורה', check(c.runIn, own('runIn'))), field('שם המערכת מעל ההערות', check(c.title, own('title')))],
          bottom && field('קו לפני המערכת הזו', select(c.rule, [['', 'כמו בכולן'], ...RULE_STYLES], own('rule')))
        )
      ],
      part('כל ההערות', field('קו בין הטקסט להערות', select(v.rule, [['', 'כמו בתבנית'], ...RULE_STYLES], set('rule'))))
    ]
  }

  const refs = () => [
    field('תוכן עניינים', select(v.toc, [['doc', 'כמו במסמך'], ['start', 'בתחילת החיבור'], ['end', 'בסוף החיבור'], ['', 'בלי']], set('toc', true))),
    ['start', 'end'].includes(v.toc) && field('עד רמה', number(v.tocDepth, 1, 4, 1, set('tocDepth'))),
    book.marked.size
      ? field('מפתח עניינים בסוף', check(v.index, set('index')))
      : el('p', { class: 'hint' }, 'מפתח עניינים יופיע בסוף החיבור כשיסומנו ערכים: לשונית "רושם" ← הוספה ← ערך למפתח העניינים'),
    field('מפתח מקורות בסוף', check(v.sources, set('sources'))),
    v.sources && el('p', { class: 'hint' }, 'הפסוקים, הדפים והסימנים שכתובים בחיבור, לפי סדר הספרים, עם מספרי העמודים. נאסף רק מה שכתוב במפורש, למשל: בראשית א, ב; ברכות ב ע״א; או״ח סימן א')
  ]

  const names = el(
    'div',
    { class: 'tabs', role: 'tablist' },
    TABS.map(([id, name]) => {
      const b = el('button', { type: 'button', role: 'tab', id: 'tab-' + id, tabIndex: id === tab ? 0 : -1, 'aria-selected': String(id === tab), 'aria-controls': 'fields' }, name)
      b.dataset.tab = id
      b.onclick = () => {
        tab = id
        redraw()
      }
      return b
    })
  )
  names.onkeydown = e => {
    const by = { ArrowLeft: 1, ArrowRight: -1 }[e.key] // מימין לשמאל: הבאה היא משמאל
    if (!by) return
    e.preventDefault()
    tab = TABS[(TABS.findIndex(t => t[0] === tab) + by + TABS.length) % TABS.length][0]
    redraw()
    root.querySelector('[aria-selected=true]').focus()
  }
  const reset = el('button', { type: 'button', title: 'כל ההגדרות, בכל הלשוניות' }, 'חזרה לברירת המחדל')
  reset.onclick = () => {
    settings.reset()
    changed(true)
  }
  const end = el('button', { type: 'button', class: 'done' }, 'סגירה')
  end.onclick = close

  // הטופס נבנה שוב אחרי כל בחירה שמשנה אותו; מי שעובד במקלדת נשאר באותו שדה
  const old = root.querySelector('#fields'),
    same = old?.dataset.tab === tab,
    controls = () => [...root.querySelectorAll('#fields :is(input, select, button, summary)')],
    at = same ? controls().indexOf(document.activeElement) : -1,
    scroll = same ? old.scrollTop : 0
  const body = el('div', { id: 'fields', role: 'tabpanel', 'aria-labelledby': 'tab-' + tab }, { page, text, heads, notes, refs }[tab]().flat(3))
  body.dataset.tab = tab
  root.replaceChildren(names, body, el('footer', {}, reset, end))
  body.scrollTop = scroll
  if (at >= 0) controls()[at]?.focus()
}
