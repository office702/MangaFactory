<template>
  <modal-shell
    :open="!!shot"
    :title="shot ? `动态视频 · ${title}` : ''"
    width="980px"
    @close="$emit('close')"
  >
    <template v-if="shot">
      <div
        v-if="info && !info.available"
        class="muted"
      >
        未配置 QWEN_API_KEY（写在仓库根目录的 .env.local 后重启服务），暂时不能生成视频。
      </div>
      <template v-else-if="info">
        <div class="muted mb-2">
          用一张定稿画面作首帧，生成一段短视频。视频按秒计费，480P 最便宜，建议先用 480P 试效果。
        </div>
        <div class="vd-frames">
          <div
            v-for="c in frames"
            :key="c.id"
            class="vd-frame"
            :class="{ 'is-picked': form.candidate_id === c.id }"
            @click="form.candidate_id = c.id"
          >
            <img :src="c.thumbnail_url || c.image_url">
          </div>
          <div
            v-if="!frames.length"
            class="thumb-empty"
          >
            这个画面还没有定稿图：先在「⑦ 审核定稿」里定稿一张
          </div>
        </div>
        <div class="row mt-3 vd-row">
          <select
            v-model="form.model"
            class="select select-bordered select-sm"
            title="视频模型"
          >
            <option
              v-for="m in info.models"
              :key="m.name"
              :value="m.name"
            >
              {{ m.label }}
            </option>
          </select>
          <select
            v-model="form.resolution"
            class="select select-bordered select-sm"
            title="分辨率"
          >
            <option
              v-for="r in info.resolutions"
              :key="r"
              :value="r"
            >
              {{ r }}
            </option>
          </select>
          <select
            v-model="form.ratio"
            class="select select-bordered select-sm"
            title="画幅"
          >
            <option
              v-for="r in info.ratios"
              :key="r"
              :value="r"
            >
              {{ r === 'adaptive' ? '画幅跟随首帧' : r }}
            </option>
          </select>
          <label class="muted">时长</label>
          <input
            v-model.number="form.duration"
            type="number"
            min="2"
            :max="maxDuration"
            class="input input-bordered input-sm w-20"
          >
          <span class="muted">秒</span>
          <label class="muted vd-check">
            <input
              v-model="form.audio"
              type="checkbox"
              class="checkbox checkbox-xs"
            > 带声音
          </label>
        </div>
        <label class="field mt-3">
          <span>动作描述（描述镜头和人物怎么动；留空使用默认的「小幅自然动作」）</span>
          <textarea
            v-model="form.prompt"
            class="textarea textarea-bordered"
            rows="3"
            :placeholder="info.default_prompt"
          />
        </label>
        <div class="modal-action">
          <button
            class="btn btn-primary"
            :disabled="!form.candidate_id || submitting"
            @click="submit"
          >
            {{ submitting ? '提交中…' : '生成视频' }}
          </button>
        </div>
      </template>

      <div class="vd-list mt-3">
        <div
          v-for="v in clips"
          :key="v.id"
          class="vd-clip"
        >
          <video
            v-if="v.video_url"
            :src="v.video_url"
            :poster="v.poster_url"
            controls
            preload="metadata"
          />
          <div
            v-else
            class="vd-pending"
            :style="v.poster_url ? { backgroundImage: `url(${v.poster_url})` } : {}"
          >
            <span>{{ v.status_label }}…</span>
          </div>
          <div class="vd-meta">
            <div>
              <span
                class="mf-chip"
                :class="v.status === 'done' ? 'mf-chip--ok' : v.status === 'failed' ? 'mf-chip--bad' : 'mf-chip--accent'"
              >{{ v.status_label }}</span>
              <span class="muted"> #{{ v.id }} · {{ v.model }} · {{ v.params.resolution }} · {{ v.params.duration }}s</span>
            </div>
            <div
              class="muted vd-prompt"
              :title="v.prompt"
            >
              {{ v.prompt }}
            </div>
            <div
              v-if="v.error"
              class="vd-error"
            >
              {{ v.error }}
            </div>
            <div class="row mt-1">
              <a
                v-if="v.video_url"
                :href="v.video_url"
                download
                class="btn btn-ghost btn-xs"
              >下载</a>
              <button
                v-if="v.status !== 'done' && v.task_id"
                class="btn btn-ghost btn-xs"
                title="服务重启或超时后，继续查询同一个任务（不会重复扣费）"
                @click="resume(v)"
              >
                继续查询
              </button>
              <button
                class="btn btn-ghost btn-xs"
                @click="remove(v)"
              >
                删除
              </button>
            </div>
          </div>
        </div>
        <div
          v-if="!clips.length"
          class="muted"
        >
          还没有视频
        </div>
      </div>
    </template>
  </modal-shell>
