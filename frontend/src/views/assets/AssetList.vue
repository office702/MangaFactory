<template>
  <div class="page-shell">
    <div class="page-header">
      <div class="page-header-main">
        <h1 class="page-title">
          资产管理
        </h1>
        <p class="page-subtitle">
          资产圣经：人物立绘、道具、场景按「病例 → 题目类型 → 全局」复用；定稿锚点后作为生成参考图
        </p>
      </div>
      <div class="header-actions">
        <asset-tabs active="assets" />
        <button
          class="primary-action"
          @click="$router.push('/assets/new')"
        >
          <span>新建资产</span>
        </button>
      </div>
    </div>

    <div class="filter-bar">
      <input
        v-model="f.q"
        class="input input-bordered input-sm w-56"
        placeholder="搜索名称 / code"
        @keyup.enter="load"
      >
      <select
        v-model="f.asset_type"
        class="select select-bordered select-sm"
        @change="load"
      >
        <option value="">
          全部类型
        </option>
        <option
          v-for="(v, k) in TYPE_LABEL"
          :key="k"
          :value="k"
        >
          {{ v }}
        </option>
      </select>
      <select
        v-model="f.scope"
        class="select select-bordered select-sm"
        @change="load"
      >
        <option value="">
          全部层级
        </option>
        <option
          v-for="(v, k) in SCOPE_LABEL"
          :key="k"
          :value="k"
        >
          {{ v }}
        </option>
      </select>
      <select
        v-model="f.for_case"
        class="select select-bordered select-sm"
        @change="load"
      >
        <option value="">
          不限病例
        </option>
        <option
          v-for="c in cases"
          :key="c.id"
          :value="c.id"
        >
          病例 {{ c.code }} 可用的资产
        </option>
      </select>
      <span class="muted">{{ assets.length }} 个主资产</span>
    </div>

    <loading-container :loading="loading">
      <section
        v-for="g in groups"
        :key="g.type"
        class="mb-8"
      >
        <h2 class="group-title">
          {{ TYPE_LABEL[g.type] || g.type }}（{{ g.list.length }}）
        </h2>
        <div class="thumb-grid is-tall">
          <div
            v-for="a in g.list"
            :key="a.id"
            class="thumb-card"
            :class="{ 'is-locked': a.status === 'locked' }"
            @click="$router.push(`/assets/${a.id}`)"
          >
            <img
              v-if="a.anchor_url"
              :src="a.anchor_transparent_url || a.anchor_url"
              loading="lazy"
            >
            <div
              v-else
              class="thumb-empty"
              style="aspect-ratio: 3 / 4"
            >
              尚无锚点
            </div>
            <div class="thumb-corner">
              <span
                class="mf-chip"
                :class="'mf-chip--' + (ASSET_TONE[a.status] || '')"
              >{{ a.status_label }}</span>
              <span
                v-if="(a.tags || []).includes('临时锚点')"
                class="mf-chip mf-chip--warn"
              >临时</span>
            </div>
            <div class="thumb-cap">
              <span class="t">{{ a.name }}</span>
              <span class="muted">{{ SCOPE_LABEL[a.scope] }}{{ a.variant_count ? ` · ${a.variant_count} 差分` : '' }}</span>
            </div>
          </div>
        </div>
      </section>
      <div
        v-if="!loading && !assets.length"
        class="empty-state"
      >
        <div class="empty-hero">
          没有匹配的资产
        </div>
      </div>
    </loading-container>
  </div>
</template>

<script>
import { mapState } from 'vuex';
import api from '@/api/studio';
import LoadingContainer from '@/components/common/LoadingContainer.vue';
import AssetTabs from '@/components/studio/AssetTabs.vue';
import { ASSET_TONE, SCOPE_LABEL, TYPE_LABEL } from '@/utils/labels';

let savedFilter = { q: '', asset_type: '', scope: '', for_case: '' };

export default {
  name: 'AssetList',
  components: { LoadingContainer, AssetTabs },
  data() {
    return { loading: false, assets: [], f: { ...savedFilter }, ASSET_TONE, SCOPE_LABEL, TYPE_LABEL };
  },
  computed: {
    ...mapState('studio', ['cases']),
    groups() {
      const order = ['character', 'item', 'scene'];
      const map = {};
      this.assets.forEach((a) => {
        (map[a.asset_type] = map[a.asset_type] || []).push(a);
      });
      return order.filter((t) => map[t]).map((t) => ({ type: t, list: map[t] }));
    },
  },
  created() {
    this.$store.dispatch('studio/loadCommon');
    this.load();
  },
  methods: {
    async load() {
      savedFilter = { ...this.f };
      this.loading = true;
      try {
        const params = { base_only: 1 };
        Object.entries(this.f).forEach(([k, v]) => {
          if (v) params[k] = v;
        });
        this.assets = await api.assets(params);
      } catch (e) {
        this.$message.error(e.message);
      } finally {
        this.loading = false;
      }
    },
  },
};
</script>

<style scoped>
.group-title {
  font-size: 1rem;
  font-weight: 600;
  color: #64748b;
  margin-bottom: 1rem;
}
</style>
