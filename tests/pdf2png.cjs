// צילום עמוד PDF דרך מציג ה-PDF של Chrome: node pdf2png.cjs <pdf> <page> <png>
const path = require('path')
const { createRequire } = require('module')
const req = createRequire(path.resolve(__dirname, '../../code/tests/chrome/run-all.js'))
const pup = req('puppeteer-core')
;(async () => {
  const [pdf, page, png] = process.argv.slice(2)
  const b = await pup.launch({ executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: false, args: ['--window-position=-3000,0'], defaultViewport: { width: 1900, height: 1250 } })
  const p = await b.newPage()
  await p.goto('file:///' + encodeURI(path.resolve(pdf).replace(/\\/g, '/')) + `#page=${page}&toolbar=0&navpanes=0&view=Fit`)
  await new Promise(r => setTimeout(r, 5000))
  await p.screenshot({ path: png })
  await b.close()
})().catch(e => { console.error(e.message); process.exit(1) })
