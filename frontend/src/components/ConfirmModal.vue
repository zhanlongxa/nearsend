<template>
  <div v-if="state" class="modal-overlay open">
    <div class="modal-box">
      <div class="modal-title">{{ state.title }}</div>
      <div class="modal-body">{{ state.message }}</div>
      <div class="modal-footer">
        <button type="button" class="modal-btn modal-btn-cancel" @click="state.resolve(false)">取消</button>
        <button type="button" class="modal-btn modal-btn-confirm" @click="state.resolve(true)">确定</button>
      </div>
    </div>
  </div>
</template>

<script setup>
defineProps({
  state: {
    type: Object,
    default: null,
  },
})
</script>
