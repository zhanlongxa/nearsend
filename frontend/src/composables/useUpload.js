import { ref } from 'vue'
import { uploadFile } from '../api/upload'

export function useUpload({ refreshItems, showToast } = {}) {
  const uploading = ref(false)
  const uploadProgress = ref(0)
  const uploadStatusText = ref('等待上传')
  const uploadResult = ref(null)
  const uploadDetails = ref([])

  async function uploadFiles(files, keyword) {
    if (!files.length || uploading.value) return

    uploading.value = true
    uploadProgress.value = 0
    uploadStatusText.value = `准备上传 ${files.length} 个文件...`
    uploadResult.value = null
    uploadDetails.value = []

    let successCount = 0
    let failCount = 0
    let completedBytes = 0
    const totalBytes = files.reduce((sum, file) => sum + (file.size || 0), 0)

    for (let index = 0; index < files.length; index += 1) {
      const file = files[index]
      let lastLoaded = 0
      try {
        await uploadFile(file, keyword, (loaded, total) => {
          const delta = Math.max(0, loaded - lastLoaded)
          lastLoaded = loaded
          completedBytes += delta
          const base = totalBytes > 0 ? totalBytes : total
          const percent = base > 0 ? (completedBytes / base) * 100 : ((index + loaded / Math.max(1, total)) / files.length) * 100
          uploadProgress.value = Math.max(0, Math.min(100, percent))
          uploadStatusText.value = `上传中：${index + 1}/${files.length} - ${file.name}`
        })

        successCount += 1
        uploadDetails.value.push({ ok: true, text: `成功：${file.name}` })
      } catch (error) {
        failCount += 1
        uploadDetails.value.push({ ok: false, text: `失败：${file.name} - ${error.message}` })
      }

      uploadProgress.value = ((index + 1) / files.length) * 100
      uploadStatusText.value = `已完成：${index + 1}/${files.length}`
    }

    uploadResult.value = {
      ok: failCount === 0,
      text: `批量上传完成：成功 ${successCount}，失败 ${failCount}${failCount ? '（见下方明细）' : ''}`,
    }
    uploading.value = false
    showToast?.(failCount ? '部分文件上传失败' : '上传完成', failCount ? 'err' : 'ok')
    await refreshItems?.()
    return { ok: failCount === 0, successCount, failCount }
  }

  return {
    uploading,
    uploadProgress,
    uploadStatusText,
    uploadResult,
    uploadDetails,
    uploadFiles,
  }
}
