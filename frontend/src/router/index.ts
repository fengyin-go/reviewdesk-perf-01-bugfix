import { createRouter, createWebHistory } from 'vue-router'

import Overview from '@/views/Overview.vue'
import WorkbenchView from '@/views/WorkbenchView.vue'
import ReviewView from '@/views/ReviewView.vue'
import KpiView from '@/views/KpiView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'overview', component: Overview },
    { path: '/ai-review', name: 'ai-review', component: ReviewView },
    { path: '/kpi-dashboard', name: 'kpi-dashboard', component: KpiView },
    { path: '/:moduleKey', name: 'module', component: WorkbenchView, props: true },
  ],
})

export default router