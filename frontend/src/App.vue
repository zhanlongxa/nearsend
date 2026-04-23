<template>
  <div class="container">
    <!-- Hero Section -->
    <div class="card hero">
      <div>
        <h1>局域网互传</h1>
        <div class="muted">同一页面支持手机/电脑互传文件、图片、文字并实时预览。</div>
      </div>
      <div class="hero-qr" v-if="config.lanUrl">
        <img class="qr" :src="config.entryQrDataUrl" alt="入口二维码" />
        <div>
          <div class="muted">手机扫码打开</div>
          <div><a :href="config.lanUrl" target="_blank">{{ config.lanUrl }}</a></div>
        </div>
      </div>
    </div>

    <div class="layout">
      <!-- Left Panel -->
      <div class="left">
        <!-- Upload Form -->
        <div class="card">
          <h2 class="section-title">批量上传</h2>
          <div class="muted">支持手机和电脑一次多选上传。</div>
          <form @submit.prevent="handleUpload">
            <div class="field file-picker">
              <label for="fileInput" class="file-picker-btn">
                <span class="file-picker-icon">📁</span>
                <span class="file-picker-title">点击选择文件</span>
                <span class="file-picker-sub">支持多选（图片/文档/其他文件）</span>
              </label>
              <input type="file" id="fileInput" multiple @change="onFileChange" ref="fileInput" />
              <div class="file-picker-text">{{ filePickerText }}</div>
            </div>
            <div class="field">
              <input type="text" v-model="uploadKeyword" placeholder="标签（可选）" />
            </div>
            <button type="submit" :disabled="uploading">
              {{ uploading ? '上传中...' : '开始上传' }}
            </button>
          </form>
          <div class="progress-wrap" v-if="uploading || uploadProgress > 0">
            <div class="progress-bar">
              <div class="progress-fill" :style="{ width: uploadProgress + '%' }"></div>
            </div>
            <div class="muted">{{ uploadStatusText }}</div>
          </div>
          <div v-if="uploadResultMsg" :style="{ color: uploadResultIsError ? 'var(--err)' : 'var(--ok)' }" class="muted" style="margin-top:8px">
            {{ uploadResultMsg }}
          </div>
        </div>

        <!-- Text Form -->
        <div class="card">
          <h2 class="section-title">发送文字</h2>
          <form @submit.prevent="handleTextSubmit">
            <div class="field">
              <textarea v-model="textInput" placeholder="输入要互传的文字" required></textarea>
            </div>
            <div class="field">
              <input type="text" v-model="textKeyword" placeholder="标签（可选）" />
            </div>
            <button type="submit">发送文字</button>
          </form>
        </div>

        <!-- P2P Section -->
        <div class="card">
          <h2 class="section-title">P2P 直连 (WebRTC)</h2>
          <div class="muted" style="margin-bottom:10px;">实验功能：支持设备间直接传输，不经过服务器。</div>
          <div class="field" style="display:flex; gap:8px; align-items:center;">
             <button type="button" @click="toggleP2P" style="flex:1;">
               {{ p2pActive ? '停止 P2P' : '开启 P2P 等待连接' }}
             </button>
             <div class="p2p-status">
               <span class="p2p-dot" :class="{ active: p2pConnected }"></span>
               <span>{{ p2pStatusLabel }}</span>
             </div>
          </div>
          <div v-if="p2pInfo" class="muted" style="font-size:11px; margin-top:8px; word-break:break-all;" v-html="p2pInfo"></div>
        </div>
      </div>

      <!-- Right Panel: Records -->
      <div class="card">
        <div class="records-head">
          <h2 class="section-title" style="margin:0;">传输记录</h2>
          <input class="search" type="text" v-model="searchQuery" placeholder="搜索文件名或标签" />
        </div>
        <div class="toolbar">
          <button v-for="k in ['all', 'image', 'file', 'text']" 
                  :key="k"
                  type="button" 
                  class="chip" 
                  :class="{ active: activeKind === k }"
                  @click="activeKind = k">
            {{ kindLabels[k] }}
          </button>
        </div>
        <div class="stats">当前显示 {{ filteredItems.length }} 条记录</div>
        
        <div class="grid" v-if="filteredItems.length">
          <div v-for="item in filteredItems" :key="item.id" class="item">
            <div class="item-top">
              <span class="badge">{{ item.kind }}</span>
              <span v-if="item.keyword" class="badge">{{ item.keyword }}</span>
            </div>
            <div class="name">{{ item.originalName }}</div>
            <div class="meta">大小：{{ item.sizeReadable }} | 时间：{{ item.createdAt }}</div>
            
            <div v-if="item.kind === 'image'" class="preview-wrap" @click="showImage(item.fileUrl)">
              <img class="preview-img" :src="item.fileUrl" :alt="item.originalName" />
              <span class="preview-icon">🔍</span>
            </div>
            <pre v-else-if="item.kind === 'text'">{{ item.textPreview }}</pre>
            <div v-else class="muted">文件预览不可用</div>

            <div class="links">
              <a :href="item.fileUrl" target="_blank">打开/下载</a>
              <a :href="item.qrCodeUrl" target="_blank">查看二维码</a>
              <button type="button" class="link-btn" @click="confirmDelete(item)">删除</button>
            </div>
          </div>
        </div>
        <div v-else class="empty">暂无匹配记录，换个筛选试试。</div>
      </div>
    </div>

    <!-- Modals -->
    <div v-if="imageModalUrl" class="img-modal" @click.self="imageModalUrl = null">
      <button class="img-modal-close" @click="imageModalUrl = null">×</button>
      <div class="img-modal-content">
        <img :src="imageModalUrl" alt="预览" />
      </div>
    </div>

    <div v-if="confirmModal" class="modal-overlay">
      <div class="modal-box">
        <div class="modal-title">{{ confirmModal.title }}</div>
        <div class="modal-body">{{ confirmModal.message }}</div>
        <div class="modal-footer">
          <button class="modal-btn modal-btn-cancel" @click="confirmModal.resolve(false)">取消</button>
          <button class="modal-btn modal-btn-confirm" @click="confirmModal.resolve(true)">确定</button>
        </div>
      </div>
    </div>

    <div id="toastContainer">
      <div v-for="t in toasts" :key="t.id" class="toast" :class="t.type">
        <span>{{ t.type === 'ok' ? '✅' : '❌' }}</span>
        <span class="toast-text">{{ t.msg }}</span>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'

