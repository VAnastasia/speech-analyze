<template>
  <div
    class="drop-zone"
    :class="{ 'drop-zone--dragging': isDragging, 'drop-zone--uploading': isUploading }"
    @dragenter.prevent="isDragging = true"
    @dragover.prevent
    @dragleave.prevent="isDragging = false"
    @drop.prevent="onDrop"
  >
    <input
      ref="fileInput"
      type="file"
      accept=".mp4,.mp3,.wav,.m4a,.ogg"
      class="drop-zone__input"
      @change="onFileChange"
    />

    <div v-if="!isUploading" class="drop-zone__content">
      <div class="drop-zone__icon">☁</div>
      <p class="drop-zone__title">Перетащите файл сюда</p>
      <p class="drop-zone__formats">mp4 · mp3 · wav · m4a · ogg &nbsp;·&nbsp; до 500 МБ</p>
      <button class="btn btn--primary" @click="fileInput.click()">Выбрать файл</button>
      <p v-if="error" class="drop-zone__error">{{ error }}</p>
    </div>

    <div v-else class="drop-zone__progress">
      <p class="drop-zone__uploading-name">{{ fileName }}</p>
      <div class="progress-bar">
        <div class="progress-bar__fill" :style="{ width: uploadProgress + '%' }"></div>
      </div>
      <p class="drop-zone__uploading-pct">{{ uploadProgress }}%</p>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { uploadFile } from '../api/index.js'

const router = useRouter()
const fileInput = ref(null)
const isDragging = ref(false)
const isUploading = ref(false)
const uploadProgress = ref(0)
const fileName = ref('')
const error = ref('')

const ALLOWED_EXT = new Set(['.mp4', '.mp3', '.wav', '.m4a', '.ogg'])
const MAX_SIZE = 500 * 1024 * 1024

function validate(file) {
  const ext = '.' + file.name.split('.').pop().toLowerCase()
  if (!ALLOWED_EXT.has(ext)) {
    return `Неподдерживаемый формат: ${ext}`
  }
  if (file.size > MAX_SIZE) {
    return `Файл слишком большой (максимум 500 МБ)`
  }
  return null
}

async function handleFile(file) {
  error.value = validate(file)
  if (error.value) return

  fileName.value = file.name
  isUploading.value = true
  uploadProgress.value = 0

  try {
    const resp = await uploadFile(file, (pct) => {
      uploadProgress.value = pct
    })
    router.push(`/progress/${resp.data.job_id}`)
  } catch (e) {
    error.value = e.response?.data?.detail || 'Ошибка загрузки'
    isUploading.value = false
  }
}

function onDrop(e) {
  isDragging.value = false
  const file = e.dataTransfer.files[0]
  if (file) handleFile(file)
}

function onFileChange(e) {
  const file = e.target.files[0]
  if (file) handleFile(file)
}
</script>

<style scoped>
.drop-zone {
  border: 2px dashed var(--border);
  border-radius: var(--radius);
  padding: 60px 40px;
  text-align: center;
  cursor: pointer;
  transition: border-color var(--transition), background var(--transition);
  background: var(--bg-secondary);
}

.drop-zone--dragging {
  border-color: var(--accent);
  background: rgba(108, 99, 255, 0.08);
}

.drop-zone__input {
  display: none;
}

.drop-zone__icon {
  font-size: 48px;
  margin-bottom: 16px;
  opacity: 0.6;
}

.drop-zone__title {
  font-size: 20px;
  font-weight: 600;
  margin-bottom: 8px;
  color: var(--text-primary);
}

.drop-zone__formats {
  color: var(--text-secondary);
  font-size: 14px;
  margin-bottom: 24px;
}

.drop-zone__error {
  color: var(--error);
  font-size: 14px;
  margin-top: 16px;
}

.drop-zone__uploading-name {
  font-size: 16px;
  font-weight: 500;
  margin-bottom: 16px;
  color: var(--text-primary);
}

.drop-zone__uploading-pct {
  color: var(--accent);
  font-size: 14px;
  margin-top: 8px;
}

.progress-bar {
  height: 6px;
  background: var(--border);
  border-radius: 3px;
  overflow: hidden;
  width: 100%;
  max-width: 360px;
  margin: 0 auto;
}

.progress-bar__fill {
  height: 100%;
  background: var(--accent);
  border-radius: 3px;
  transition: width 0.3s ease;
}
</style>
