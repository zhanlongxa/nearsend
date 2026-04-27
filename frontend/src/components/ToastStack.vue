<template>
  <div id="toastContainer">
    <div v-for="toast in toasts" :key="toast.id" class="toast" :class="toast.type">
      <span class="toast-icon">{{ toast.type === 'ok' ? '成功' : '错误' }}</span>
      <span class="toast-text">{{ toast.message }}</span>
    </div>
  </div>
</template>

<script setup>
defineProps({
  toasts: {
    type: Array,
    required: true,
  },
})
</script>
