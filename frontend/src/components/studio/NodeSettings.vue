<template>
  <modal-shell
    :open="open && !!node"
    :title="node ? `节点设置 · ${node.phase} · ${node.node_name}` : ''"
    width="620px"
    @close="$emit('close')"
  >
    <div
      v-if="node"
      class="ns"
    >
      <p class="muted">
        游戏目录：<code>{{ nodeDir }}</code> · {{ node.shots.length }} 个画面（节点画面 + {{ node.shots.length - 1 }} 个考题 / 补充场景）
      </p>
      <div class="form-grid">
        <label class="field">
          <span>节点名称</span>
          <input
            v-model="form.node_name"
            class="input input-bordered input-sm"
          >
        </label>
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
          <span>场景类型</span>
          <select
            v-model="form.scene_key"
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
      </div>
      <label class="check">
        <input
          v-model="form.rename_folder"
          type="checkbox"
          class="checkbox checkbox-sm"
        >
        <span>改名时同时修改游戏目录名
          <em v-if="!custom">（这个节点来自游戏，改目录名后导出的位置会和游戏原目录不一致，一般不要勾）</em></span>
      </label>
      <p
        v-if="form.phase !== node.phase"
        class="muted warn"
      >
        换阶段会把节点移到「{{ form.phase }}」的最后，游戏目录也会移到 {{ PHASE_DIR[form.phase] }}/ 下面。
      </p>

      <div class="row">
        <button
          class="btn btn-primary btn-sm"
          :disabled="busy"
          @click="save"
        >
          保存
        </button>
        <span class="grow" />
        <button
          class="btn btn-sm"
          :disabled="busy"
          title="和本阶段前一个节点交换顺序"
          @click="move(-1)"
        >
          ↑ 前移
        </button>
        <button
          class="btn btn-sm"
          :disabled="busy"
          title="和本阶段后一个节点交换顺序"
          @click="move(1)"
        >
          ↓ 后移
        </button>
      </div>

      <div class="danger-zone">
        <span class="muted">删除节点会删掉它下面全部 {{ node.shots.length }} 个画面，以及它们的候选图和定稿图（已导出到游戏目录的文件不受影响）。</span>
        <button
          class="btn btn-sm btn-ghost text-error"
          :disabled="busy"
          @click="remove"
        >
          删除节点
        </button>
      </div>
    </div>
  </modal-shell>
</template>

<script>
import { mapState } from 'vuex';
import api from '@/api/studio';
import ModalShell from './ModalShell.vue';

const PHASE_DIR = { 术前: '1-术前', 术中: '2-术中', 术后: '3-术后' };

export default {
  name: 'NodeSettings',
  components: { ModalShell },
  props: {
    open: { type: Boolean, default: false },
    caseId: { type: [Number, String], required: true },
    node: { type: Object, default: null }, // groupNodes() 的一项
  },
  data() {
    return { form: {}, busy: false, PHASE_DIR };
  },
  computed: {
    ...mapState('studio', ['meta']),
    custom() {
      return !!(this.node && String(this.node.node_key || '').startsWith('custom'));
    },
    nodeDir() {
      if (!this.node) return '';
      const main = this.node.shots.reduce((a, s) => (s.target_dir.length < a.target_dir.length ? s : a), this.node.shots[0]);
      return main.target_dir.split('/').slice(0, 2).join('/');
    },
  },
  watch: {
    open(v) {
      if (v && this.node) this.reset();
    },
    node() {
      if (this.open && this.node) this.reset();
    },
  },
  methods: {
    reset() {
      this.form = { node_name: this.node.node_name, phase: this.node.phase, scene_key: this.node.scene_key || '', rename_folder: this.custom };
    },
    async save() {
      this.busy = true;
      try {
        const r = await api.updateNode(this.caseId, { node_order: this.node.order, ...this.form });
        this.$message.success(`节点已保存（目录：${r.node_dir}）`);
        this.$emit('changed', r.node_order);
        this.$emit('close');
      } catch (e) {
        this.$message.error(e.message);
      } finally {
        this.busy = false;
      }
    },
    async move(direction) {
      this.busy = true;
      try {
        const r = await api.moveNode(this.caseId, this.node.order, direction);
        this.$message.success(direction < 0 ? '已前移' : '已后移');
        this.$emit('changed', r.node_order);
      } catch (e) {
        this.$message.error(e.message);
      } finally {
        this.busy = false;
      }
    },
    async remove() {
      const ok = await this.$confirm(
        `确定删除节点「${this.node.phase} · ${this.node.node_name}」吗？它下面的 ${this.node.shots.length} 个画面和候选图、定稿图都会删除，此操作不可恢复。`,
        '删除节点',
        { tone: 'danger', confirmText: '删除节点' },
      );
      if (!ok) return;
      this.busy = true;
      try {
        const r = await api.deleteNode(this.caseId, this.node.order);
        this.$message.success(`已删除节点及其 ${r.deleted} 个画面`);
        this.$emit('deleted');
        this.$emit('close');
      } catch (e) {
        this.$message.error(e.message);
      } finally {
        this.busy = false;
      }
    },
  },
};
</script>

<style scoped>
.ns {
  display: flex;
  flex-direction: column;
  gap: 0.9rem;
}
.check {
  display: flex;
  gap: 0.5rem;
  align-items: flex-start;
  font-size: 0.85rem;
}
.check em {
  color: #b45309;
  font-style: normal;
}
.warn {
  color: #b45309;
}
.danger-zone {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 1rem;
  padding-top: 0.8rem;
  border-top: 1px dashed rgba(239, 68, 68, 0.35);
}
code {
  font-size: 0.8rem;
}
</style>
