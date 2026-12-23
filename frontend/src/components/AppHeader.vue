<template>
  <div class="card hero">
    <div>
      <h1>近传 NearSend</h1>
      <div class="muted">同一页面支持手机/电脑互传文件、图片、文字并实时预览。</div>
    </div>
    <div v-if="config.lanUrl" class="hero-qr">
      <img class="qr" :src="config.entryQrDataUrl" alt="入口二维码" />
      <div>
        <div class="muted">手机扫码打开</div>
        <div><a :href="config.lanUrl" target="_blank" rel="noopener noreferrer">{{ config.baseUrl }}</a></div>
        <div class="muted">入口二维码可授权设备访问，请仅向可信设备展示。</div>
      </div>
    </div>
  </div>
</template>

<script setup>
defineProps({
  config: {
    type: Object,
    required: true,
  },
})
</script>
