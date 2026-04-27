import { computed, ref } from 'vue'

export function useRecordFilters(items) {
  const activeKind = ref('all')
  const searchQuery = ref('')

  const filteredItems = computed(() => {
    const query = searchQuery.value.trim().toLowerCase()
    return items.value.filter(item => {
      const kindMatches = activeKind.value === 'all' || item.kind === activeKind.value
      if (!kindMatches) return false
      if (!query) return true

      const haystack = `${item.originalName || ''} ${item.keyword || ''}`.toLowerCase()
      return haystack.includes(query)
    })
  })

  return { activeKind, searchQuery, filteredItems }
}
