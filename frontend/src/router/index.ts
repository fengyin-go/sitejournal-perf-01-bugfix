import { createRouter, createWebHistory } from 'vue-router'

import Overview from '@/views/Overview.vue'
import WorkbenchView from '@/views/WorkbenchView.vue'
import MilestoneGraph from '@/views/MilestoneGraph.vue'
import InspectionTimeline from '@/views/InspectionTimeline.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'overview', component: Overview },
    { path: '/milestone', name: 'milestone', component: MilestoneGraph },
    { path: '/inspection', name: 'inspection', component: InspectionTimeline },
    { path: '/:moduleKey', name: 'module', component: WorkbenchView, props: true },
  ],
})

export default router
