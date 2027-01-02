// בדיקת השילוב: node pane.cjs <docx> – WordCraft האמיתי, הגשר, והחלונית ב־Chrome
// node pane.cjs <docx> --times – רק מדידה: העמודים הראשונים, ומאות שהוקלדה עד שהיא בעימוד. שורת JSON (speed.py)
const path = require('path'), fs = require('fs')
const { spawn } = require('child_process')
const { createRequire } = require('module')
// מחוץ למחשב הפיתוח: npm i puppeteer-core בתיקייה הזאת, ו־CHROME – הנתיב של הדפדפן
const main = path.resolve(__dirname, '../../code/tests/chrome/run-all.js')
const pup = createRequire(fs.existsSync(main) ? main : __filename)('puppeteer-core')
const wait = ms => new Promise(r => setTimeout(r, ms))
const { out, python, bridge, channel, report } = require('./program.cjs')
const TIMES = process.argv.includes('--times')

;(async () => {
  const src = path.resolve(process.argv[2]), doc = path.join(out, 'pane-' + path.basename(src))
  fs.copyFileSync(src, doc)
  const templates = fs.mkdtempSync(path.join(require('os').tmpdir(), 'roshem-tpl-'))
  const t0 = Date.now()
  const py = spawn(python, bridge(doc, '--no-pane'), { env: { ...process.env, ROSHEM_TEMPLATES: templates } })
  py.stderr.on('data', d => console.log('PY', String(d).slice(0, 600)))
  const info = await new Promise(r => { let b = ''; py.stdout.on('data', d => { b += d; if (b.includes('\n')) r(JSON.parse(b)) }) })
  const browser = await pup.launch({ executablePath: process.env.CHROME || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true, defaultViewport: { width: 760, height: 1000 } })
  const fail = []
  const ok = (what, good, more = '') => (console.log(good ? 'ok  ' : 'FAIL', what, good ? '' : more), good || fail.push(what))
  const failed = []
  let wc, first, page
  try {
    page = await browser.newPage()
    page.on('requestfailed', r => failed.push(r.url().split('/').slice(4).join('/') + ' ' + r.failure()?.errorText))
    page.on('console', m => m.type() === 'error' && failed.push('console: ' + m.text().slice(0, 200)))
    page.on('pageerror', e => fail.push('pageerror ' + e.message))
    page.on('response', async r => r.status() >= 400 && !r.url().endsWith('favicon.ico') && fail.push(r.status() + ' ' + r.url().split('/').slice(4).join('/') + ' ' + (await r.text().catch(() => ''))))
    await page.goto(info.url)
    let f
    while (!(f = page.frames().find(f => f.url().includes('/pane/index.html')))) await wait(50)
    await f.waitForFunction(() => window.RoshemPane?.last, { timeout: 60000 })
    first = Date.now() - t0
    console.log('first pages after', first, 'ms;', JSON.stringify(await f.evaluate(() => RoshemPane.last)))
    wc = await channel(info.port, info.token)
    // חלון מכוסה לא עונה לפקודות, ולכן בזמן הבדיקה הוא מעל האחרים
    require('child_process').execFileSync('powershell', ['-NoProfile', '-c', `$p=(Get-CimInstance Win32_Process -Filter "ParentProcessId=${py.pid}" | ? Name -eq wordcraft.exe).ProcessId; Add-Type -Name U -Namespace W -MemberDefinition '[DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr h, IntPtr a, int x, int y, int w, int t, uint f);'; [W.U]::SetWindowPos((Get-Process -Id $p).MainWindowHandle, [IntPtr](-1), 0, 0, 0, 0, 0x13)`])
    const has = async (text, what, since) => {
      try {
        await f.waitForFunction(t => RoshemPane.book.doc.textContent.includes(t) && RoshemPane.result && [...document.querySelectorAll('#pages .ln')].some(l => l.textContent.includes(t.slice(0, 8))), { timeout: 20000, polling: 20 }, text)
        const at = await f.evaluate(() => performance.timeOrigin + performance.now())
        console.log(what, Math.round(at - since), 'ms')
        return at - since
      } catch { fail.push(what + ': not in the layout'); return NaN }
    }
    const texts = () => page.evaluate(() => RoshemShell.editor.texts().map(b => ({ id: b.id, sys: b.sys, text: b.text, notes: b.notes })))
    const until = async (what, test, ms = 15000) => {
      const end = Date.now() + ms
      let v
      while (Date.now() < end) {
        if ((v = await test())) return ok(what, true), v
        await wait(100)
      }
      ok(what, false)
      return v
    }
    const blocks = (await wc.call('document.inspect', { text: false })).result.blocks.length
    const at = (p, off) => wc.run('select.range', { anchor: { story: 'body', path: p, off }, focus: { story: 'body', path: p, off } })
    const all = []
    for (const [i, word] of [[1, 'אאבב'], [blocks >> 1, 'גגדד'], [blocks - 2, 'ההוו']]) {
      await at([i], 0)
      await wait(700)
      for (let k = 0; k < 4; k++) {
        const since = Date.now(), w = word + 'קרשת'[k % 4].repeat(k + 1)
        await wc.run('text.insert', { text: w })
        all.push(await has(w, `  typing in block ${i}:`, since))
        await wait(150)
      }
      await wait(1500) // הקריאה החוזרת של כל המסמך
    }
    all.sort((a, b) => a - b)
    const good = all.filter(x => x > 0)
    console.log('typing median', Math.round(good[good.length >> 1]), 'max', Math.round(good.at(-1)))
    if (TIMES) {
      console.log('TIMES ' + JSON.stringify({ first, typing: all }))
      return // המסמך הוא עותק, והחלון נסגר בלי לשמור
    }
    for (let i = 0; i < 12; i++) await wc.run('edit.undo').catch(() => {})
    // במחשב עמוס הביטולים מגיעים לחלונית מאוחר, וקריאה מוקדמת נותנת בסיס שגוי להשוואה
    await until('typing undone', async () => !(await texts()).some(b => /אאבב|גגדד|ההוו/.test(b.text)))
    await wait(2500)
    const start = await texts()

    // לחיצה בעימוד מעמידה את הסמן ב־WordCraft באות שלחצו עליה, וההפך
    await f.evaluate(() => (document.getElementById('scroll').scrollTop = 0))
    await wait(400)
    const line = k => f.evaluate(k => {
      const e = [...document.querySelectorAll('#pages .flow-piece .ln')].filter(l => !l.closest('[data-nid]') && l.textContent.length > 40)[k], w = document.createTreeWalker(e, NodeFilter.SHOW_TEXT)
      let t
      while ((t = w.nextNode())) if (t.data.length > 25) break
      const i = t.data.indexOf(' ', 12) + 1, r = document.createRange()
      r.setStart(t, i); r.setEnd(t, i + 1)
      const b = r.getBoundingClientRect()
      return { x: b.right - 1, y: (b.top + b.bottom) / 2, word: t.data.slice(i, i + 10) }
    }, k)
    const spot = await line(3)
    const box = await (await page.$('#pane')).boundingBox()
    await page.mouse.click(box.x + spot.x, box.y + spot.y)
    await wait(600)
    const after = async () => {
      const sel = (await wc.run('document.selection')).focus
      return Buffer.from((await wc.run('document.paragraph', { story: sel.story, path: sel.path })).paragraph.text).subarray(sel.off).toString().slice(0, 10)
    }
    const landed = await after()
    ok('click lands on ' + spot.word, landed === spot.word, landed)
    ok('and the caret comes back', (await page.evaluate(() => { const s = RoshemShell.editor.sel; return RoshemShell.editor.texts().find(b => b.id === s.head.id).text.slice(s.head.unit) })).startsWith(spot.word))

    // שתי לחיצות בזמן שהחלונית משנה משהו בסוף המסמך: הן לא אובדות, והאחרונה קובעת
    const other = await line(1)
    await page.evaluate(() => {
      const b = RoshemShell.editor.texts().filter(b => !b.sys && /[א-ת]{4}/.test(b.text)).at(-1), from = /[א-ת]{4}/.exec(b.text).index
      RoshemShell.editor.change([{ id: b.id, from, to: from + 4, text: 'זזזז' }])
    })
    for (const s of [spot, other]) await page.mouse.click(box.x + s.x, box.y + s.y)
    console.log('  the clicks waited:', await page.evaluate(() => !!RoshemShell.editor.clicked))
    await until('a click while the pane is busy lands on ' + other.word, async () => (await page.evaluate(() => !RoshemShell.editor.busy && !RoshemShell.editor.placing)) && (await after()) === other.word)
    await wc.run('edit.undo')
    await until('and the change is undone', async () => JSON.stringify((await texts()).map(b => b.text)) === JSON.stringify(start.map(b => b.text)))

    // ניקוי טקסט: שינוי בכל המסמך, וביטול אחד
    const target = start.filter(b => /[א-ת]{4}/.test(b.text)).slice(0, 40)
    let since = Date.now()
    await page.evaluate(list => RoshemShell.editor.change(list), target.map(b => { const m = /[א-ת]{4}/.exec(b.text); return { id: b.id, from: m.index, to: m.index + 4, text: 'זזזזז' } }))
    await until('40 changes', async () => (await texts()).filter(b => b.text.includes('זזזזז')).length === target.length)
    console.log('  after', Date.now() - since, 'ms')
    await wc.run('edit.undo')
    await until('one undo brings them all back', async () => JSON.stringify((await texts()).map(b => b.text)) === JSON.stringify(start.map(b => b.text)))

    // ליטוש מהחלונית: עמוד חדש
    const third = start.filter(b => !b.sys)[3]
    const pages = () => f.evaluate(() => RoshemPane.result.pages.length)
    await page.evaluate(id => RoshemShell.editor.polish({ b: 1 }, id), third.id)
    await until('polish: a new page', () => f.evaluate(id => RoshemPane.result.pageOf(id) === 1, third.id))
    ok('polish is listed', (await page.evaluate(() => RoshemShell.editor.polishes().length)) === 1)
    // הערה חדשה מהלשונית, ומערכת חדשה
    await at([1], 0)
    await wc.run('ui.roshem', { action: 'system', name: 'חדשה' })
    await wc.run('text.insert', { text: 'מערכתחדשה' })
    await has('מערכתחדשה', 'new system', Date.now())
    ok('the system is known', await page.evaluate(() => RoshemShell.editor.systems.some(s => s.name === 'רושם – חדשה')))

    // הגדרות העימוד: נשמרות בקובץ
    await f.select('#template', 'gemara')
    await until('gemara', () => f.evaluate(() => /עמ׳/.test(document.getElementById('state').textContent) && RoshemPane.settings.values.template === 'gemara'))
    await wait(1200)
    await wc.run('edit.undo')
    await wait(1800)
    await wc.run('edit.redo')
    await wait(1800)
    ok('undo keeps the template', await f.evaluate(() => RoshemPane.settings.values.template === 'gemara'))
    // תבנית נשמרת לתיקייה
    await f.evaluate(() => RoshemPane.settings.library.save({ kind: 'ktav-layout', v: 1, id: 'test1234', name: 'בדיקה', base: 'regular', layout: { page: { w: 170, h: 240, top: 20, bottom: 20, inner: 20, outer: 20 }, body: { columns: 1 }, sections: [{ id: 'x1', position: 'bottom', roles: [{ role: 'main', n: 0 }] }] } }))
    await until('a template is a file', async () => fs.readdirSync(templates).some(n => n === 'בדיקה-test1234.ktlayout'))

    // בסוף: מה שבעימוד זהה לקריאה נקייה של המסמך
    await wait(2500)
    const now = () => f.evaluate(() => JSON.stringify([RoshemPane.book.doc.textContent, RoshemPane.result.pages.length, RoshemPane.settings.values.template]))
    const before = await now()
    await page.screenshot({ path: path.join(out, 'pane.png') })
    failed.length = 0
    since = Date.now()
    await page.reload()
    while (!(f = page.frames().find(f => f.url().includes('/pane/index.html')))) await wait(50)
    await f.waitForFunction(() => window.RoshemPane?.last, { timeout: 60000 }) // כמו בטעינה הראשונה
    console.log('  loaded again after', Date.now() - since, 'ms')
    await wait(1500)
    ok('the same after a reload', before === (await now()))
    await wc.run('file.save')
    await wait(800)
    const { execFileSync } = require('child_process')
    const xml = execFileSync('python', ['-X', 'utf8', '-c', "import zipfile,sys\nz=zipfile.ZipFile(sys.argv[1])\nprint([n for n in z.namelist() if 'customXml' in n], any(b'urn:roshem:layout' in z.read(n) and b'gemara' in z.read(n) for n in z.namelist()), '_roshem_' in z.read('word/document.xml').decode())", doc]).toString()
    ok('settings and polish are in the file', /True True/.test(xml), xml)
    console.log('  ' + xml.trim())
  } catch (e) {
    fail.push(e.stack)
    await report(page, failed)
  } finally {
    await browser.close().catch(() => {})
    if (wc) await Promise.race([wc.call('app.quit').catch(() => {}), wait(300)])
    spawn('taskkill', ['/PID', String(py.pid), '/T', '/F'])
    await wait(600)
    console.log(fail.length ? 'FAILED\n' + fail.join('\n') : 'all good')
    process.exit(fail.length ? 1 : 0)
  }
})()
