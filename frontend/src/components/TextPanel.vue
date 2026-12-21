<template>
  <div class="card">
    <h2 class="section-title">发送文字</h2>
    <form @submit.prevent="submit">
      <div class="field">
        <textarea v-model="text" placeholder="输入要互传的文字" maxlength="65536" :disabled="submitting" required></textarea>
      </div>
      <div class="field">
        <input v-model="keyword" type="text" placeholder="标签（可选）" maxlength="80" :disabled="submitting" />
      </div>
      <button type="submit" :disabled="submitting">{{ submitting ? '发送中...' : '发送文字' }}</button>
    </form>
  </div>
</template>

<script setup>
import { ref } from 'vue'

defineProps({
  submitting: Boolean,
})

const emit = defineEmits(['submit-text'])
const text = ref('')
const keyword = ref('')

function submit() {
  emit('submit-text', {
    text: text.value,
    keyword: keyword.value,
    reset,
  })
}

function reset() {
  text.value = ''
  keyword.value = ''
}
</script>
