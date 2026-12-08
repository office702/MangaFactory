<template>
  <modal-shell
    :open="open"
    :title="isNew ? '新增画面' : `编辑画面 · ${shotLabel}`"
    width="980px"
    @close="$emit('close')"
  >
    <div
      v-if="open"
      class="editor"
    >
      <div class="tab-switch">
        <button
          :class="{ active: tab === 'basic' }"
          @click="tab = 'basic'"
        >
          基本信息
        </button>
        <button
          :class="{ active: tab === 'spec' }"
          :disabled="isNew"
          :title="isNew ? '先创建画面，再细调画面规格' : ''"
          @click="tab = 'spec'"
        >
          画面规格
        </button>
        <button
          :class="{ active: tab === 'json' }"
          :disabled="isNew"
          @click="openJson"
        >
          高级（JSON）
        </button>
      </div>

      <!-- ========== 基本信息 ========== -->
      <div
        v-if="tab === 'basic'"
        class="pane"
      >
        <template v-if="isNew">
          <div class="field">
            <span>新增什么</span>
            <div class="kind-row">
              <label
                v-for="k in KINDS"
                :key="k.value"
                class="kind-card"
                :class="{ active: form.kind === k.value }"
              >
                <input
                  v-model="form.kind"
                  type="radio"
                  :value="k.value"
                  hidden
                >
                <b>{{ k.label }}</b><span>{{ k.hint }}</span>
              </label>
            </div>
          </div>

          <div class="form-grid">
            <template v-if="form.kind === 'node'">
              <label class="field">
                <span>阶段</span>
                <select
                  v-model="form.phase"
                  class="select select-bordered select-sm"
                >
                  <option
                    v-for="p in ['术前', '术中', '术后']"
                    :key="p"
                    :value="p"
                  >{{ p }}</option>
                </select>
              </label>
              <label class="field">
                <span>节点名称</span>
                <input
                  v-model="form.node_name"
                  class="input input-bordered input-sm"
                  placeholder="如：气管拔管"
                >
              </label>
            </template>
            <template v-else>
              <label class="field">
                <span>放进哪个节点</span>
                <select
                  v-model.number="form.node_order"
                  class="select select-bordered select-sm"
                >
                  <option
                    v-for="n in nodes"
                    :key="n.order"
                    :value="n.order"
                  >{{ n.phase }} · {{ n.node_name }}</option>
                </select>
              </label>
              <label
                v-if="form.kind === 'question'"
                class="field"
              >
                <span>题号</span>
                <input
                  v-model.number="form.question_number"
                  type="number"
                  min="1"
                  class="input input-bordered input-sm"
                >
              </label>
            </template>
            <label class="field">
              <span>场景类型（决定默认的场景、机位、风格和人物）</span>
              <select
                v-model="form.scene_key"
                class="select select-bordered select-sm"
              >
                <option value="">
                  {{ form.kind === 'node' ? '（请选择）' : '（沿用所在节点）' }}
                </option>
                <option
                  v-for="(label, k) in meta.scene_keys || {}"
                  :key="k"
                  :value="k"
                >{{ label }}</option>
              </select>
            </label>
            <label
              v-if="form.kind !== 'node'"
              class="field"
            >
              <span>起点</span>
              <select
                v-model="form.copy_from"
                class="select select-bordered select-sm"
              >
                <option value="">按模板自动生成画面规格</option>
                <option
                  v-for="s in shots"
                  :key="s.id"
                  :value="s.id"
                >复制：{{ shotName(s) }}</option>
              </select>
            </label>
          </div>
          <label
            v-if="form.kind === 'question'"
            class="field"
          >
            <span>题目</span>
            <input
              v-model="form.question_text"
              class="input input-bordered input-sm"
              placeholder="如：拔管指征有哪些？"
            >
          </label>
          <label class="field">
            <span>画面描述（写清楚在哪、谁在做什么，生成时会用到）</span>
            <textarea
              v-model="form.description"
              class="textarea textarea-bordered textarea-sm"
              rows="3"
            />
          </label>
          <label
            v-if="form.kind !== 'node'"
            class="field"
          >
            <span>目录名（可选；留空按{{ form.kind === 'question' ? '题目' : '描述' }}自动起名）</span>
            <input
              v-model="form.folder"
              class="input input-bordered input-sm"
              :placeholder="form.kind === 'question' ? '如：拔管指征' : '如：拔管后面罩吸氧'"
            >
          </label>
          <p class="muted">
            游戏目录：<code>{{ folderPreview }}</code>
          </p>
        </template>

        <template v-else>
          <div class="block">
            <div class="block-head">
              <b>位置</b>
              <span class="muted">游戏目录：<code>{{ current.target_dir }}</code></span>
            </div>
            <template v-if="isMainShot">
              <p class="muted">
                这是节点画面，目录跟着节点走：改节点名、换阶段、前后移动、删除整个节点，请用画布顶部的「⚙ 节点设置」。
              </p>
            </template>
            <div
              v-else
              class="form-grid"
            >
              <label class="field">
                <span>所属节点（移到别的节点）</span>
                <select
                  v-model.number="loc.node_order"
                  class="select select-bordered select-sm"
                >
                  <option
                    v-for="n in nodes"
                    :key="n.order"
                    :value="n.order"
                  >{{ n.phase }} · {{ n.node_name }}</option>
                </select>
              </label>
              <label class="field">
                <span>目录名</span>
                <input
                  v-model="loc.folder"
                  class="input input-bordered input-sm"
                >
              </label>
              <div class="field loc-btn">
                <span>&nbsp;</span>
                <button
                  class="btn btn-sm"
                  :disabled="busy || !locChanged"
                  @click="relocate"
                >
                  移动 / 改名
                </button>
              </div>
            </div>
            <p
              v-if="!isMainShot && !String(current.node_key || '').startsWith('custom')"
              class="muted"
            >
              这个画面来自游戏：改目录名或移到别的节点后，导出位置会和游戏原目录不一致。
            </p>
          </div>
          <div class="form-grid">
            <label
              v-if="shot.question_number"
              class="field"
            >
              <span>题号</span>
              <input
                v-model.number="basic.question_number"
                type="number"
                min="1"
                class="input input-bordered input-sm"
              >
            </label>
            <label class="field">
              <span>场景类型</span>
              <select
                v-model="basic.scene_key"
                class="select select-bordered select-sm"
              >
                <option value="">（未设置）</option>
                <option
                  v-for="(label, k) in meta.scene_keys || {}"
                  :key="k"
                  :value="k"
                >{{ label }}</option>
              </select>
            </label>
            <label class="field">
              <span>游戏中水平镜像</span>
              <select
                v-model="basic.mirror"
                class="select select-bordered select-sm"
              >
                <option :value="false">否</option>
                <option :value="true">是</option>
              </select>
            </label>
          </div>
          <label
            v-if="shot.question_number"
            class="field"
          >
            <span>题目</span>
            <input
              v-model="basic.question_text"
              class="input input-bordered input-sm"
            >
          </label>
          <label class="field">
            <span>画面描述</span>
            <textarea
              v-model="basic.description"
              class="textarea textarea-bordered textarea-sm"
              rows="4"
            />
          </label>
          <div class="danger-zone">
            <span class="muted">删除这个画面会一起删掉它的候选图和定稿图（游戏目录里已导出的文件不受影响）。</span>
            <button
              class="btn btn-sm btn-ghost text-error"
              @click="remove"
            >
              删除画面
            </button>
          </div>
        </template>
      </div>

      <!-- ========== 画面规格（表单） ========== -->
      <div
        v-else-if="tab === 'spec'"
        class="pane"
      >
        <div class="form-grid">
          <label class="field">
            <span>场景（资产）</span>
            <select
              v-model="sceneValue"
              class="select select-bordered select-sm"
            >
              <option value="">（无）</option>
              <option
                v-for="a in sceneAssets"
                :key="a.id"
                :value="a.code + '@' + (a.variant_label || '')"
              >{{ a.name }}{{ a.status === 'locked' ? '' : '（未定稿）' }}</option>
            </select>
          </label>
          <label class="field">
            <span>机位</span>
            <select
              v-model="spec.camera"
              class="select select-bordered select-sm"
            >
              <option value="">（默认）</option>
              <option
                v-for="(label, k) in meta.cameras || {}"
                :key="k"
                :value="k"
                :title="label"
              >{{ CAMERA_NAMES[k] || k }}</option>
            </select>
          </label>
          <label class="field">
            <span>画面风格</span>
            <select
              v-model="spec.style_preset"
              class="select select-bordered select-sm"
            >
              <option
                v-for="p in presets"
                :key="p.code"
                :value="p.code"
              >{{ p.name }}</option>
            </select>
          </label>
          <label class="field">
            <span>候选张数</span>
            <input
              v-model.number="spec.variants"
              type="number"
              min="1"
              max="8"
              class="input input-bordered input-sm"
            >
          </label>
        </div>
        <label class="field">
          <span>画面内容 / 动作（写给生图模型）</span>
          <textarea
            v-model="spec.action"
            class="textarea textarea-bordered textarea-sm"
            rows="3"
          />
        </label>

        <div class="block">
          <div class="block-head">
            <b>出场人物</b>
            <button
              class="btn btn-xs"
              @click="addCharacter"
            >
              ＋ 添加人物
            </button>
          </div>
          <div
            v-for="(c, i) in spec.characters"
            :key="i"
            class="cast-row"
          >
            <select
              v-model="c.role"
              class="select select-bordered select-xs"
              @change="c.code = ''"
            >
              <option
                v-for="(label, r) in meta.roles"
                :key="r"
                :value="r"
              >{{ label }}{{ castName(r) ? '（' + castName(r) + '）' : '（未选角）' }}</option>
            </select>
            <select
              v-model="c.pose"
              class="select select-bordered select-xs"
            >
              <option value="">（默认姿态）</option>
              <option
                v-for="[k, label] in poseOptions(c)"
                :key="k"
                :value="k"
              >{{ label }}</option>
            </select>
            <select
              v-model="c.visible"
              class="select select-bordered select-xs"
            >
              <option value="">全身</option>
              <option value="hands_only">只露双手（第一视角）</option>
            </select>
            <input
              v-model="c.action"
              class="input input-bordered input-xs grow"
              placeholder="在做什么，如：扶着患者手臂"
            >
            <button
              class="btn btn-ghost btn-xs"
              title="上移"
              :disabled="i === 0"
              @click="move(spec.characters, i, -1)"
            >
              ↑
            </button>
            <button
              class="btn btn-ghost btn-xs text-error"
              @click="spec.characters.splice(i, 1)"
            >
              删除
            </button>
          </div>
          <p
            v-if="!spec.characters.length"
            class="muted"
          >
            没有人物
          </p>
        </div>

        <div class="block">
          <div class="block-head">
            <b>器械 / 道具（{{ spec.items.length }}）</b>
            <select
              v-model="addItemCode"
              class="select select-bordered select-xs"
              @change="addItem"
            >
              <option value="">＋ 添加器械…</option>
              <option
                v-for="a in itemChoices"
                :key="a.code"
                :value="a.code"
              >{{ a.name }}{{ a.status === 'locked' ? '' : '（未定稿）' }}</option>
            </select>
          </div>
          <div class="chips">
            <span
              v-for="(it, i) in spec.items"
              :key="it.code + i"
              class="mf-chip"
            >{{ itemName(it.code) }}<a @click="spec.items.splice(i, 1)">×</a></span>
          </div>
        </div>

        <div class="form-grid two">
          <label class="field">
            <span>必须出现（每行一条，会写进提示词和核对清单）</span>
            <textarea
              v-model="mustShow"
              class="textarea textarea-bordered textarea-sm"
              rows="3"
            />
          </label>
          <label class="field">
            <span>不得出现（每行一条）</span>
            <textarea
              v-model="mustNot"
              class="textarea textarea-bordered textarea-sm"
              rows="3"
            />
          </label>
        </div>
      </div>

      <!-- ========== 高级 JSON ========== -->
      <div
        v-else
        class="pane"
      >
        <p class="muted">
          直接编辑画面规格 JSON（表单没有的字段，如 alternatives，也在这里）。保存后会重新匹配资产并重新拼版。
        </p>
        <textarea
          v-model="jsonText"
          class="textarea textarea-bordered code-editor"
          style="min-height: 48vh"
        />
      </div>

      <div class="modal-action">
        <button
          class="btn"
          @click="$emit('close')"
        >
          取消
        </button>
        <button
          class="btn btn-primary"
          :disabled="busy"
          @click="save"
        >
          {{ busy ? '保存中…' : isNew ? '创建画面' : '保存并重新拼版' }}
        </button>
      </div>
    </div>
  </modal-shell>
