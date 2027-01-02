// מדידה בחלון אמיתי: לחיצה בעמוד המעומד ומיד הקלדה (docs/WRITE-IN-PAGE-PLAN.md, שלב 0). node click_type.cjs [docx]
// לאן הולכת המקלדת אחרי לחיצה, מתי הסמן מגיע, לאן הגיעו האותיות, לחיצה כשהחלונית עסוקה, לחיצה על אות מנוקדת, וכמה עולה כל מקש.
// אין כאן פסק דין של עבר או נכשל: נכשלת רק מדידה שלא הצליחה לרוץ. הטבלה ב־out/click/table.md, והמספרים ב־runs.json.
// node click_type.cjs --check – החשבון בלבד, בלי חלון
const path = require('path'), fs = require('fs'), os = require('os')
const { spawn, execFileSync } = require('child_process')
const { createRequire } = require('module')
const wait = ms => new Promise(r => setTimeout(r, ms))

const KEYS = 'QWERTYUIOP'
const ENOUGH = 18 * 60000 // על מחשב איטי עוצרים כאן ומציגים את מה שנמדד, לפני המגבלה של 25 דקות
/** ממתין לתשובה, ואם היא לא באה בזמן – שגיאה עם שם הפעולה. בלי זה המדידה הייתה נתקעת עד סוף הזמן, והיומן לא היה מראה מי לא ענה */
function within(answer, ms, what) {
  let timer
  const late = new Promise((_, no) => (timer = setTimeout(() => no(Error(`no answer in ${Math.round(ms / 100) / 10} seconds: ${what}`)), ms)))
  return Promise.race([answer, late]).finally(() => clearTimeout(timer))
}
/** כמה זמן נמשכת בקשה ל־keys.py, לפי מה שהתבקש בה */
const lasts = job => (job.click ? 150 : 0) + Math.max(job.watch || 0, (job.delay || 0) + (job.gap || 30) * (job.keys?.length || 0))
const LATE = 15000 // כמה מעבר לזה. keys.py כותבת קודם, אחרי 10 שניות, איפה היא עומדת
const ANSWER = 75000 // WordCraft עונה "timeout: not run" אחרי 60 שניות גם כשהחלון לא מצייר

const median = list => { const s = list.filter(x => x != null).sort((a, b) => a - b); return s.length ? (s[(s.length - 1) >> 1] + s[s.length >> 1]) / 2 : null }
const span = list => { const s = list.filter(x => x != null); return s.length ? `${Math.round(median(s))} (${Math.round(Math.min(...s))}–${Math.round(Math.max(...s))})` : '–' }

/** האותיות שנוספו לפסקה, אם נוספו ברצף אחד: { off, text } בבתים. null – השינוי אחר */
function added(before, after) {
  const a = Buffer.from(before), b = Buffer.from(after), n = b.length - a.length
  if (n < 0) return null
  let i = 0
  while (i < a.length && a[i] === b[i]) i++
  if (!a.subarray(i).equals(b.subarray(i + n))) return null
  return { off: i, text: b.subarray(i, i + n).toString() }
}

/** לאן הגיעו המקשים. to ו־from: { before, after, off } – הפסקה שלחצו עליה והפסקה שהסמן היה בה */
function landed(keys, to, from) {
  const at = p => {
    const x = added(p.before, p.after)
    return { text: x ? x.text.toLowerCase() : '', here: !!x && x.off === p.off, odd: !x }
  }
  const t = at(to), f = at(from), want = keys.toLowerCase()
  return {
    good: t.text === want && t.here && !f.text && !f.odd,
    right: t.here ? t.text.length : 0, // במקום שלחצו עליו
    old: f.text.length, // במקום הקודם
    astray: (t.here ? 0 : t.text.length), // בפסקה הנכונה, במקום אחר
    lost: t.odd || f.odd ? null : Math.max(0, want.length - t.text.length - f.text.length),
    order: [f.text, t.text].every(s => { let i = -1; return [...s].every(c => (c = want.indexOf(c)) > i && ((i = c), true)) })
  }
}

/** המקום (בבתים) הוא בין אות לסימן שמעליה או שמתחתיה */
const splits = (text, off) => /^\p{M}/u.test(Buffer.from(text).subarray(off).toString())

