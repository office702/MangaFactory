<template>
  <modal-shell
    :open="open"
    title="导入病例"
    width="880px"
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
      <button
        :class="{ active: mode === 'intake' }"
        @click="mode = 'intake'"
      >
        病历 + 考题（AI 规划）
      </button>
    </div>

    <div
      v-if="mode === 'intake'"
      class="mt-4 flex flex-col gap-3"
    >
      <p class="form-hint">
        粘贴后端给的手术病历与考题（JSON，格式见 docs/病历接入格式.md；范例 cases/lmx-liver/intake-sample.json）。
        DeepSeek 为每道题选通用场景模板并写一句画面动作；人物、器械只用素材库里有的。请先检查规划结果，再导入。
        病历必须已脱敏（不含患者姓名、住院号等）。
      </p>
      <textarea
        v-model="intakeText"
        class="textarea textarea-bordered font-mono text-xs"
        rows="8"
        placeholder="{ &quot;schema&quot;: &quot;manga-factory/surgery-intake@0&quot;, &quot;case_code&quot;: ..., &quot;patient&quot;: {...}, &quot;staff&quot;: {&quot;anesthesiologist&quot;: &quot;高飞&quot;}, &quot;nodes&quot;: [...] }"
        @input="planned = null"
      />
      <label class="label cursor-pointer justify-start gap-2">
        <input
          v-model="useLlm"
          type="checkbox"
          class="checkbox checkbox-sm"
          @change="planned = null"
        >
        <span class="label-text">用 DeepSeek 规划（不勾选则按关键词匹配模板）</span>
      </label>
      <div
        v-if="planned"
        class="plan-report"
      >
        <p class="text-sm">
          规划方式：<b>{{ planned.report.planner }}</b>；患者：<b>{{ planned.report.patient.pool }}</b>
          <span
            v-if="!planned.report.patient.locked"
            class="text-warning"
          >（患者库形象未定稿）</span>；
          麻醉医生：<b>{{ planned.card.casting.anesthesiologist }}</b>
        </p>
        <p
          v-for="(n, i) in [...planned.report.casting_notes, ...planned.report.missing, ...planned.report.dropped]"
          :key="'n' + i"
          class="text-xs text-warning"
        >
          ⚠ {{ n }}
        </p>
        <table class="table table-xs">
          <thead>
            <tr>
              <th>题</th><th>场景模板</th><th>画面动作</th><th>理由</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="s in planned.report.shots"
              :key="s.node + '-' + s.number"
            >
              <td>{{ s.number }}</td>
              <td class="whitespace-nowrap">
                {{ s.template_name }}
              </td>
              <td>{{ s.action }}</td>
              <td class="muted">
                {{ s.reason }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>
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
      v-else-if="mode === 'game'"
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
        {{ submitLabel }}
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
    return {
      mode: 'card', gameImages: true, code: 'lmx-liver', topic: null, dir: '', busy: false,
      intakeText: '', useLlm: true, planned: null,
    };
  },
  computed: {
    ...mapState('studio', ['topicTypes']),
    submitLabel() {
      if (this.mode === 'intake' && !this.planned) return this.busy ? '规划中...' : '生成规划';
      return this.busy ? '导入中...' : '导入';
    },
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
        if (this.mode === 'intake') {
          if (!this.planned) {
            let intake;
            try {
              intake = JSON.parse(this.intakeText);
            } catch (e) {
              this.$message.warning('病历不是合法的 JSON');
              return;
            }
            this.planned = await api.planIntake(intake, this.useLlm);
            return;
          }
          r = await api.importCardJson(this.planned.card);
          this.planned = null;
          this.$message.success('已按规划导入病例');
        } else if (this.mode === 'card') {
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

<style scoped>
.plan-report {
  max-height: 46vh;
  overflow: auto;
  border: 1px solid var(--color-base-300, #ddd);
  border-radius: 8px;
  padding: 0.5rem 0.75rem;
}
</style>
