<template>
  <transition name="slide">
    <div v-if="show" class="history-panel">
      <div class="history-panel__header">
        <h3 class="history-panel__title">История</h3>
        <button class="close-btn" @click="$emit('close')">✕</button>
      </div>

      <div v-if="loading" class="history-panel__state">Загрузка...</div>
      <div v-else-if="items.length === 0" class="history-panel__state">Нет записей</div>
      <div v-else class="history-panel__list">
        <HistoryCard
          v-for="item in items"
          :key="item.id"
          :item="item"
          @select="onSelect"
        />
      </div>
    </div>
  </transition>
</template>

<script setup>
import { ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { getHistory } from '../api/index.js'
import HistoryCard from './HistoryCard.vue'

const props = defineProps({ show: Boolean })
defineEmits(['close'])
const router = useRouter()

const items = ref([])
const loading = ref(false)

watch(() => props.show, async (val) => {
  if (val) {
    loading.value = true
    try {
      const resp = await getHistory()
      items.value = resp.data
    } finally {
      loading.value = false
    }
  }
})

function onSelect(id) {
  router.push(`/result/${id}`)
}
</script>

<style scoped>
.history-panel {
  position: fixed;
  top: 0;
  right: 0;
  width: 340px;
  height: 100vh;
  background: var(--bg-secondary);
  border-left: 1px solid var(--border);
  display: flex;
  flex-direction: column;
  z-index: 100;
  overflow: hidden;
}

.history-panel__header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 20px 20px;
  border-bottom: 1px solid var(--border);
}

.history-panel__title {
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

.close-btn:hover {
  color: var(--text-primary);
}

.history-panel__state {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--text-secondary);
  font-size: 14px;
}

.history-panel__list {
  flex: 1;
  overflow-y: auto;
  padding: 16px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.slide-enter-active,
.slide-leave-active {
  transition: transform 0.25s ease;
}

.slide-enter-from,
.slide-leave-to {
  transform: translateX(100%);
}
</style>
