// איפה הולך הזמן בהוספת הערה בתחילת מסמך גדול: העימוד לבדו, בלי WordCraft. node profile.cjs <json של המסמך>
const path = require('path'), http = require('http'), fs = require('fs')
const { execFileSync } = require('child_process')
const { createRequire } = require('module')
const pup = createRequire(path.resolve(__dirname, '../../code/tests/chrome/run-all.js'))('puppeteer-core')
const root = path.join(__dirname, '../pane')
const code = `
import sys, json
sys.path.insert(0, sys.argv[2]); from reader import Reader
d = json.load(open(sys.argv[1], encoding='utf-8')); r = Reader(); out = [r.whole(d)]
import copy
e = copy.deepcopy(d); n = str(max(map(int, e['parts'])) + 1)
p = e['parts'][n] = copy.deepcopy(e['parts']['2']); p['blocks'][0]['objects'][0]['id'] = int(n)
b = e['body'][1]; b['text'] = '\\ufffc' + b['text']; b['runs'].insert(0, {'len': 3}); b['objects'].insert(0, {'type': 'noteRef', 'kind': 'footnote', 'id': int(n), 'custom': ''})
out.append(r.whole(e))
f = copy.deepcopy(e); q = f['parts'][n]['blocks'][0]; q['text'] += 'אבג'; q['runs'].append({'len': 6}); out.append(r.whole(f))
print(json.dumps(out))`
const steps = JSON.parse(execFileSync('python', ['-X', 'utf8', '-c', code, process.argv[2], path.join(__dirname, '../bridge')], { maxBuffer: 1e9 }))
let client
const types = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css' }
const server = http.createServer((q, r) => {
  const u = q.url.split('?')[0]
  if (u === '/events') { r.writeHead(200, { 'content-type': 'text/event-stream' }); client = r; return r.write(': \n\n') }
  const f = path.join(root, u)
  if (!fs.existsSync(f)) return r.writeHead(404).end()
  r.writeHead(200, { 'content-type': types[path.extname(f)] || 'application/octet-stream' }).end(fs.readFileSync(f))
}).listen(0, async () => {
  const b = await pup.launch({ executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true, defaultViewport: { width: 760, height: 1000 } })
  const page = await b.newPage(), cdp = await page.createCDPSession()
  await page.goto(`http://127.0.0.1:${server.address().port}/index.html`)
  const send = async (data, label, profile) => {
    if (profile) { await cdp.send('Profiler.enable'); await cdp.send('Profiler.start') }
    const turn = await page.evaluate(() => RoshemPane.last?.turn || 0), t = Date.now()
    client.write('data: ' + JSON.stringify({ type: 'document', data, title: '', at: 0 }) + '\n\n')
    await page.waitForFunction(n => RoshemPane.last?.turn > n, { polling: 20, timeout: 40000 }, turn)
    console.log(label, Date.now() - t, 'ms', JSON.stringify(await page.evaluate(() => [RoshemPane.last.ms, RoshemPane.last.pages, RoshemPane.result.timing])))
    if (!profile) return
    const { profile: p } = await cdp.send('Profiler.stop'), self = new Map(), by = new Map(p.nodes.map(n => [n.id, n]))
    p.samples.forEach((id, i) => { const c = by.get(id).callFrame, k = c.functionName + ' ' + c.url.split('/').slice(-2).join('/') + ':' + c.lineNumber; self.set(k, (self.get(k) || 0) + p.timeDeltas[i] / 1000) })
    console.log([...self].sort((a, b) => b[1] - a[1]).slice(0, 14).map(([k, v]) => '   ' + Math.round(v) + ' ' + k).join('\n'))
  }
  await send(steps[0], 'first')
  await send(steps[1], 'note added', true)
  await send(steps[2], 'typing in the note', true)
  await b.close(); process.exit()
})
