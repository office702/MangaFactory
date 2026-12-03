<template>
  <div class="page-shell">
    <div class="page-header">
      <div class="page-header-main">
        <h1 class="page-title">
          资产管理
        </h1>
        <p class="page-subtitle">
          素材库：游戏现有画面、参考照片、手部叠加层等。上传的实拍照片默认「待审核」，不会发送给外部生图模型
        </p>
      </div>
      <div class="header-actions">
        <asset-tabs active="library" />
        <label class="primary-action cursor-pointer">
          <span>上传图片</span>
          <input
            type="file"
            accept="image/*"
            multiple
            hidden
            @change="upload"
          >
        </label>
      </div>
    </div>

    <div class="filter-bar">
      <input
        v-model="f.q"
        class="input input-bordered input-sm w-56"
        placeholder="搜索标题 / 节点 / 备注"
        @keyup.enter="load"
      >
      <select
        v-model="f.kind"
        class="select select-bordered select-sm"
        @change="load"
      >
        <option value="">
          全部类别
        </option>
        <option
          v-for="[k, v] in facets.kinds"
          :key="k"
          :value="k"
        >
          {{ v }}
        </option>
      </select>
      <select
        v-model="f.privacy_status"
        class="select select-bordered select-sm"
        @change="load"
      >
        <option value="">
          全部隐私状态
        </option>
        <option
          v-for="[k, v] in facets.privacy"
          :key="k"
          :value="k"
        >
          {{ v }}
        </option>
      </select>
      <select
        v-model="f.target_dir"
        class="select select-bordered select-sm max-w-xs"
        @change="load"
      >
        <option value="">
          全部游戏目录
        </option>
        <option
          v-for="d in facets.target_dirs"
          :key="d"
          :value="d"
        >
          {{ d }}
        </option>
      </select>
      <span class="muted">{{ items.length }} / {{ facets.total }}</span>
    </div>

    <loading-container :loading="loading">
      <div class="thumb-grid">
        <div
          v-for="l in items"
          :key="l.id"
          class="thumb-card"
          @click="openId = l.id"
        >
          <img
            :src="l.thumbnail_url"
            loading="lazy"
          >
          <div class="thumb-corner">
            <span class="mf-chip">{{ LIB_KIND[l.kind] || l.kind }}</span>
            <span
              v-if="l.privacy_status !== 'clean'"
              class="mf-chip"
              :class="l.privacy_status === 'needs_review' ? 'mf-chip--bad' : 'mf-chip--warn'"
            >{{ l.privacy_status === 'needs_review' ? '待审核' : '已脱敏' }}</span>
          </div>
          <div class="thumb-cap">
            <span
              class="t"
              :title="l.title"
            >{{ l.title }}</span>
            <span class="muted">{{ l.width }}×{{ l.height }}</span>
          </div>
        </div>
      </div>
      <div
        v-if="!loading && !items.length"
        class="empty-state"
      >
        <div class="empty-hero">
          没有素材
        </div>
      </div>
    </loading-container>

    <library-dialog
      :item-id="openId"
      @close="openId = null"
      @changed="load"
      @locked="(id) => $router.push(`/assets/${id}`)"
    />
  </div>
</template>

<script>
import api from '@/api/studio';
import LoadingContainer from '@/components/common/LoadingContainer.vue';
import AssetTabs from '@/components/studio/AssetTabs.vue';
import LibraryDialog from '@/components/studio/LibraryDialog.vue';
import { LIB_KIND } from '@/utils/labels';

let savedFilter = { q: '', kind: '', privacy_status: '', target_dir: '' };

export default {
  name: 'LibraryList',
  components: { LoadingContainer, AssetTabs, LibraryDialog },
  data() {
    return {
      loading: false, items: [], facets: { kinds: [], privacy: [], target_dirs: [], total: 0 },
      f: { ...savedFilter }, openId: null, LIB_KIND,
    };
  },
  created() {
    this.load();
  },
  methods: {
    async load() {
      savedFilter = { ...this.f };
      this.loading = true;
      try {
        const params = {};
        Object.entries(this.f).forEach(([k, v]) => {
          if (v) params[k] = v;
        });
        [this.items, this.facets] = await Promise.all([api.library(params), api.libraryFacets()]);
      } catch (e) {
        this.$message.error(e.message);
      } finally {
        this.loading = false;
      }
    },
    async upload(ev) {
      const files = Array.from(ev.target.files || []);
      try {
        for (const file of files) await api.uploadLibrary(file);
        this.$message.success(`已上传 ${files.length} 张`);
      } catch (e) {
        this.$message.error(e.message);
      }
      ev.target.value = '';
      this.load();
    },
  },
};
</script>
