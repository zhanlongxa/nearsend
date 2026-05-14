<template>
  <div class="card">
    <div class="records-head">
      <h2 class="section-title records-title">传输记录</h2>
      <input
        :value="searchQuery"
        class="search"
        type="text"
        placeholder="搜索文件名或标签"
        @input="$emit('update:searchQuery', $event.target.value)"
      />
    </div>

    <div class="toolbar">
      <button
        v-for="kind in kinds"
        :key="kind.value"
        type="button"
        class="chip"
        :class="{ active: activeKind === kind.value }"
        @click="$emit('update:activeKind', kind.value)"
      >
        {{ kind.label }}
      </button>
    </div>

    <div class="stats">当前显示 {{ items.length }} 条记录</div>
    <div v-if="loading && !items.length" class="empty">正在加载记录...</div>
    <div v-else-if="items.length" class="grid">
      <RecordCard
        v-for="item in items"
        :key="item.id"
        :item="item"
        @preview="$emit('preview', $event)"
        @delete="$emit('delete', $event)"
        @copy-text="$emit('copy-text', $event)"
      />
    </div>
    <div v-else class="empty">暂无匹配记录，换个筛选试试。</div>
  </div>
</template>

<script setup>
import RecordCard from './RecordCard.vue'

defineProps({
  items: {
    type: Array,
    required: true,
  },
  loading: Boolean,
  activeKind: {
    type: String,
    required: true,
  },
  searchQuery: {
    type: String,
    required: true,
  },
})

defineEmits(['update:activeKind', 'update:searchQuery', 'preview', 'delete', 'copy-text'])

const kinds = [
  { value: 'all', label: '全部' },
  { value: 'image', label: '图片' },
  { value: 'file', label: '文件' },
  { value: 'text', label: '文字' },
]
</script>
