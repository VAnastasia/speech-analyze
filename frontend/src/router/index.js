import { createRouter, createWebHistory } from 'vue-router'
import HomeView from '../views/HomeView.vue'

const routes = [
  { path: '/', component: HomeView },
  {
    path: '/progress/:jobId',
    component: () => import('../components/ProgressTracker.vue'),
  },
  {
    path: '/result/:jobId',
    component: () => import('../components/ResultView.vue'),
  },
]

export default createRouter({
  history: createWebHistory(),
  routes,
})