// --- State ---
const config = ref({ lanUrl: '', entryQrDataUrl: '' })
const allItems = ref([])
const activeKind = ref('all')
const searchQuery = ref('')
const uploading = ref(false)
const uploadProgress = ref(0)
const uploadStatusText = ref('')
const uploadResultMsg = ref('')
const uploadResultIsError = ref(false)
const uploadKeyword = ref('')
const filePickerText = ref('尚未选择文件')
const textInput = ref('')
const textKeyword = ref('')
const toasts = ref([])
const imageModalUrl = ref(null)
const confirmModal = ref(null)

const kindLabels = { all: '全部', image: '图片', file: '文件', text: '文字' }

// --- Computed ---
const filteredItems = computed(() => {
  const query = searchQuery.value.trim().toLowerCase()
  return allItems.value.filter(item => {
    const kindMatch = activeKind.value === 'all' || item.kind === activeKind.value
    if (!kindMatch) return false
    if (!query) return true
    return (item.originalName + (item.keyword || '')).toLowerCase().includes(query)
  })
})

// --- API Methods ---
async function fetchConfig() {
  const res = await fetch('/api/config')
  config.value = await res.json()
}

async function fetchItems() {
  const res = await fetch('/api/items')
  const data = await res.json()
  allItems.value = data.items || []
}

function showToast(msg, type = 'ok') {
  const id = Date.now()
  toasts.value.push({ id, msg, type })
  setTimeout(() => {
    toasts.value = toasts.value.filter(t => t.id !== id)
  }, 3000)
}

async function askConfirm(title, message) {
  return new Promise(resolve => {
    confirmModal.value = { title, message, resolve: (res) => {
      confirmModal.value = null
      resolve(res)
    }}
  })
}

// --- Handlers ---
const onFileChange = (e) => {
  const files = Array.from(e.target.files)
  if (!files.length) {
    filePickerText.value = '尚未选择文件'
    return
  }
  if (files.length === 1) {
    filePickerText.value = '已选择 1 个文件：' + files[0].name
  } else {
    filePickerText.value = `已选择 ${files.length} 个文件：${files[0].name} 等`
  }
}

async function handleUpload() {
  const files = Array.from(document.getElementById('fileInput').files)
  if (!files.length) return
  
  uploading.value = true
  uploadResultMsg.value = ''
  uploadProgress.value = 0
  
  let successCount = 0
  let failCount = 0
  let totalBytes = files.reduce((s, f) => s + f.size, 0)
  let completedBytes = 0

  for (let i = 0; i < files.length; i++) {
    const file = files[i]
    try {
      await uploadFile(file, uploadKeyword.value, (loaded) => {
        // Simple progress approx
        uploadProgress.value = ((completedBytes + loaded) / totalBytes) * 100
        uploadStatusText.value = `上传中: ${i+1}/${files.length} - ${file.name}`
      })
      completedBytes += file.size
      successCount++
    } catch (err) {
      failCount++
    }
  }

  uploading.value = false
  uploadResultIsError.value = failCount > 0
  uploadResultMsg.value = `完成：成功 ${successCount}, 失败 ${failCount}`
  uploadKeyword.value = ''
  document.getElementById('fileInput').value = ''
  filePickerText.value = '尚未选择文件'
  fetchItems()
}

