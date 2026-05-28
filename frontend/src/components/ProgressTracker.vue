<template>
  <div class="progress-page">
    <div class="progress-card">
      <h2 class="progress-card__title">Обработка файла</h2>
      <p class="progress-card__filename">{{ filename }}</p>

      <div class="steps">
        <div
          v-for="(step, i) in steps"
          :key="i"
          class="step"
          :class="{
            'step--done': step.done,
            'step--active': step.active,
          }"
        >
          <div class="step__icon">
            <span v-if="step.done">✓</span>
            <span v-else-if="step.active" class="spinner"></span>
            <span v-else>{{ step.icon }}</span>
          </div>
          <div class="step__info">
            <p class="step__label">{{ step.label }}</p>
            <p v-if="step.active && step.pct !== null" class="step__pct">{{ step.pct }}%</p>
          </div>
        </div>
      </div>

      <div class="overall-progress">
        <div class="progress-bar">
          <div class="progress-bar__fill" :style="{ width: progress + '%' }"></div>
        </div>
        <span class="progress-pct">{{ progress }}%</span>
      </div>
      <p v-if="staleNotice" class="stale-notice">{{ staleNotice }}</p>

      <div v-if="status === 'error'" class="error-block">
        <p class="error-block__title">Произошла ошибка</p>
        <p class="error-block__summary">{{ errorSummary }}</p>
        <details v-if="errorMsg" class="error-block__details">
          <summary>Технические детали</summary>
          <pre class="error-block__msg">{{ errorMsg }}</pre>
        </details>
        <button class="btn btn--primary" @click="router.push('/')">Назад</button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { getStatus } from '../api/index.js'

const route = useRoute()
const router = useRouter()

const jobId = route.params.jobId
const status = ref('pending')
const progress = ref(0)
const filename = ref('')
const errorMsg = ref('')
const lastChangeAt = ref(Date.now())
const lastPollErrorAt = ref(null)
let intervalId = null
const POLL_INTERVAL_MS = 5000
const STALE_AFTER_MS = 2 * 60 * 1000

const errorSummary = computed(() => {
  if (!errorMsg.value) {
    return 'Подробности ошибки не получены. Проверьте логи backend.'
  }

  const runtimeLine = errorMsg.value
    .split('\n')
    .map((line) => line.trim())
    .reverse()
    .find((line) => line && !line.startsWith('File "') && !line.startsWith('Traceback'))

  return runtimeLine || 'Обработка завершилась с ошибкой. Проверьте технические детали.'
})

const staleNotice = computed(() => {
  if (!['pending', 'transcribing', 'analyzing'].includes(status.value)) {
    return ''
  }

  const staleForMs = Date.now() - lastChangeAt.value
  if (staleForMs < STALE_AFTER_MS && !lastPollErrorAt.value) {
    return ''
  }

  const staleMinutes = Math.max(1, Math.floor(staleForMs / 60000))
  if (lastPollErrorAt.value) {
    return `Нет ответа от backend. Последнее изменение было ${staleMinutes} мин. назад.`
  }

  return `Прогресс не менялся ${staleMinutes} мин. Проверьте логи backend.`
})

const steps = computed(() => {
  const s = status.value
  return [
    {
      icon: '⬆',
      label: 'Загрузка файла',
      done: true,
      active: false,
      pct: 100,
    },
    {
      icon: '🎙',
      label: 'Транскрипция',
      done: ['analyzing', 'done'].includes(s),
      active: s === 'transcribing',
      pct: s === 'transcribing' ? progress.value : null,
    },
    {
      icon: '🧠',
      label: 'Анализ ИИ',
      done: s === 'done',
      active: s === 'analyzing',
      pct: s === 'analyzing' ? progress.value : null,
    },
  ]
})

async function poll() {
  try {
    const resp = await getStatus(jobId)
    const data = resp.data
    if (data.status !== status.value || data.progress !== progress.value) {
      lastChangeAt.value = Date.now()
    }
    status.value = data.status
    progress.value = data.progress
    filename.value = data.filename || ''
    errorMsg.value = data.error_msg || ''
    lastPollErrorAt.value = null

    if (data.status === 'done') {
      clearInterval(intervalId)
      router.push(`/result/${jobId}`)
    } else if (data.status === 'error') {
      clearInterval(intervalId)
    }
  } catch {
    lastPollErrorAt.value = Date.now()
    // retry next tick
  }
}

onMounted(() => {
  poll()
  intervalId = setInterval(poll, POLL_INTERVAL_MS)
})

onUnmounted(() => {
  clearInterval(intervalId)
})
</script>

<style scoped>
.progress-page {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
}

.progress-card {
  background: var(--bg-secondary);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 48px 40px;
  width: 100%;
  max-width: 480px;
}

.progress-card__title {
  font-size: 22px;
  font-weight: 700;
  margin-bottom: 8px;
  color: var(--text-primary);
}

.progress-card__filename {
  color: var(--text-secondary);
  font-size: 14px;
  margin-bottom: 36px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.steps {
  display: flex;
  flex-direction: column;
  gap: 20px;
  margin-bottom: 32px;
}

.step {
  display: flex;
  align-items: center;
  gap: 16px;
  opacity: 0.4;
  transition: opacity var(--transition);
}

.step--done,
.step--active {
  opacity: 1;
}

.step__icon {
  width: 40px;
  height: 40px;
  border-radius: 50%;
  background: var(--bg-card);
  border: 2px solid var(--border);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 18px;
  flex-shrink: 0;
  transition: border-color var(--transition), background var(--transition);
}

.step--done .step__icon {
  background: var(--success);
  border-color: var(--success);
  color: #fff;
}

.step--active .step__icon {
  border-color: var(--accent);
}

.step__label {
  font-size: 15px;
  font-weight: 500;
  color: var(--text-primary);
}

.step__pct {
  font-size: 13px;
  color: var(--accent);
  margin-top: 2px;
}

.overall-progress {
  display: flex;
  align-items: center;
  gap: 12px;
}

.progress-bar {
  flex: 1;
  height: 6px;
  background: var(--border);
  border-radius: 3px;
  overflow: hidden;
}

.progress-bar__fill {
  height: 100%;
  background: var(--accent);
  border-radius: 3px;
  transition: width 0.5s ease;
}

.progress-pct {
  font-size: 13px;
  color: var(--text-secondary);
  min-width: 36px;
  text-align: right;
}

.stale-notice {
  margin-top: 12px;
  font-size: 13px;
  color: var(--text-secondary);
  line-height: 1.4;
}

.spinner {
  display: inline-block;
  width: 18px;
  height: 18px;
  border: 2px solid var(--border);
  border-top-color: var(--accent);
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

.error-block {
  margin-top: 24px;
  padding: 16px;
  background: rgba(255, 107, 107, 0.1);
  border: 1px solid var(--error);
  border-radius: 8px;
}

.error-block__title {
  font-weight: 600;
  color: var(--error);
  margin-bottom: 8px;
}

.error-block__summary {
  font-size: 14px;
  line-height: 1.5;
  color: var(--text-primary);
  margin-bottom: 12px;
  overflow-wrap: anywhere;
}

.error-block__details {
  margin-bottom: 16px;
}

.error-block__details summary {
  cursor: pointer;
  color: var(--text-secondary);
  font-size: 13px;
  margin-bottom: 8px;
}

.error-block__msg {
  font-size: 12px;
  color: var(--text-secondary);
  white-space: pre-wrap;
  margin-bottom: 16px;
  max-height: 120px;
  overflow-y: auto;
}
</style>
