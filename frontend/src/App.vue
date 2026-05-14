<template>
  <div class="container">
    <AppHeader :config="config" />

    <div class="layout">
      <div class="left">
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
        v-model:active-kind="activeKind"
        v-model:search-query="searchQuery"
        :items="filteredItems"
        :loading="loading"
        @preview="openPreview"
        @delete="handleDelete"
        @copy-text="handleCopyText"
      />
    </div>

    <PreviewModal :url="previewUrl" @close="closePreview" />
    <ConfirmModal :state="confirmState" />
    <ToastStack :toasts="toasts" />
  </div>
</template>

<script setup>
import { onMounted, onUnmounted, ref } from 'vue'
import { fetchConfig } from './api/items'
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

const config = ref({ lanUrl: '', entryQrDataUrl: '' })
const { toasts, showToast } = useToast()
const { confirmState, askConfirm } = useConfirm()
const { previewUrl, openPreview, closePreview } = usePreviewModal()
const { items, loading, refreshItems, removeItem } = useItems({ showToast })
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
  await uploadFiles(files, keyword)
  reset()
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

onMounted(() => {
  loadConfig()
  document.addEventListener('keydown', onKeydown)
})

onUnmounted(() => {
  document.removeEventListener('keydown', onKeydown)
})
</script>