</template>

<script>
import { mapState } from 'vuex';
import api from '@/api/studio';
import ModalShell from './ModalShell.vue';

const KINDS = [
  { value: 'question', label: '考题画面', hint: '某个节点里新增一道题的画面' },
  { value: 'scene', label: '补充场景', hint: '节点里的额外画面，如「气道评估-张口」' },
  { value: 'node', label: '新节点', hint: '新增一个流程节点（节点画面）' },
];
const CAMERA_NAMES = {
  ward_bedside: '病房床旁', office_table: '办公室桌旁', or_wide: '手术室全景', or_wide_door: '手术室全景（门口视角）',
  or_mid: '手术台中景', or_head_pov: '麻醉医生第一视角（头端）', or_head_side: '头端侧面', or_head_high: '头端俯视',
  closeup_hands: '双手特写', icu_bedside: 'ICU 床旁',
};
const PHASE_DIR = { 术前: '1-术前', 术中: '2-术中', 术后: '3-术后' };
const clean = (t) => (t || '').replace(/[\\/:*?"<>|\s]+/g, '').replace(/[？?。，,；;：！!、（）()].*$/, '').slice(0, 24);

export default {
  name: 'ShotEditor',
  components: { ModalShell },
  props: {
    open: { type: Boolean, default: false },
    caseId: { type: [Number, String], required: true },
    shot: { type: Object, default: null }, // null = 新增
    shots: { type: Array, default: () => [] }, // 本病例全部画面（选节点、复制用）
    nodes: { type: Array, default: () => [] },
    presetNodeOrder: { type: Number, default: null },
    casting: { type: Object, default: () => ({}) },
  },
  data() {
    return {
      tab: 'basic', busy: false, KINDS, CAMERA_NAMES,
      form: {}, basic: {}, loc: {}, spec: { characters: [], items: [] }, mustShow: '', mustNot: '', jsonText: '',
      presets: [], sceneAssets: [], charAssets: [], itemAssets: [], addItemCode: '', current: null,
    };
  },
  computed: {
    ...mapState('studio', ['meta']),
    isNew() {
      return !this.current;
    },
    shotLabel() {
      return this.current ? this.shotName(this.current) : '';
    },
    sceneValue: {
      get() {
        return this.spec.location ? `${this.spec.location}@${this.spec.scene_state || ''}` : '';
      },
      set(v) {
        const [code, variant] = (v || '').split('@');
        this.$set(this.spec, 'location', code || '');
        this.$set(this.spec, 'scene_state', variant || '');
      },
    },
    isMainShot() {
      return !!this.current && this.current.target_dir.split('/').length <= 2;
    },
    locChanged() {
      if (!this.current) return false;
      return this.loc.node_order !== this.current.node_order || (this.loc.folder || '') !== this.current.target_dir.split('/').pop();
    },
    itemChoices() {
      const have = new Set(this.spec.items.map((i) => i.code));
      return this.itemAssets.filter((a) => !have.has(a.code));
    },
    folderPreview() {
      const f = this.form;
      if (f.kind === 'node') {
        const n = new Set(this.shots.filter((s) => s.phase === f.phase).map((s) => s.target_dir.split('/').slice(0, 2).join('/'))).size + 1;
        return `${PHASE_DIR[f.phase] || ''}/${n}-${clean(f.node_name) || '节点名称'}`;
      }
      const node = this.nodes.find((n) => n.order === f.node_order);
      const dir = node ? node.shots.reduce((a, s) => (s.target_dir.length < a.length ? s.target_dir : a), node.shots[0].target_dir).split('/').slice(0, 2).join('/') : '…';
      if (f.kind === 'question') return `${dir}/q${String(f.question_number || 0).padStart(2, '0')}-${clean(f.folder) || clean(f.question_text) || '考题'}`;
      return `${dir}/${clean(f.folder) || clean(f.description) || '补充场景'}`;
    },
  },
  watch: {
    open: {
      immediate: true,
      handler(v) {
        if (v) this.init();
      },
    },
  },
  methods: {
    shotName(s) {
      const tail = s.question_number ? `q${String(s.question_number).padStart(2, '0')}` : s.target_dir.split('/').length > 2 ? s.target_dir.split('/').pop() : '节点画面';
      return `${s.phase} · ${s.node_name} · ${tail}`;
    },
    async init() {
      this.current = this.shot;
      this.tab = 'basic';
      const maxQ = Math.max(0, ...this.shots.map((s) => s.question_number || 0));
      this.form = {
        kind: 'question', phase: '术中', node_name: '', node_order: this.presetNodeOrder || (this.nodes[0] || {}).order,
        question_number: maxQ + 1, question_text: '', description: '', folder: '', scene_key: '', copy_from: '',
      };
      if (this.current) this.loadShot(this.current);
      try {
        await this.$store.dispatch('studio/loadCommon');
        const [presets, scenes, chars, items] = await Promise.all([
          api.stylePresets(),
          api.assets({ asset_type: 'scene', for_case: this.caseId }),
          api.assets({ asset_type: 'character', for_case: this.caseId }),
          api.assets({ asset_type: 'item', base_only: 1, for_case: this.caseId }),
        ]);
        this.presets = presets;
        this.sceneAssets = scenes;
        this.charAssets = chars;
        this.itemAssets = items;
      } catch (e) {
        this.$message.error(e.message);
      }
    },
    loadShot(s) {
      this.loc = { node_order: s.node_order, folder: s.target_dir.split('/').pop() };
      this.basic = {
        question_number: s.question_number, question_text: s.question_text, description: s.description,
        scene_key: s.scene_key, mirror: s.mirror,
      };
      const spec = JSON.parse(JSON.stringify(s.spec || {}));
      spec.characters = (spec.characters || []).map((c) => (typeof c === 'string' ? { code: c } : c))
        .map((c) => ({ role: '', code: '', pose: '', visible: '', action: '', ...c, pose: c.pose || c.state || '' }));
      spec.items = (spec.items || []).map((i) => (typeof i === 'string' ? { code: i } : i));
      spec.variants = spec.variants || 2;
      this.spec = spec;
      this.mustShow = (spec.must_show || []).join('\n');
      this.mustNot = (spec.must_not || []).join('\n');
    },
    castName(role) {
      const code = (this.casting || {})[role];
      if (!code) return '';
      const a = this.charAssets.find((x) => x.code === code && !x.variant_label);
      return a ? a.name.replace(/（.*）/, '') : code;
    },
    poseOptions(c) {
      const code = c.code || (this.casting || {})[c.role];
      const variants = this.charAssets.filter((a) => a.code === code && a.variant_label).map((a) => [a.variant_label, a.name.split('·').pop().trim()]);
      if (variants.length) return variants;
      return Object.entries(this.meta.poses || {});
    },
    itemName(code) {
      const a = this.itemAssets.find((x) => x.code === code);
      return a ? a.name : code;
    },
    addCharacter() {
      const used = new Set(this.spec.characters.map((c) => c.role));
      const role = Object.keys(this.meta.roles || {}).find((r) => !used.has(r)) || 'patient';
      this.spec.characters.push({ role, code: '', pose: '', visible: '', action: '' });
    },
    addItem() {
      if (this.addItemCode) this.spec.items.push({ code: this.addItemCode });
      this.addItemCode = '';
    },
    move(list, i, d) {
      const [x] = list.splice(i, 1);
      list.splice(i + d, 0, x);
    },
    openJson() {
      this.jsonText = JSON.stringify(this.collectSpec(), null, 2);
      this.tab = 'json';
    },
    collectSpec() {
      const lines = (t) => t.split('\n').map((x) => x.trim()).filter(Boolean);
      const chars = this.spec.characters.map((c) => {
        const out = {};
        if (c.code) out.code = c.code;
        else out.role = c.role;
        if (c.pose) out.pose = c.pose;
        if (c.visible) out.visible = c.visible;
        if (c.action) out.action = c.action;
        return out;
      });
      return {
        ...this.spec,
        characters: chars,
        items: this.spec.items.map((i) => ({ code: i.code })),
        must_show: lines(this.mustShow),
        must_not: lines(this.mustNot),
      };
    },
    async save() {
      this.busy = true;
      try {
        if (this.isNew) {
          const body = { ...this.form };
          if (!body.copy_from) delete body.copy_from;
          const shot = await api.addShot(this.caseId, body);
          this.$message.success(`已新增画面：${shot.target_dir}`);
          this.$emit('saved', shot);
          // 接着细调画面规格
          this.current = shot;
          this.loadShot(shot);
          this.tab = 'spec';
          return;
        }
        let spec;
        if (this.tab === 'json') {
          try {
            spec = JSON.parse(this.jsonText);
          } catch (e) {
            this.$message.error(`JSON 格式错误：${e.message}`);
            return;
          }
        } else {
          spec = this.collectSpec();
        }
        const body = { ...this.basic, spec };
        if (!this.current.question_number) {
          delete body.question_number;
          delete body.question_text;
        }
        const shot = await api.saveShot(this.current.id, body);
        this.current = shot;
        this.loadShot(shot);
        this.$message.success('已保存，资产已重新匹配并重新拼版');
        this.$emit('saved', shot);
      } catch (e) {
        this.$message.error(e.message);
      } finally {
        this.busy = false;
      }
    },
    async relocate() {
      this.busy = true;
      try {
        const body = {};
        if (this.loc.node_order !== this.current.node_order) body.node_order = this.loc.node_order;
        if (this.loc.folder !== this.current.target_dir.split('/').pop()) body.folder = this.loc.folder;
        const shot = await api.relocateShot(this.current.id, body);
        this.current = shot;
        this.loadShot(shot);
        this.$message.success(`已移到 ${shot.target_dir}`);
        this.$emit('saved', shot);
      } catch (e) {
        this.$message.error(e.message);
      } finally {
        this.busy = false;
      }
    },
    async remove() {
      const ok = await this.$confirm(`确定删除画面「${this.shotLabel}」吗？它的候选图和定稿图会一起删除，此操作不可恢复。`, '删除画面', { tone: 'danger', confirmText: '删除' });
      if (!ok) return;
      try {
        await api.deleteShot(this.current.id);
        this.$message.success('画面已删除');
        this.$emit('deleted', this.current);
        this.$emit('close');
      } catch (e) {
        this.$message.error(e.message);
      }
    },
  },
};
</script>

<style scoped>
.editor {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}
.pane {
  display: flex;
  flex-direction: column;
  gap: 0.8rem;
  max-height: 62vh;
  overflow: auto;
  padding-right: 0.25rem;
}
.form-grid.two {
  grid-template-columns: 1fr 1fr;
}
.kind-row {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 0.6rem;
}
.kind-card {
  display: flex;
  flex-direction: column;
  gap: 0.2rem;
  padding: 0.7rem 0.9rem;
  border-radius: 12px;
  border: 2px solid rgba(148, 163, 184, 0.3);
  cursor: pointer;
  font-size: 0.8rem;
  color: #64748b;
}
.kind-card b {
  color: #0f172a;
  font-size: 0.95rem;
}
.kind-card.active {
  border-color: #14b8a6;
  background: rgba(20, 184, 166, 0.08);
}
.block {
  border: 1px solid rgba(148, 163, 184, 0.25);
  border-radius: 12px;
  padding: 0.7rem 0.8rem;
  display: flex;
  flex-direction: column;
  gap: 0.45rem;
}
.block-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 0.5rem;
}
.cast-row {
  display: flex;
  gap: 0.35rem;
  align-items: center;
  flex-wrap: wrap;
}
.chips {
  display: flex;
  flex-wrap: wrap;
  gap: 0.35rem;
}
.chips .mf-chip + .mf-chip {
  margin-left: 0;
}
.chips a {
  margin-left: 0.35rem;
  cursor: pointer;
  color: #b91c1c;
}
.loc-btn {
  justify-content: flex-end;
}
.danger-zone {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 1rem;
  margin-top: 0.5rem;
  padding-top: 0.8rem;
  border-top: 1px dashed rgba(239, 68, 68, 0.35);
}
code {
  font-size: 0.8rem;
}
</style>
