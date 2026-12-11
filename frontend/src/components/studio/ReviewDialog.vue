<template>
  <modal-shell
    :open="!!c"
    :title="c ? `审核候选 #${c.id}${shot ? ' · ' + shot.node_name + (shot.question_number ? ' · q' + shot.question_number : '') : ''}` : ''"
    width="1240px"
    @close="close"
  >
    <div
      v-if="c"
      class="review-grid"
    >
      <div>
        <div
          ref="wrap"
          class="canvas-wrap"
        >
          <img :src="compare ? compare.image_url : c.image_url">
          <div
            v-if="compare"
            class="compare-banner"
            @mousedown.stop
            @click="compare = null"
          >
            正在看游戏原图：{{ compare.title.split('/').pop() }} · 点这里回到候选图
          </div>
          <template v-if="shot">
            <div
              class="zone"
              style="left: 0; top: 0; width: 30%; height: 40%"
            />
            <div
              class="zone"
              style="right: 0; top: 0; width: 33%; height: 100%"
            />
          </template>
          <div
            ref="layer"
            class="layer"
            @mousedown.prevent="startDraw"
          >
            <div
              v-for="(a, i) in c.annotations"
              :key="'a' + a.id"
              class="box"
              :class="{ resolved: a.resolved }"
              :style="boxStyle(a)"
            >
              <span>{{ i + 1 }} {{ a.issue_label }}</span>
            </div>
            <div
              v-for="(d, i) in drafts"
              :key="'d' + i"
              class="box draft"
              :style="boxStyle(d)"
            >
              <span>新{{ i + 1 }}</span>
            </div>
            <div
              v-if="temp"
              class="box draft"
              :style="boxStyle(temp)"
            />
          </div>
        </div>
        <p class="muted mt-2">
          在图上拖拽框出问题区域；黄色虚线为游戏遮挡区（左上监护、右侧答题栏）。
        </p>
        <div
          v-if="examples.length"
          class="compare-strip"
        >
          <span class="muted">对照游戏原图：</span>
          <img
            v-for="l in examples"
            :key="l.id"
            :src="l.thumbnail_url"
            :title="l.title"
            :class="{ active: compare && compare.id === l.id }"
            @click="compare = compare && compare.id === l.id ? null : l"
          >
        </div>
        <details class="mt-2">
          <summary class="muted">
            本图提示词与参考图
          </summary>
          <div
            class="pre mt-2"
            v-text="c.batch_prompt"
          />
          <ul class="ref-list">
            <li
              v-for="r in c.batch_references || []"
              :key="r.index + '-' + r.id"
            >
              参考图 {{ r.index }}：{{ r.label }} <span class="muted">{{ r.kind }} #{{ r.id }} v{{ r.version }}</span>
            </li>
          </ul>
        </details>
      </div>

      <div class="side">
        <div class="row">
          <button
            class="btn btn-primary btn-sm"
            @click="toggleLock"
          >
            {{ c.locked ? '取消定稿' : (c.shot ? '定稿（可多张）' : '定稿为锚点') }}
          </button>
          <button
            class="btn btn-sm"
            @click="toggleReject"
          >
            {{ c.rejected ? '取消淘汰' : '淘汰' }}
          </button>
          <a
            class="btn btn-sm btn-ghost"
            :href="c.image_url"
            target="_blank"
          >原图</a>
        </div>

        <div v-if="checklist.length">
          <h4 class="side-title">
            临床核对清单
          </h4>
          <label
            v-for="(t, i) in checklist"
            :key="i"
            class="check-row"
          >
            <input
              type="checkbox"
              class="checkbox checkbox-sm"
              :checked="!!(c.checklist_result || {})[i]"
              @change="setCheck(i, $event.target.checked)"
            >
            <span>{{ t }}</span>
          </label>
        </div>

        <div>
          <h4 class="side-title">
            问题标注
          </h4>
          <div
            v-for="(a, i) in c.annotations"
            :key="a.id"
            class="row ann-row"
          >
            <span class="mf-chip">{{ i + 1 }}</span>
            <span
              class="mf-chip"
              :class="a.resolved ? 'mf-chip--ok' : 'mf-chip--bad'"
            >{{ a.issue_label }}</span>
            <span class="grow">{{ a.note }}</span>
            <span
              v-if="a.resolved"
              class="muted"
            >已处理</span>
            <button
              class="btn btn-ghost btn-xs text-error"
              @click="removeAnn(a)"
            >
              删除
            </button>
          </div>
          <div
            v-for="(d, i) in drafts"
            :key="'draft' + i"
            class="draft-card"
          >
            <div class="row">
              <span class="mf-chip mf-chip--warn">新标注 {{ i + 1 }}</span>
              <select
                v-model="d.issue_type"
                class="select select-bordered select-xs"
              >
                <option
                  v-for="[k, v] in ISSUES"
                  :key="k"
                  :value="k"
                >
                  {{ v }}
                </option>
              </select>
            </div>
            <input
              v-model="d.note"
              class="input input-bordered input-sm w-full"
              placeholder="问题说明，例如：钳子拿反了"
            >
            <div class="row">
              <button
                class="btn btn-primary btn-xs"
                @click="saveDraft(i)"
              >
                保存标注
              </button>
              <button
                class="btn btn-ghost btn-xs"
                @click="drafts.splice(i, 1)"
              >
                放弃
              </button>
            </div>
          </div>
          <p
            v-if="!c.annotations.length && !drafts.length"
            class="muted"
          >
            暂无标注
          </p>
        </div>

        <div class="flex flex-col gap-2">
          <h4 class="side-title">
            留言给 AI 修改
          </h4>
          <textarea
            v-model="comment"
            class="textarea textarea-bordered textarea-sm"
            placeholder="直接写哪里不对，例如：麻醉医生的口罩是挂耳的，应该是绑带式；患者看起来太胖"
          />
          <div class="row">
            <select
              v-model="reviseMode"
              class="select select-bordered select-sm"
            >
              <option value="">
                AI 判断改法
              </option>
              <option value="edit">
                局部修改
              </option>
              <option value="regenerate">
                整张重画
              </option>
            </select>
            <input
              v-model.number="reviseN"
              type="number"
              min="1"
              max="4"
              class="input input-bordered input-sm w-16"
            >
            <button
              class="btn btn-primary btn-sm"
              :disabled="!comment.trim() || revising"
              @click="revise"
            >
              {{ revising ? 'AI 理解中...' : '按留言修改' }}
            </button>
          </div>
          <div
            v-if="revised"
            class="revised"
          >
            <p><b>AI 理解：</b>{{ revised.summary }}</p>
            <p><b>改法：</b>{{ revised.mode === 'regenerate' ? '整张重画' : '局部修改' }}</p>
            <p class="muted">
              {{ revised.instruction }}
            </p>
          </div>
          <batch-progress
            :batch="reviseBatch"
            @done="$emit('changed')"
          />
        </div>

        <div class="flex flex-col gap-2">
          <h4 class="side-title">
            局部重画
          </h4>
          <textarea
            v-model="instruction"
            class="textarea textarea-bordered textarea-sm"
            placeholder="补充修改说明（可选），例如：导管改为从右口角引出，白色胶布横贴两颊"
          />
          <div class="row">
            <label class="muted">张数</label>
            <input
              v-model.number="editN"
              type="number"
              min="1"
              max="4"
              class="input input-bordered input-sm w-20"
            >
            <button
              class="btn btn-primary btn-sm"
              @click="edit"
            >
              按未解决的标注重画
            </button>
          </div>
          <batch-progress
            :batch="editBatch"
            @done="$emit('changed')"
          />
        </div>
      </div>
    </div>
  </modal-shell>