function uploadFile(file, keyword, onProgress) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest()
    xhr.open('POST', '/upload')
    xhr.upload.onprogress = (e) => onProgress(e.loaded)
    xhr.onload = () => xhr.status === 200 ? resolve() : reject()
    xhr.onerror = reject
    const fd = new FormData()
    fd.append('files', file)
    fd.append('keyword', keyword)
    xhr.send(fd)
  })
}

async function handleTextSubmit() {
  const res = await fetch('/generate_text_qr', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text: textInput.value, keyword: textKeyword.value })
  })
  if (res.ok) {
    showToast('发送成功')
    textInput.value = ''
    textKeyword.value = ''
    fetchItems()
  } else {
    showToast('发送失败', 'err')
  }
}

async function confirmDelete(item) {
  if (await askConfirm('删除确认', '确定要删除这条记录吗？')) {
    const res = await fetch(`/api/items/${item.id}`, { method: 'DELETE' })
    if (res.ok) {
      showToast('已删除')
      fetchItems()
    } else {
      showToast('删除失败', 'err')
    }
  }
}

function showImage(url) {
  imageModalUrl.value = url
}

// --- WebRTC ---
const p2pActive = ref(false)
const p2pConnected = ref(false)
const p2pStatusLabel = ref('未连接')
const p2pInfo = ref('')
let pc = null
let myId = Math.random().toString(36).substr(2, 9)

async function toggleP2P() {
  if (p2pActive.value) {
    if (pc) pc.close()
    p2pActive.value = false
    p2pConnected.value = false
    p2pStatusLabel.value = '未连接'
    p2pInfo.value = ''
    return
  }
  
  p2pActive.value = true
  initPC()
  
  const urlParams = new URLSearchParams(window.location.search)
  const target = urlParams.get('peer')
  if (target) {
    p2pStatusLabel.value = '正在连接...'
    const offer = await pc.createOffer()
    await pc.setLocalDescription(offer)
    sendSignal(target, { type: 'offer', offer })
  } else {
    const url = window.location.origin + window.location.pathname + '?peer=' + myId
    p2pInfo.value = `等待连接。分享此链接给另一端：<br><a href="${url}" target="_blank">${url}</a>`
  }
}

function initPC() {
  pc = new RTCPeerConnection({ iceServers: [{ urls: 'stun:stun.l.google.com:19302' }] })
  pc.onicecandidate = (e) => e.candidate && sendSignal(new URLSearchParams(window.location.search).get('peer') || peerId, { type: 'candidate', candidate: e.candidate })
  pc.onconnectionstatechange = () => {
    p2pConnected.value = pc.connectionState === 'connected'
    p2pStatusLabel.value = pc.connectionState
  }
  // Data channel etc... (omitted for brevity in this initial version)
}

let peerId = null
async function sendSignal(target, data) {
  if (!target) return
  await fetch(`/api/rtc/signal/${target}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ from: myId, ...data })
  })
}

async function pollSignals() {
  if (!p2pActive.value) { setTimeout(pollSignals, 2000); return; }
  try {
    const res = await fetch(`/api/rtc/signal/${myId}`)
    const data = await res.json()
    for (const sig of data.signals) {
      peerId = sig.from
      if (sig.type === 'offer') {
        initPC()
        await pc.setRemoteDescription(new RTCSessionDescription(sig.offer))
        const answer = await pc.createAnswer()
        await pc.setLocalDescription(answer)
        sendSignal(peerId, { type: 'answer', answer })
      } else if (sig.type === 'answer') {
        await pc.setRemoteDescription(new RTCSessionDescription(sig.answer))
      } else if (sig.type === 'candidate') {
        await pc.addIceCandidate(new RTCIceCandidate(sig.candidate))
      }
    }
  } catch(e) {}
  setTimeout(pollSignals, 2000)
}

// --- Lifecycle ---
let pollInterval = null
onMounted(() => {
  fetchConfig()
  fetchItems()
  pollInterval = setInterval(fetchItems, 10000)
  pollSignals()
})
onUnmounted(() => {
  clearInterval(pollInterval)
})
</script>
