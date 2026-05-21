import { defineStore } from 'pinia'
import { getModels, getSettings, saveSettings } from '../api/index.js'

export const useSettingsStore = defineStore('settings', {
  state: () => ({
    model: localStorage.getItem('model') || 'openai/gpt-4o-mini',
    language: localStorage.getItem('language') || 'ru',
    models: [],
    loading: false,
    error: null,
  }),

  actions: {
    async loadModels() {
      this.loading = true
      try {
        const resp = await getModels()
        this.models = resp.data
      } catch (e) {
        this.error = 'Не удалось загрузить модели'
      } finally {
        this.loading = false
      }
    },

    async loadSettings() {
      try {
        const resp = await getSettings()
        this.model = resp.data.model
        this.language = resp.data.language
      } catch {
        // keep defaults
      }
    },

    async save(model, language) {
      await saveSettings({ model, language })
      this.model = model
      this.language = language
      localStorage.setItem('model', model)
      localStorage.setItem('language', language)
    },
  },
})
