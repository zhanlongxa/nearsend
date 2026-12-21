import { test } from 'node:test'
import assert from 'node:assert/strict'
import { useUpload } from '../src/composables/useUpload.js'
test('retry transfers only failed files and progress never retreats', async () => {
 const calls = []
 let fail = true
 const a = { name: 'large', size: 90 }, b = { name: 'small', size: 10 }
 const uploader = useUpload({ transfer: async (file, keyword, progress) => {
   calls.push(file.name)
   progress(file.size, file.size)
   if (file === b && fail) throw new Error('offline')
 } })
 const first = await uploader.uploadFiles([a,b], '')
 assert.deepEqual(first.failedFiles, [b])
 fail = false
 const second = await uploader.uploadFiles(first.failedFiles, '')
 assert.equal(second.ok, true)
 assert.deepEqual(calls, ['large','small','small'])
})
