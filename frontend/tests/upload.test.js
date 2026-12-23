import assert from 'node:assert/strict'
import { test } from 'node:test'
import { useUpload } from '../src/composables/useUpload.js'

test('progress uses file sizes and waits for server confirmation before showing the record', async t => {
  const original = globalThis.XMLHttpRequest
  t.after(() => { globalThis.XMLHttpRequest = original })
  let request
  globalThis.XMLHttpRequest = class {
    upload = {}
    open() {}
    send() { request = this }
  }
  const added = []
  const state = useUpload({ addUploadedItem: item => added.push(item) })
  const done = state.uploadFiles([new File(['abc'], 'a'), new File(['d'], 'b')], '')
  request.upload.onprogress({ lengthComputable: true, loaded: 403, total: 403 })
  assert.equal(state.uploadProgress.value, 75)
  assert.equal(added.length, 0)
  request.status = 200
  request.responseText = JSON.stringify({ item: { id: 'a' } })
  request.onload()
  await Promise.resolve()
  assert.deepEqual(added, [{ id: 'a' }])
  request.upload.onprogress({ lengthComputable: true, loaded: 401, total: 401 })
  assert.match(state.uploadStatusText.value, /等待服务器确认/)
  assert.ok(state.uploadProgress.value < 100)
  request.onerror()
  assert.deepEqual(await done, { ok: false, successCount: 1, failCount: 1 })
  assert.deepEqual(added, [{ id: 'a' }])
  assert.equal(state.uploading.value, false)
})

test('selection only reads a small local slice and probes the session without a body', async t => {
  const { prepareUpload } = await import('../src/api/upload.js')
  const calls = []
  t.mock.method(globalThis, 'fetch', async (...args) => {
    calls.push(args)
    throw new Error('offline')
  })
  let read = false
  prepareUpload({ slice(start, end) {
    assert.deepEqual([start, end], [0, 65536])
    return { async arrayBuffer() { read = true } }
  } })
  assert.equal(read, true)
  assert.deepEqual(calls, [['/api/session', { method: 'HEAD', cache: 'no-store' }]])
})
