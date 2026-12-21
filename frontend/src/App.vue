<template>
  <div class="container">
    <div v-if="!paired" class="card">
      <h1>局域网互传</h1>
      <p>扫描已连接设备上的入口二维码，或输入服务启动时提供的访问口令。</p>
      <p v-if="connecting">正在连接...</p>
      <form v-else @submit.prevent="handlePair">
        <div class="field"><input v-model="pairToken" type="password" placeholder="访问口令" autocomplete="off" required /></div>
        <button type="submit">连接设备</button>
      </form>
      <p v-if="pairError" role="alert">{{ pairError }}</p>
    </div>
    <template v-else>
      <AppHeader :config="config" />

      <div class="layout">
        <div class="left" :class="{ 'mobile-hidden': mobileTab !== 'send' }">
          <UploadPanel
            :uploading="uploading"
            :upload-progress="uploadProgress"
            :upload-status-text="uploadStatusText"
            :upload-result="uploadResult"
            :upload-details="uploadDetails"
            @upload="handleUpload"
          />
          <TextPanel :submitting="submitting" @submit-text="handleTextSubmit" />
        </div>

        <RecordsPanel
          :class="{ 'mobile-hidden': mobileTab !== 'records' }"
          v-model:active-kind="activeKind"
          v-model:search-query="searchQuery"
          :items="filteredItems"
          :loading="loading"
          @preview="openPreview"
          @delete="handleDelete"
          @copy-text="handleCopyText"
        />
      </div>

      <nav class="mobile-nav" aria-label="主导航">
        <button :class="{ active: mobileTab === 'send' }" @click="mobileTab = 'send'">发送</button>
        <button :class="{ active: mobileTab === 'records' }" @click="mobileTab = 'records'">传输记录</button>
      </nav>
      <PreviewModal :url="previewUrl" @close="closePreview" />
      <ConfirmModal :state="confirmState" />
      <ToastStack :toasts="toasts" />
    </template>
  </div>
</template>

<script setup>
import { onMounted, onUnmounted, ref } from 'vue'
import { fetchConfig } from './api/items'
import { pairDevice, restoreSession } from './api/auth'
import AppHeader from './components/AppHeader.vue'
import ConfirmModal from './components/ConfirmModal.vue'
import PreviewModal from './components/PreviewModal.vue'
import RecordsPanel from './components/RecordsPanel.vue'
import TextPanel from './components/TextPanel.vue'
import ToastStack from './components/ToastStack.vue'
import UploadPanel from './components/UploadPanel.vue'
import { useConfirm } from './composables/useConfirm'
import { useItems } from './composables/useItems'
import { usePreviewModal } from './composables/usePreviewModal'
import { useRecordFilters } from './composables/useRecordFilters'
import { useTextSubmit } from './composables/useTextSubmit'
import { useToast } from './composables/useToast'
import { useUpload } from './composables/useUpload'

const mobileTab = ref('send')
const config = ref({ lanUrl: '', entryQrDataUrl: '' })
const paired = ref(false)
const connecting = ref(true)
const pairToken = ref('')
const pairError = ref('')
const { toasts, showToast } = useToast()
const { confirmState, askConfirm } = useConfirm()
const { previewUrl, openPreview, closePreview } = usePreviewModal()
const { items, loading, refreshItems, removeItem } = useItems({ showToast, enabled: paired })
const { activeKind, searchQuery, filteredItems } = useRecordFilters(items)
const {
  uploading,
  uploadProgress,
  uploadStatusText,
  uploadResult,
  uploadDetails,
  uploadFiles,
} = useUpload({ refreshItems, showToast })
const { submitting, sendText } = useTextSubmit({ refreshItems, showToast })

async function loadConfig() {
  try {
    config.value = await fetchConfig()
  } catch (error) {
    showToast(error.message || '加载入口二维码失败', 'err')
  }
}

async function handleUpload({ files, keyword, reset }) {
  const result = await uploadFiles(files, keyword)
  if (result) reset(result.failedFiles)
}

async function handleTextSubmit({ text, keyword, reset }) {
  const ok = await sendText(text, keyword)
  if (ok) reset()
}

async function handleDelete(item) {
  const confirmed = await askConfirm('删除确认', '确定要删除这条历史记录吗？相关文件和二维码会一起删除。')
  if (!confirmed) return

  try {
    await removeItem(item)
  } catch (error) {
    showToast(error.message || '删除失败，请稍后再试', 'err')
  }
}

function handleCopyText({ ok, scope = 'line' }) {
  const successMessage = scope === 'all' ? '已复制全部到剪贴板' : '已复制该行到剪贴板'
  showToast(ok ? successMessage : '复制失败，请稍后再试', ok ? 'ok' : 'err')
}

function onKeydown(event) {
  if (event.key === 'Escape' && previewUrl.value) {
    closePreview()
  }
}

async function handlePair() {
  connecting.value = true
  pairError.value = ''
  try {
    await pairDevice(pairToken.value.trim())
    pairToken.value = ''
    paired.value = true
    await loadConfig()
  } catch (error) {
    pairError.value = error.message || '连接失败'
  } finally {
    connecting.value = false
  }
}

async function restoreConnection() {
  connecting.value = true
  pairError.value = ''
  try {
    paired.value = await restoreSession()
    if (paired.value) await loadConfig()
  } catch (error) {
    pairError.value = error.message || '连接失败'
  } finally {
    connecting.value = false
  }
}

onMounted(() => {
  document.addEventListener('keydown', onKeydown)
  window.addEventListener('hashchange', restoreConnection)
  restoreConnection()
})

onUnmounted(() => {
  document.removeEventListener('keydown', onKeydown)
  window.removeEventListener('hashchange', restoreConnection)
})
</script>
