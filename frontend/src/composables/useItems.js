import { onMounted, onUnmounted, ref } from 'vue'
import { deleteItem, listItems } from '../api/items'

export function useItems({ showToast } = {}) {
  const items = ref([])
  const loading = ref(false)
  let pollTimer = null

  async function refreshItems({ silent } = {}) {
    const useSilent = silent ?? items.value.length > 0
    if (!useSilent) {
      loading.value = true
    }
    try {
      const data = await listItems()
      items.value = data.items || []
    } catch (error) {
      showToast?.(error.message || '加载记录失败', 'err')
    } finally {
      if (!useSilent) {
        loading.value = false
      }
    }
  }

  async function removeItem(item) {
    await deleteItem(item.id)
    showToast?.('已成功删除记录')
    await refreshItems()
  }

  onMounted(() => {
    refreshItems()
    pollTimer = window.setInterval(refreshItems, 10000)
  })

  onUnmounted(() => {
    if (pollTimer) window.clearInterval(pollTimer)
  })

  return { items, loading, refreshItems, removeItem }
}