</template>

<script>
import api from '@/api/studio';
import ModalShell from './ModalShell.vue';

export default {
  name: 'VideoDialog',
  components: { ModalShell },
  props: {
    shot: { type: Object, default: null },
    title: { type: String, default: '' },
  },
  data() {
    return {
      info: null, clips: [], submitting: false, timer: null,
      form: { candidate_id: null, model: '', resolution: '480P', ratio: 'adaptive', duration: 5, audio: false, prompt: '' },
    };
  },
  computed: {
    frames() {
      return (this.shot && this.shot.locked_candidates) || [];
    },
    maxDuration() {
      const m = ((this.info && this.info.models) || []).find((x) => x.name === this.form.model);
      return m ? m.max_duration : 30;
    },
    busy() {
      return this.clips.some((v) => v.status === 'queued' || v.status === 'running');
    },
  },
  watch: {
    shot: {
      immediate: true,
      handler(s) {
        this.stop();
        this.clips = [];
        if (!s) return;
        this.form.candidate_id = this.frames.length ? this.frames[0].id : null;
        this.load();
      },
    },
  },
  beforeDestroy() {
    this.stop();
  },
  methods: {
    async load() {
      try {
        if (!this.info) {
          this.info = await api.videoProviders();
          const def = this.info.models.find((m) => m.default) || this.info.models[0];
          this.form.model = def ? def.name : '';
        }
        await this.refresh();
      } catch (e) {
        this.$message.error(`加载失败：${e.message}`);
      }
    },
    async refresh() {
      if (!this.shot) return;
      this.clips = await api.shotVideos(this.shot.id);
      this.stop();
      if (this.busy) this.timer = setTimeout(() => this.refresh().catch(() => {}), 5000);
    },
    stop() {
      if (this.timer) clearTimeout(this.timer);
      this.timer = null;
    },
    async submit() {
      this.submitting = true;
      try {
        await api.createShotVideo(this.shot.id, { ...this.form });
        this.$message.success('已提交，通常 1–3 分钟完成');
        await this.refresh();
      } catch (e) {
        this.$message.error(e.message);
      } finally {
        this.submitting = false;
      }
    },
    async resume(v) {
      try {
        await api.resumeVideo(v.id);
        await this.refresh();
      } catch (e) {
        this.$message.error(e.message);
      }
    },
    async remove(v) {
      const ok = await this.$confirm(`删除视频 #${v.id}？`, '删除视频', { tone: 'warning' });
      if (!ok) return;
      try {
        await api.deleteVideo(v.id);
        await this.refresh();
      } catch (e) {
        this.$message.error(e.message);
      }
    },
  },
};
</script>

<style scoped>
.vd-frames { display: flex; gap: 8px; flex-wrap: wrap; }
.vd-frame { width: 160px; border: 2px solid transparent; border-radius: 6px; overflow: hidden; cursor: pointer; }
.vd-frame img { width: 100%; display: block; }
.vd-frame.is-picked { border-color: var(--color-primary, #4f7cff); }
.vd-row { flex-wrap: wrap; gap: 8px; align-items: center; }
.vd-check { display: inline-flex; gap: 4px; align-items: center; }
.vd-list { display: flex; flex-direction: column; gap: 12px; }
.vd-clip { display: flex; gap: 12px; align-items: flex-start; }
.vd-clip video, .vd-pending { width: 360px; aspect-ratio: 16 / 9; border-radius: 6px; background: #111; flex: none; }
.vd-pending { background-size: cover; background-position: center; display: flex; align-items: center; justify-content: center; }
.vd-pending span { background: rgba(0, 0, 0, 0.6); color: #fff; padding: 4px 10px; border-radius: 4px; }
.vd-meta { min-width: 0; flex: 1; }
.vd-prompt { display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden; }
.vd-error { color: #d33; font-size: 12px; margin-top: 4px; word-break: break-all; }
</style>