function table(runs) {
  const out = []
  const rows = (head, list) => out.push(`| ${head.join(' | ')} |`, '|---'.repeat(head.length) + '|', ...list.map(r => `| ${r.join(' | ')} |`), '')
  const sum = (list, k) => list.reduce((a, r) => a + (r[k] || 0), 0)
  out.push('**לחיצה בלי הקלדה** (אלפיות שנייה מהלחיצה, חציון, ובסוגריים מהקטן לגדול)', '')
  const c = runs.click
  rows(['לחיצות', 'המקלדת עברה לדף', 'וחזרה לכתיבה', 'הסמן הגיע ב־WordCraft', 'המקלדת חזרה לפני הסמן', 'הסמן לא הגיע'], [[c.length, span(c.map(r => r.left)), span(c.map(r => r.back)), span(c.map(r => r.caret)), c.filter(r => r.caret != null && (r.left == null || (r.back != null && r.back < r.caret))).length, c.filter(r => r.caret == null).length]])
  const typed = (title, groups) => {
    out.push(`**${title}** (${KEYS.length} אותיות, אחת בכל 30 אלפיות שנייה)`, '')
    rows(['מהלחיצה עד האות הראשונה', 'פעמים', 'הכול במקום ולפי הסדר', 'אותיות במקום הנכון', 'במקום הקודם', 'במקום אחר', 'אבדו', 'סדר שגוי', 'לא פוענחו', 'ביטול החזיר הכול', 'ביטולים'],
      groups.map(([name, l]) => [name, l.length, l.filter(r => r.good).length, sum(l, 'right'), sum(l, 'old'), sum(l, 'astray'), sum(l, 'lost'), l.filter(r => !r.order).length, l.filter(r => r.lost == null).length, l.filter(r => r.undone).length, span(l.map(r => r.undos))]))
  }
  typed('לחיצה ומיד הקלדה', [...new Set(runs.type.map(r => r.delay))].map(d => [d, runs.type.filter(r => r.delay === d)]))
  typed('לחיצה בזמן שהחלונית עסוקה בשינוי', [['0', runs.busy]])
  out.push(`בפועל הייתה עסוקה ברגע הלחיצה ב־${runs.busy.filter(r => r.busy).length} מתוך ${runs.busy.length}.`, '')
  out.push(`הסמן הגיע בסוף לשורה שלחצו עליה ב־${runs.busy.filter(r => r.reached).length} מתוך ${runs.busy.length}. אותיות שנכתבו במקום שהחלונית שינתה: ${sum(runs.busy, 'third')}.`, '')
  const p = runs.points
  out.push('**לחיצה על שורה מנוקדת**', '', `${p.length} לחיצות; ב־${p.filter(r => r.split).length} הסמן ב־WordCraft נפל בין אות לניקוד שלה.`, '')
  out.push('**מקש אחד** (אלפיות שנייה, מהמקש)', '')
  rows(['מקש', 'פעמים', 'עד שהשינוי הגיע לחלונית', 'עד שהעמוד נפרס מחדש', 'קריאות של כל המסמך', 'מהן של בדיקה אחרי הפסקה'], Object.entries(runs.keys).map(([k, l]) => [k, l.length, span(l.map(r => r.read)), span(l.map(r => r.laid)), sum(l, 'full'), sum(l, 'check')]))
  const { missed = 0, short } = runs
  if (missed) out.push(`${missed} פעמים לא נמדדו, כי הסמן לא הגיע לשורה שממנה מתחילים.`, '')
  if (short) out.push(`המחשב איטי, והמדידה נעצרה לפני הסוף: ${short}.`, '')
  return out.join('\n')
}

