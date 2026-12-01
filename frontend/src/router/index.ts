import { createRouter, createWebHistory } from 'vue-router'
import { auth } from '../api/client'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/login', component: () => import('../views/Login.vue') },
    {
      path: '/admin',
      component: () => import('../layouts/AdminLayout.vue'),
      meta: { role: 'admin' },
      redirect: '/admin/dashboard',
      children: [
        { path: 'dashboard', component: () => import('../views/admin/Dashboard.vue'), meta: { title: '首页仪表盘' } },
        { path: 'devices', component: () => import('../views/admin/Devices.vue'), meta: { title: '设备资产档案' } },
        { path: 'applications', component: () => import('../views/admin/Applications.vue'), meta: { title: '长期配备审批' } },
        { path: 'loans', component: () => import('../views/admin/Loans.vue'), meta: { title: '临时借用管理' } },
        { path: 'idle', component: () => import('../views/admin/Idle.vue'), meta: { title: '闲置设备管理' } },
        { path: 'stats', component: () => import('../views/admin/Stats.vue'), meta: { title: '数据统计' } },
        { path: 'people', component: () => import('../views/admin/People.vue'), meta: { title: '人员管理' } },
      ],
    },
    {
      path: '/m',
      component: () => import('../layouts/MobileLayout.vue'),
      meta: { role: 'sales' },
      redirect: '/m/devices',
      children: [
        { path: 'devices', component: () => import('../views/mobile/MyDevices.vue'), meta: { title: '我的设备' } },
        { path: 'apply', component: () => import('../views/mobile/Apply.vue'), meta: { title: '申请长期配备' } },
        { path: 'loan', component: () => import('../views/mobile/LoanApply.vue'), meta: { title: '活动临时借用' } },
        { path: 'applications', component: () => import('../views/mobile/MyApplications.vue'), meta: { title: '我的申请' } },
      ],
    },
    { path: '/:pathMatch(.*)*', redirect: '/login' },
  ],
})

router.beforeEach((to) => {
  if (to.path === '/login') return true
  const user = auth.user
  if (!user) return '/login'
  const role = to.matched.find((r) => r.meta.role)?.meta.role
  if (role && role !== user.role) return user.role === 'admin' ? '/admin' : '/m'
  return true
})

export default router
