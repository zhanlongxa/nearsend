<template>
  <div class="item">
    <div class="item-top">
      <span class="badge">{{ { image: '图片', text: '文字', file: '文件' }[item.kind] }}</span>
      <span v-if="item.keyword" class="badge">{{ item.keyword }}</span>
    </div>
    <div class="name">{{ item.originalName }}</div>
    <div class="meta">大小：{{ item.sizeReadable }} | 时间：{{ item.createdAt }}</div>

    <button v-if="item.kind === 'image'" type="button" class="preview-wrap" @click="$emit('preview', item.previewUrl || item.fileUrl)">
      <img class="preview-img" :src="item.previewUrl || item.fileUrl" :alt="item.originalName" loading="lazy" />
      <span class="preview-icon">查看</span>
    </button>
    <div v-else-if="item.kind === 'text'" class="text-lines">
      <div v-for="(line, index) in textLines" :key="index" class="text-line">
        <pre class="text-line-content">{{ line || ' ' }}</pre>
        <button
          type="button"
          class="text-line-copy"
          :disabled="copyingLine === index"
          @click="handleCopyLine(index)"
        >
          {{ copyingLine === index ? '复制中...' : '复制' }}
        </button>
      </div>
      <button v-if="!textLoaded" type="button" class="link-btn" :disabled="loadingText" @click="expandText">
        {{ loadingText ? '加载中...' : '展开全文' }}
      </button>
      <p v-if="textError" role="alert">{{ textError }}</p>
      <p v-if="textLoaded && allLines.length > 200" class="muted">仅展示前 200 行，“全部复制”包含完整文本。</p>
    </div>
    <div v-else class="muted">文件预览不可用</div>
    <div v-if="isExternalQrTarget" class="qr-target-hint">
      二维码扫码打开：{{ item.qrTargetUrl }}
    </div>

    <div class="links">
      <a :href="item.fileUrl" target="_blank" rel="noopener noreferrer">打开/下载</a>
      <a v-if="isExternalQrTarget" :href="item.qrTargetUrl" target="_blank" rel="noopener noreferrer">打开链接</a>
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
import { computed, ref } from 'vue'
import { copyTextValue, loadTextRecord, splitTextLines } from '../composables/useCopyText'

const props = defineProps({
  item: {
    type: Object,
    required: true,
  },
})

const emit = defineEmits(['preview', 'delete', 'copy-text'])

const fullText = ref(null)
const textLoaded = computed(() => fullText.value !== null)
const loadingText = ref(false)
const textError = ref('')
const allLines = computed(() => splitTextLines(fullText.value ?? props.item.textPreview ?? ''))
const textLines = computed(() => allLines.value.slice(0, 200))
const copyingLine = ref(null)
const copyingAll = ref(false)

const isExternalQrTarget = computed(() => {
  return props.item.isExternalLink === true
})

let textRequest = null
async function ensureFullText() {
  if (textLoaded.value) return fullText.value
  if (!textRequest) {
    textRequest = loadTextRecord(props.item).then(text => {
      fullText.value = text
      return text
    }).finally(() => { textRequest = null })
  }
  return textRequest
}

async function expandText() {
  loadingText.value = true
  textError.value = ''
  try {
    await ensureFullText()
  } catch (error) {
    textError.value = error.message || '全文加载失败，请重试'
  } finally {
    loadingText.value = false
  }
}

async function handleCopyAll() {
  if (copyingAll.value || copyingLine.value !== null) return

  copyingAll.value = true
  try {
    const text = await ensureFullText()
    await copyTextValue(text)
    emit('copy-text', { ok: true, scope: 'all' })
  } catch {
    emit('copy-text', { ok: false, scope: 'all' })
  } finally {
    copyingAll.value = false
  }
}

async function handleCopyLine(index) {
  if (copyingLine.value !== null || copyingAll.value) return

  copyingLine.value = index
  try {
    // The final preview line may have been cut at character 500.
    const text = await ensureFullText()
    await copyTextValue(splitTextLines(text)[index] ?? '')
    emit('copy-text', { ok: true, scope: 'line' })
  } catch {
    emit('copy-text', { ok: false, scope: 'line' })
  } finally {
    copyingLine.value = null
  }
}
</script>