</template>

<script>
import api from '@/api/studio';
import { ISSUES } from '@/utils/labels';
import ModalShell from './ModalShell.vue';
import BatchProgress from './BatchProgress.vue';

export default {
  name: 'ReviewDialog',
  components: { ModalShell, BatchProgress },
  props: {
    candidateId: { type: [Number, String], default: null },
  },
  data() {
    return { c: null, shot: null, examples: [], compare: null, drafts: [], temp: null, start: null, instruction: '', editN: 1, editBatch: null, ISSUES,
      comment: '', reviseMode: '', reviseN: 1, revised: null, reviseBatch: null, revising: false };
  },
  computed: {
    checklist() {
      return (this.shot && this.shot.checklist) || [];
    },
  },
  watch: {
    candidateId: {
      immediate: true,
      async handler(id) {
        this.c = null;
        this.shot = null;
        this.drafts = [];
        this.editBatch = null;
        this.instruction = '';
        this.comment = '';
        this.revised = null;
        this.reviseBatch = null;
        if (!id) return;
        try {
          const c = await api.candidate(id);
          this.shot = c.shot ? await api.shot(c.shot) : null;
          this.examples = c.shot ? await api.shotExamples(c.shot) : [];
          this.compare = null;
          this.c = c;
        } catch (e) {
          this.$message.error(e.message);
          this.$emit('close');
        }
      },
    },
  },
  mounted() {
    this.onMove = (e) => {
      if (!this.start) return;
      const p = this.pos(e);
      this.temp = this.rect(this.start, p);
    };
    this.onUp = (e) => {
      if (!this.start) return;
      const b = this.rect(this.start, this.pos(e));
      this.start = null;
      this.temp = null;
      if (b.w > 0.01 && b.h > 0.01) this.drafts.push({ ...b, issue_type: 'other', note: '' });
    };
    window.addEventListener('mousemove', this.onMove);
    window.addEventListener('mouseup', this.onUp);
  },
  beforeDestroy() {
    window.removeEventListener('mousemove', this.onMove);
    window.removeEventListener('mouseup', this.onUp);
  },
  methods: {
    close() {
      this.$emit('close');
    },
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
    },
    boxStyle(a) {
      return { left: `${a.x * 100}%`, top: `${a.y * 100}%`, width: `${a.w * 100}%`, height: `${a.h * 100}%` };
    },
    async toggleLock() {
      try {
        const locking = !this.c.locked;
        await api.lockCandidate(this.c.id, locking);
        this.$message.success(locking ? '已定稿' : '已取消定稿');
        this.$emit('changed');
        this.close();
      } catch (e) {
        this.$message.error(e.message);
      }
    },
    async toggleReject() {
      try {
        await api.saveCandidate(this.c.id, { rejected: !this.c.rejected });
        this.$emit('changed');
        this.close();
      } catch (e) {
        this.$message.error(e.message);
      }
    },
    async setCheck(i, val) {
      // 先在本地累积（连续快速勾选时不会互相覆盖），再把完整结果存到后端
      const r = { ...(this.c.checklist_result || {}), [i]: val };
      this.c = { ...this.c, checklist_result: r };
      try {
        await api.saveCandidate(this.c.id, { checklist_result: this.c.checklist_result });
      } catch (e) {
        this.$message.error(e.message);
      }
    },
    async saveDraft(i) {
      const d = this.drafts[i];
      try {
        const a = await api.addAnnotation(this.c.id, { x: d.x, y: d.y, w: d.w, h: d.h, issue_type: d.issue_type, note: d.note });
        this.c.annotations.push(a);
        this.drafts.splice(i, 1);
      } catch (e) {
        this.$message.error(e.message);
      }
    },
    async removeAnn(a) {
      try {
        await api.deleteAnnotation(a.id);
        this.c.annotations = this.c.annotations.filter((x) => x.id !== a.id);
      } catch (e) {
        this.$message.error(e.message);
      }
    },
    async revise() {
      this.revising = true;
      try {
        const r = await api.reviseCandidate(this.c.id, { comment: this.comment, mode: this.reviseMode, n: this.reviseN });
        this.revised = r.refined;
        this.reviseBatch = r.batch;
        this.$message.success('已按留言提交修改');
      } catch (e) {
        this.$message.error(e.message);
      } finally {
        this.revising = false;
      }
    },
    async edit() {
      try {
        this.editBatch = await api.editCandidate(this.c.id, { instruction: this.instruction, n: this.editN });
        this.$message.success('已提交局部重画');
      } catch (e) {
        this.$message.error(e.message);
      }
    },
  },
};
</script>

