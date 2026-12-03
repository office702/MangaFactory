<template>
  <div class="page-shell">
    <div class="page-header">
      <div class="page-header-main">
        <h1 class="page-title">
          病例卡
        </h1>
        <p class="page-subtitle">
          病例卡（JSON）是正式输入：患者、选角、器械包、每个画面的出场人物与器械。格式见 docs/病例卡格式.md
        </p>
      </div>
      <button
        class="primary-action"
        @click="importOpen = true"
      >
        <span>导入病例卡</span>
      </button>
    </div>

    <loading-container :loading="loading">
      <div
        v-if="!loading && !cases.length"
        class="empty-state"
      >
        <div class="empty-hero">
          暂无病例卡
        </div>
        <p class="empty-hint">
          示例：cases/lmx-liver/case-card.json（由 healthcaregame 现有范例反推）
        </p>
        <button
          class="secondary-action"
          @click="importOpen = true"
        >
          导入病例卡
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
          @click="view(c)"
        >
          <div class="card-top">
            <div>
              <h2 class="card-title">
                {{ c.code }}
              </h2>
              <p class="card-desc">
                {{ c.surgery || c.title }}
              </p>
            </div>
            <span
              class="status-pill"
              :class="c.has_card ? 'status-pill--ok' : 'status-pill--warn'"
            >{{ c.has_card ? '有病例卡' : '仅游戏导入' }}</span>
          </div>
          <div class="card-meta">
            <div class="meta-item">
              <span class="meta-label">画面</span>
              <span class="meta-value">{{ c.shot_count }}</span>
            </div>
            <div class="meta-item">
              <span class="meta-label">选角</span>
              <span class="meta-value">{{ Object.keys(c.casting || {}).length }} 个角色</span>
            </div>
          </div>
          <div class="card-footer">
            <span class="meta-time">器械包 {{ (c.kit || []).length }} 件</span>
            <div class="project-card-actions">
              <button
                v-if="c.has_card"
                class="project-card-action"
                @click.stop="download(c)"
              >
                下载 JSON
              </button>
              <button
                class="project-card-action"
                @click.stop="$router.push({ name: 'CaseDetail', params: { id: c.id } })"
              >
                打开病例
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

    <modal-shell
      :open="!!current"
      :title="current ? `病例卡 · ${current.code}` : ''"
      width="960px"
      @close="current = null"
    >
      <template v-if="current">
        <p
          v-if="!cardText"
          class="muted"
        >
          该病例由游戏 case.js 导入，没有病例卡。
        </p>
        <textarea
          v-else
          class="textarea textarea-bordered code-editor"
          style="min-height: 65vh"
          readonly
          :value="cardText"
        />
      </template>
    </modal-shell>
  </div>
</template>

<script>
import { mapState } from 'vuex';
import api from '@/api/studio';
import LoadingContainer from '@/components/common/LoadingContainer.vue';
import ImportDialog from '@/components/studio/ImportDialog.vue';
import ModalShell from '@/components/studio/ModalShell.vue';

export default {
  name: 'CardList',
  components: { LoadingContainer, ImportDialog, ModalShell },
  data() {
    return { loading: false, importOpen: false, current: null, cardText: '' };
  },
  computed: {
    ...mapState('studio', ['cases']),
  },
  async created() {
    this.loading = true;
    try {
      await this.$store.dispatch('studio/loadCommon', true);
    } finally {
      this.loading = false;
    }
  },
  methods: {
    async view(c) {
      this.current = c;
      this.cardText = '';
      if (!c.has_card) return;
      try {
        this.cardText = JSON.stringify(await api.caseCard(c.id), null, 2);
      } catch (e) {
        this.$message.error(e.message);
      }
    },
    async download(c) {
      try {
        const card = await api.caseCard(c.id);
        const blob = new Blob([JSON.stringify(card, null, 2)], { type: 'application/json' });
        const a = document.createElement('a');
        a.href = URL.createObjectURL(blob);
        a.download = `${c.code}-case-card.json`;
        a.click();
        URL.revokeObjectURL(a.href);
      } catch (e) {
        this.$message.error(e.message);
      }
    },
    onImported(c) {
      this.importOpen = false;
      if (c) this.$router.push({ name: 'CaseDetail', params: { id: c.id } });
    },
  },
};
</script>
