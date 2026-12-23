import { ref } from 'vue'
import { uploadFile } from '../api/upload.js'

export function useUpload({ addUploadedItem, showToast } = {}) {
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
      const label = `${index + 1}/${files.length} - ${file.name}`
      uploadStatusText.value = `正在读取文件并连接电脑：${label}`
      const waiting = setTimeout(() => {
        uploadStatusText.value = `尚未收到上传进度，请检查文件是否已下载到本机、Wi-Fi 是否连通（${label}）`
      }, 4000)
      try {
        const data = await uploadFile(file, keyword, (loaded, total) => {
          if (loaded > 0) clearTimeout(waiting)
          const fraction = total > 0 ? Math.min(1, loaded / total) : 0
          // Multipart overhead is not part of the selected files' byte count.
          const progress = totalBytes
            ? (completedBytes + file.size * fraction) / totalBytes
            : (index + fraction) / files.length
          uploadProgress.value = Math.min(99, progress * 100)
          uploadStatusText.value = fraction === 1 ? `等待服务器确认：${label}` : `上传中：${label}`
        })
        addUploadedItem?.(data.item)
        successCount += 1
        uploadDetails.value.push({ ok: true, text: `成功：${file.name}` })
      } catch (error) {
        failCount += 1
        uploadDetails.value.push({ ok: false, text: `失败：${file.name} - ${error.message}` })
      } finally {
        clearTimeout(waiting)
      }

      completedBytes += file.size
      uploadProgress.value = index === files.length - 1 ? 100
        : Math.min(99, (totalBytes ? completedBytes / totalBytes : (index + 1) / files.length) * 100)
      uploadStatusText.value = `已完成：${index + 1}/${files.length}`
    }

    uploadResult.value = {
      ok: failCount === 0,
      text: `批量上传完成：成功 ${successCount}，失败 ${failCount}${failCount ? '（见下方明细）' : ''}`,
    }
    uploading.value = false
    showToast?.(failCount ? '部分文件上传失败' : '上传完成', failCount ? 'err' : 'ok')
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
