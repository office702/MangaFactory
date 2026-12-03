import Vue from 'vue';
import VueRouter from 'vue-router';

Vue.use(VueRouter);

const Layout = () => import('@/views/Layout.vue');

const routes = [
  { path: '/', redirect: '/cases' },
  {
    path: '/cases',
    component: Layout,
    children: [
      { path: '', name: 'CaseList', component: () => import('@/views/cases/CaseList.vue'), meta: { title: '病例列表' } },
      { path: ':id', name: 'CaseDetail', component: () => import('@/views/cases/CaseDetail.vue'), meta: { title: '病例详情' } },
      {
        path: ':id/nodes/:order',
        name: 'NodeCanvas',
        component: () => import('@/views/cases/NodeCanvas.vue'),
        meta: { title: '节点画布', fullBleed: true },
      },
    ],
  },
  {
    // 全屏，不套导航布局，审核更有沉浸感
    path: '/play/:id',
    name: 'CasePlayer',
    component: () => import('@/views/cases/CasePlayer.vue'),
    meta: { title: '模拟游戏流程' },
  },
  {
    path: '/cards',
    component: Layout,
    children: [{ path: '', name: 'CardList', component: () => import('@/views/cards/CardList.vue'), meta: { title: '病例卡' } }],
  },
  {
    path: '/templates',
    component: Layout,
    children: [{ path: '', name: 'TemplateList', component: () => import('@/views/templates/TemplateList.vue'), meta: { title: '风格与模板' } }],
  },
  {
    path: '/assets',
    component: Layout,
    children: [
      { path: '', name: 'AssetList', component: () => import('@/views/assets/AssetList.vue'), meta: { title: '资产圣经' } },
      { path: 'library', name: 'LibraryList', component: () => import('@/views/assets/LibraryList.vue'), meta: { title: '素材库' } },
      { path: 'new', name: 'AssetCreate', component: () => import('@/views/assets/AssetDetail.vue'), meta: { title: '新建资产' } },
      { path: ':id', name: 'AssetDetail', component: () => import('@/views/assets/AssetDetail.vue'), meta: { title: '资产详情' } },
    ],
  },
  {
    path: '/models',
    component: Layout,
    children: [{ path: '', name: 'ModelList', component: () => import('@/views/models/ModelList.vue'), meta: { title: '模型与任务' } }],
  },
  { path: '*', component: () => import('@/views/NotFound.vue') },
];

const router = new VueRouter({
  mode: 'history',
  base: process.env.BASE_URL,
  routes,
  scrollBehavior: () => ({ x: 0, y: 0 }),
});

router.afterEach((to) => {
  const title = to.meta && to.meta.title;
  document.title = title ? `${title} - 画面工坊` : '画面工坊';
});

export default router;
