<template>
  <div class="page-shell">
    <div class="page-header">
      <div class="page-header-main">
        <button
          class="back-link"
          @click="$router.push('/assets')"
        >
          ← 返回资产管理
        </button>
        <h1 class="page-title">
          {{ isNew ? '新建资产' : (a ? a.name : '资产详情') }}
        </h1>
        <p
          v-if="a"
          class="page-subtitle"
        >
          {{ a.code }}{{ a.variant_label ? '@' + a.variant_label : '' }} · {{ a.type_label }} ·
          {{ a.scope_label }}{{ a.topic_type_name ? '：' + a.topic_type_name : '' }}{{ a.case_code ? '：' + a.case_code : '' }}
        </p>
      </div>
      <div
        v-if="a"
        class="header-actions"
      >
        <span
          class="status-pill"
          :class="'status-pill--' + (ASSET_TONE[a.status] || '')"
        >{{ a.status_label }}{{ a.version ? ' v' + a.version : '' }}</span>
      </div>
    </div>

    <loading-container :loading="loading">
      <div
        v-if="a || isNew"
        class="two-col"
      >
        <div>
          <div
            v-if="a"
            class="section-card"
          >
            <div class="section-head">
              <h3 class="section-title">
                定稿锚点
              </h3>
              <div class="row">
                <button
                  class="btn btn-sm"
                  @click="pickOpen = true"
                >
                  从画面提取 / 选为锚点
                </button>
                <label class="btn btn-sm">
                  上传人工精修图
                  <input
                    type="file"
                    accept="image/*"
                    hidden
                    @change="uploadAnchor"
                  >
                </label>
              </div>
            </div>
            <div
              v-if="a.parent"
              class="muted"
            >
              差分自 <router-link
                class="link link-primary"
                :to="`/assets/${a.parent}`"
              >
                {{ a.parent_name }}
              </router-link>
              {{ a.parent_status !== 'locked' ? '（主资产尚未定稿，需先定稿主资产）' : '' }}
            </div>
            <div class="anchor-box">
              <img
                v-if="a.anchor_url"
                :src="a.anchor_transparent_url || a.anchor_url"
              >
              <div
                v-else
                class="thumb-empty"
              >
                尚无定稿锚点图
              </div>
            </div>
            <p class="muted">
              定稿锚点后，用到此资产的画面生成都会带上它作为参考图；重新定稿会把已定稿的相关画面标为「待更新」。
            </p>
          </div>

          <div
            v-if="a && !a.parent"
            class="section-card"
          >
            <div class="section-head">
              <h3 class="section-title">
                差分（状态 / 姿态 / 表情）
              </h3>
              <button
                class="btn btn-sm"
                @click="newVariant"
              >
                新建差分
              </button>
            </div>
            <div
              v-if="variants.length"
              class="thumb-grid is-tall"
            >
              <div
                v-for="v in variants"
                :key="v.id"
                class="thumb-card"
                :class="{ 'is-locked': v.status === 'locked' }"
                @click="$router.push(`/assets/${v.id}`)"
              >
                <img
                  v-if="v.anchor_url"
                  :src="v.anchor_transparent_url || v.anchor_url"
                  loading="lazy"
                >
                <div
                  v-else
                  class="thumb-empty"
                  style="aspect-ratio: 3 / 4"
                >
                  尚无锚点
                </div>
                <div class="thumb-cap">
                  <span class="t">@{{ v.variant_label }}</span>
                  <span
                    class="mf-chip"
                    :class="'mf-chip--' + (ASSET_TONE[v.status] || '')"
                  >{{ v.status_label }}</span>
                </div>
              </div>
            </div>
            <p
              v-else
              class="muted"
            >
              暂无差分
            </p>
          </div>

          <div
            v-if="a"
            class="section-card"
          >
            <div class="section-head">
              <h3 class="section-title">
                生成候选
              </h3>
              <div class="row">
                <input
                  v-model.number="gen.n"
                  type="number"
                  min="1"
                  max="8"
                  class="input input-bordered input-sm w-20"
                >
                <select
                  v-model="gen.provider"
                  class="select select-bordered select-sm"
                >
                  <option
                    v-for="p in providers"
                    :key="p.name"
                    :value="p.name"
                  >
                    {{ p.label }}
                  </option>
                </select>
                <button
                  class="btn btn-primary btn-sm"
                  :disabled="!!batch"
                  @click="generate"
                >
                  生成
                </button>
              </div>
            </div>
            <details>
              <summary class="muted">
                提示词预览
              </summary>
              <div
            class="pre mt-2"
            v-text="prompt.prompt || prompt.note || ''"
          />
            </details>
            <textarea
              v-model="gen.prompt"
              class="textarea textarea-bordered textarea-sm"
              rows="2"
              placeholder="自定义提示词（留空用自动组装）"
            />
            <batch-progress
              :batch="batch"
              @done="onDone"
            />
            <div
              v-if="cands.length"
              class="thumb-grid is-tall"
            >
              <div
                v-for="c in cands"
                :key="c.id"
                class="thumb-card"
                :class="{ 'is-locked': c.locked }"
                @click="c.status === 'ok' && (reviewId = c.id)"
              >
                <img
                  v-if="c.status === 'ok'"
                  :src="c.thumbnail_url"
                  loading="lazy"
                >
                <div
                  v-else
                  class="thumb-empty"
                  style="aspect-ratio: 3 / 4"
                >
                  {{ c.status === 'failed' ? '失败：' + c.error : '生成中…' }}
                </div>
                <div class="thumb-cap">
                  <span class="muted">#{{ c.id }}</span>
                  <button
                    v-if="c.status === 'ok' && !c.locked"
                    class="btn btn-xs"
                    @click.stop="lock(c)"
                  >
                    定稿
                  </button>
                  <span
                    v-else-if="c.locked"
                    class="mf-chip mf-chip--ok"
                  >当前锚点</span>
                </div>
              </div>
            </div>
            <p
              v-else
              class="muted"
            >
              暂无候选
            </p>
          </div>
        </div>

        <div class="section-card form-card">
          <h3 class="section-title">
            {{ isNew ? '基本信息' : '资产设定' }}
          </h3>
          <div class="form-grid">
            <label class="field">
              <span>名称</span>
              <input
                v-model="form.name"
                class="input input-bordered input-sm"
              >
            </label>
            <label class="field">
              <span>code（语义标识）</span>
              <input
                v-model="form.code"
                class="input input-bordered input-sm"
                :disabled="!isNew"
              >
            </label>
            <label class="field">
              <span>类型</span>
              <select
                v-model="form.asset_type"
                class="select select-bordered select-sm"
                :disabled="!isNew"
              >
                <option
                  v-for="(v, k) in TYPE_LABEL"
                  :key="k"
                  :value="k"
                >{{ v }}</option>
              </select>
            </label>
            <label class="field">
              <span>分类</span>
              <input
                v-model="form.category"
                class="input input-bordered input-sm"
                placeholder="anesthesiologist / airway / or …"
              >
            </label>
            <label class="field">
              <span>层级</span>
              <select
                v-model="form.scope"
                class="select select-bordered select-sm"
                :disabled="!!(a && a.parent)"
              >
                <option
                  v-for="(v, k) in SCOPE_LABEL"
                  :key="k"
                  :value="k"
                >{{ v }}</option>
              </select>
            </label>
            <label
              v-if="form.scope === 'topic_type'"
              class="field"
            >
              <span>题目类型</span>
              <select
                v-model="form.topic_type"
                class="select select-bordered select-sm"
              >
                <option
                  v-for="t in topicTypes"
                  :key="t.id"
                  :value="t.id"
                >{{ t.name }}</option>
              </select>
            </label>
            <label
              v-if="form.scope === 'case'"
              class="field"
            >
              <span>病例</span>
              <select
                v-model="form.case"
                class="select select-bordered select-sm"
              >
                <option
                  v-for="c in cases"
                  :key="c.id"
                  :value="c.id"
                >{{ c.code }}</option>
              </select>
            </label>
            <label class="field">
              <span>透明底（抠图）</span>
              <select
                v-model="form.transparent"
                class="select select-bordered select-sm"
              >
                <option :value="true">是</option>
                <option :value="false">否</option>
              </select>
            </label>
          </div>
          <label
            v-if="a && a.parent"
            class="field"
          >
            <span>差分修改说明（相对主资产改什么）</span>
            <textarea
              v-model="form.variant_instruction"
              class="textarea textarea-bordered textarea-sm"
              rows="3"
            />
          </label>
          <label
            v-else
            class="field"
          >
            <span>锁定外貌 / 材质描述</span>
            <textarea
              v-model="form.locked_appearance"
              class="textarea textarea-bordered textarea-sm"
              rows="4"
            />
          </label>
          <label class="field">
            <span>临床正确要点（每行一条；写入提示词和核对清单）</span>
            <textarea
              v-model="form.correctness_notes"
              class="textarea textarea-bordered textarea-sm"
              rows="4"
            />
          </label>
          <label class="field">
            <span>标签（逗号分隔）</span>
            <input
              v-model="form.tags"
              class="input input-bordered input-sm"
            >
          </label>
          <div class="row">
            <button
              class="btn btn-primary btn-sm"
              @click="save"
            >
              {{ isNew ? '创建' : '保存' }}
            </button>
            <button
              v-if="a"
              class="btn btn-ghost btn-sm text-error"
              @click="remove"
            >
              删除
            </button>
          </div>
        </div>
      </div>
    </loading-container>

    <review-dialog
      :candidate-id="reviewId"
      @close="reviewId = null"
      @changed="load"
    />

    <modal-shell
      :open="pickOpen"
      title="选择一张画面：框出人物或器械提取为本资产，或整张设为锚点"
      width="1100px"
      @close="pickOpen = false"
    >
      <input
        v-model="pickQ"
        class="input input-bordered input-sm mb-3 w-64"
        placeholder="搜索标题"
        @keyup.enter="loadPick"
      >
      <div class="thumb-grid">
        <div
          v-for="l in pickItems"
          :key="l.id"
          class="thumb-card"
          @click="libId = l.id"
        >
          <img
            :src="l.thumbnail_url"
            loading="lazy"
          >
          <div class="thumb-cap">
            <span class="t">{{ l.title }}</span>
          </div>
        </div>
      </div>
    </modal-shell>

    <library-dialog
      :item-id="libId"
      :pick-for-asset="a ? a.id : null"
      @close="libId = null"
      @locked="pickOpen = false; load()"
      @extracted="pickOpen = false; load()"
    />

    <modal-shell
      :open="!!variantForm"
      title="新建差分"
      width="560px"
      @close="variantForm = null"
    >
      <template v-if="variantForm">
        <label class="field">
          <span>差分标签（英文 / 拼音，如 or_intubated、smile）</span>
          <input
            v-model="variantForm.label"
            class="input input-bordered input-sm"
          >
        </label>
        <label class="field mt-3">
          <span>相对主资产要改什么</span>
          <textarea
            v-model="variantForm.instruction"
            class="textarea textarea-bordered textarea-sm"
            rows="3"
            placeholder="例如：全麻已插管，自然闭眼"
          />
        </label>
        <div class="modal-action">
          <button
            class="btn btn-primary"
            @click="createVariant"
          >
            创建
          </button>
        </div>
      </template>
    </modal-shell>
  </div>