async function check() {
  let bad = 0
  const ok = (what, yes, got) => { console.log((yes ? 'ok    ' : 'FAIL  ') + what, yes ? '' : JSON.stringify(got)); bad += !yes }
  const same = (a, b) => JSON.stringify(a) === JSON.stringify(b)
  const was = 'ספר בית', other = 'דרך מים', off = Buffer.byteLength('ספר ')
  const put = (s, at, t) => Buffer.concat([Buffer.from(s).subarray(0, at), Buffer.from(t), Buffer.from(s).subarray(at)]).toString()
  const go = (a, b) => landed('QWE', { before: was, after: a, off }, { before: other, after: b, off: 0 })
  let r = go(put(was, off, 'qwe'), other)
  ok('all the letters where the click was', r.good && r.right === 3 && !r.old && !r.lost && r.order, r)
  r = go(put(was, off, 'we'), put(other, 0, 'q'))
  ok('one that stayed behind in the old place', !r.good && r.right === 2 && r.old === 1 && r.lost === 0 && r.order, r)
  r = go(put(was, off, 'qe'), other)
  ok('one that was lost', !r.good && r.lost === 1, r)
  r = go(put(was, off, 'qew'), other)
  ok('letters out of order', !r.good && !r.order && r.lost === 0, r)
  r = go(put(was, 0, 'qwe'), other)
  ok('the right paragraph, the wrong place', !r.good && r.astray === 3 && r.right === 0, r)
  ok('a paragraph that changed in another way is not counted', go('אחר לגמרי', other).lost === null)
  ok('between a letter and its point', splits('בַּת', Buffer.byteLength('ב')) && !splits('בַּת', 0) && !splits('בַּת', Buffer.byteLength('בַּ')))
  ok('the middle of an even list', median([4, null, 1, 3, 2]) === 2.5 && span([]) === '–')
  const one = { good: true, right: 10, old: 0, astray: 0, lost: 0, order: true, undone: true, undos: 1, delay: 0 }
  const t = table({ click: [{ left: 5, back: 20, caret: 90 }, { left: null, back: null, caret: 80 }, { left: 5, back: 90, caret: null }], type: [one, { ...one, delay: 50, good: false, old: 3, right: 7 }], busy: [{ ...one, busy: 1, reached: true, third: 4 }, { ...one, busy: 1, reached: false, third: 3 }], points: [{ split: true }, { split: false }], keys: { 'אות': [{ read: 10, laid: 20, full: 0, check: 1 }] } })
  ok('a click whose keyboard came back before the caret, or never left, is counted', t.includes('| 3 | 5 (5–5) | 55 (20–90) | 85 (80–90) | 2 | 1 |'), t)
  ok('a row for every delay', t.includes('| 0 | 1 | 1 | 10 | 0 |') && t.includes('| 50 | 1 | 0 | 7 | 3 |'), t)
  ok('where the caret and the letters went when the pane was busy', t.includes('ב־1 מתוך 2. אותיות שנכתבו במקום שהחלונית שינתה: 7.'), t)
  ok('the pointed line', same(/(\d+) לחיצות; ב־(\d+)/.exec(t).slice(1), ['2', '1']), t)
  ok('a whole measurement says nothing about missing rounds', !/לא נמדדו|נעצרה/.test(t), t)
  const part = table({ click: [], type: [], busy: [], points: [], keys: {}, missed: 2, short: 'keys' })
  ok('a measurement that is not whole says so', part.includes('2 פעמים לא נמדדו') && part.includes('לפני הסוף: keys'), part)
  const late = await within(new Promise(() => {}), 50, 'keys.py {"click":[1,2]}').catch(e => e.message)
  ok('an answer that does not come stops the measurement, and is named', late === 'no answer in 0.1 seconds: keys.py {"click":[1,2]}', late)
  ok('an answer in time, and an error, pass as they are', (await within(Promise.resolve(7), 50, 'x')) === 7 && (await within(Promise.reject(Error('no')), 50, 'x').catch(e => e.message)) === 'no')
  ok('how long a request to the keyboard takes', lasts({ click: [1, 2], keys: ['A', 'B'], delay: 400, gap: 30 }) === 610 && lasts({ click: [1, 2], watch: 2500 }) === 2650 && lasts({ keys: ['A'] }) === 30)
  // ערוץ השליטה מול שרת שמנתק חיבור שעומד, כמו WordCraft
  const server = require('net').createServer(c => {
    c.setTimeout(150, () => c.destroy())
    c.on('error', () => {})
    c.on('data', d => { for (const l of String(d).trim().split('\n')) { const q = JSON.parse(l); if (q.params.command === 'quit') c.destroy(); else c.write(JSON.stringify({ id: q.id, ok: true, result: q.params.command || q.method }) + '\n') } })
  })
  await new Promise(r => server.listen(0, '127.0.0.1', r))
  const line = await require('./program.cjs').channel(server.address().port, 'x', 100)
  const first = await line.run('a')
  await wait(400)
  const second = await within(line.run('b'), 2000, 'b').catch(e => e.message)
  ok('a request after the connection was idle and was closed is answered', first === 'a' && second === 'b', [first, second])
  const cut = await within(line.run('quit'), 2000, 'quit').catch(e => e.message)
  const next = await within(line.run('c'), 2000, 'c').catch(e => e.message)
  ok('a connection closed in the middle is an error, and the next request opens another', cut === 'WordCraft closed the connection: engine.execute' && next === 'c', [cut, next])
  server.close()
  console.log(bad ? 'FAILED' : 'all good')
  process.exit(bad ? 1 : 0)
}

