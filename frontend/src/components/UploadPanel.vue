<template>
  <div class="card">
    <h2 class="section-title">批量上传</h2>
    <div class="muted">支持手机和电脑一次多选上传。</div>
    <form @submit.prevent="submit">
      <div class="field file-picker">
        <label for="fileInput" class="file-picker-btn">
          <span class="file-picker-icon">文件</span>
          <span class="file-picker-title">点击选择文件</span>
          <span class="file-picker-sub">支持多选（图片/文档/其他文件）</span>
        </label>
        <input id="fileInput" ref="fileInput" type="file" multiple required :disabled="uploading" @change="updateFileText" />
        <div class="file-picker-text">{{ filePickerText }}</div>
      </div>
      <div class="field">
        <input v-model="keyword" type="text" placeholder="标签（可选）" maxlength="80" :disabled="uploading" />
      </div>
      <button type="submit" :disabled="uploading">{{ uploading ? '上传中...' : '开始上传' }}</button>
    </form>

    <UploadProgress
      :progress="uploadProgress"
      :status-text="uploadStatusText"
      :result="uploadResult"
      :details="uploadDetails"
    />
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { prepareUpload } from '../api/upload.js'
import UploadProgress from './UploadProgress.vue'

defineProps({
  uploading: Boolean,
  uploadProgress: {
    type: Number,
    default: 0,
  },
  uploadStatusText: {
    type: String,
    default: '等待上传',
  },
  uploadResult: {
    type: Object,
    default: null,
  },
  uploadDetails: {
    type: Array,
    default: () => [],
  },
})

const emit = defineEmits(['upload'])
const keyword = ref('')
const fileInput = ref(null)
const filePickerText = ref('尚未选择文件')

function updateFileText() {
  const files = Array.from(fileInput.value?.files || [])
  if (!files.length) {
    filePickerText.value = '尚未选择文件'
    return
  }

  prepareUpload(files[0])
  if (files.length === 1) {
    filePickerText.value = `已选择 1 个文件：${files[0].name}`
    return
  }

  const names = files.slice(0, 3).map(file => file.name).join('、')
  const suffix = files.length > 3 ? ` 等 ${files.length} 个文件` : ''
  filePickerText.value = `已选择 ${files.length} 个文件：${names}${suffix}`
}

async function submit() {
  const files = Array.from(fileInput.value?.files || [])
  if (!files.length) return

  emit('upload', { files, keyword: keyword.value.trim(), reset })
}

function reset() {
  keyword.value = ''
  if (fileInput.value) fileInput.value.value = ''
  updateFileText()
}
</script>
