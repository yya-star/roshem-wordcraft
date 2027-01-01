// איפה התוכנה שבדיקות החלון מפעילות, ואיזה Python מריץ את הגשר: אותם משתנים כמו ב־program.py
const path = require('path'), fs = require('fs'), net = require('net')
const root = process.env.ROSHEM_APP || path.resolve(__dirname, '..')
const python = process.env.ROSHEM_PYTHON || 'python' // של הגשר; הבדיקה עצמה מריצה python מה־PATH
const out = path.join(__dirname, 'out')
fs.mkdirSync(out, { recursive: true })
/** ערוץ השליטה של WordCraft, כמו channel.py. WordCraft מנתק חיבור שעמד 30 שניות בלי בקשה, ולכן אחרי idle אלפיות שנייה נפתח חיבור חדש.
 * חיבור שנותק באמצע בקשה הוא שגיאה, ולא המתנה בלי סוף */
async function channel(port, token, idle = 20000) {
  let s, waiting, used = 0, n = 0
  const send = (method, params) => new Promise((yes, no) => {
    if (!s) return no(Error('WordCraft closed the connection: ' + method))
    waiting.push([yes, no, method])
    s.write(JSON.stringify({ id: ++n, method, params }) + '\n')
  }).finally(() => (used = Date.now()))
  const connect = () => {
    s?.destroy()
    const mine = (s = net.connect(port, '127.0.0.1')), asked = (waiting = [])
    let rest = ''
    mine.setEncoding('utf8')
    mine.on('error', () => {})
    mine.on('close', () => {
      if (s === mine) s = null
      for (const [, no, method] of asked.splice(0)) no(Error('WordCraft closed the connection: ' + method))
    })
    mine.on('data', d => {
      rest += d
      let i
      while ((i = rest.indexOf('\n')) >= 0) {
        const a = JSON.parse(rest.slice(0, i))
        rest = rest.slice(i + 1)
        asked.shift()?.[0](a)
      }
    })
    return send('auth', { token })
  }
  let ready = connect()
  await ready
  const call = async (method, params = {}) => {
    await ready
    if (!waiting.length && (!s || Date.now() - used > idle)) await (ready = connect())
    return send(method, params)
  }
  const run = async (command, params = {}) => {
    const a = await call('engine.execute', { command, params })
    if (!a.ok) throw Error(command + ': ' + a.error)
    return a.result
  }
  return { call, run }
}

/** מה שרואים בדף כשבדיקה נתקעת: ב־GitHub אין מי שיסתכל בחלון, והיומן הוא כל מה שנשאר */
async function report(page, more = []) {
  const soon = p => Promise.race([Promise.resolve(p).catch(e => 'error: ' + e.message.slice(0, 120)), new Promise(r => setTimeout(r, 3000, 'no answer'))])
  const say = (what, v) => console.log('  [state]', what, JSON.stringify(v)?.slice(0, 1500))
  for (const f of page?.frames() || []) {
    say(f.url().split('/').slice(4).join('/') || f.url(), await soon(f.evaluate(() => {
      const all = performance.getEntriesByType('resource'), slow = [...all].sort((a, b) => b.duration - a.duration)[0]
      return { ready: document.readyState, hidden: document.hidden, now: Math.round(performance.now()), files: all.length, slowest: slow && [slow.name.split('/').pop(), Math.round(slow.duration)],
        last: Math.round(Math.max(0, ...all.map(r => r.responseEnd))), sent: window.RoshemShell?.sent, pane: window.RoshemPane && { last: RoshemPane.last, book: !!RoshemPane.book }, text: document.getElementById('state')?.textContent, toast: document.getElementById('toast')?.textContent }
    })))
  }
  if (more.length) say('failed requests and errors', more.slice(0, 20))
  const log = path.join(process.env.ROSHEM_DATA || root, 'bridge.log')
  if (fs.existsSync(log)) console.log('  [bridge.log]\n' + fs.readFileSync(log, 'utf8').split('\n').slice(-25).map(l => '    ' + l.slice(0, 300)).join('\n'))
}

module.exports = { channel, report, root, out, python, bridge: (doc, ...more) => ['-X', 'utf8', path.join(root, 'bridge/main.py'), doc, ...more] }
