import { onMounted, onUnmounted, ref, watch } from 'vue'
import { deleteItem, listItems } from '../api/items'

export function useItems({ showToast, enabled = ref(true) } = {}) {
  const items = ref([])
  const loading = ref(false)
  let pollTimer = null
  let pending = null
  let failures = 0
  let disposed = false
  // Keep confirmed uploads when a list request started before they were saved.
  let duringRefresh = []

  function addUploadedItem(item) {
    if (disposed || !enabled.value || !item?.id) return
    if (pending) duringRefresh.unshift(item)
    items.value = [item, ...items.value.filter(row => row.id !== item.id)]
  }

  async function refreshItems({ silent } = {}) {
    if (!enabled.value || disposed) return
    if (pending) {
      await pending
      return refreshItems({ silent })
    }
    const useSilent = silent ?? items.value.length > 0
    if (!useSilent) {
      loading.value = true
    }
    pending = (async () => {
      try {
        const data = await listItems()
        if (!disposed && enabled.value) {
          const rows = data.items || []
          const ids = new Set(rows.map(row => row.id))
          items.value = [...duringRefresh.filter(row => !ids.has(row.id)), ...rows]
        }
        failures = 0
      } catch (error) {
        failures += 1
        if (!useSilent) showToast?.(error.message || '加载记录失败', 'err')
      } finally {
        if (!useSilent) loading.value = false
      }
    })()
    try {
      await pending
    } finally {
      duringRefresh = []
      pending = null
    }
  }

  async function removeItem(item) {
    await deleteItem(item.id)
    showToast?.('已成功删除记录')
    await refreshItems()
  }

  async function poll() {
    if (!enabled.value || disposed) return
    if (!document.hidden) await refreshItems({ silent: items.value.length > 0 })
    if (enabled.value && !disposed) {
      pollTimer = window.setTimeout(poll, Math.min(60000, 10000 * (2 ** Math.min(failures, 3))))
    }
  }

  function restartPolling() {
    window.clearTimeout(pollTimer)
    if (enabled.value && !disposed) poll()
  }

  watch(enabled, restartPolling)
  onMounted(restartPolling)

  onUnmounted(() => {
    disposed = true
    window.clearTimeout(pollTimer)
  })

  return { items, loading, refreshItems, removeItem, addUploadedItem }
}