<style scoped>
.revised {
  font-size: 0.8rem;
  line-height: 1.5;
  background: var(--color-base-200, #f4f4f5);
  border-radius: 6px;
  padding: 0.5rem 0.6rem;
}
.review-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.7fr) minmax(300px, 1fr);
  gap: 1.25rem;
}
.canvas-wrap {
  position: relative;
  border-radius: 12px;
  overflow: hidden;
  user-select: none;
}
.canvas-wrap img {
  width: 100%;
  display: block;
}
.compare-banner {
  position: absolute;
  left: 50%;
  top: 0.6rem;
  transform: translateX(-50%);
  z-index: 3;
  background: rgba(15, 23, 42, 0.85);
  color: #fff;
  font-size: 0.8rem;
  padding: 0.3rem 0.8rem;
  border-radius: 999px;
  cursor: pointer;
  white-space: nowrap;
}
.compare-strip {
  display: flex;
  align-items: center;
  gap: 0.4rem;
  margin-top: 0.5rem;
  flex-wrap: wrap;
}
.compare-strip img {
  width: 96px;
  aspect-ratio: 16 / 9;
  object-fit: cover;
  border-radius: 6px;
  cursor: pointer;
  border: 2px solid transparent;
}
.compare-strip img.active {
  border-color: #14b8a6;
}
.zone {
  position: absolute;
  border: 2px dashed rgba(234, 179, 8, 0.8);
  background: rgba(234, 179, 8, 0.08);
  pointer-events: none;
}
.layer {
  position: absolute;
  inset: 0;
  cursor: crosshair;
}
.box {
  position: absolute;
  border: 2px solid #ef4444;
  background: rgba(239, 68, 68, 0.1);
}
.box.resolved {
  border-color: #22c55e;
  background: rgba(34, 197, 94, 0.08);
}
.box.draft {
  border-style: dashed;
  border-color: #f59e0b;
}
.box span {
  position: absolute;
  top: -1.4rem;
  left: -2px;
  font-size: 0.72rem;
  background: #ef4444;
  color: #fff;
  padding: 0 0.35rem;
  border-radius: 4px;
  white-space: nowrap;
}
.box.draft span {
  background: #f59e0b;
}
.box.resolved span {
  background: #22c55e;
}
.side {
  display: flex;
  flex-direction: column;
  gap: 1.1rem;
  max-height: 78vh;
  overflow: auto;
  padding-right: 0.25rem;
}
.side-title {
  font-weight: 600;
  font-size: 0.9rem;
  margin-bottom: 0.4rem;
}
.check-row {
  display: flex;
  gap: 0.5rem;
  align-items: flex-start;
  font-size: 0.85rem;
  padding: 0.2rem 0;
}
.ann-row {
  font-size: 0.85rem;
  margin-bottom: 0.3rem;
}
.draft-card {
  display: flex;
  flex-direction: column;
  gap: 0.4rem;
  padding: 0.6rem;
  border-radius: 12px;
  background: rgba(245, 158, 11, 0.08);
  margin-bottom: 0.5rem;
}
.ref-list {
  font-size: 0.8rem;
  margin-top: 0.5rem;
  padding-left: 1rem;
  list-style: disc;
}
@media (max-width: 900px) {
  .review-grid {
    grid-template-columns: 1fr;
  }
}
</style>
