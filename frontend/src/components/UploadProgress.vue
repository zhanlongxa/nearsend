<template>
  <div class="progress-wrap">
    <div class="progress-bar">
      <div class="progress-fill" :style="{ width: clampedProgress + '%' }"></div>
    </div>
    <div class="muted">{{ statusText }}</div>
    <div v-if="result" class="muted" :class="result.ok ? 'upload-detail ok' : 'upload-detail err'">
      {{ result.text }}
    </div>
    <div v-if="details.length" class="upload-details">
      <div v-for="detail in details" :key="detail.text" class="upload-detail" :class="detail.ok ? 'ok' : 'err'">
        {{ detail.text }}
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  progress: {
    type: Number,
    default: 0,
  },
  statusText: {
    type: String,
    default: '等待上传',
  },
  result: {
    type: Object,
    default: null,
  },
  details: {
    type: Array,
    default: () => [],
  },
})

const clampedProgress = computed(() => Math.max(0, Math.min(100, props.progress)))
</script>
