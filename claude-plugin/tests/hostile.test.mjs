// Input a stranger or a looping model could send: it must finish fast, and nothing slips the card.
import assert from 'node:assert/strict'
import { spawnSync } from 'node:child_process'
import { test } from 'node:test'
import { MAX_COMMAND, classify } from '../axioma/hooks/lib/classify.mjs'
import { Axioma } from '../axioma/hooks/lib/engine.mjs'

const lib = (name) => new URL('../axioma/hooks/lib/' + name, import.meta.url).href
// Run in a child: a backtracking regex blocks the event loop, so only a process timeout can stop it.
const CHILD = `
const [kind, unit, head, tail] = process.argv.slice(1)
const text = head + unit.repeat(Math.floor(30000 / unit.length)) + tail
if (kind === 'shell') (await import('${lib('classify.mjs')}')).classify('Bash', { command: text })
else new (await import('${lib('engine.mjs')}')).Axioma().renderMessage('r', text)
`

test('30000 characters of near-miss input finish quickly', () => {
  for (const [kind, unit, head, tail] of [
    ['shell', '-a ', 'git ', 'x'],
    ['text', ' ', '[signal:', ''],
    ['text', ' ', '[/signal', 'a'],
  ]) {
    const r = spawnSync(process.execPath, ['--input-type=module', '-e', CHILD, kind, unit, head, tail], { timeout: 8000 })
    assert.equal(r.status, 0, kind + ' ' + JSON.stringify(head) + ': ' + (r.error?.code || r.stderr))
  }
})

test('a command too long to read is carded, not read', () => {
  const long = 'echo ' + 'x'.repeat(MAX_COMMAND)
  assert.deepEqual(classify('Bash', { command: long }), { categories: ['send', 'spin', 'scrub'], unparsed: true })
  assert.deepEqual(classify('Bash', { command: 'echo ' + 'x'.repeat(1000) }).categories, [])
  assert.deepEqual(classify('Write', { command: long }).categories, [])
})

test('blanks around a tag value are ignored', () => {
  const out = new Axioma().renderMessage('r', '[signal : \u200bstop ]x[/signal ]')
  assert.equal(out.plainText, 'x (stop)')
})

test('connected-app tool names in capitals are carded', () => {
  for (const name of ['SEND_EMAIL', 'SEND_DRAFT', 'REPLY_TO_THREAD']) assert.deepEqual(classify('mcp__gmail__' + name, {}).categories, ['send'], name)
})
