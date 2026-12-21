import assert from 'node:assert/strict'
import { afterEach, test } from 'node:test'
import { copyTextValue, loadTextRecord } from '../src/composables/useCopyText.js'
import { requestJson } from '../src/api/client.js'
import { restoreSession } from '../src/api/auth.js'

const originalFetch = globalThis.fetch
const originalWindow = globalThis.window
const originalNavigator = Object.getOwnPropertyDescriptor(globalThis, 'navigator')
afterEach(() => {
  globalThis.fetch = originalFetch
  globalThis.window = originalWindow
  if (originalNavigator) Object.defineProperty(globalThis, 'navigator', originalNavigator)
  else delete globalThis.navigator
})

test('copying a text record uses all content, beyond the preview', async () => {
  const text = 'full text\n'.repeat(100)
  globalThis.fetch = async () => new Response(text)
  let clipboard = ''
  Object.defineProperty(globalThis, 'navigator', {
    configurable: true,
    value: { clipboard: { writeText: async value => { clipboard = value } } },
  })
  const loaded = await loadTextRecord({ fileUrl: '/file', textPreview: text.slice(0, 500) })
  await copyTextValue(loaded)
  assert.equal(clipboard, text)
})

test('a failed full-text request never silently returns a truncated preview', async () => {
  const item = { fileUrl: '/file', textPreview: 'preview only' }
  globalThis.fetch = async () => new Response('unavailable', { status: 503 })
  await assert.rejects(loadTextRecord(item), /全文加载失败/)
  globalThis.fetch = async () => { throw new Error('offline') }
  await assert.rejects(loadTextRecord(item), /offline/)
})

test('a successful HTML response is reported as an invalid API response', async () => {
  globalThis.fetch = async () => new Response('<!doctype html><title>Vite fallback</title>')
  await assert.rejects(requestJson('/api/items'), /响应格式错误/)
})

test('pairing removes the fragment before sending credentials and stores no token in a URL', async () => {
  const calls = []
  globalThis.window = {
    location: { hash: '#pair=test-pairing-token', pathname: '/', search: '?view=all' },
    history: { replaceState: (...args) => calls.push(['history', ...args]) },
  }
  globalThis.fetch = async (url, options) => {
    calls.push(['fetch', url, options])
    return Response.json({ paired: true })
  }
  assert.equal(await restoreSession(), true)
  assert.deepEqual(calls[0], ['history', null, '', '/?view=all'])
  assert.equal(calls[1][1], '/api/pair')
  assert.equal(JSON.parse(calls[1][2].body).token, 'test-pairing-token')
})
