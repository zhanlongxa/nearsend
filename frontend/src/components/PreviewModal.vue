<template>
  <div v-if="url" class="img-modal open" aria-hidden="false" @click.self="$emit('close')">
    <button class="img-modal-close" type="button" aria-label="关闭预览" @click="$emit('close')">×</button>
    <div class="img-modal-content">
      <img :src="url" alt="预览" />
    </div>
  </div>
</template>

<script setup>
defineProps({
  url: {
    type: String,
    default: '',
  },
})

defineEmits(['close'])
</script>
