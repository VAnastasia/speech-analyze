<template>
  <div class="history-card" @click="$emit('select', item.id)">
    <div class="history-card__top">
      <span class="history-card__name" :title="item.filename">{{ item.filename }}</span>
      <span class="history-card__badge" :class="`badge--${item.status}`">{{ statusLabel }}</span>
    </div>
    <p v-if="item.audit_preview" class="history-card__preview">{{ item.audit_preview }}</p>
    <div class="history-card__meta">
      <span>{{ formattedDate }}</span>
      <span v-if="item.model_used" class="history-card__model">{{ shortModel }}</span>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({ item: Object })
defineEmits(['select'])

const statusLabel = computed(() => ({
  done: 'Готово',
  error: 'Ошибка',
  pending: 'Ожидание',
  transcribing: 'Транскрипция',
  analyzing: 'Анализ',
}[props.item.status] || props.item.status))

const formattedDate = computed(() => {
  const d = new Date(props.item.created_at)
  return d.toLocaleString('ru-RU', { day: '2-digit', month: '2-digit', year: '2-digit', hour: '2-digit', minute: '2-digit' })
})

const shortModel = computed(() => {
  const m = props.item.model_used || ''
  return m.split('/').pop()
})
</script>

<style scoped>
.history-card {
  padding: 14px 16px;
  border: 1px solid var(--border);
  border-radius: 8px;
  background: var(--bg-card);
  cursor: pointer;
  transition: border-color var(--transition), background var(--transition);
}

.history-card:hover {
  border-color: var(--accent);
  background: rgba(108, 99, 255, 0.06);
}

.history-card__top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 6px;
}

.history-card__name {
  font-size: 13px;
  font-weight: 500;
  color: var(--text-primary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  flex: 1;
}

.history-card__badge {
  font-size: 11px;
  padding: 2px 8px;
  border-radius: 12px;
  flex-shrink: 0;
}

.badge--done { background: rgba(76, 175, 130, 0.15); color: var(--success); }
.badge--error { background: rgba(255, 107, 107, 0.15); color: var(--error); }
.badge--pending,
.badge--transcribing,
.badge--analyzing { background: rgba(108, 99, 255, 0.15); color: var(--accent); }

.history-card__preview {
  font-size: 12px;
  color: var(--text-secondary);
  line-height: 1.5;
  margin-bottom: 8px;
  overflow: hidden;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
}

.history-card__meta {
  display: flex;
  justify-content: space-between;
  font-size: 11px;
  color: var(--text-secondary);
}

.history-card__model {
  color: var(--accent);
}
</style>
