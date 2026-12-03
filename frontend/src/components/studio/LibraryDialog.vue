<template>
  <modal-shell
    :open="!!item"
    :title="item ? item.title : ''"
    width="1180px"
    @close="$emit('close')"
  >
    <div
      v-if="item"
      class="lib-grid"
    >
      <div>
        <div
          ref="wrap"
          class="img-wrap"
          :class="{ drawing: tab === 'extract' }"
        >
          <img
            :src="item.image_url"
            class="lib-img"
            draggable="false"
          >
          <div
            v-if="tab === 'extract'"
            ref="layer"
            class="layer"
            @mousedown.prevent="startDraw"
          >
            <div
              v-if="box"
              class="box"
              :style="boxStyle(box)"
            >
              <span>提取区域</span>
            </div>
          </div>
        </div>
        <p class="muted mt-2">
          <template v-if="tab === 'extract'">
            在图上拖框圈出要提取的医生 / 护士 / 器械（框大一点没关系，被截断的身体由模型补全）。提取空场景可不框。
          </template>
          <template v-else>
            {{ item.width }}×{{ item.height }} · {{ item.source_path }}
          </template>
        </p>
      </div>

      <div class="flex flex-col gap-3">
        <div class="tab-switch self-start">
          <button
            :class="{ active: tab === 'extract' }"
            @click="tab = 'extract'"
          >
            提取为素材
          </button>
          <button
            :class="{ active: tab === 'info' }"
            @click="tab = 'info'"
          >
            素材信息
          </button>
        </div>

        <!-- 提取为素材 -->
        <template v-if="tab === 'extract'">
          <p class="form-hint">
            把这张已生成画面里的人物或器械交给生图模型「单独提取出来」，补全被遮挡、截断的部分，生成一张完整的素材立绘，作为该资产的候选图；满意后在资产页定稿。
          </p>
          <div class="tab-switch self-start">
            <button
              :class="{ active: !creating }"
              @click="creating = false"
            >
              提取到已有资产
            </button>
            <button
              :class="{ active: creating }"
              @click="creating = true"
            >
              新建资产
            </button>
          </div>
          <label
            v-if="!creating"
            class="field"
          >
            <span>目标资产（人物可直接选姿态差分，如「张伟 · 俯身操作」）</span>
            <select
              v-model="target"
              class="select select-bordered select-sm"
            >
              <optgroup
                v-for="g in assetGroups"
                :key="g.label"
                :label="g.label"
              >
                <option
                  v-for="a in g.list"
                  :key="a.id"
                  :value="a.id"
                >
                  {{ a.parent ? '　' : '' }}{{ a.name }}{{ a.status === 'locked' ? '（已定稿）' : '' }}
                </option>
              </optgroup>
            </select>
          </label>
          <div
            v-else
            class="form-grid"
          >
            <label class="field">
              <span>名称</span>
              <input
                v-model="newAsset.name"
                class="input input-bordered input-sm"
                placeholder="如：巡回护士（短发）"
              >
            </label>
            <label class="field">
              <span>code（英文）</span>
              <input
                v-model="newAsset.code"
                class="input input-bordered input-sm"
                placeholder="如：actor_nurse_02"
              >
            </label>
            <label class="field">
              <span>类型</span>
              <select
                v-model="newAsset.asset_type"
                class="select select-bordered select-sm"
              >
                <option value="character">人物立绘</option>
                <option value="item">道具 / 器械</option>
                <option value="scene">场景（去掉人物）</option>
              </select>
            </label>
            <label class="field">
              <span>分类</span>
              <input
                v-model="newAsset.category"
                class="input input-bordered input-sm"
                placeholder="anesthesiologist / nurse / airway …"
              >
            </label>
          </div>
          <label class="field">
            <span>要提取的对象（写清楚是谁，便于模型定位）</span>
            <input
              v-model="note"
              class="input input-bordered input-sm"
              placeholder="如：画面左侧戴蓝色手术帽、站在麻醉机旁的麻醉医生"
            >
          </label>
          <div class="row">
            <label class="muted">张数</label>
            <input
              v-model.number="n"
              type="number"
              min="1"
              max="4"
              class="input input-bordered input-sm w-20"
            >
            <select
              v-model="provider"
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
              class="btn btn-ghost btn-sm"
              :disabled="creating"
              @click="previewPrompt"
            >
              预览提示词
            </button>
            <button
              class="btn btn-primary btn-sm"
              :disabled="busy || !!batch"
              @click="extract"
            >
              提取生成
            </button>
          </div>
          <div
            v-if="promptText"
            class="pre"
            v-text="promptText"
          />
          <batch-progress
            :batch="batch"
            @done="onDone"
          />
          <div
            v-if="doneAssetId"
            class="row"
          >
            <span class="muted">候选图已生成。</span>
            <router-link
              class="btn btn-sm"
              :to="`/assets/${doneAssetId}`"
              @click.native="$emit('close')"
            >
              去资产页查看并定稿
            </router-link>
          </div>
          <p
            v-if="item.privacy_status !== 'clean' && item.privacy_status !== 'deidentified'"
            class="muted text-error"
          >
            这张素材隐私状态为「待审核」，外部生图模型会拒绝使用。
          </p>
        </template>

        <!-- 素材信息 -->
        <template v-else>
          <label class="field">
            <span>标题</span>
            <input
              v-model="form.title"
              class="input input-bordered input-sm"
            >
          </label>
          <div class="form-grid">
            <label
              v-for="[key, label, list] in selects"
              :key="key"
              class="field"
            >
              <span>{{ label }}</span>
              <select
                v-model="form[key]"
                class="select select-bordered select-sm"
              >
                <option
                  v-for="[k, v] in list"
                  :key="k"
                  :value="k"
                >{{ v }}</option>
              </select>
            </label>
          </div>
          <label class="field">
            <span>标签（逗号分隔）</span>
            <input
              v-model="form.tags"
              class="input input-bordered input-sm"
            >
          </label>
          <label class="field">
            <span>备注</span>
            <textarea
              v-model="form.notes"
              class="textarea textarea-bordered textarea-sm"
              rows="3"
            />
          </label>
          <div class="row">
            <button
              class="btn btn-primary btn-sm"
              @click="save"
            >
              保存
            </button>
            <button
              class="btn btn-ghost btn-sm text-error"
              @click="remove"
            >
              删除
            </button>
          </div>
          <div class="divider my-1">
            整张图直接设为资产定稿锚点
          </div>
          <div class="row">
            <select
              v-model="target"
              class="select select-bordered select-sm grow"
            >
              <optgroup
                v-for="g in assetGroups"
                :key="g.label"
                :label="g.label"
              >
                <option
                  v-for="a in g.list"
                  :key="a.id"
                  :value="a.id"
                >
                  {{ a.parent ? '　' : '' }}{{ a.name }}
                </option>
              </optgroup>
            </select>
            <button
              class="btn btn-sm"
              :disabled="!target"
              @click="toAsset(target)"
            >
              设为锚点
            </button>
          </div>
          <p class="muted">
            适合空场景图（如空手术室）；人物请用「提取为素材」。
          </p>
        </template>
      </div>
    </div>
  </modal-shell>