</template>

<script>
import { mapGetters, mapState } from 'vuex';
import api from '@/api/studio';
import LoadingContainer from '@/components/common/LoadingContainer.vue';
import ModalShell from '@/components/studio/ModalShell.vue';
import ReviewDialog from '@/components/studio/ReviewDialog.vue';
import LibraryDialog from '@/components/studio/LibraryDialog.vue';
import BatchProgress from '@/components/studio/BatchProgress.vue';
import { ASSET_TONE, SCOPE_LABEL, TYPE_LABEL } from '@/utils/labels';

const emptyForm = (code = '') => ({
  name: '', code, asset_type: 'item', category: '', scope: 'global', topic_type: null, case: null,
  transparent: true, locked_appearance: '', variant_instruction: '', correctness_notes: '', tags: '',
});

export default {
  name: 'AssetDetail',
  components: { LoadingContainer, ModalShell, ReviewDialog, LibraryDialog, BatchProgress },
  data() {
    return {
      loading: false, a: null, cands: [], variants: [], prompt: {}, form: emptyForm(),
      gen: { n: 2, provider: '', prompt: '' }, batch: null, reviewId: null,
      pickOpen: false, pickItems: [], pickQ: '', libId: null, variantForm: null,
      ASSET_TONE, SCOPE_LABEL, TYPE_LABEL,
    };
  },
  computed: {
    ...mapState('studio', ['providers', 'topicTypes', 'cases']),
    ...mapGetters('studio', ['defaultProvider']),
    isNew() {
      return this.$route.name === 'AssetCreate';
    },
  },
  watch: {
    '$route.params.id'() {
      this.load();
    },
    pickOpen(v) {
      if (v && !this.pickItems.length) this.loadPick();
    },
  },
  created() {
    this.load();
  },
  methods: {
    async load() {
      this.loading = true;
      try {
        await this.$store.dispatch('studio/loadCommon');
        this.gen.provider = this.gen.provider || this.defaultProvider;
        if (this.isNew) {
          this.a = null;
          this.form = emptyForm(this.$route.query.code || '');
          return;
        }
        const id = this.$route.params.id;
        const [a, cands, prompt, variants] = await Promise.all([
          api.asset(id), api.assetCandidates(id), api.assetPrompt(id), api.assets({ parent: id }),
        ]);
        this.a = a;
        this.cands = cands;
        this.prompt = prompt;
        this.variants = variants;
        this.form = {
          name: a.name, code: a.code, asset_type: a.asset_type, category: a.category, scope: a.scope,
          topic_type: a.topic_type, case: a.case, transparent: a.transparent,
          locked_appearance: a.locked_appearance, variant_instruction: a.variant_instruction,
          correctness_notes: a.correctness_notes, tags: (a.tags || []).join(', '),
        };
      } catch (e) {
        this.$message.error(e.message);
      } finally {
        this.loading = false;
      }
    },
    body() {
      const f = this.form;
      const b = {
        name: f.name, category: f.category, correctness_notes: f.correctness_notes, transparent: f.transparent,
        tags: f.tags.split(/[,，]/).map((s) => s.trim()).filter(Boolean),
      };
      if (this.isNew) {
        b.code = f.code;
        b.asset_type = f.asset_type;
      }
      if (this.a && this.a.parent) {
        b.variant_instruction = f.variant_instruction;
      } else {
        b.scope = f.scope;
        b.topic_type = f.scope === 'topic_type' ? f.topic_type : null;
        b.case = f.scope === 'case' ? f.case : null;
        b.locked_appearance = f.locked_appearance;
      }
      return b;
    },
    async save() {
      try {
        if (this.isNew) {
          const a = await api.createAsset(this.body());
          this.$message.success('已创建');
          this.$router.replace(`/assets/${a.id}`);
        } else {
          await api.saveAsset(this.a.id, this.body());
          this.$message.success('已保存');
          this.load();
        }
      } catch (e) {
        this.$message.error(e.message);
      }
    },
    async remove() {
      const ok = await this.$confirm('删除该资产及其全部候选图和差分？此操作不可撤销。', '删除资产', { tone: 'danger', confirmText: '删除' });
      if (!ok) return;
      try {
        await api.deleteAsset(this.a.id);
        this.$message.success('已删除');
        this.$router.push('/assets');
      } catch (e) {
        this.$message.error(e.message);
      }
    },
    async generate() {
      try {
        this.batch = await api.generateAsset(this.a.id, { n: this.gen.n, provider: this.gen.provider, prompt: this.gen.prompt });
      } catch (e) {
        this.$message.error(e.message);
      }
    },
    onDone() {
      this.batch = null;
      this.load();
    },
    async lock(c) {
      try {
        await api.lockCandidate(c.id, true);
        this.$message.success('已定稿');
        this.load();
      } catch (e) {
        this.$message.error(e.message);
      }
    },
    async uploadAnchor(ev) {
      const file = ev.target.files[0];
      if (!file) return;
      try {
        await api.uploadAnchor(this.a.id, file);
        this.$message.success('已上传并定稿');
        this.load();
      } catch (e) {
        this.$message.error(e.message);
      }
      ev.target.value = '';
    },
    async loadPick() {
      try {
        this.pickItems = await api.library(this.pickQ ? { q: this.pickQ } : {});
      } catch (e) {
        this.$message.error(e.message);
      }
    },
    newVariant() {
      this.variantForm = { label: '', instruction: '' };
    },
    async createVariant() {
      if (!this.variantForm.label.trim()) {
        this.$message.warning('请填写差分标签');
        return;
      }
      try {
        const v = await api.createVariant(this.a.id, { variant_label: this.variantForm.label.trim(), variant_instruction: this.variantForm.instruction });
        this.variantForm = null;
        this.$message.success('已创建差分');
        this.$router.push(`/assets/${v.id}`);
      } catch (e) {
        this.$message.error(e.message);
      }
    },
  },
};
</script>

<style scoped>
.anchor-box {
  border-radius: 14px;
  overflow: hidden;
  background: repeating-conic-gradient(#e2e8f0 0% 25%, #f8fafc 0% 50%) 50% / 16px 16px;
  display: flex;
  justify-content: center;
}
.anchor-box img {
  max-height: 420px;
  max-width: 100%;
  object-fit: contain;
}
.form-card {
  align-self: start;
  position: sticky;
  top: 0;
}
</style>
