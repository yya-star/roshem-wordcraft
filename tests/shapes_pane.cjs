// צורות, תרשימים ותמונות בכותרות בחלונית עצמה, בדפדפן: node shapes_pane.cjs
// המסמכים והתמונות באים מ־shapes_check.py (הגשר ו־wordcraft-cli), והתשובות של השרת – כמו אלה של bridge/main.py
const path = require('path'), http = require('http'), fs = require('fs')
const { spawnSync } = require('child_process')
const { createRequire } = require('module')
const main = path.resolve(__dirname, '../../code/tests/chrome/run-all.js')
const pup = createRequire(fs.existsSync(main) ? main : __filename)('puppeteer-core')
const root = path.resolve(__dirname, '..'), out = path.join(__dirname, 'out')
fs.mkdirSync(out, { recursive: true })
const types = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css' }
const LOST = '[לא מוצג: ', LOST_PICTURE = LOST + 'תמונה]'
;(async () => {
  const fail = []
  const ok = (what, good, more = '') => (console.log(good ? 'ok  ' : 'FAIL', what, good ? '' : more), good || fail.push(what))
  const file = path.join(out, 'shapes.json')
  fs.rmSync(file, { force: true })
  spawnSync(process.env.PYTHON || 'python', ['-X', 'utf8', path.join(__dirname, 'shapes_check.py'), file], { stdio: 'ignore' })
  const docs = JSON.parse(fs.readFileSync(file, 'utf8'))
  const launch = () => pup.launch({ executablePath: process.env.CHROME || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true, defaultViewport: { width: 900, height: 900 } })
  let browser = await launch()

  /** פותח מסמך בחלונית. broken – פריטים שהשרת לא מצליח לצייר; bare – בלי pane-heads.js */
  async function open(name, { broken = new Set(), bare = false } = {}) {
    const d = docs[name], asked = []
    let push = null
    const server = http.createServer((q, r) => {
      const name = decodeURIComponent(q.url.split('?')[0].replace(/^\/k\//, ''))
      if (name === 'events') {
        r.writeHead(200, { 'Content-Type': 'text/event-stream' })
        push = m => r.write('data: ' + JSON.stringify(m) + '\n\n')
        push({ type: 'fonts', list: [] })
        push({ type: 'settings', text: '', title: 'בדיקה' })
        push({ type: 'document', data: d.data, at: Date.now() / 1000 })
      } else if (name === 'do') q.on('data', () => {}).on('end', () => r.writeHead(200).end())
      else if (name.startsWith('media/')) d.media[name.slice(6)] ? r.writeHead(200, { 'Content-Type': 'image/png' }).end(Buffer.from(d.media[name.slice(6)], 'base64')) : r.writeHead(404).end()
      else if (name.startsWith('object/')) {
        asked.push(name)
        const got = d.objects[name.slice(7)]
        if (!got || broken.has(name)) return r.writeHead(got ? 404 : 410).end()
        const { png, ...place } = got
        r.writeHead(200, { 'Content-Type': 'image/png', 'X-Place': JSON.stringify(place) }).end(Buffer.from(png, 'base64'))
      } else {
        const f = path.join(root, 'pane', name)
        if (!fs.existsSync(f)) return r.writeHead(404).end()
        let body = fs.readFileSync(f)
        if (bare && name === 'pane/index.html') body = body.toString().replace('<script type="module" src="pane-heads.js"></script>', '')
        r.writeHead(200, { 'Content-Type': types[path.extname(f)] || 'application/octet-stream' }).end(body)
      }
    }).listen(0)
    const page = await browser.newPage()
    page.on('pageerror', e => fail.push(name + ' pageerror ' + e.message) && console.log('ERR', e.message))
    await page.goto(`http://127.0.0.1:${server.address().port}/k/shell.html`)
    let f
    while (!(f = page.frames().find(f => f.url().includes('/pane/index.html')))) await new Promise(r => setTimeout(r, 50))
    const all = Object.keys(d.objects).length
    // העימוד נגמר, וכל התמונות שהתבקשו הגיעו ועומדו
    const quiet = () => f.evaluate(() => (window.was = null)).then(() => f.waitForFunction(() => {
      const now = [window.RoshemPane?.last?.turn, document.querySelectorAll('#pages img').length].join()
      if (now !== window.was || !window.RoshemPane?.last || /מעמד/.test(document.getElementById('state').textContent)) [window.was, window.since] = [now, performance.now()]
      return performance.now() - window.since > 700
    }, { timeout: 40000, polling: 50 }))
    await quiet()
    return { page, f, asked, quiet, all, push: m => push(m), close: async () => { await page.close(); server.closeAllConnections?.(); server.close() } }
  }
  const state = f => f.evaluate(() => document.getElementById('state').textContent)
  const shot = (page, name) => page.screenshot({ path: path.join(out, `shapes-${name}.png`) })

  // ---- כל סוג של פריט בגוף, בטבלה וכו׳
  let t = await open('kinds')
  const images = () => t.f.evaluate(async () => {
    RoshemPane.result.pages.forEach((_, i) => RoshemPane.result.draw(i))
    const list = [...document.querySelectorAll('#pages .page img')]
    await Promise.all(list.map(i => i.decode().catch(() => {})))
    return list.map(i => ({ ok: i.naturalWidth > 0, w: i.getBoundingClientRect().width, src: i.src }))
  })
  let shown = await images()
  ok('every object is shown as a picture', shown.length === t.all && t.all === 12 && shown.every(i => i.ok && i.w > 1), JSON.stringify(shown.map(i => [i.ok, i.w])))
  ok('and nothing is counted as missing', !/לא מוצג/.test(await state(t.f)), await state(t.f))
  await shot(t.page, 'kinds')
  const first = t.asked[0]
  await t.close()

  // ---- WordCraft לא הצליח לצייר אחד מהם: סימן במקומו
  t = await open('kinds', { broken: new Set([first]) })
  shown = await images()
  ok('an object that could not be drawn still has something in its place', shown.length === t.all, shown.length)
  const mark = await t.f.evaluate(async src => {
    const url = RoshemPane.book.images.get(src), img = new Image()
    img.src = url || ''
    await img.decode().catch(() => {})
    const c = document.createElement('canvas')
    ;[c.width, c.height] = [img.naturalWidth || 1, img.naturalHeight || 1]
    const g = c.getContext('2d')
    g.drawImage(img, 0, 0)
    const px = g.getImageData(0, 0, c.width, c.height).data
    let ink = 0
    for (let i = 0; i < px.length; i += 4) ink += px[i] < 120
    return { here: [...document.querySelectorAll('#pages img')].some(i => i.src === url), ink, corner: [...px.slice(0, 4)] }
  }, first)
  ok('a frame with words in it, that is clearly a mark', mark.here && mark.ink > 200 && mark.corner[3] === 255, JSON.stringify(mark))
  await shot(t.page, 'lost')
  await t.close()

  // ---- כותרות
  const heads = f => f.evaluate(() => {
    const k = parseFloat(getComputedStyle(document.getElementById('pages')).zoom) || 1
    return [...document.querySelectorAll('#pages .page')].map(p => {
      const at = p.getBoundingClientRect(), mm = v => (v / k) * (25.4 / 96), frame = p.querySelector('.flow-frame').getBoundingClientRect()
      const box = e => { const r = e.getBoundingClientRect(); return { left: mm(r.left - at.left), top: mm(r.top - at.top), w: mm(r.width), h: mm(r.height), over: r.bottom > frame.top + 1 && r.top < frame.bottom - 1 } }
      return { top: p.querySelector('.phead')?.textContent || '', bottom: p.querySelector('.pnum')?.textContent || '', inside: [...p.querySelectorAll('.phead img')].map(box), apart: [...p.querySelectorAll(':scope > .head-picture img')].map(box) }
    })
  })
  t = await open('header')
  let list = await heads(t.f)
  const good = l => l.length > 1 && l.every(p => p.inside.length === 1 && p.apart.length === 1 && !p.top.includes(LOST) && !p.inside[0].over && !p.apart[0].over)
  ok('the pictures of the header are on every page, instead of their marks', good(list), JSON.stringify(list.slice(0, 2)))
  ok('the one in the line at its size', list.every(p => p.inside.length && p.inside.every(i => Math.abs(i.w - 20) < 0.5 && Math.abs(i.h - 8) < 0.5)), JSON.stringify(list[0].inside))
  ok('the floating one in its place on the page', list.every(p => p.apart.length && p.apart.every(i => Math.abs(i.left - 150) < 1 && Math.abs(i.top - 8) < 1)), JSON.stringify(list[0].apart))
  ok('the words of the header stay', list.every(p => /[א-ת]/.test(p.top)), list[0].top)
  ok('a shape with the page number in it keeps a mark', list.every(p => p.bottom.includes(LOST)), list[0].bottom)
  await shot(t.page, 'header')
  const asked = t.asked.length
  t.push({ type: 'document', data: { ...docs.header.data, whole: true }, again: true, at: Date.now() / 1000 })
  await t.quiet()
  list = await heads(t.f)
  ok('after another pagination there is still one of each, and they are not asked for again', good(list) && t.asked.length === asked, JSON.stringify([list[0], asked, t.asked.length]))
  await t.close()
  t = await open('header', { broken: new Set(Object.keys(docs.header.objects).map(k => 'object/' + k)) })
  list = await heads(t.f)
  ok('pictures that do not arrive leave their marks', list.every(p => !p.inside.length && !p.apart.length && p.top.split(LOST).length === 3), JSON.stringify(list[0]))
  await shot(t.page, 'header-lost')
  await t.close()

  // ---- תמונה גבוהה מהמקום שמעל הטקסט
  t = await open('high')
  list = await heads(t.f)
  ok('a picture a little too high is made smaller, and never covers the text', list.every(p => p.inside.length === 1 && !p.inside[0].over && p.inside[0].h > 5 && Math.abs(p.inside[0].w / p.inside[0].h - 2) < 0.1), JSON.stringify(list[0]))
  ok('one that has no room at all keeps its mark', list.every(p => p.top.split(LOST).length === 2), list[0].top)
  await shot(t.page, 'high')
  await t.close()

  // ---- תמונה רחבה: אף חלק שלה לא נחתך, גם כשהיא בצד
  const zones = f => f.evaluate(() => {
    const mm = v => (v / (parseFloat(getComputedStyle(document.getElementById('pages')).zoom) || 1)) * (25.4 / 96)
    return [...document.querySelectorAll('#pages .page')].map(p => [...p.querySelectorAll('.phead .hfz')].map(z => {
      const at = z.getBoundingClientRect()
      return { text: z.textContent, cut: z.scrollWidth > z.clientWidth + 1, images: [...z.querySelectorAll('img')].map(i => i.getBoundingClientRect()).map(i => ({ w: mm(i.width), h: mm(i.height), whole: i.left > at.left - 1 && i.right < at.right + 1 })) }
    }))
  })
  for (const [name, wide, high] of [['wide', 140, 8], ['wide-words', 100, 10], ['wide-three', 90, 10]]) {
    t = await open(name)
    list = await zones(t.f)
    const images = list.flatMap(p => p.flatMap(z => z.images))
    ok(name + ': the picture is on every page, whole', images.length === list.length && images.every(i => i.whole) && list.every(p => p.every(z => !z.cut)), JSON.stringify(list[0]))
    ok(name + ': in its own proportions, and small only where there is no room', images.every(i => Math.abs(i.w / i.h - wide / high) < 0.2 && (name === 'wide-three' ? i.w > wide / 3 : i.w > wide * 0.99)), JSON.stringify(images[0]))
    await shot(t.page, name)
    await t.close()
  }
  t = await open('wide-full')
  list = await zones(t.f)
  ok('a picture with no room beside the words keeps its mark, and the mark is not cut', list.every(p => p.some(z => z.text.includes(LOST) && !z.cut && !z.images.length)), JSON.stringify(list[0]))
  await shot(t.page, 'wide-full')
  await t.close()

  t = await open('long')
  const seen = await t.f.evaluate(() => [...document.querySelectorAll('#pages .page')].map(p => p.querySelector(':scope > .head-picture')?.textContent))
  ok('a mark that is cut off with a long header is written in the margin instead', seen.length > 0 && seen.every(s => s === LOST_PICTURE), JSON.stringify(seen))
  await shot(t.page, 'long')
  await t.close()

  // ---- צפה שנכנסת לשטח של הטקסט: הסימן נשאר, והתמונה לא מופיעה במקום אחר
  for (const name of ['float-over', 'float-touch']) {
    t = await open(name)
    list = await heads(t.f)
    ok(name + ': the mark stays, and the picture is not moved elsewhere', list.every(p => p.top.includes(LOST) && !p.inside.length && !p.apart.length), JSON.stringify(list[0]))
    await t.close()
  }

  // ---- סימן מים: כיתוב בשוליים, והעמוד עצמו כמו בלעדיו
  const flow = f => f.evaluate(() => [...document.querySelectorAll('#pages .page')].map(p => [...p.children].filter(e => !e.classList.contains('head-picture')).map(e => e.outerHTML).join('')))
  t = await open('no-water')
  const dry = await flow(t.f)
  await t.close()
  t = await open('water')
  const signs = await t.f.evaluate(() => [...document.querySelectorAll('#pages .page')].map(p => {
    const e = p.querySelector(':scope > .head-picture'), r = e?.getBoundingClientRect(), head = p.querySelector('.phead').getBoundingClientRect()
    return { text: e?.textContent, inside: !!r && r.top >= p.getBoundingClientRect().top && r.bottom <= head.top + 1 }
  }))
  ok('a watermark has a mark on every page, above the header', signs.length > 0 && signs.every(s => s.text === LOST + 'סימן מים]' && s.inside), JSON.stringify(signs[0]))
  ok('and nothing else on the page changes', JSON.stringify(await flow(t.f)) === JSON.stringify(dry) && dry.join('').length > 1000)
  await shot(t.page, 'water')
  await t.close()

  // ---- פסקה שיש בה רק פריט מוסתר: שורה ריקה, ולא נעלמת
  t = await open('hidden')
  const tops = await t.f.evaluate(() => [...document.querySelectorAll('#pages .flow-piece')].map(e => e.getBoundingClientRect()).map(r => [r.top, r.height]))
  ok('a paragraph with only a hidden object keeps its line', tops.length === 3 && tops[1][0] > tops[0][0] && Math.abs(tops[1][1] - tops[0][1]) < 2 && tops[2][0] > tops[1][0] + tops[1][1] / 2, JSON.stringify(tops))
  ok('and is not counted as missing', !/לא מוצג/.test(await state(t.f)), await state(t.f))
  await t.close()

  // ---- הקלדה: כל שינוי של פסקה נשלח עם הכותרות, ופריט שאי אפשר לצייר לא מבוקש שוב בכל פעם
  t = await open('header', { broken: new Set(Object.keys(docs.header.objects).map(k => 'object/' + k)) })
  const before = t.asked.length
  const typed = n => {
    const d = structuredClone(docs.header.data), id = d.order[0]
    d.blocks[id][0].runs[0].t = 'א'.repeat(n) + d.blocks[id][0].runs[0].t
    return { ...d, whole: false, order: null, blocks: { [id]: d.blocks[id] } }
  }
  for (let n = 1; n < 7; n++) {
    t.push({ type: 'document', data: typed(n), at: Date.now() / 1000 })
    await new Promise(r => setTimeout(r, 100))
  }
  await t.quiet()
  ok('typing does not ask again for what cannot be drawn', before > 0 && t.asked.length === before, [before, t.asked.length])
  t.push({ type: 'document', data: { ...docs.header.data, whole: true }, again: true, at: Date.now() / 1000 })
  await t.quiet()
  ok('a new reading of the whole document does', t.asked.length === 2 * before, [before, t.asked.length])
  await t.close()

  // ---- מסמך בלי תמונות בכותרת: העמודים זהים, תו בתו, גם בלי הקובץ שלנו
  // דפדפן חדש: אחרי הרבה דפים Chrome מנתק לפעמים את החיבור, והשלב הזה לא היה רץ
  await browser.close().catch(() => {})
  browser = await launch()
  const pages = async bare => {
    t = await open('plain', { bare })
    const html = await t.f.evaluate(() => (RoshemPane.result.pages.forEach((_, i) => RoshemPane.result.draw(i)), document.getElementById('pages').innerHTML))
    await t.close()
    return html
  }
  const [ours, without] = [await pages(false), await pages(true)]
  ok('a document without such objects looks exactly as before', ours === without && ours.length > 5000, [ours.length, without.length])

  await browser.close()
  console.log(fail.length ? 'FAILED ' + fail.join(' | ') : 'all good')
  process.exit(fail.length ? 1 : 0)
})()
