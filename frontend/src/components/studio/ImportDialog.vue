<template>
  <modal-shell
    :open="open"
    title="导入病例"
    width="640px"
    @close="$emit('close')"
  >
    <div class="tab-switch">
      <button
        :class="{ active: mode === 'card' }"
        @click="mode = 'card'"
      >
        病例卡（JSON）
      </button>
      <button
        :class="{ active: mode === 'game' }"
        @click="mode = 'game'"
      >
        从 healthcaregame 导入
      </button>
    </div>

    <div
      v-if="mode === 'card'"
      class="mt-4 flex flex-col gap-3"
    >
      <p class="form-hint">
        病例卡描述患者、选角、器械包和每个画面的出场人物与器械，格式见 docs/病例卡格式.md。重复导入只会更新，不会删除已有工作。
      </p>
      <input
        ref="file"
        type="file"
        accept=".json,application/json"
        class="file-input file-input-bordered w-full"
      >
      <label class="label cursor-pointer justify-start gap-2">
        <input
          v-model="gameImages"
          type="checkbox"
          class="checkbox checkbox-sm"
        >
        <span class="label-text">同时把游戏现有图片导入素材库（实拍照片目录自动跳过）</span>
      </label>
    </div>

    <div
      v-else
      class="mt-4 flex flex-col gap-3"
    >
      <p class="form-hint">
        读取 anesthesia-game/cases/&lt;id&gt;/case.js 和 cases/&lt;id&gt;/case.json，适合还没有病例卡的病例。
      </p>
      <label class="field">
        <span>游戏病例 id</span>
        <input
          v-model="code"
          class="input input-bordered w-full"
        >
      </label>
      <label class="field">
        <span>题目类型（手术类型）</span>
        <select
          v-model="topic"
          class="select select-bordered w-full"
        >
          <option
            v-for="t in topicTypes"
            :key="t.id"
            :value="t.id"
          >{{ t.name }}</option>
        </select>
      </label>
      <label class="field">
        <span>healthcaregame 目录（留空使用 .env 配置）</span>
        <input
          v-model="dir"
          class="input input-bordered w-full"
          placeholder="E:/Project/healthcaregame"
        >
      </label>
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
        @click="submit"
      >
        {{ busy ? '导入中...' : '导入' }}
      </button>
    </div>
  </modal-shell>
</template>

<script>
import { mapState } from 'vuex';
import api from '@/api/studio';
import ModalShell from './ModalShell.vue';

export default {
  name: 'ImportDialog',
  components: { ModalShell },
  props: { open: { type: Boolean, default: false } },
  data() {
    return { mode: 'card', gameImages: true, code: 'lmx-liver', topic: null, dir: '', busy: false };
  },
  computed: {
    ...mapState('studio', ['topicTypes']),
  },
  watch: {
    topicTypes: {
      immediate: true,
      handler(list) {
        if (!this.topic && list.length) this.topic = list[0].id;
      },
    },
  },
  methods: {
    async submit() {
      this.busy = true;
      try {
        let r;
        if (this.mode === 'card') {
          const f = this.$refs.file && this.$refs.file.files[0];
          if (!f) {
            this.$message.warning('请选择病例卡 JSON 文件');
            return;
          }
          r = await api.importCard(f, this.gameImages);
          this.$message.success('病例卡已导入');
        } else {
          r = await api.importGame({ case_code: this.code.trim(), topic_type: this.topic, game_dir: this.dir.trim() || undefined });
          const lib = (r.stats && r.stats.library) || {};
          this.$message.success(`画面：新增 ${r.stats.shots_created}、更新 ${r.stats.shots_updated}；素材库新增 ${lib.added || 0} 张`);
        }
        await this.$store.dispatch('studio/refreshCases');
        this.$emit('imported', r.case);
      } catch (e) {
        this.$message.error(e.message);
      } finally {
        this.busy = false;
      }
    },
  },
};
</script>
