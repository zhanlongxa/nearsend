import { ref } from 'vue'
import { submitText } from '../api/text'

export function useTextSubmit({ refreshItems, showToast } = {}) {
  const submitting = ref(false)

  async function sendText(text, keyword) {
    if (!text.trim() || submitting.value) return

    submitting.value = true
    try {
      await submitText({ text: text.trim(), keyword: keyword.trim() })
      showToast?.('文字发送成功，已生成二维码')
      await refreshItems?.()
      return true
    } catch (error) {
      showToast?.(error.message || '发送失败', 'err')
      return false
    } finally {
      submitting.value = false
    }
  }

  return { submitting, sendText }
}
