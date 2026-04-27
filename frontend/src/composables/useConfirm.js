import { ref } from 'vue'

export function useConfirm() {
  const confirmState = ref(null)

  function askConfirm(title, message) {
    return new Promise(resolve => {
      confirmState.value = {
        title,
        message,
        resolve(result) {
          confirmState.value = null
          resolve(result)
        },
      }
    })
  }

  return { confirmState, askConfirm }
}
