<template>
  <div class="item">
    <div class="item-top">
      <span class="badge">{{ item.kind }}</span>
      <span v-if="item.keyword" class="badge">{{ item.keyword }}</span>
    </div>
    <div class="name">{{ item.originalName }}</div>
    <div class="meta">大小：{{ item.sizeReadable }} | 时间：{{ item.createdAt }}</div>

    <button v-if="item.kind === 'image'" type="button" class="preview-wrap" @click="$emit('preview', item.fileUrl)">
      <img class="preview-img" :src="item.fileUrl" :alt="item.originalName" />
      <span class="preview-icon">查看</span>
    </button>
    <div v-else-if="item.kind === 'text'" class="text-lines">
      <div v-for="(line, index) in textLines" :key="index" class="text-line">
        <pre class="text-line-content">{{ line || ' ' }}</pre>
        <button
          type="button"
          class="text-line-copy"
          :disabled="copyingLine === index"
          @click="handleCopyLine(line, index)"
        >
          {{ copyingLine === index ? '复制中...' : '复制' }}
        </button>
      </div>
    </div>
    <div v-else class="muted">文件预览不可用</div>
    <div v-if="isExternalQrTarget" class="qr-target-hint">
      二维码扫码打开：{{ item.qrTargetUrl }}
    </div>

    <div class="links">
      <a :href="item.fileUrl" target="_blank">打开/下载</a>
      <a v-if="isExternalQrTarget" :href="item.qrTargetUrl" target="_blank">打开链接</a>
      <button
        v-if="item.kind === 'text'"
        type="button"
        class="link-btn link-primary"
        :disabled="copyingAll"
        @click="handleCopyAll"
      >
        {{ copyingAll ? '复制中...' : '全部复制' }}
      </button>
      <button type="button" class="link-btn link-primary" @click="$emit('preview', item.qrCodeUrl)">查看二维码</button>
      <button type="button" class="link-btn" @click="$emit('delete', item)">删除</button>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { copyTextValue, loadTextRecord, splitTextLines } from '../composables/useCopyText'

const props = defineProps({
  item: {
    type: Object,
    required: true,
  },
})

const emit = defineEmits(['preview', 'delete', 'copy-text'])

const textLines = ref([])
const fullText = ref('')
const copyingLine = ref(null)
const copyingAll = ref(false)

const isExternalQrTarget = computed(() => {
  return props.item.qrTargetUrl && props.item.qrTargetUrl !== props.item.fileUrl
})

onMounted(async () => {
  if (props.item.kind !== 'text') return

  textLines.value = splitTextLines(props.item.textPreview || '')
  fullText.value = props.item.textPreview || ''

  try {
    const text = await loadTextRecord(props.item)
    fullText.value = text
    textLines.value = splitTextLines(text)
  } catch {
    // Keep preview lines when the full file cannot be loaded.
  }
})

async function handleCopyAll() {
  if (copyingAll.value || copyingLine.value !== null) return

  copyingAll.value = true
  try {
    const text = fullText.value || (await loadTextRecord(props.item))
    await copyTextValue(text)
    emit('copy-text', { ok: true, scope: 'all' })
  } catch {
    emit('copy-text', { ok: false, scope: 'all' })
  } finally {
    copyingAll.value = false
  }
}

async function handleCopyLine(line, index) {
  if (copyingLine.value !== null || copyingAll.value) return

  copyingLine.value = index
  try {
    await copyTextValue(line)
    emit('copy-text', { ok: true, scope: 'line' })
  } catch {
    emit('copy-text', { ok: false, scope: 'line' })
  } finally {
    copyingLine.value = null
  }
}
</script>