</template>

<script>
import { mapGetters, mapState } from 'vuex';
import api from '@/api/studio';
import { TYPE_LABEL } from '@/utils/labels';
import ModalShell from './ModalShell.vue';
import BatchProgress from './BatchProgress.vue';

export default {
  name: 'LibraryDialog',
  components: { ModalShell, BatchProgress },
  props: {
    itemId: { type: [Number, String], default: null },
    // 指定目标资产时（从资产页进入），默认提取到该资产
    pickForAsset: { type: [Number, String], default: null },
  },
  data() {
    return {
      item: null, facets: null, form: {}, assets: [], target: null, tab: 'extract',
      box: null, start: null, note: '', n: 1, provider: '', creating: false,
      newAsset: { name: '', code: '', asset_type: 'character', category: '' },
      promptText: '', batch: null, busy: false, doneAssetId: null,
    };
  },
  computed: {
    ...mapState('studio', ['providers']),
    ...mapGetters('studio', ['defaultProvider']),
    selects() {
      const f = this.facets || {};
      return [
        ['kind', '类别', f.kinds || []],
        ['source', '来源', f.sources || []],
        ['usage', '用途', f.usages || []],
        ['privacy_status', '隐私', f.privacy || []],
      ];
    },
    assetGroups() {
      // 主资产后紧跟它的差分
      const byParent = {};
      this.assets.filter((a) => a.parent).forEach((a) => {
        (byParent[a.parent] = byParent[a.parent] || []).push(a);
      });
      const groups = { character: [], item: [], scene: [] };
      this.assets.filter((a) => !a.parent).forEach((a) => {
        const g = groups[a.asset_type] || (groups[a.asset_type] = []);
        g.push(a, ...(byParent[a.id] || []));
      });
      return Object.entries(groups).filter(([, l]) => l.length).map(([t, list]) => ({ label: TYPE_LABEL[t] || t, list }));
    },
  },
  watch: {
    itemId: {
      immediate: true,
      async handler(id) {
        this.item = null;
        this.box = null;
        this.batch = null;
        this.promptText = '';
        this.doneAssetId = null;
        if (!id) return;
        try {
          await this.$store.dispatch('studio/loadCommon');
          this.provider = this.provider || this.defaultProvider;
          const [item, facets] = await Promise.all([api.libraryItem(id), api.libraryFacets()]);
          this.facets = facets;
          this.form = {
            title: item.title, kind: item.kind, source: item.source, usage: item.usage,
            privacy_status: item.privacy_status, notes: item.notes, tags: (item.tags || []).join(', '),
          };
          if (!this.assets.length) this.assets = await api.assets({ base_only: 0 });
          if (this.pickForAsset) this.target = Number(this.pickForAsset);
          else if (!this.target && this.assets.length) this.target = (this.assets.find((a) => a.asset_type === 'character') || this.assets[0]).id;
          this.tab = item.kind === 'overlay' ? 'info' : 'extract';
          this.item = item;
        } catch (e) {
          this.$message.error(e.message);
          this.$emit('close');
        }
      },
    },
    target() {
      this.promptText = '';
    },
  },
  mounted() {
    this.onMove = (e) => {
      if (!this.start) return;
      this.box = this.rect(this.start, this.pos(e));
    };
    this.onUp = (e) => {
      if (!this.start) return;
      const b = this.rect(this.start, this.pos(e));
      this.start = null;
      this.box = b.w > 0.02 && b.h > 0.02 ? b : null;
      this.promptText = '';
    };
    window.addEventListener('mousemove', this.onMove);
    window.addEventListener('mouseup', this.onUp);
  },
  beforeDestroy() {
    window.removeEventListener('mousemove', this.onMove);
    window.removeEventListener('mouseup', this.onUp);
  },
  methods: {
    pos(e) {
      const r = this.$refs.layer.getBoundingClientRect();
      const clamp = (v) => Math.min(1, Math.max(0, v));
      return { x: clamp((e.clientX - r.left) / r.width), y: clamp((e.clientY - r.top) / r.height) };
    },
    rect(a, b) {
      return { x: Math.min(a.x, b.x), y: Math.min(a.y, b.y), w: Math.abs(a.x - b.x), h: Math.abs(a.y - b.y) };
    },
    startDraw(e) {
      this.start = this.pos(e);
      this.box = null;
    },
    boxStyle(a) {
      return { left: `${a.x * 100}%`, top: `${a.y * 100}%`, width: `${a.w * 100}%`, height: `${a.h * 100}%` };
    },
    targetAsset() {
      return this.assets.find((a) => a.id === this.target);
    },
    async previewPrompt() {
      try {
        const r = await api.extractPreview(this.target, { library_image_id: this.item.id, box: this.box, note: this.note });
        this.promptText = r.prompt;
      } catch (e) {
        this.$message.error(e.message);
      }
    },
    async extract() {
      this.busy = true;
      try {
        let assetId = this.target;
        if (this.creating) {
          const na = this.newAsset;
          if (!na.name.trim() || !na.code.trim()) {
            this.$message.warning('请填写新资产的名称和 code');
            return;
          }
          const a = await api.createAsset({
            name: na.name.trim(), code: na.code.trim(), asset_type: na.asset_type, category: na.category.trim(),
            scope: 'global', transparent: na.asset_type !== 'scene', tags: ['从画面提取'],
          });
          this.assets.push(a);
          assetId = a.id;
          this.target = a.id;
          this.creating = false;
        }
        const ta = this.assets.find((a) => a.id === assetId);
        if (ta && ta.asset_type !== 'scene' && !this.box) {
          this.$message.warning('请先在图上框出要提取的人物或器械');
          return;
        }
        this.batch = await api.extractAsset(assetId, {
          library_image_id: this.item.id, box: this.box, note: this.note, n: this.n, provider: this.provider,
        });
        this.doneAssetId = null;
        this.pendingAssetId = assetId;
      } catch (e) {
        this.$message.error(e.message);
      } finally {
        this.busy = false;
      }
    },
    onDone() {
      this.batch = null;
      this.doneAssetId = this.pendingAssetId;
      this.$emit('extracted', this.pendingAssetId);
    },
    async save() {
      try {
        await api.saveLibraryItem(this.item.id, {
          ...this.form,
          tags: this.form.tags.split(/[,，]/).map((s) => s.trim()).filter(Boolean),
        });
        this.$message.success('已保存');
        this.$emit('changed');
      } catch (e) {
        this.$message.error(e.message);
      }
    },
    async remove() {
      const ok = await this.$confirm('从素材库删除这张图片？已用它定稿的资产不受影响。', '删除素材', { tone: 'danger', confirmText: '删除' });
      if (!ok) return;
      try {
        await api.deleteLibraryItem(this.item.id);
        this.$message.success('已删除');
        this.$emit('changed');
        this.$emit('close');
      } catch (e) {
        this.$message.error(e.message);
      }
    },
    async toAsset(assetId) {
      try {
        await api.lockFromLibrary(assetId, this.item.id);
        this.$message.success('已设为定稿锚点');
        this.$emit('close');
        this.$emit('locked', assetId);
      } catch (e) {
        this.$message.error(e.message);
      }
    },
  },
};
</script>

<style scoped>
.lib-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.6fr) minmax(320px, 1fr);
  gap: 1.25rem;
}
.img-wrap {
  position: relative;
  border-radius: 12px;
  overflow: hidden;
  user-select: none;
}
.lib-img {
  width: 100%;
  display: block;
}
.layer {
  position: absolute;
  inset: 0;
  cursor: crosshair;
}
.box {
  position: absolute;
  border: 3px solid #ef4444;
  background: rgba(239, 68, 68, 0.08);
}
.box span {
  position: absolute;
  top: -1.4rem;
  left: -3px;
  font-size: 0.72rem;
  background: #ef4444;
  color: #fff;
  padding: 0 0.35rem;
  border-radius: 4px;
  white-space: nowrap;
}
.form-hint {
  color: #64748b;
  font-size: 0.85rem;
  line-height: 1.6;
}
@media (max-width: 900px) {
  .lib-grid {
    grid-template-columns: 1fr;
  }
}
</style>
