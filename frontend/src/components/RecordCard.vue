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
    <pre v-else-if="item.kind === 'text'">{{ item.textPreview }}</pre>
    <div v-else class="muted">文件预览不可用</div>

    <div class="links">
      <a :href="item.fileUrl" target="_blank">打开/下载</a>
      <button type="button" class="link-btn link-primary" @click="$emit('preview', item.qrCodeUrl)">查看二维码</button>
      <button type="button" class="link-btn" @click="$emit('delete', item)">删除</button>
    </div>
  </div>
</template>

<script setup>
defineProps({
  item: {
    type: Object,
    required: true,
  },
})

defineEmits(['preview', 'delete'])
</script>
