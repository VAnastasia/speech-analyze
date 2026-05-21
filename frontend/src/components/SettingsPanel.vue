<template>
  <transition name="fade">
    <div v-if="show" class="modal-backdrop" @click.self="$emit('close')">
      <div class="modal">
        <div class="modal__header">
          <h3 class="modal__title">Настройки</h3>
          <button class="close-btn" @click="$emit('close')">✕</button>
        </div>

        <div class="modal__body">
          <div class="field">
            <label class="field__label">Модель анализа</label>
            <select v-model="localModel" class="field__select" :disabled="store.loading">
              <option v-if="store.loading" value="">Загрузка моделей...</option>
              <template v-else>
                <optgroup
                  v-for="(group, provider) in groupedModels"
                  :key="provider"
                  :label="providerLabel(provider)"
                >
                  <option v-for="m in group" :key="m.id" :value="m.id">{{ m.name }}</option>
                </optgroup>
              </template>
            </select>
          </div>

          <div class="field">
            <label class="field__label">Язык транскрипции</label>
            <select v-model="localLanguage" class="field__select">
              <option value="ru">Русский</option>
              <option value="en">English</option>
              <option value="auto">Auto (определить автоматически)</option>
            </select>
          </div>

          <div class="api-links">
            <a href="https://openrouter.ai/keys" target="_blank" rel="noopener">
              Получить OpenRouter API Key →
            </a>
          </div>
        </div>

        <div class="modal__footer">
          <p v-if="saved" class="saved-msg">✓ Сохранено</p>
          <button class="btn btn--primary" :disabled="saving" @click="onSave">
            {{ saving ? 'Сохранение...' : 'Сохранить' }}
          </button>
        </div>
      </div>
    </div>
  </transition>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import { useSettingsStore } from '../stores/settings.js'

const props = defineProps({ show: Boolean })
const emit = defineEmits(['close'])

const store = useSettingsStore()
const localModel = ref(store.model)
const localLanguage = ref(store.language)
const saving = ref(false)
const saved = ref(false)

watch(() => props.show, async (val) => {
  if (val) {
    localModel.value = store.model
    localLanguage.value = store.language
    if (store.models.length === 0) await store.loadModels()
  }
})

const groupedModels = computed(() => {
  const groups = {}
  const PRIORITY = ['openai', 'anthropic', 'google', 'meta-llama']
  for (const m of store.models) {
    if (!groups[m.provider]) groups[m.provider] = []
    groups[m.provider].push(m)
  }
  const sorted = {}
  for (const key of PRIORITY) {
    if (groups[key]) sorted[key] = groups[key]
  }
  for (const key of Object.keys(groups)) {
    if (!sorted[key]) sorted[key] = groups[key]
  }
  return sorted
})

function providerLabel(p) {
  return { openai: 'OpenAI', anthropic: 'Anthropic', google: 'Google', 'meta-llama': 'Meta' }[p] || p
}

async function onSave() {
  saving.value = true
  try {
    await store.save(localModel.value, localLanguage.value)
    saved.value = true
    setTimeout(() => { saved.value = false }, 2000)
  } finally {
    saving.value = false
  }
}
</script>

<style scoped>
.modal-backdrop {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.6);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 200;
}

.modal {
  background: var(--bg-secondary);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  width: 100%;
  max-width: 440px;
  margin: 16px;
}

.modal__header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 20px 24px;
  border-bottom: 1px solid var(--border);
}

.modal__title {
  font-size: 16px;
  font-weight: 600;
}

.close-btn {
  background: none;
  border: none;
  color: var(--text-secondary);
  cursor: pointer;
  font-size: 18px;
  padding: 4px;
  transition: color var(--transition);
}

.close-btn:hover { color: var(--text-primary); }

.modal__body {
  padding: 24px;
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.field__label {
  display: block;
  font-size: 13px;
  color: var(--text-secondary);
  margin-bottom: 8px;
  font-weight: 500;
}

.field__select {
  width: 100%;
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: 8px;
  color: var(--text-primary);
  padding: 10px 12px;
  font-size: 14px;
  font-family: inherit;
  outline: none;
  transition: border-color var(--transition);
}

.field__select:focus {
  border-color: var(--accent);
}

.api-links {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.api-links a {
  font-size: 13px;
  color: var(--accent);
  text-decoration: none;
  transition: opacity var(--transition);
}

.api-links a:hover { opacity: 0.75; }

.modal__footer {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 12px;
  padding: 16px 24px;
  border-top: 1px solid var(--border);
}

.saved-msg {
  font-size: 13px;
  color: var(--success);
}

.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.2s ease;
}

.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}
</style>
