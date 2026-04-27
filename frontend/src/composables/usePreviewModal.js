import { ref } from 'vue'

export function usePreviewModal() {
  const previewUrl = ref('')

  function openPreview(url) {
    previewUrl.value = url
  }

  function closePreview() {
    previewUrl.value = ''
  }

  return { previewUrl, openPreview, closePreview }
}