async function measure() {
  const main = path.resolve(__dirname, '../../code/tests/chrome/run-all.js')
  const pup = createRequire(fs.existsSync(main) ? main : __filename)('puppeteer-core')
  const { python, root, out, bridge, channel, report } = require('./program.cjs')
  const dir = path.join(out, 'click')
  fs.mkdirSync(dir, { recursive: true })
  const doc = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'click-')), 'try.docx')
  fs.copyFileSync(path.resolve(process.argv[2] || path.join(__dirname, '../samples/דוגמה.docx')), doc)
  const py = spawn(python, bridge(doc, '--info'))
  const runs = { click: [], type: [], busy: [], points: [], keys: {} }
  const began = Date.now()
  let b, page, keys, at = 'start', failed = 0
  const end = async () => {
    fs.writeFileSync(path.join(dir, 'runs.json'), JSON.stringify(runs, null, 1))
    // גם מדידה שנעצרה באמצע משאירה את מה שכבר נמדד
    const text = table(runs)
    fs.writeFileSync(path.join(dir, 'table.md'), text + '\n')
    console.log(text)
    keys?.kill()
    spawn('taskkill', ['/PID', String(py.pid), '/T', '/F'])
    await wait(500)
    process.exit(failed)
  }
  setTimeout(async () => { failed = 1; console.log('stuck at:', at); await report(page); end() }, 25 * 60000)
  try {
    const info = await new Promise(r => { let b = ''; py.stdout.on('data', d => { b += d; if (b.includes('\n')) r(JSON.parse(b)) }) })
    const wc = await channel(info.port, info.token)
    const run = wc.run
    wc.run = (command, params) => within(run(command, params), ANSWER, `WordCraft ${command} ${JSON.stringify(params || {}).slice(0, 200)}`)
    await wc.run('ui.roshemPane', { value: true })
    at = 'connect to the pane'
    for (const until = Date.now() + 60000; !b && Date.now() < until;) b = (await wait(300), await pup.connect({ browserURL: 'http://127.0.0.1:9333', defaultViewport: null }).catch(() => null))
    if (!b) throw Error('no debugging port')
    let f
    for (let i = 0; i < 300 && !f; i++) {
      await wait(100)
      for (const p of await b.pages()) {
        const inside = p.frames().find(f => f.url().includes('/pane/index.html'))
        if (inside || !page) [page, f] = [p, inside]
      }
    }
    if (!f) throw Error('no layout in the pane')
    await f.waitForFunction(() => window.RoshemPane?.last && RoshemPane.cursor.sel, { timeout: 30000 })
    const pid = +execFileSync('powershell', ['-NoProfile', '-c', `(Get-CimInstance Win32_Process -Filter "ParentProcessId=${py.pid}" | ? Name -eq wordcraft.exe).ProcessId`]).toString()
    const front = execFileSync('python', ['-c', `
import sys
sys.path[:0]=[r'${__dirname}',r'${path.join(root, 'bridge')}']
import program,windows
print(program.to_front(windows.main_window(${pid})))`]).toString().trim()
    if (front !== 'True') throw Error('no foreground window on this machine: the keyboard cannot be measured')

    keys = spawn('python', ['-X', 'utf8', path.join(__dirname, 'keys.py'), String(pid), path.join(root, 'bridge')])
    keys.stderr.on('data', d => console.log('KEYS', String(d).slice(0, 600)))
    const answers = []
    let rest = ''
    keys.stdout.on('data', d => { rest += d; let i; while ((i = rest.indexOf('\n')) >= 0) { answers.shift()?.(JSON.parse(rest.slice(0, i))); rest = rest.slice(i + 1) } })
    const gone = new Promise((_, no) => keys.on('exit', (code, signal) => no(Error(`keys.py is not running any more: ${code ?? signal}`))))
    gone.catch(() => {}) // בסוף המדידה היא נסגרת, ואז אין מי שמחכה
    const act = job => {
      const answer = new Promise(r => answers.push(r))
      keys.stdin.write(JSON.stringify(job) + '\n')
      return within(Promise.race([answer, gone]), lasts(job) + LATE, 'keys.py ' + JSON.stringify(job)).catch(async e => {
        // האם גם WordCraft תקוע
        const began = Date.now()
        console.log('  [state] WordCraft', await within(run('document.selection'), 5000, 'document.selection').then(() => `answers, ${Date.now() - began} ms`, x => x.message))
        throw e
      })
    }

    const focus = async () => (await wc.run('document.selection')).focus
    const textAt = async s => (await wc.run('document.paragraph', { story: s.story, path: s.path })).paragraph.text
    const where = s => JSON.stringify([s.story, s.path, s.off])
    await page.evaluate(() => {
      const ed = RoshemShell.editor, read = ed.read.bind(ed)
      window.seen = []
      ed.read = d => (seen.push(performance.timeOrigin + performance.now()), read(d))
    })
    /** עד ששום דבר לא זז: לא בגשר, לא בסמן ולא בעימוד */
    const calm = async (quiet = 1000) => {
      let was = '', since = Date.now()
      for (const until = Date.now() + 20000; Date.now() < until; await wait(80)) {
        const now = JSON.stringify([await page.evaluate(() => [seen.length, RoshemShell.editor.busy, RoshemShell.editor.sel]), await f.evaluate(() => RoshemPane.last.at)])
        if (now !== was) [was, since] = [now, Date.now()]
        else if (Date.now() - since > quiet) return
      }
      console.log('  still busy after 20 seconds')
    }
    const scale = await page.evaluate(() => devicePixelRatio)
    /** שורות של גוף החיבור שנראות עכשיו, אחת לכל פסקה, והמקום שבין שתי מילים בהן */
    const spots = async test => {
      const box = await (await page.$('#pane')).boundingBox()
      const list = await f.evaluate(pattern => {
        const seen = new Set(), out = [], all = document.getElementById('scroll').getBoundingClientRect()
        for (const e of document.querySelectorAll('#pages .flow-piece .ln')) {
          const r = e.getBoundingClientRect(), piece = e.closest('.flow-piece')
          if (e.closest('[data-nid]') || seen.has(piece) || r.top < all.top + 10 || r.bottom > all.bottom - 10 || !(pattern ? new RegExp(pattern, 'u').test(e.textContent) : e.textContent.length > 30)) continue
          const w = document.createTreeWalker(e, NodeFilter.SHOW_TEXT)
          let t
          while ((t = w.nextNode())) if (t.data.length > 20) break
          // בשורה מנוקדת הטקסט יכול להיות מחולק לקטעים קצרים, ולוחצים בה על כל הרוחב
          if (!t && !pattern) continue
          const l = document.createRange()
          l.selectNodeContents(e)
          const line = l.getBoundingClientRect()
          let s = line
          if (t) {
            const i = t.data.indexOf(' ', 8) + 1, g = document.createRange()
            g.setStart(t, i); g.setEnd(t, i + 1)
            s = g.getBoundingClientRect()
          }
          seen.add(piece)
          out.push({ x: s.right - 1, y: (s.top + s.bottom) / 2, left: line.left, right: line.right, text: e.textContent.slice(0, 30) })
        }
        return out
      }, test || '')
      return list.map(s => ({ ...s, left: (box.x + s.left) * scale, right: (box.x + s.right) * scale, click: [(box.x + s.x) * scale, (box.y + s.y) * scale] }))
    }

    at = 'targets'
    await wc.run('select.range', { anchor: { story: 'body', path: [1], off: 0 }, focus: { story: 'body', path: [1], off: 0 } })
    await f.evaluate(() => (document.getElementById('scroll').scrollTop = 0))
    await calm(2000)
    const targets = []
    for (const s of await spots()) {
      await act({ click: s.click, watch: 300 })
      await calm()
      const to = await focus(), id = await page.evaluate(() => RoshemShell.editor.sel.head.id)
      if (to.story === 'body' && !targets.some(t => where(t.to) === where(to) || JSON.stringify(t.to.path) === JSON.stringify(to.path))) targets.push({ ...s, to, id })
      if (targets.length === 4) break
    }
    console.log('targets', JSON.stringify(targets.map(t => [t.text, t.to.path, t.to.off])))
    if (targets.length < 2) throw Error('not enough lines to click on')
    const pair = k => [targets[k % targets.length], targets[(k + 1) % targets.length]]
    const reach = async t => {
      for (let i = 0; i < 3; i++) {
        // המקומות נמדדו כשהעמוד בראשו, והקלדה או ביטול יכולים לגלול אותו
        await f.evaluate(() => (document.getElementById('scroll').scrollTop = 0))
        await act({ click: t.click, watch: 300 })
        await calm()
        if (where(await focus()) === where(t.to)) return
      }
      throw Object.assign(Error('the caret does not reach ' + t.text + ' ' + JSON.stringify({ want: t.to, got: await focus() })), { missed: true })
    }
    /** n פעמים. פעם שהסמן לא הגיע בה להתחלה נספרת ולא עוצרת את השאר; אם אף פעם לא הגיע, המדידה נכשלת */
    const rounds = async (n, one) => {
      let done = 0, last
      for (let k = 0; k < n; k++) {
        if (Date.now() - began > ENOUGH) return void (runs.short ||= at)
        try {
          await one(k)
          done++
        } catch (e) {
          if (!e.missed) throw e
          runs.missed = (runs.missed || 0) + 1
          last = e
          console.log('  not measured:', at, e.message)
        }
      }
      if (!done) throw last
    }

    at = 'a click alone'
    await rounds(12, async k => {
      const [from, to] = pair(k)
      await reach(from)
      const done = act({ click: to.click, watch: 2500 })
      let here = null
      for (const until = Date.now() + 2600; !here && Date.now() < until;) if (where(await focus()) === where(to.to)) here = Date.now()
      const r = await done
      runs.click.push({ left: r.left, back: r.back, caret: here && here - r.at })
    })
    console.log('click', JSON.stringify(runs.click))

    /** לחיצה והקלדה, לאן הגיעו האותיות, וביטול עד שהטקסט חוזר */
    const clickAndType = async (k, delay, before) => {
      const [from, to] = pair(k)
      await reach(from)
      const was = [await textAt(to.to), await textAt(from.to)]
      const busy = before && (await before(to, from))
      const r = await act({ click: to.click, keys: [...KEYS], delay, gap: 30 })
      await calm(1500)
      const now = [await textAt(to.to), await textAt(from.to)]
      // בשורות האחרות אין אותיות לועזיות: מה שיש בשורה שהחלונית שינתה הוקלד בה בטעות
      const astray = before && { reached: JSON.stringify((await focus()).path) === JSON.stringify(to.to.path), third: await page.evaluate(() => (RoshemShell.editor.texts().find(b => b.text.includes('זזזז'))?.text.match(/[a-z]/gi) || []).length) }
      const got = { delay, busy, ...landed(KEYS, { before: was[0], after: now[0], off: to.to.off }, { before: was[1], after: now[1], off: from.to.off }), typedIn: r.keys.map(x => x[1]), back: r.back, ...astray }
      let undos = 0
      const whole = async () => (await textAt(to.to)) === was[0] && (await textAt(from.to)) === was[1]
      // השינוי שהחלונית עשתה קודם מתבטל גם הוא
      const others = async () => !before || !(await page.evaluate(() => RoshemShell.editor.texts().some(b => b.text.includes('זזזז'))))
      while (undos < 15 && !((await whole()) && (await others()))) {
        undos++
        await wc.run('edit.undo')
        await calm(700)
      }
      Object.assign(got, { undone: await whole(), undos })
      // מה שלא חזר נשאר במסמך, והמדידה ממשיכה מהמקומות החדשים
      if (!got.undone) {
        console.log('  undo did not bring the text back', JSON.stringify({ was, now, later: [await textAt(to.to), await textAt(from.to)] }))
        for (const t of targets) {
          await act({ click: t.click, watch: 300 })
          await calm()
          t.to = await focus()
        }
      }
      return got
    }
    at = 'click and type'
    for (const delay of [0, 50, 150, 400]) await rounds(6, async k => runs.type.push(await clickAndType(k, delay)))
    for (const r of runs.type) console.log('type', JSON.stringify(r))

    at = 'a click while the pane is busy'
    const third = await page.evaluate(skip => {
      const t = RoshemShell.editor.texts().find(b => !b.sys && !skip.includes(b.id) && /[א-ת]{4}/.test(b.text))
      return { id: t.id, from: /[א-ת]{4}/.exec(t.text).index }
    }, targets.map(t => t.id))
    await rounds(6, async k =>
      runs.busy.push(await clickAndType(k, 0, () => page.evaluate(({ id, from }) => (RoshemShell.editor.change([{ id, from, to: from + 4, text: 'זזזז' }]), RoshemShell.editor.busy), third)))
    )
    for (const r of runs.busy) console.log('busy', JSON.stringify(r))

    at = 'keys'
    const log = path.join(process.env.ROSHEM_DATA || root, 'bridge.log')
    const full = () => fs.readFileSync(log, 'utf8').split('\n').filter(l => l.includes('read all:'))
    await rounds(6, async k => {
      await reach(pair(k)[0])
      for (const [name, key] of [['אות', 'Q'], ['מחיקה', 'BACK'], ['Enter', 'ENTER'], ['ביטול', 'CTRL+Z']]) {
        await calm(2200)
        const n = await page.evaluate(() => seen.length), reads = full().length
        const r = await act({ keys: [key] })
        const got = await page.waitForFunction(n => seen[n], { timeout: 8000, polling: 10 }, n).then(h => h.jsonValue()).catch(() => null)
        const laid = got && (await f.waitForFunction(t => RoshemPane.last.at > t && RoshemPane.last.at, { timeout: 8000, polling: 10 }, got).then(h => h.jsonValue()).catch(() => null))
        await calm(2200)
        const more = full().slice(reads)
        ;(runs.keys[name] ||= []).push({ read: got && got - r.at, laid: laid && laid - r.at, full: more.length, check: more.filter(l => l.includes('(check)')).length })
      }
    })
    console.log('keys', JSON.stringify(runs.keys))

    at = 'a pointed line'
    const first = { story: 'body', path: targets[0].to.path, off: 0 }
    await wc.run('select.range', { anchor: first, focus: first })
    await wc.run('text.insert', { text: 'שֻׁלְחָן סֵפֶר בַּיִת דֶּרֶךְ מַיִם עִיר שֶׁמֶשׁ חַלּוֹן גֶּשֶׁר נָהָר עָנָן אִילָן פְּרִי ' })
    await calm(2000)
    await f.evaluate(() => (document.getElementById('scroll').scrollTop = 0))
    await calm(700)
    const [line] = await spots('\\p{M}.*\\p{M}')
    if (!line) console.log('the pointed line is not in the layout', JSON.stringify(await f.evaluate(() => [...document.querySelectorAll('#pages .flow-piece .ln')].slice(0, 4).map(e => e.textContent.slice(0, 40)))))
    for (let i = 0; line && i < 24; i++) {
      if (Date.now() - began > ENOUGH) { runs.short ||= at; break }
      await act({ click: [line.left + ((i + 0.5) / 24) * (line.right - line.left), line.click[1]], watch: 200 })
      await calm(700)
      const s = await focus()
      runs.points.push({ off: s.off, split: splits(await textAt(s), s.off) })
    }
    console.log('points', JSON.stringify(runs.points))
    b.disconnect()
  } catch (e) { failed = 1; console.log('at:', at, '\n' + e.stack); await report(page) }
  await end()
}

if (process.argv.includes('--check')) check()
else measure()
