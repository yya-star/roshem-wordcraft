// איפה התוכנה שבדיקות החלון מפעילות, ואיזה Python מריץ את הגשר: אותם משתנים כמו ב־program.py
const path = require('path'), fs = require('fs')
const root = process.env.ROSHEM_APP || path.resolve(__dirname, '..')
const python = process.env.ROSHEM_PYTHON || 'python' // של הגשר; הבדיקה עצמה מריצה python מה־PATH
const out = path.join(__dirname, 'out')
fs.mkdirSync(out, { recursive: true })
module.exports = { root, out, python, bridge: (doc, ...more) => ['-X', 'utf8', path.join(root, 'bridge/main.py'), doc, ...more] }
