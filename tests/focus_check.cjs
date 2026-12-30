// לחיצה בעימוד שבתוך החלון: הסמן עובר לשם והמקלדת חוזרת לכתיבה. node focus_check.cjs
const path = require('path'), fs = require('fs'), os = require('os')
const { spawn, execFileSync } = require('child_process')
const { createRequire } = require('module')
const main = path.resolve(__dirname, '../../code/tests/chrome/run-all.js')
const pup = createRequire(fs.existsSync(main) ? main : __filename)('puppeteer-core')
const { python, root, bridge, channel, report } = require('./program.cjs')
const wait = ms => new Promise(r => setTimeout(r, ms))
const focus = pid => execFileSync('python', ['-c', `
import ctypes,sys
from ctypes import wintypes
u=ctypes.windll.user32
class G(ctypes.Structure): _fields_=[('n',wintypes.DWORD),('f',wintypes.DWORD)]+[(k,wintypes.HWND) for k in 'afcmov']+[('r',wintypes.RECT)]
sys.path.insert(0,r'${path.join(root, 'bridge')}')
import windows
h=windows.main_window(${pid}); g=G(); g.n=ctypes.sizeof(g); u.GetGUIThreadInfo(u.GetWindowThreadProcessId(wintypes.HWND(h),None),ctypes.byref(g))
b=ctypes.create_unicode_buffer(99); u.GetClassNameW(g.f or 0,b,99); print('editor' if g.f==h else 'page' if g.f else 'none', b.value)
`]).toString().trim()
// הבדיקה היא על חלון שהמשתמש עובד בו, ולכן קודם מעלים אותו לקדמה
const front = pid => execFileSync('python', ['-c', `
import sys
sys.path[:0]=[r'${__dirname}',r'${path.join(root, 'bridge')}']
import program,windows
print('front' if program.to_front(windows.main_window(${pid})) else 'behind')
`]).toString().trim()
;(async () => {
  const doc = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'focus-')), 'try.docx')
  fs.copyFileSync(path.join(__dirname, '../samples/דוגמה.docx'), doc)
  const py = spawn(python, bridge(doc, '--info'), { env: { ...process.env, WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS: '--remote-debugging-port=9333' } })
  let bad = 0, b, page, at = ''
  const step = s => { at = s; console.log('- ' + s) }
  const end = async () => {
    spawn('taskkill', ['/PID', String(py.pid), '/T', '/F'])
    await wait(500)
    console.log(bad ? 'FAILED' : 'all good')
    process.exit(bad)
  }
  // בדיקה שנתקעת אומרת איפה, לפני ש־check.py עוצר אותה
  setTimeout(async () => { bad++; console.log('FAIL stuck at:', at); await report(page); end() }, 180000)
  try {
    step('start')
    const info = await new Promise(r => { let b = ''; py.stdout.on('data', d => { b += d; if (b.includes('\n')) r(JSON.parse(b)) }) })
    // חלונית שנסגרה בפעם הקודמת נשארת סגורה, ואז אין בכלל דפדפן להתחבר אליו
    step('open the pane')
    const wc = await channel(info.port, info.token)
    await wc.run('ui.roshemPane', { value: true })
    step('connect to the pane')
    // לפי שעון ולא לפי מספר ניסיונות: ב־Windows ניסיון אחד לפורט סגור נמשך כשתי שניות
    for (const until = Date.now() + 60000; !b && Date.now() < until;) b = (await wait(300), await pup.connect({ browserURL: 'http://127.0.0.1:9333', defaultViewport: null }).catch(() => null))
    if (!b) {
      const list = execFileSync('powershell', ['-NoProfile', '-c', `Get-CimInstance Win32_Process -Filter "Name='msedgewebview2.exe'" | % { $_.ProcessId.ToString() + ' < ' + $_.ParentProcessId + ' ' + (($_.CommandLine -split ' --' | ? { $_ -match 'type=|remote-debugging|user-data-dir|webview-exe-name' }) -join ' --') }`]).toString()
      console.log('  [state] the bridge', py.exitCode ?? 'runs', '\n  [state] WebView2 processes\n' + (list || 'none'))
      throw Error('no debugging port')
    }
    let f
    for (let i = 0; i < 300 && !f; i++) {
      await wait(100)
      for (const p of await b.pages()) {
        const inside = p.frames().find(f => f.url().includes('/pane/index.html'))
        if (inside || !page) [page, f] = [p, inside]
      }
    }
    if (!f) throw Error('no layout in the pane: ' + b.targets().map(t => t.type() + ' ' + t.url().split('/').slice(4).join('/')))
    step('first pages')
    await f.waitForFunction(() => window.RoshemPane?.last && RoshemPane.cursor.sel, { timeout: 30000 })
    const pid = +execFileSync('powershell', ['-NoProfile', '-c', `(Get-CimInstance Win32_Process -Filter "ParentProcessId=${py.pid}" | ? Name -eq wordcraft.exe).ProcessId`]).toString()
    const click = async (sel, frame) => {
      const spot = await frame.evaluate(s => { const r = document.querySelector(s).getBoundingClientRect(); return { x: r.right - 60, y: (r.top + r.bottom) / 2 } }, sel)
      const box = frame === f ? await (await page.$('#pane')).boundingBox() : { x: 0, y: 0 }
      await page.mouse.click(box.x + spot.x, box.y + spot.y)
      await wait(700)
    }
    step('window to the front')
    if (front(pid) !== 'front') throw Error('no foreground window on this machine: the keyboard cannot be checked')
    step('click in the layout')
    const before = await page.evaluate(() => JSON.stringify(RoshemShell.editor.sel))
    await click('#pages .flow-piece:nth-of-type(3) .ln, #pages .ln:nth-of-type(4)', f)
    // הדרך היא חלונית ← WordCraft ← חלונית, ובמחשב איטי היא ארוכה מהמתנה קבועה
    const clicked = Date.now()
    await page.waitForFunction(was => JSON.stringify(RoshemShell.editor.sel) !== was, { timeout: 10000 }, before).catch(() => {})
    console.log('the caret came back', Date.now() - clicked, 'ms after the click was over')
    const after = await page.evaluate(() => JSON.stringify(RoshemShell.editor.sel)), where = focus(pid)
    console.log('caret', before, '->', after, '| keyboard:', where)
    if (before === after || !where.startsWith('editor')) bad++
    step('search box')
    await page.click('#strip-find')
    await wait(500)
    console.log('in the search box the keyboard is in the page:', focus(pid), await page.evaluate(() => document.activeElement.className))
    await page.evaluate(() => (document.activeElement.value = 'ראשון', document.activeElement.dispatchEvent(new Event('input'))))
    await wait(500)
    const found = await page.evaluate(() => document.querySelector('.rf-count').textContent)
    console.log('found', found)
    if (!/מתוך/.test(found)) bad++
    b.disconnect()
  } catch (e) { console.log(e.stack); await report(page); bad++ }
  await end()
})()
