import { ref } from 'vue'
import { uploadFile } from '../api/upload.js'

export function useUpload({ refreshItems, showToast, transfer = uploadFile } = {}) {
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
    const failedFiles = []
    const totalBytes = files.reduce((sum, file) => sum + (file.size || 1), 0)

    for (let index = 0; index < files.length; index += 1) {
      const file = files[index]
      const weight = file.size || 1
      try {
        await transfer(file, keyword, (loaded, total) => {
          const percent = ((completedBytes + weight * loaded / Math.max(1, total)) / Math.max(1, totalBytes)) * 100
          uploadProgress.value = Math.max(uploadProgress.value, Math.min(100, percent))
          uploadStatusText.value = `上传中：${index + 1}/${files.length} - ${file.name}`
        })

        successCount += 1
        uploadDetails.value.push({ ok: true, text: `成功：${file.name}` })
      } catch (error) {
        failCount += 1
        failedFiles.push(file)
        uploadDetails.value.push({ ok: false, text: `失败：${file.name} - ${error.message}` })
      }

      completedBytes += weight
      uploadProgress.value = completedBytes / totalBytes * 100
      uploadStatusText.value = `已完成：${index + 1}/${files.length}`
    }

    uploadResult.value = {
      ok: failCount === 0,
      text: `批量上传完成：成功 ${successCount}，失败 ${failCount}${failCount ? '（见下方明细）' : ''}`,
    }
    uploading.value = false
    showToast?.(failCount ? '部分文件上传失败' : '上传完成', failCount ? 'err' : 'ok')
    await refreshItems?.()
    return { ok: failCount === 0, successCount, failCount, failedFiles }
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
