// Input a stranger or a looping model could send: it must finish fast, and nothing slips the card.
import assert from 'node:assert/strict'
import { spawnSync } from 'node:child_process'
import { test } from 'node:test'
import { MAX_COMMAND, classify, gitRuns, inOneCommand } from '../axioma/hooks/lib/classify.mjs'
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

test('a long command takes time in step with its length', () => {
  for (const unit of ['find ', 'rsync ', 'git ', '-git ', 'git -a ', '-git - ', 'netlify ', 'find -exec ', 'find ; -exec /', 'x\n']) {
    const command = ('echo ' + unit.repeat(MAX_COMMAND)).slice(0, MAX_COMMAND - 1)
    const times = [0, 1, 2].map(() => { const t = performance.now(); classify('Bash', { command }); return performance.now() - t })
    assert.ok(Math.min(...times) < 100, unit + ': ' + Math.min(...times) + ' ms')
  }
})

test('git options with any kind of value, and pairs inside one command', () => {
  for (const command of ['git status', 'git -C - status', 'git -C fixture status', 'git -c a=b --no-pager status', '/usr/bin/GIT -C - Status', 'git\n-C\n-\nstatus -s']) {
    assert.ok(gitRuns(command, 'status'), command)
  }
  for (const command of ['git log status', 'git - status', 'digit status', 'git -C a b status', 'git', 'git statusline']) assert.ok(!gitRuns(command, 'status'), command)
  const pair = [/\bseek\b/g, /(?<=\s)-print/g]
  for (const text of ['seek . -print', 'seek a; seek b -print', 'seek\n-print', '-print seek -print']) assert.ok(inOneCommand(text, ...pair), text)
  for (const text of ['seek a; ls -print', '-print seek', 'seek x-print', 'seek a\nb -print', '']) assert.ok(!inOneCommand(text, ...pair), text)
  for (const [command, found] of [['git push', ['send']], ['git -C - push', ['send']], ['git log; push', []], ['vercel --cwd a deploy', ['spin']], ['netlify status; echo deploy', []]]) {
    assert.deepEqual(classify('Bash', { command }).categories, found, command)
  }
})
