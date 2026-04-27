import { ref } from 'vue'

export function useToast() {
  const toasts = ref([])

  function showToast(message, type = 'ok') {
    const id = `${Date.now()}-${Math.random()}`
    toasts.value.push({ id, message, type })
    window.setTimeout(() => {
      toasts.value = toasts.value.filter(toast => toast.id !== id)
    }, 3000)
  }

  return { toasts, showToast }
}
