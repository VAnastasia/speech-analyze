<template>
  <div class="result-page">
    <header class="result-header">
      <h1 class="result-header__title">MeetingLens</h1>
      <div class="result-header__meta">
        <span v-if="data.filename" class="result-header__filename">{{ data.filename }}</span>
        <span v-if="data.model_used" class="result-header__model">{{ data.model_used }}</span>
      </div>
    </header>

    <div v-if="loading" class="loading">Загрузка результата...</div>

    <div v-else-if="error" class="error-msg">{{ error }}</div>

    <div v-else class="result-columns">
      <div class="result-col">
        <div class="result-col__header">
          <span class="result-col__title">Транскрипт</span>
          <button class="icon-btn" title="Копировать" @click="copy(data.transcript, 'transcript')">
            {{ copied === 'transcript' ? '✓' : '📋' }}
          </button>
        </div>
        <pre class="result-col__body result-col__body--transcript">{{ data.transcript }}</pre>
      </div>

      <div class="result-col">
        <div class="result-col__header">
          <span class="result-col__title">Аудит</span>
          <button class="icon-btn" title="Копировать" @click="copy(data.audit, 'audit')">
            {{ copied === 'audit' ? '✓' : '📋' }}
          </button>
        </div>
        <div class="result-col__body result-col__body--audit" v-html="auditHtml"></div>
      </div>
    </div>

    <div v-if="!loading && !error" class="result-actions">
      <button class="btn btn--secondary" @click="download('txt')">Скачать .txt</button>
      <button class="btn btn--secondary" @click="download('md')">Скачать .md</button>
      <button class="btn btn--primary" @click="router.push('/')">Новый файл</button>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { marked } from 'marked'
import { getResult } from '../api/index.js'

const route = useRoute()
const router = useRouter()
const jobId = route.params.jobId

const data = ref({})
const loading = ref(true)
const error = ref('')
const copied = ref('')

const auditHtml = computed(() =>
  data.value.audit ? marked.parse(data.value.audit) : ''
)

async function load() {
  try {
    const resp = await getResult(jobId)
    data.value = resp.data
  } catch {
    error.value = 'Не удалось загрузить результат'
  } finally {
    loading.value = false
  }
}

function copy(text, key) {
  if (!text) return
  navigator.clipboard.writeText(text)
  copied.value = key
  setTimeout(() => { copied.value = '' }, 2000)
}

function download(format) {
  const name = (data.value.filename || 'result').replace(/\.[^.]+$/, '')
  let content, mime, ext

  if (format === 'txt') {
    content = `${data.value.transcript || ''}\n\n---\n\n${data.value.audit || ''}`
    mime = 'text/plain'
    ext = 'txt'
  } else {
    content = `# Транскрипт\n\n${data.value.transcript || ''}\n\n---\n\n# Аудит\n\n${data.value.audit || ''}`
    mime = 'text/markdown'
    ext = 'md'
  }

  const blob = new Blob([content], { type: mime })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `${name}.${ext}`
  a.click()
  URL.revokeObjectURL(url)
}

onMounted(load)
</script>

<style scoped>
.result-page {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
  padding: 24px;
  max-width: 1400px;
  margin: 0 auto;
}

.result-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 24px;
}

.result-header__title {
  font-size: 20px;
  font-weight: 700;
  color: var(--accent);
}

.result-header__meta {
  display: flex;
  gap: 12px;
  align-items: center;
}

.result-header__filename,
.result-header__model {
  font-size: 13px;
  color: var(--text-secondary);
  background: var(--bg-card);
  padding: 4px 10px;
  border-radius: 20px;
}

.loading,
.error-msg {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 16px;
  color: var(--text-secondary);
}

.error-msg {
  color: var(--error);
}

.result-columns {
  flex: 1;
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 20px;
  min-height: 0;
}

.result-col {
  background: var(--bg-secondary);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.result-col__header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 14px 18px;
  border-bottom: 1px solid var(--border);
  background: var(--bg-card);
}

.result-col__title {
  font-size: 14px;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--text-secondary);
}

.result-col__body {
  flex: 1;
  overflow-y: auto;
  padding: 20px 18px;
  font-size: 14px;
  line-height: 1.7;
}

.result-col__body--transcript {
  white-space: pre-wrap;
  word-break: break-word;
  font-family: inherit;
  color: var(--text-primary);
}

.result-col__body--audit :deep(h2),
.result-col__body--audit :deep(h3) {
  color: var(--accent);
  margin: 20px 0 8px;
  font-size: 15px;
}

.result-col__body--audit :deep(ul) {
  padding-left: 20px;
}

.result-col__body--audit :deep(li) {
  margin-bottom: 6px;
}

.result-col__body--audit :deep(strong) {
  color: var(--text-primary);
}

.result-col__body--audit :deep(p) {
  margin-bottom: 10px;
}

.result-actions {
  display: flex;
  gap: 12px;
  justify-content: flex-end;
  margin-top: 20px;
}

.icon-btn {
  background: none;
  border: none;
  color: var(--text-secondary);
  cursor: pointer;
  font-size: 16px;
  padding: 4px;
  border-radius: 4px;
  transition: color var(--transition);
}

.icon-btn:hover {
  color: var(--accent);
}

@media (max-width: 768px) {
  .result-columns {
    grid-template-columns: 1fr;
  }
}
</style>
