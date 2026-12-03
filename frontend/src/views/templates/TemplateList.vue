<template>
  <div class="page-shell">
    <div class="page-header">
      <div class="page-header-main">
        <h1 class="page-title">
          风格与模板
        </h1>
        <p class="page-subtitle">
          阶段风格预设（术前 / 术中 / 术后）与题目类型（手术类型）的步骤模板
        </p>
      </div>
      <div class="tab-switch">
        <button
          :class="{ active: tab === 'styles' }"
          @click="tab = 'styles'"
        >
          阶段风格（{{ presets.length }}）
        </button>
        <button
          :class="{ active: tab === 'topics' }"
          @click="tab = 'topics'"
        >
          题目类型模板（{{ topicTypes.length }}）
        </button>
      </div>
    </div>

    <loading-container :loading="loading">
      <div
        v-if="tab === 'styles'"
        class="card-grid"
      >
        <article
          v-for="p in presets"
          :key="p.id"
          class="data-card"
          role="button"
          tabindex="0"
          @click="editPreset(p)"
        >
          <div class="card-top">
            <div>
              <h2 class="card-title">
                {{ p.name }}
              </h2>
              <p class="card-desc clamp">
                {{ p.prompt_zh }}
              </p>
            </div>
            <span class="pill">{{ p.code }}</span>
          </div>
          <div class="card-meta">
            <div class="meta-item">
              <span class="meta-label">禁止项</span>
              <span class="meta-value">{{ (p.negative_rules || []).length }} 条</span>
            </div>
          </div>
        </article>
      </div>

      <div
        v-else
        class="card-grid"
      >
        <article
          v-for="t in topicTypes"
          :key="t.id"
          class="data-card"
          role="button"
          tabindex="0"
          @click="editTopic(t)"
        >
          <div class="card-top">
            <div>
              <h2 class="card-title">
                {{ t.name }}
              </h2>
              <p class="card-desc">
                {{ t.description || '暂无描述' }}
              </p>
            </div>
            <span class="pill">{{ t.code }}</span>
          </div>
          <div class="card-meta">
            <div class="meta-item">
              <span class="meta-label">场景步骤</span>
              <span class="meta-value">{{ Object.keys(t.step_template || {}).filter((k) => !k.startsWith('_')).length }}</span>
            </div>
            <div class="meta-item">
              <span class="meta-label">病例级资产</span>
              <span class="meta-value">{{ ((t.step_template || {})._case_assets || []).length }}</span>
            </div>
          </div>
        </article>
      </div>
    </loading-container>

    <modal-shell
      :open="!!preset"
      :title="preset ? `阶段风格 · ${preset.name}` : ''"
      width="760px"
      @close="preset = null"
    >
      <template v-if="preset">
        <label class="field">
          <span>中文提示词</span>
          <textarea
            v-model="preset.prompt_zh"
            class="textarea textarea-bordered"
            rows="6"
          />
        </label>
        <label class="field mt-3">
          <span>禁止项（每行一条）</span>
          <textarea
            v-model="preset.negText"
            class="textarea textarea-bordered"
            rows="6"
          />
        </label>
        <div class="modal-action">
          <button
            class="btn"
            @click="preset = null"
          >
            取消
          </button>
          <button
            class="btn btn-primary"
            @click="savePreset"
          >
            保存
          </button>
        </div>
      </template>
    </modal-shell>

    <modal-shell
      :open="!!topic"
      :title="topic ? `步骤模板 · ${topic.name}` : ''"
      width="960px"
      @close="topic = null"
    >
      <template v-if="topic">
        <p class="muted mb-2">
          按 scene_key（ward / preparation / entry / induction / surgery / bloodloss / shock / icu）给出默认场景、人物、道具和风格；
          _keywords 按关键词追加道具；_case_assets 在导入病例时创建病例级资产（患者及其状态）。保存后对画面「按模板重新规划」生效。
        </p>
        <textarea
          v-model="topic.text"
          class="textarea textarea-bordered code-editor"
          style="min-height: 60vh"
        />
        <div class="modal-action">
          <button
            class="btn"
            @click="topic = null"
          >
            取消
          </button>
          <button
            class="btn btn-primary"
            @click="saveTopic"
          >
            保存模板
          </button>
        </div>
      </template>
    </modal-shell>
  </div>
</template>

<script>
import api from '@/api/studio';
import LoadingContainer from '@/components/common/LoadingContainer.vue';
import ModalShell from '@/components/studio/ModalShell.vue';

export default {
  name: 'TemplateList',
  components: { LoadingContainer, ModalShell },
  data() {
    return { loading: false, tab: 'styles', presets: [], topicTypes: [], preset: null, topic: null };
  },
  created() {
    this.load();
  },
  methods: {
    async load() {
      this.loading = true;
      try {
        [this.presets, this.topicTypes] = await Promise.all([api.stylePresets(), api.topicTypes()]);
      } catch (e) {
        this.$message.error(e.message);
      } finally {
        this.loading = false;
      }
    },
    editPreset(p) {
      this.preset = { ...p, negText: (p.negative_rules || []).join('\n') };
    },
    editTopic(t) {
      this.topic = { ...t, text: JSON.stringify(t.step_template, null, 2) };
    },
    async savePreset() {
      const p = this.preset;
      try {
        await api.saveStylePreset(p.id, {
          prompt_zh: p.prompt_zh,
          negative_rules: p.negText.split('\n').map((s) => s.trim()).filter(Boolean),
        });
        this.$message.success('已保存');
        this.preset = null;
        this.load();
      } catch (e) {
        this.$message.error(e.message);
      }
    },
    async saveTopic() {
      let tpl;
      try {
        tpl = JSON.parse(this.topic.text);
      } catch (e) {
        this.$message.error(`JSON 格式错误：${e.message}`);
        return;
      }
      try {
        await api.saveTopicType(this.topic.id, { step_template: tpl });
        this.$message.success('模板已保存（对画面点「按模板重新规划」生效）');
        this.topic = null;
        this.load();
      } catch (e) {
        this.$message.error(e.message);
      }
    },
  },
};
</script>

<style scoped>
.clamp {
  display: -webkit-box;
  -webkit-line-clamp: 4;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
.data-card .card-meta {
  grid-template-columns: repeat(2, minmax(0, 1fr));
}
</style>
