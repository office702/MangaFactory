/**
 * 共享词表：角色、姿态、机位、生图模型、题目类型、病例列表；以及进行中的生成任务数。
 */
import api from '@/api/studio';

const state = {
  meta: { roles: {}, role_categories: {}, poses: {}, cameras: {} },
  providers: [],
  topicTypes: [],
  cases: [],
  loaded: false,
  activeBatches: 0,
};

const getters = {
  roleLabel: (s) => (r) => s.meta.roles[r] || r,
  poseLabel: (s) => (p) => s.meta.poses[p] || p,
  defaultProvider: (s) => (s.providers.find((p) => p.default) || s.providers[0] || {}).name || 'mock',
};

const mutations = {
  SET(state, payload) {
    Object.assign(state, payload);
  },
  BATCH_DELTA(state, d) {
    state.activeBatches = Math.max(0, state.activeBatches + d);
  },
};

const actions = {
  async loadCommon({ state, commit }, force = false) {
    if (state.loaded && !force) return;
    const [meta, providers, topicTypes, cases] = await Promise.all([api.meta(), api.providers(), api.topicTypes(), api.cases()]);
    commit('SET', { meta, providers, topicTypes, cases, loaded: true });
  },
  async refreshCases({ commit }) {
    commit('SET', { cases: await api.cases() });
  },
};

export default { namespaced: true, state, getters, mutations, actions };
