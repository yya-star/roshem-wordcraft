// איפה התוכנה שבדיקות החלון מפעילות, ואיזה Python מריץ את הגשר: אותם משתנים כמו ב־program.py
const path = require('path'), fs = require('fs'), net = require('net')
const root = process.env.ROSHEM_APP || path.resolve(__dirname, '..')
const python = process.env.ROSHEM_PYTHON || 'python' // של הגשר; הבדיקה עצמה מריצה python מה־PATH
const out = path.join(__dirname, 'out')
fs.mkdirSync(out, { recursive: true })
/** ערוץ השליטה של WordCraft, כמו channel.py */
function channel(port, token) {
  const s = net.connect(port, '127.0.0.1'), waiting = []
  let rest = '', n = 0
  s.setEncoding('utf8')
  s.on('error', () => {})
  s.on('data', d => {
    rest += d
    let i
    while ((i = rest.indexOf('\n')) >= 0) {
      const a = JSON.parse(rest.slice(0, i))
      rest = rest.slice(i + 1)
      waiting.shift()?.(a)
    }
  })
  const call = (method, params = {}) => new Promise(r => { waiting.push(r); s.write(JSON.stringify({ id: ++n, method, params }) + '\n') })
  const run = async (command, params = {}) => {
    const a = await call('engine.execute', { command, params })
    if (!a.ok) throw Error(command + ': ' + a.error)
    return a.result
  }
  return call('auth', { token }).then(() => ({ call, run }))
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
