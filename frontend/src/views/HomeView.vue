<template>
  <div class="home">
    <header class="home-header">
      <h1 class="home-header__logo">MeetingLens</h1>
      <div class="home-header__actions">
        <button class="btn btn--ghost" @click="showHistory = true">История</button>
        <button class="icon-btn" title="Настройки" @click="showSettings = true">⚙</button>
      </div>
    </header>

    <main class="home-main">
      <DropZone />
    </main>

    <HistoryList :show="showHistory" @close="showHistory = false" />
    <SettingsPanel :show="showSettings" @close="showSettings = false" />
  </div>
</template>

<script setup>
import { ref } from 'vue'
import DropZone from '../components/DropZone.vue'
import HistoryList from '../components/HistoryList.vue'
import SettingsPanel from '../components/SettingsPanel.vue'

const showHistory = ref(false)
const showSettings = ref(false)
</script>

<style scoped>
.home {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
}

.home-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 20px 32px;
  border-bottom: 1px solid var(--border);
}

.home-header__logo {
  font-size: 20px;
  font-weight: 700;
  color: var(--accent);
  letter-spacing: -0.02em;
}

.home-header__actions {
  display: flex;
  align-items: center;
  gap: 12px;
}

.home-main {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 48px 24px;
}

.home-main > * {
  width: 100%;
  max-width: 560px;
}

.icon-btn {
  background: none;
  border: 1px solid var(--border);
  color: var(--text-secondary);
  cursor: pointer;
  font-size: 18px;
  width: 36px;
  height: 36px;
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: color var(--transition), border-color var(--transition);
}

.icon-btn:hover {
  color: var(--text-primary);
  border-color: var(--accent);
}
</style>
