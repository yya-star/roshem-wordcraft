// בדיקת הדף והכלים בלי WordCraft: node shell.cjs – הנתונים של reader.py על קובצי דוגמה, והתשובות של הגשר מדומות
const path = require('path'), http = require('http'), fs = require('fs')
const { execFileSync } = require('child_process')
const { createRequire } = require('module')
// מחוץ למחשב הפיתוח: npm i puppeteer-core בתיקייה הזאת, ו־CHROME – הנתיב של הדפדפן
const main = path.resolve(__dirname, '../../code/tests/chrome/run-all.js')
const pup = createRequire(fs.existsSync(main) ? main : __filename)('puppeteer-core')
const root = path.resolve(__dirname, '..'), out = path.join(__dirname, 'out')
fs.mkdirSync(out, { recursive: true })
const wait = ms => new Promise(r => setTimeout(r, ms))
const py = `
import json,os,sys,subprocess,tempfile,pathlib
sys.path.insert(0,sys.argv[1]+'/bridge')
from reader import Reader
import fonts
cli=os.environ.get('WORDCRAFT_CLI') or next(pathlib.Path(sys.argv[1],'app').glob('*/wordcraft-cli.exe')); t=pathlib.Path(tempfile.mkdtemp())/'a.json'
subprocess.run([str(cli),'convert',sys.argv[2],str(t)],check=True,capture_output=True)
r=Reader(); d=json.loads(t.read_text(encoding='utf-8')); m=r.whole(d)
i=next(i for i,b in enumerate(d['body']) if b['kind']=='para' and len(b['text'])>60)
at={'story':'body','path':[i],'off':20}
sys.stdout.buffer.write(json.dumps({'data':m,'sel':r.spot(at),'id':r.id_at('body',[i]),'media':d.get('media') or {},'fonts':fonts.shown(pathlib.Path(sys.argv[1],'pane/pane/fonts.css'))},ensure_ascii=False).encode())
`
const types = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css' }
;(async () => {
  const fail = []
  const ok = (what, good, more = '') => (console.log(good ? 'ok  ' : 'FAIL', what, good ? '' : more), good || fail.push(what))
  const browser = await pup.launch({ executablePath: process.env.CHROME || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true, defaultViewport: { width: +process.env.W || 900, height: 900 } })
  for (const src of process.argv.slice(2)) {
    const d = JSON.parse(execFileSync(process.env.PYTHON || 'python', ['-X', 'utf8', '-c', py, root, path.resolve(src)], { maxBuffer: 1 << 28 }))
    const said = []
    // שתי גרסאות קודמות, כמו ש־bridge/versions.py מוסר אותן; השנייה זוהתה רק לפי השם
    const kept = { type: 'versions', document: 7, saved: true, restore: true, folder: 'C:\\backups', total: 3200000, list: [
      { id: 'a 2026-01-02 03-04-05.docx', when: '2026-01-02 03-04-05', size: 48000, reason: 'before-restore', sure: true },
      { id: 'a 2020-01-02 03-04-05.docx', when: '2020-01-02 03-04-05', size: 1600000, reason: 'open', sure: false }] }
    let push = null
    const server = http.createServer((q, r) => {
      const name = decodeURIComponent(q.url.split('?')[0].replace(/^\/k\//, ''))
      if (name === 'events') {
        r.writeHead(200, { 'Content-Type': 'text/event-stream' })
        push = m => r.write('data: ' + JSON.stringify(m) + '\n\n')
        push({ type: 'fonts', list: d.fonts })
        push({ type: 'templates', list: [] })
        push({ type: 'settings', text: '', title: 'בדיקה' })
        push({ type: 'document', data: d.data, at: Date.now() / 1000 })
        push({ type: 'caret', id: d.id, sel: { anchor: d.sel, head: d.sel } })
      } else if (name === 'do') {
        let b = ''
        q.on('data', x => (b += x)).on('end', () => {
          const m = JSON.parse(b)
          said.push(m)
          r.writeHead(200).end()
          if (m.type === 'versions') push(kept)
          if (m.type === 'resend') push({ type: 'document', data: { ...d.data, whole: true }, again: true, at: Date.now() / 1000 })
        })
      } else if (name.startsWith('media/')) r.writeHead(200, { 'Content-Type': 'image/png' }).end(Buffer.from(d.media[name.slice(6)] || '', 'base64'))
      else {
        const f = path.join(root, 'pane', name)
        fs.existsSync(f) ? r.writeHead(200, { 'Content-Type': types[path.extname(f)] || 'application/octet-stream' }).end(fs.readFileSync(f)) : r.writeHead(404).end()
      }
    }).listen(0)
    const port = server.address().port, tag = path.basename(src, '.docx')
    const page = await browser.newPage()
    page.on('pageerror', e => fail.push(tag + ' pageerror ' + e.message) && console.log('ERR', e.message))
    page.on('console', m => m.type() === 'error' && !/favicon/.test(m.location().url) && console.log('console', m.text().slice(0, 300)))
    await page.goto(`http://127.0.0.1:${port}/k/shell.html`)
    const frame = async () => { for (;;) { const f = page.frames().find(f => f.url().includes('/pane/index.html')); if (f) return f; await wait(50) } }
    const f = await frame()
    const laid = async was => f.waitForFunction(t => window.RoshemPane?.last && RoshemPane.last.turn !== t && !/מעמד/.test(document.getElementById('state').textContent), { timeout: 40000 }, was)
    const turn = () => f.evaluate(() => RoshemPane.last?.turn)
    await laid(null)
    const state = () => f.evaluate(() => document.getElementById('state').textContent)
    console.log('==', tag, await state(), JSON.stringify(await f.evaluate(() => RoshemPane.last)))
    ok('caret drawn', await f.evaluate(() => !!RoshemPane.cursor.layer?.children.length || !!document.querySelector('#pages .caret, #pages i')), '')
    await page.screenshot({ path: path.join(out, `shell-${tag}.png`) })
    // כל התבניות, ואין אחת שנכשלת
    for (const t of ['classic', 'mb', 'mb:print', 'sa', 'gemara', 'parallel', 'regular']) {
      const was = await turn()
      await f.select('#template', t)
      await laid(was)
      const s = await state()
      ok('template ' + t + ' ' + s, /עמ׳/.test(s) && !/נכשל/.test(s), s)
      if (process.env.SHOTS && t !== 'regular') await page.screenshot({ path: path.join(out, `shell-${tag}-${t.replace(':', '-')}.png`) })
    }
    // רציף ובחזרה
    let was = await turn()
    await page.click('#strip-flow')
    await laid(was)
    ok('flow', await f.evaluate(() => document.body.classList.contains('flow') && document.querySelectorAll('#pages .ln').length > 3))
    await page.screenshot({ path: path.join(out, `shell-${tag}-flow.png`) })
    // ברציף הביאורים סגורים (כמו ברושם אופיס 0.13), והכפתור פותח את כולם ובחזרה
    const inNotes = () => f.evaluate(() => document.querySelectorAll('#pages .flow-piece[data-flow-id^="n"] .ln').length)
    const closed = await inNotes()
    was = await turn()
    await page.click('#strip-folds')
    await laid(was)
    const open = await inNotes()
    ok('all notes open in the flow', open > closed && (await page.evaluate(() => document.getElementById('strip-folds').getAttribute('aria-pressed'))) === 'true', JSON.stringify([closed, open]))
    was = await turn()
    await page.click('#strip-folds')
    await laid(was)
    ok('and closed again', (await inNotes()) === closed, String(await inNotes()))
    was = await turn()
    await page.click('#strip-pages')
    await laid(was)
    ok('the notes button only in the flow', await page.evaluate(() => document.getElementById('strip-folds').hidden))
    // חלוניות וכלים
    for (const n of ['polish', 'notes', 'find', 'versions', 'check']) {
      await page.click('#strip-' + n)
      await wait(350)
      ok('panel ' + n, await page.evaluate(() => !document.getElementById('side').hidden && document.getElementById('side').textContent.length > 20))
      if (process.env.SHOTS) await page.screenshot({ path: path.join(out, `shell-${tag}-${n}.png`) })
    }
    await page.click('#strip-check')
    await page.click('#strip-polish')
    await page.evaluate(() => [...document.querySelectorAll('#side label')].find(l => l.textContent.includes('עמוד חדש')).querySelector('input').click())
    await wait(100)
    ok('polish sent', JSON.stringify(said.at(-1)) === JSON.stringify({ type: 'polish', items: [{ id: d.id, values: { b: 1 } }] }), JSON.stringify(said.at(-1)))
    await page.click('#strip-polish')
    for (const name of ['ניקוי הטקסט', 'סוגריים', 'מילים ראשונות', 'ערך למפתח העניינים', 'תווים מיוחדים', 'תאריך ושעה']) {
      await page.click('#strip-tools')
      await page.evaluate(n => [...document.querySelectorAll('dialog button')].find(b => b.firstChild.data === n).click(), name)
      await wait(150)
      ok('tool ' + name, await page.evaluate(n => document.querySelector('dialog[open] h2')?.textContent === n, name), await page.evaluate(() => document.querySelector('dialog[open] h2')?.textContent))
      if (process.env.SHOTS) await page.screenshot({ path: path.join(out, `shell-${tag}-tool-${name.replace(/ /g, '-')}.png`) })
      if (name === 'תאריך ושעה') {
        await page.evaluate(() => document.querySelector('dialog .menu button').click())
        await wait(80)
        ok('date sent: ' + said.at(-1).text, said.at(-1).type === 'insert' && /ב.+ ה?ת/.test(said.at(-1).text), JSON.stringify(said.at(-1)))
      } else await page.evaluate(() => document.querySelector('dialog[open]').close())
    }
    // חיפוש: כל התוצאות נשלחות גם לדפי הכתיבה (כאן אין מי שיגביל אותן), וסגירת החיפוש מנקה
    await page.click('#strip-find')
    const word = await page.evaluate(() => RoshemShell.editor.texts().find(b => /[א-ת]{3}/.test(b.text)).text.match(/[א-ת]{3}/)[0])
    await page.evaluate(w => { const i = document.querySelector('#side .rf-input'); i.value = w; i.dispatchEvent(new Event('input', { bubbles: true })) }, word)
    await wait(700)
    const hits = await page.evaluate(() => RoshemShell.find.state.hits.length)
    const marks = said.filter(m => m.type === 'found')
    ok('found sent: ' + hits, hits > 0 && marks.at(-1)?.hits.length === hits, JSON.stringify([word, hits, marks.at(-1)?.hits.length]))
    await page.click('#strip-find')
    await wait(300)
    ok('closing the search clears', said.filter(m => m.type === 'found').at(-1)?.hits.length === 0, '')
    // גרסאות קודמות: צפייה ושחזור שולחים רק את המזהה, ושחזור – רק אחרי אישור
    await page.click('#strip-versions')
    await page.waitForSelector('.versions-row')
    const rows = () => page.evaluate(() => [...document.querySelectorAll('.versions-row')].map(r => r.textContent))
    const press = (row, name) => page.evaluate((row, name) => [...document.querySelectorAll('.versions-row')[row].querySelectorAll('button')].find(b => b.textContent === name).click(), row, name)
    const got = await rows()
    ok('versions listed', got.length === 2 && got[0].includes('2.1.2026, 3:04') && !/לפי השם/.test(got[0]) && /לפי השם/.test(got[1]), JSON.stringify(got))
    await press(0, 'לצפייה')
    await page.waitForFunction(() => !document.querySelector('.versions-row button').disabled)
    ok('a version is viewed', JSON.stringify(said.filter(m => /^version-/.test(m.type))) === JSON.stringify([{ type: 'version-view', id: kept.list[0].id, document: 7 }]), JSON.stringify(said.slice(-3)))
    // גרסה שזוהתה בוודאות: אין אזהרה, וגם לא נשאר במקומה כלום
    await press(0, 'שחזור')
    const asked = await page.evaluate(() => [...document.querySelector('dialog[open]').childNodes].filter(n => n.nodeType === 3).map(n => n.data).join())
    ok('the question has no stray words', asked === '', asked)
    await page.evaluate(() => [...document.querySelectorAll('dialog[open] button')].find(b => b.textContent === 'ביטול').click())
    await page.waitForFunction(() => !document.querySelector('dialog'))
    await press(1, 'שחזור')
    ok('restoring asks first', !said.some(m => m.type === 'version-restore') && (await page.evaluate(() => /עותק של המצב הנוכחי/.test(document.querySelector('dialog[open]')?.textContent))))
    // מי ששמר פעם אחת – השמירה האוטומטית כותבת את הגרסה לקובץ בעצמה, כמה שניות אחרי השחזור
    ok('and says that AutoSave writes the file too', await page.evaluate(() => /השמירה האוטומטית/.test(document.querySelector('dialog[open]')?.textContent)))
    if (process.env.SHOTS) await page.screenshot({ path: path.join(out, `shell-${tag}-restore.png`) })
    await page.evaluate(() => [...document.querySelectorAll('dialog[open] button')].find(b => b.textContent === 'ביטול').click())
    await page.waitForFunction(() => !document.querySelector('dialog')) // החלון יורד מהדף רגע אחרי שנסגר
    ok('and Cancel sends nothing', !said.some(m => m.type === 'version-restore'))
    await press(1, 'שחזור')
    // לא בעכבר: החלון יושב מעל החלונית, שרצה בתהליך אחר, ולחיצה לפני שהוא צויר מגיעה אליה
    await page.evaluate(() => document.querySelector('dialog[open] #versions-go').click())
    await page.waitForFunction(() => /שוחזרה/.test(document.getElementById('toast').textContent))
    ok('a version is restored', JSON.stringify(said.filter(m => m.type === 'version-restore')) === JSON.stringify([{ type: 'version-restore', id: kept.list[1].id, document: 7 }]), JSON.stringify(said.slice(-3)))
    // WordCraft הרשמי: רק צפייה
    kept.restore = false // גם הרשימה שהדף מבקש אחרי השחזור תצא כזאת
    push(kept)
    await page.waitForFunction(() => document.querySelectorAll('.versions-row').length === 2 && document.querySelectorAll('.versions-row button').length === 2)
    ok('without the command only viewing is offered', (await rows()).every(t => t.includes('לצפייה') && !t.endsWith('שחזור')))
    await page.click('#strip-versions')
    // לחיצה בעימוד מעמידה את הסמן באות שלחצו עליה
    await f.evaluate(() => (document.getElementById('scroll').scrollTop = 0))
    await wait(200)
    const spot = await f.evaluate(() => {
      const e = [...document.querySelectorAll('#pages .flow-piece .ln')].filter(l => !l.closest('[data-nid]') && l.textContent.length > 25)[1], w = document.createTreeWalker(e, NodeFilter.SHOW_TEXT)
      let t
      while ((t = w.nextNode())) if (t.data.length > 12) break
      const i = t.data.indexOf(' ', 3) + 1, r = document.createRange()
      r.setStart(t, i); r.setEnd(t, i + 1)
      const b = r.getBoundingClientRect()
      return { x: b.right - 1, y: (b.top + b.bottom) / 2, word: t.data.slice(i, i + 8) }
    }).catch(e => ({ error: e.message }))
    const box = await (await page.$('#pane')).boundingBox()
    ok('a line to click', !spot.error, spot.error)
    if (!spot.error) {
      await page.mouse.click(box.x + spot.x, box.y + spot.y)
      await wait(150)
      const p = said.filter(m => m.type === 'place').at(-1)
      const got = p && (await page.evaluate(a => RoshemShell.editor.texts().find(b => b.id === a.id)?.text.slice(a.unit), p.anchor))
      ok('click', got?.startsWith(spot.word), JSON.stringify([spot, p, got?.slice(0, 20)]))
    }
    // עיצוב, ושמירה של תבנית
    await page.click('#strip-design')
    await wait(400)
    ok('design form', await f.evaluate(() => !document.getElementById('form').hidden && document.querySelectorAll('#form [role=tab]').length === 5))
    await page.screenshot({ path: path.join(out, `shell-${tag}-design.png`) })
    ok('settings kept', said.some(m => m.type === 'settings' && !m.quiet && JSON.parse(m.text).v), '')
    // ההעדפות של החלונית (office-0.13: src/shared/prefs.js) נשמרות בדף שסביבה
    ok('pane prefs kept by the shell', await page.evaluate(() => !!JSON.parse(localStorage.getItem('roshem-prefs') || '{}')['roshem-pane']))
    await page.close()
    server.closeAllConnections?.()
    server.close()
  }
  await browser.close()
  if (process.argv.length < 3) fail.push('no document was given: node shell.cjs <docx>')
  console.log(fail.length ? 'FAILED ' + fail.join(' | ') : 'all good')
  process.exit(fail.length ? 1 : 0)
})()
