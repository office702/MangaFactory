<template>
  <div class="page-shell">
    <div class="page-header">
      <div class="page-header-main">
        <h1 class="page-title">
          病例管理
        </h1>
        <p class="page-subtitle">
          {{ cases.length }} 个病例 · 病例下按节点组织画面，每个节点进入画布逐步出图
        </p>
      </div>
      <div class="header-actions">
        <button
          class="primary-action"
          @click="importOpen = true"
        >
          <span>导入病例</span>
        </button>
      </div>
    </div>

    <div
      v-if="overview"
      class="card-meta overview-strip"
    >
      <div class="meta-item">
        <span class="meta-label">素材库图片</span><span class="meta-value">{{ overview.library }}</span>
      </div>
      <div class="meta-item">
        <span class="meta-label">资产（已定稿 / 全部）</span><span class="meta-value">{{ overview.assets_locked }} / {{ overview.assets }}</span>
      </div>
      <div class="meta-item">
        <span class="meta-label">画面（已定稿 / 全部）</span><span class="meta-value">{{ overview.shots_locked }} / {{ overview.shots }}</span>
      </div>
      <div class="meta-item">
        <span class="meta-label">待更新画面</span><span class="meta-value">{{ overview.shots_stale }}</span>
      </div>
      <div class="meta-item">
        <span class="meta-label">生图模型</span><span class="meta-value">{{ overview.default_provider }}</span>
      </div>
    </div>

    <loading-container :loading="loading">
      <div
        v-if="!loading && cases.length === 0"
        class="empty-state"
      >
        <div class="empty-hero">
          暂无病例
        </div>
        <p class="empty-hint">
          导入病例卡（JSON）或从 healthcaregame 导入后，每个节点和每道考题都会生成一个画面
        </p>
        <button
          class="secondary-action"
          @click="importOpen = true"
        >
          导入病例
        </button>
      </div>

      <div
        v-else
        class="card-grid"
      >
        <article
          v-for="c in cases"
          :key="c.id"
          class="data-card"
          role="button"
          tabindex="0"
          @click="open(c.id)"
          @keyup.enter="open(c.id)"
        >
          <div class="card-top">
            <div>
              <h2 class="card-title">
                {{ c.surgery || c.title }}
              </h2>
              <p class="card-desc">
                {{ c.patient_summary || '暂无患者描述' }}
              </p>
            </div>
            <span class="pill">{{ c.code }}</span>
          </div>

          <div class="card-meta">
            <div class="meta-item">
              <span class="meta-label">画面数</span>
              <span class="meta-value">{{ c.shot_count || 0 }}</span>
            </div>
            <div class="meta-item">
              <span class="meta-label">已定稿</span>
              <span class="meta-value">{{ c.locked_count || 0 }}</span>
            </div>
            <div class="meta-item">
              <span class="meta-label">题目类型</span>
              <span class="meta-value">{{ c.topic_type_name || '未设置' }}</span>
            </div>
            <div class="meta-item">
              <span class="meta-label">来源</span>
              <span class="meta-value">{{ c.has_card ? '病例卡' : '游戏 case.js' }}</span>
            </div>
          </div>

          <div class="card-footer">
            <span class="meta-time">更新于 {{ formatDate(c.updated_at) }}</span>
            <div class="project-card-actions">
              <button
                class="project-card-action"
                @click.stop="exportCase(c)"
              >
                导出定稿
              </button>
              <button
                class="project-card-action project-card-action--danger"
                @click.stop="remove(c)"
              >
                删除
              </button>
            </div>
          </div>
        </article>
      </div>
    </loading-container>

    <import-dialog
      :open="importOpen"
      @close="importOpen = false"
      @imported="onImported"
    />
  </div>
</template>

<script>
import { mapState } from 'vuex';
import api from '@/api/studio';
import LoadingContainer from '@/components/common/LoadingContainer.vue';
import ImportDialog from '@/components/studio/ImportDialog.vue';
import { formatDate } from '@/utils/helpers';

export default {
  name: 'CaseList',
  components: { LoadingContainer, ImportDialog },
  data() {
    return { loading: false, importOpen: false, overview: null };
  },
  computed: {
    ...mapState('studio', ['cases']),
  },
  created() {
    this.load();
  },
  methods: {
    formatDate,
    async load() {
      this.loading = true;
      try {
        await this.$store.dispatch('studio/loadCommon', true);
        this.overview = await api.overview();
      } catch (e) {
        this.$message.error(`加载失败：${e.message}`);
      } finally {
        this.loading = false;
      }
    },
    open(id) {
      this.$router.push({ name: 'CaseDetail', params: { id } });
    },
    onImported(c) {
      this.importOpen = false;
      if (c) this.open(c.id);
    },
    async exportCase(c) {
      try {
        const r = await api.caseExport(c.id);
        await this.$alert(`目录：${r.case_dir}\n写入 ${r.written.length} 张，移除旧导出 ${r.removed.length} 张。`, '导出完成');
      } catch (e) {
        this.$message.error(e.message);
      }
    },
    async remove(c) {
      const ok = await this.$confirm(`确定删除病例「${c.code}」吗？其下全部画面、候选图和病例级资产都会删除，此操作不可恢复。`, '删除病例', { tone: 'danger', confirmText: '删除' });
      if (!ok) return;
      try {
        await api.deleteCase(c.id);
        this.$message.success('病例已删除');
        this.load();
      } catch (e) {
        this.$message.error(e.message);
      }
    },
  },
};
</script>

<style scoped>
.overview-strip {
  grid-template-columns: repeat(5, minmax(0, 1fr));
  margin-bottom: 1.75rem;
}
.data-card .card-meta {
  grid-template-columns: repeat(2, minmax(0, 1fr));
}
@media (max-width: 900px) {
  .overview-strip {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
