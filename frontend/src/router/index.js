import { createRouter, createWebHistory } from 'vue-router'
import { trackFunnel, FUNNEL_EVENTS } from '@/api/modules/analytics'

const routes = [
  // 产品门面（未登录可访问）
  { path: '/', name: 'landing', component: () => import('@/views/LandingPage.vue'), meta: { public: true } },
  { path: '/login', name: 'login', component: () => import('@/views/AuthView.vue'), meta: { public: true } },
  { path: '/share/:token', name: 'share', component: () => import('@/views/ShareView.vue'), meta: { public: true } },
  // 灵感画廊（公开：未登录也能逛，登录后才能复制成自己的行程）
  { path: '/gallery', name: 'gallery', component: () => import('@/views/GalleryView.vue'), meta: { public: true } },
  // 模板商店（公开浏览；兑换需登录，路由守卫引导）
  { path: '/frames', name: 'frames', component: () => import('@/views/FrameStoreView.vue'), meta: { public: true } },
  // 登录后页面
  { path: '/trips', name: 'trips', component: () => import('@/views/TripListView.vue') },
  { path: '/plan', name: 'plan', component: () => import('@/views/PlanWizard.vue') },
  { path: '/chat', name: 'chat', component: () => import('@/views/ChatView.vue') },
  { path: '/preferences', name: 'preferences', component: () => import('@/views/PreferencesView.vue') },
  // PWA Web Share Target 接收页（task-share-target-eval）：系统分享 → GET /share-target?text=&url=
  // 需登录（分享落地 → 预填导入）；未登录由守卫转 /login 并在登录后 redirect 回本页。
  { path: '/share-target', name: 'share-target', component: () => import('@/views/ShareTargetView.vue') },
  { path: '/favorites', name: 'favorites', component: () => import('@/views/FavoritesView.vue') },
  // 需人工复核的行程（escalation-review）：只读评审队列；无 meta.public → 守卫跳登录并回跳
  { path: '/escalations', name: 'escalations', component: () => import('@/views/EscalationsView.vue') },
  {
    path: '/trips/:id',
    name: 'trip-detail',
    component: () => import('@/views/TripDetailView.vue'),
    props: true,
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

// 漏斗：每次路由导航记一次访问（匿名也记录，fire-and-forget）
router.afterEach((to) => {
  trackFunnel(FUNNEL_EVENTS.pageView, { payload: { path: to.fullPath } })
})

// 路由守卫：除 /login 外都需要登录
router.beforeEach((to) => {
  const token = localStorage.getItem('trip_planner_token')
  if (!to.meta.public && !token) {
    return { path: '/login', query: { redirect: to.fullPath } }
  }
  return true
})

export default router