<template>
  <div
    ref="root"
    class="player"
    :class="{ 'with-ui': showUi }"
    tabindex="0"
    @keydown="onKey"
  >
    <!-- 模拟游戏顶栏 -->
    <header
      v-if="showUi"
      class="g-topbar"
    >
      <div class="g-brand">
        <span class="g-mark" />
        <b>临床镜像</b><i class="g-sep" /><span class="g-surgery">{{ kase ? (kase.surgery || kase.title) : '' }}</span>
      </div>
      <div class="g-top-right">
        <span class="g-chip">{{ cur ? `${cur.phase} · ${cur.node_name}${cur.question_number ? ' · 第 ' + cur.question_number + ' 题' : ''}` : '' }}</span>
        <span class="g-icon">⏸</span><span class="g-icon">☰</span><span class="g-icon">🔊</span><span class="g-icon">↺</span>
        <span class="g-teach">ⓘ 教学模拟 · 非真实患者</span>
      </div>
    </header>

    <!-- 画面 -->
    <div class="stage-area">
      <div
        class="stage"
        @click="showUi ? null : next()"
      >
        <img
          v-if="view.url"
          :key="view.url"
          :src="view.url"
          class="stage-img"
        >
        <div
          v-else
          class="stage-empty"
        >
          这个画面还没有{{ SOURCE_LABEL[source] }}图片
        </div>

        <template v-if="showUi && cur">
          <nav class="g-sidenav">
            <span v-for="t in ['病例', '麻醉', '检验', '用药']" :key="t"><i />{{ t }}</span>
          </nav>

          <section
            v-if="vitals"
            class="g-monitor"
            :class="{ alarm: vitals.alarm }"
          >
            <div class="g-mon-head">
              <span>病例监护 · 示意</span><span class="g-alarm">{{ vitals.alarm || '—' }}</span>
            </div>
            <div
              v-for="row in vitalRows"
              :key="row.k"
              class="g-vrow"
            >
              <svg
                class="g-wave"
                viewBox="0 0 120 24"
                preserveAspectRatio="none"
              ><path
                :d="row.wave"
                :stroke="row.color"
              /></svg>
              <div class="g-vnum">
                <label>{{ row.label }}</label><b :style="{ color: row.color }">{{ row.value }}</b>
              </div>
            </div>
          </section>

          <section class="g-quiz">
            <div class="g-quiz-head">
              <span>◎ 当前考题</span>
              <span class="g-round">{{ cur.question_number ? `第 ${cur.question_number} / ${totalQuestions} 题` : '节点画面' }}</span>
            </div>
            <div class="g-quiz-meta">
              <span>节点 {{ nodeIndex + 1 }} / {{ nodeCount }} · {{ cur.node_name }}</span>
              <span>{{ cur.phase }}</span>
            </div>
            <div class="g-quiz-body">
              <div class="g-loc">
                {{ locationLabel }}
              </div>
              <div class="g-speaker">
                带教老师
              </div>
              <p class="g-qtext">
                {{ cur.question_text || firstLine(cur.description) || '（本节点没有考题，展示节点场景）' }}
              </p>
              <div class="g-label">
                作答记录
              </div>
              <div class="g-answer">
                写下你的判断与理由
              </div>
            </div>
            <div class="g-quiz-actions">
              <span class="g-btn primary">提交本轮作答</span>
              <div class="g-row">
                <span class="g-btn danger">模拟失败</span><span class="g-btn">模拟通过</span>
              </div>
            </div>
          </section>
        </template>

        <template v-if="showZones">
          <div class="zone zone-lt">
            监护区 30%×40%
          </div>
          <div class="zone zone-r">
            答题栏 33%
          </div>
        </template>

        <div
          v-if="cur && !showUi"
          class="caption"
        >
          <b>{{ cur.phase }} · {{ cur.node_name }}</b>
          <span v-if="cur.question_number"> · 第 {{ cur.question_number }} 题：{{ cur.question_text }}</span>
        </div>
        <div
          v-if="cur"
          class="source-tag"
          :class="'src-' + view.kind"
        >
          {{ view.label }}<template v-if="view.total > 1">
            （{{ variantIdx + 1 }}/{{ view.total }}<a @click.stop="cycleVariant">换一张</a>）
          </template>
        </div>
      </div>
    </div>

    <!-- 模拟游戏时间轴 -->
    <footer
      v-if="showUi"
      class="g-timeline"
    >
      <div
        v-for="(n, i) in nodes"
        :key="n.order"
        class="g-tnode"
        :class="{ done: i < nodeIndex, now: i === nodeIndex }"
        @click="goNode(n)"
      >
        <i /><span>{{ n.node_name }}</span>
      </div>
    </footer>

    <!-- 播放控制（工坊自己的，不属于游戏界面） -->
    <div class="controls">
      <button
        class="c-btn"
        title="返回病例"
        @click="back"
      >
        ← 返回
      </button>
      <span class="c-sep" />
      <button
        class="c-btn"
        title="第一张（Home）"
        @click="go(0)"
      >
        ⏮
      </button>
      <button
        class="c-btn"
        title="上一张（←）"
        @click="prev"
      >
        ◀
      </button>
      <button
        class="c-btn c-play"
        :title="playing ? '暂停（空格）' : '播放（空格）'"
        @click="togglePlay"
      >
        {{ playing ? '⏸ 暂停' : '▶ 播放' }}
      </button>
      <button
        class="c-btn"
        title="下一张（→）"
        @click="next"
      >
        ▶
      </button>
      <span class="c-count">{{ idx + 1 }} / {{ shots.length }}</span>
      <select
        v-model.number="interval"
        class="c-select"
        title="自动播放间隔"
      >
        <option :value="3">
          每 3 秒
        </option>
        <option :value="5">
          每 5 秒
        </option>
        <option :value="8">
          每 8 秒
        </option>
      </select>
      <span class="c-sep" />
      <select
        v-model="source"
        class="c-select"
        title="显示哪种图"
      >
        <option
          v-for="(label, k) in SOURCE_LABEL"
          :key="k"
          :value="k"
        >
          {{ label }}
        </option>
      </select>
      <button
        class="c-btn"
        :class="{ on: showUi }"
        title="开 / 关模拟游戏界面（G）"
        @click="showUi = !showUi"
      >
        🎮 游戏界面
      </button>
      <button
        class="c-btn"
        :class="{ on: showZones }"
        title="显示游戏遮挡区（Z）"
        @click="showZones = !showZones"
      >
        ▦ 遮挡区
      </button>
      <span class="c-sep" />
      <button
        class="c-btn"
        :disabled="!view.candidateId"
        title="打开审核：核对清单、框选问题、定稿"
        @click="reviewId = view.candidateId"
      >
        ✎ 审核这张
      </button>
      <button
        class="c-btn"
        title="去这个节点的画布"
        @click="openCanvas"
      >
        ⧉ 画布
      </button>
      <button
        class="c-btn"
        title="全屏（F）"
        @click="toggleFullscreen"
      >
        ⛶
      </button>
      <button
        class="c-btn"
        :class="{ on: showStrip }"
        title="显示 / 隐藏缩略图"
        @click="showStrip = !showStrip"
      >
        ▤
      </button>
    </div>
    <div
      v-if="showStrip"
      ref="strip"
      class="strip"
    >
      <div
        v-for="(s, i) in shots"
        :key="s.id"
        class="strip-item"
        :class="{ now: i === idx, locked: s.status === 'locked' }"
        :title="`${s.phase} · ${s.node_name}${s.question_number ? ' · q' + s.question_number : ''}`"
        @click="go(i)"
      >
        <img
          v-if="thumbOf(s)"
          :src="thumbOf(s)"
          loading="lazy"
        >
        <span>{{ s.question_number ? 'q' + String(s.question_number).padStart(2, '0') : s.node_name }}</span>
      </div>
    </div>

    <review-dialog
      :candidate-id="reviewId"
      @close="reviewId = null"
      @changed="reload"
    />
  </div>
</template>

<script>
import api from '@/api/studio';
import ReviewDialog from '@/components/studio/ReviewDialog.vue';
import { groupNodes } from '@/utils/labels';

const SOURCE_LABEL = {
  auto: '自动：定稿 > 候选 > 草图 > 游戏原图',
  locked: '只看定稿',
  candidate: '最新候选图',
  draft: '拼版草图',
  game: '游戏原图（healthcaregame）',
};

// 示意用的监护数值（游戏病例数据里没有逐节点生命体征）
const VITALS = {
  entry: { hr: 82, spo2: 98, co2: null, bp: '138/82', map: 101 },
  induction: { hr: 68, spo2: 100, co2: 36, bp: '102/60', map: 74 },
  surgery: { hr: 76, spo2: 100, co2: 35, bp: '112/68', map: 83 },
  bloodloss: { hr: 112, spo2: 98, co2: 31, bp: '78/45', map: 56, alarm: '低血压' },
  shock: { hr: 128, spo2: 95, co2: 28, bp: '66/38', map: 47, alarm: '严重低血压' },
  icu: { hr: 88, spo2: 98, co2: 36, bp: '118/70', map: 86 },
};
const WAVES = {
  ecg: 'M0 14 L18 14 L21 12 L24 14 L30 14 L32 3 L35 21 L38 14 L60 14 L63 12 L66 14 L72 14 L74 3 L77 21 L80 14 L102 14 L105 12 L108 14 L114 14 L116 3 L119 21',
  pleth: 'M0 18 C8 18 10 5 16 6 C22 7 22 14 28 14 C34 14 36 18 40 18 C48 18 50 5 56 6 C62 7 62 14 68 14 C74 14 76 18 80 18 C88 18 90 5 96 6 C102 7 102 14 108 14 C114 14 116 18 120 18',
  co2: 'M0 20 L8 20 L10 7 L28 6 L30 20 L40 20 L42 7 L60 6 L62 20 L72 20 L74 7 L92 6 L94 20 L104 20 L106 7 L120 6',
};

export default {
  name: 'CasePlayer',
  components: { ReviewDialog },
  data() {
    return {
      kase: null, shots: [], cands: {}, examples: {}, idx: 0, variantIdx: 0,
      source: 'auto', showUi: true, showZones: false, showStrip: true,
      playing: false, interval: 5, timer: null, reviewId: null, SOURCE_LABEL,
    };
  },
  computed: {
    cur() {
      return this.shots[this.idx] || null;
    },
    nodes() {
      return groupNodes(this.shots);
    },
    nodeCount() {
      return this.nodes.length;
    },
    nodeIndex() {
      return this.cur ? this.nodes.findIndex((n) => n.order === this.cur.node_order) : 0;
    },
    totalQuestions() {
      return this.shots.filter((s) => s.question_number).length;
    },
    locationLabel() {
      const map = { ward: '病房床旁', preparation: '手术室 · 麻醉准备', office: '麻醉科办公室', entry: '手术室 · 入室', induction: '手术室 · 麻醉诱导', surgery: '手术室 · 术中', bloodloss: '手术室 · 术中出血', shock: '手术室 · 术中', icu: 'ICU' };
      return (this.cur && map[this.cur.scene_key]) || (this.cur ? this.cur.node_name : '');
    },
    vitals() {
      return this.cur && this.cur.phase !== '术前' ? VITALS[this.cur.scene_key] || null : null;
    },
    vitalRows() {
      const v = this.vitals;
      if (!v) return [];
      const rows = [
        { k: 'hr', label: 'HR 次/分', value: v.hr, color: '#3ce57b', wave: WAVES.ecg },
        { k: 'spo2', label: 'SpO₂ %', value: v.spo2, color: '#38d8ff', wave: WAVES.pleth },
      ];
      if (v.co2) rows.push({ k: 'co2', label: 'EtCO₂ mmHg', value: v.co2, color: '#ffd84d', wave: WAVES.co2 });
      rows.push({ k: 'bp', label: 'NIBP mmHg', value: `${v.bp} (${v.map})`, color: '#ff6f7d', wave: 'M0 12 L120 12' });
      return rows;
    },
    /** 当前画面要显示的图：按来源挑选，同类有多张时可「换一张」 */
    view() {
      const s = this.cur;
      if (!s) return { url: '', label: '', kind: 'none', total: 0 };
      const cands = (this.cands[s.id] || []).filter((c) => c.status === 'ok' && !c.rejected);
      const locked = cands.filter((c) => c.locked);
      const game = this.examples[s.id] || [];
      const pick = (list, kind, label, toItem) => {
        if (!list.length) return null;
        const item = list[this.variantIdx % list.length];
        return { ...toItem(item), kind, label, total: list.length };
      };
      const fromCand = (c) => ({ url: c.image_url, candidateId: c.id });
      const options = {
        locked: () => pick(locked, 'locked', '定稿', fromCand),
        candidate: () => pick(cands, 'candidate', cands[0] && cands[0].batch_provider === 'healthcaregame' ? '候选图（游戏原图）' : '候选图', fromCand),
        draft: () => (s.draft_url ? { url: s.draft_url, kind: 'draft', label: '拼版草图', total: 1 } : null),
        game: () => pick(game, 'game', '游戏原图', (l) => ({ url: l.image_url })),
      };
      const order = this.source === 'auto' ? ['locked', 'candidate', 'draft', 'game'] : [this.source];
      for (const k of order) {
        const r = options[k]();
        if (r) return r;
      }
      return { url: '', label: '无图', kind: 'none', total: 0 };
    },
  },
  watch: {
    idx() {
      this.variantIdx = 0;
      this.$nextTick(() => {
        const el = this.$refs.strip && this.$refs.strip.children[this.idx];
        if (el) el.scrollIntoView({ block: 'nearest', inline: 'center', behavior: 'smooth' });
      });
    },
    interval() {
      if (this.playing) this.startTimer();
    },
  },
  async created() {
    await this.load();
    const start = Number(this.$route.query.shot);
    if (start) {
      const i = this.shots.findIndex((s) => s.id === start);
      if (i >= 0) this.idx = i;
    }
  },
  mounted() {
    this.$refs.root.focus();
  },
  beforeDestroy() {
    this.stopTimer();
  },
  methods: {
    firstLine(t) {
      return (t || '').split('\n')[0];
    },
    async load() {
      try {
        const id = this.$route.params.id;
        const [kase, shots] = await Promise.all([api.case(id), api.shots(id)]);
        this.kase = kase;
        document.title = `模拟游戏流程 · ${kase.code}`;
        this.shots = shots.slice().sort((a, b) => a.node_order - b.node_order || (a.question_number || 0) - (b.question_number || 0));
        await this.loadMedia();
      } catch (e) {
        this.$message.error(`加载失败：${e.message}`);
      }
    },
    async loadMedia() {
      const pairs = await Promise.all(this.shots.map(async (s) => {
        const [c, ex] = await Promise.all([api.shotCandidates(s.id), api.shotExamples(s.id)]);
        return [s.id, c, ex];
      }));
      const cands = {};
      const examples = {};
      pairs.forEach(([id, c, ex]) => {
        cands[id] = c;
        examples[id] = ex;
      });
      this.cands = cands;
      this.examples = examples;
    },
    async reload() {
      const shots = await api.shots(this.$route.params.id);
      this.shots = shots.slice().sort((a, b) => a.node_order - b.node_order || (a.question_number || 0) - (b.question_number || 0));
      if (this.cur) this.$set(this.cands, this.cur.id, await api.shotCandidates(this.cur.id));
    },
    thumbOf(s) {
      return (s.locked_candidates[0] || {}).thumbnail_url || s.draft_url || ((this.examples[s.id] || [])[0] || {}).thumbnail_url || '';
    },
    go(i) {
      this.idx = Math.max(0, Math.min(this.shots.length - 1, i));
    },
    next() {
      if (this.idx >= this.shots.length - 1) {
        this.stopTimer();
        return;
      }
      this.go(this.idx + 1);
    },
    prev() {
      this.go(this.idx - 1);
    },
    goNode(n) {
      const i = this.shots.findIndex((s) => s.node_order === n.order);
      if (i >= 0) this.go(i);
    },
    cycleVariant() {
      this.variantIdx += 1;
    },
    togglePlay() {
      if (this.playing) this.stopTimer();
      else {
        if (this.idx >= this.shots.length - 1) this.go(0);
        this.startTimer();
      }
    },
    startTimer() {
      clearInterval(this.timer);
      this.playing = true;
      this.timer = setInterval(() => this.next(), this.interval * 1000);
    },
    stopTimer() {
      clearInterval(this.timer);
      this.timer = null;
      this.playing = false;
    },
    toggleFullscreen() {
      if (document.fullscreenElement) document.exitFullscreen();
      else if (this.$refs.root.requestFullscreen) this.$refs.root.requestFullscreen();
    },
    onKey(e) {
      if (this.reviewId || e.target.tagName === 'SELECT') return;
      const k = e.key;
      if (k === 'ArrowRight' || k === 'PageDown') { e.preventDefault(); this.next(); }
      else if (k === 'ArrowLeft' || k === 'PageUp') { e.preventDefault(); this.prev(); }
      else if (k === ' ') { e.preventDefault(); this.togglePlay(); }
      else if (k === 'Home') this.go(0);
      else if (k === 'End') this.go(this.shots.length - 1);
      else if (k === 'g' || k === 'G') this.showUi = !this.showUi;
      else if (k === 'z' || k === 'Z') this.showZones = !this.showZones;
      else if (k === 'f' || k === 'F') this.toggleFullscreen();
    },
    back() {
      this.$router.push({ name: 'CaseDetail', params: { id: this.$route.params.id } });
    },
    openCanvas() {
      if (this.cur) this.$router.push({ name: 'NodeCanvas', params: { id: this.$route.params.id, order: this.cur.node_order } });
    },
  },
};
</script>

<style scoped>
.player {
  --bg: #04121a;
  --glass: rgba(6, 28, 38, 0.78);
  --line: rgba(80, 220, 230, 0.22);
  --txt: #e6f6fa;
  --muted: #a6c7d1;
  --teal: #2fd6d0;
  position: fixed;
  inset: 0;
  display: flex;
  flex-direction: column;
  background: var(--bg);
  color: var(--txt);
  font-family: 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei', system-ui, sans-serif;
  outline: none;
  overflow: hidden;
}

/* ---------- 画面 ---------- */
.stage-area {
  flex: 1;
  min-height: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  container-type: size;
}
.stage {
  position: relative;
  aspect-ratio: 16 / 9;
  width: min(100cqw, calc(100cqh * 16 / 9));
  container-type: inline-size;
  overflow: hidden;
  background: #000;
  cursor: pointer;
}
.with-ui .stage {
  cursor: default;
}
.stage-img {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  object-fit: cover;
  animation: fade 0.35s ease;
}
@keyframes fade {
  from { opacity: 0.2; }
  to { opacity: 1; }
}
.stage-empty {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--muted);
  font-size: 1.4cqw;
}
.caption {
  position: absolute;
  left: 2cqw;
  bottom: 1.6cqw;
  max-width: 70%;
  background: rgba(0, 0, 0, 0.55);
  padding: 0.6cqw 1cqw;
  border-radius: 0.6cqw;
  font-size: 1.05cqw;
  line-height: 1.5;
}
.source-tag {
  position: absolute;
  right: 1cqw;
  bottom: 1cqw;
  z-index: 9;
  font-size: 0.85cqw;
  padding: 0.25cqw 0.7cqw;
  border-radius: 99px;
  background: rgba(0, 0, 0, 0.6);
  color: #fff;
}
.with-ui .source-tag {
  right: 28cqw;
}
.source-tag a {
  margin-left: 0.5cqw;
  color: var(--teal);
  cursor: pointer;
  text-decoration: underline;
}
.src-locked { background: rgba(22, 163, 74, 0.85); }
.src-game { background: rgba(37, 99, 235, 0.85); }
.src-draft { background: rgba(217, 119, 6, 0.85); }
.zone {
  position: absolute;
  border: 2px dashed rgba(250, 204, 21, 0.9);
  background: rgba(250, 204, 21, 0.1);
  color: #fde047;
  font-size: 0.9cqw;
  padding: 0.4cqw;
  pointer-events: none;
  z-index: 8;
}
.zone-lt { left: 0; top: 0; width: 30%; height: 40%; }
.zone-r { right: 0; top: 0; width: 33%; height: 100%; text-align: right; }

/* ---------- 模拟游戏界面（仿 healthcaregame） ---------- */
.g-topbar {
  height: 56px;
  flex: none;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 0 18px;
  background: linear-gradient(180deg, rgba(3, 18, 26, 0.96), rgba(3, 18, 26, 0.85));
  border-bottom: 1px solid var(--line);
}
.g-brand {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
  white-space: nowrap;
}
.g-mark {
  width: 28px;
  height: 28px;
  border-radius: 50%;
  background: radial-gradient(circle at 35% 35%, #5ff4ea, #0b8f94);
  box-shadow: 0 0 14px rgba(47, 214, 208, 0.35);
}
.g-brand b { font-size: 17px; letter-spacing: 1px; }
.g-sep { width: 1px; height: 20px; background: rgba(80, 220, 230, 0.45); }
.g-surgery { color: #d6eef3; overflow: hidden; text-overflow: ellipsis; }
.g-top-right { display: flex; align-items: center; gap: 10px; white-space: nowrap; }
.g-chip {
  padding: 4px 12px;
  border-radius: 99px;
  border: 1px solid rgba(80, 220, 230, 0.45);
  font-size: 13px;
  color: var(--txt);
}
.g-icon {
  width: 30px;
  height: 30px;
  display: grid;
  place-items: center;
  border-radius: 8px;
  border: 1px solid var(--line);
  font-size: 13px;
  opacity: 0.8;
}
.g-teach {
  font-size: 12px;
  padding: 4px 10px;
  border-radius: 99px;
  border: 1px solid var(--line);
  color: var(--muted);
}
.g-sidenav {
  position: absolute;
  left: 1cqw;
  top: 1.2cqw;
  z-index: 6;
  display: flex;
  flex-direction: column;
  gap: 0.6cqw;
  padding: 0.6cqw 0.4cqw;
  border-radius: 1cqw;
  background: var(--glass);
  border: 1px solid var(--line);
}
.g-sidenav span {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.25cqw;
  font-size: 0.75cqw;
  color: #d6eef3;
  width: 3.6cqw;
}
.g-sidenav i {
  width: 1.5cqw;
  height: 1.5cqw;
  border: 2px solid currentColor;
  border-radius: 0.35cqw;
  opacity: 0.8;
}
.g-monitor {
  position: absolute;
  left: 6.2cqw;
  top: 1.2cqw;
  z-index: 5;
  width: 21cqw;
  border-radius: 1cqw;
  background: rgba(2, 12, 18, 0.86);
  border: 1px solid var(--line);
  overflow: hidden;
}
.g-monitor.alarm {
  box-shadow: 0 0 0 2px #ff4d5e, 0 0 2cqw rgba(255, 77, 94, 0.55);
}
.g-mon-head {
  display: flex;
  justify-content: space-between;
  padding: 0.45cqw 0.8cqw;
  font-size: 0.8cqw;
  color: var(--muted);
  border-bottom: 1px solid var(--line);
}
.alarm .g-alarm { color: #ff4d5e; font-weight: 700; }
.g-vrow {
  display: grid;
  grid-template-columns: 1fr 7cqw;
  align-items: center;
  gap: 0.4cqw;
  padding: 0.25cqw 0.8cqw;
  border-bottom: 1px solid rgba(80, 220, 230, 0.08);
}
.g-wave { width: 100%; height: 1.8cqw; }
.g-wave path { fill: none; stroke-width: 1.6; }
.g-vnum { text-align: right; }
.g-vnum label { display: block; font-size: 0.65cqw; color: var(--muted); }
.g-vnum b { font-size: 1.35cqw; font-variant-numeric: tabular-nums; }
.g-quiz {
  position: absolute;
  right: 1cqw;
  top: 1.2cqw;
  bottom: 1.2cqw;
  z-index: 6;
  width: 26cqw;
  display: flex;
  flex-direction: column;
  border-radius: 1cqw;
  background: rgba(8, 36, 48, 0.86);
  border: 1px solid var(--line);
  overflow: hidden;
}
.g-quiz-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0.9cqw 1cqw 0.5cqw;
  font-size: 1.05cqw;
  font-weight: 700;
}
.g-round { font-size: 0.85cqw; color: #ffc85a; font-weight: 600; }
.g-quiz-meta {
  display: flex;
  justify-content: space-between;
  padding: 0 1cqw 0.6cqw;
  font-size: 0.75cqw;
  color: var(--muted);
  border-bottom: 1px solid var(--line);
}
.g-quiz-body {
  flex: 1;
  min-height: 0;
  overflow: auto;
  padding: 0.9cqw 1cqw;
}
.g-loc { font-size: 0.75cqw; color: var(--muted); }
.g-speaker { margin-top: 0.6cqw; font-size: 0.8cqw; color: var(--teal); }
.g-qtext {
  margin-top: 0.3cqw;
  font-size: 1.1cqw;
  font-weight: 700;
  line-height: 1.55;
  white-space: pre-wrap;
}
.g-label { margin-top: 1cqw; font-size: 0.8cqw; color: var(--teal); }
.g-answer {
  margin-top: 0.4cqw;
  height: 5.5cqw;
  border-radius: 0.6cqw;
  border: 1px solid var(--line);
  background: rgba(2, 12, 18, 0.5);
  color: var(--muted);
  font-size: 0.8cqw;
  padding: 0.6cqw;
}
.g-quiz-actions {
  padding: 0.8cqw 1cqw;
  border-top: 1px solid var(--line);
  display: flex;
  flex-direction: column;
  gap: 0.5cqw;
}
.g-row { display: flex; gap: 0.5cqw; }
.g-btn {
  flex: 1;
  text-align: center;
  padding: 0.6cqw;
  border-radius: 0.6cqw;
  border: 1px solid var(--line);
  font-size: 0.85cqw;
}
.g-btn.primary { background: linear-gradient(180deg, #2fd6d0, #14a9a8); color: #042a2d; font-weight: 700; border: none; }
.g-btn.danger { color: #ff9aa4; border-color: rgba(255, 77, 94, 0.4); }
.g-timeline {
  flex: none;
  height: 66px;
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 0 40px;
  background: linear-gradient(0deg, rgba(3, 16, 22, 0.98), rgba(3, 16, 22, 0.9));
  border-top: 1px solid var(--line);
  overflow-x: auto;
}
.g-tnode {
  flex: 1;
  min-width: 90px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  cursor: pointer;
  position: relative;
  font-size: 12px;
  color: var(--muted);
  white-space: nowrap;
}
.g-tnode::before {
  content: '';
  position: absolute;
  top: 6px;
  left: -50%;
  right: 50%;
  height: 2px;
  background: rgba(80, 220, 230, 0.25);
}
.g-tnode:first-child::before { display: none; }
.g-tnode i {
  position: relative;
  z-index: 1;
  width: 14px;
  height: 14px;
  border-radius: 50%;
  background: #0b2a35;
  border: 2px solid rgba(80, 220, 230, 0.45);
}
.g-tnode.done i { background: var(--teal); border-color: var(--teal); }
.g-tnode.now i { background: #ffc85a; border-color: #ffc85a; box-shadow: 0 0 12px #ffc85a; }
.g-tnode.now { color: #ffc85a; }

/* ---------- 工坊播放控制 ---------- */
.controls {
  flex: none;
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 8px 14px;
  background: #0b1a22;
  border-top: 1px solid rgba(148, 163, 184, 0.2);
  flex-wrap: wrap;
}
.c-btn {
  height: 32px;
  padding: 0 12px;
  border-radius: 8px;
  border: 1px solid rgba(148, 163, 184, 0.3);
  background: rgba(255, 255, 255, 0.04);
  color: #e2e8f0;
  font-size: 13px;
  white-space: nowrap;
}
.c-btn:hover:not(:disabled) { border-color: var(--teal); }
.c-btn:disabled { opacity: 0.4; cursor: default; }
.c-btn.on { background: rgba(47, 214, 208, 0.2); border-color: var(--teal); }
.c-play { background: #14b8a6; border-color: #14b8a6; color: #032326; font-weight: 700; min-width: 86px; }
.c-count { min-width: 64px; text-align: center; font-variant-numeric: tabular-nums; color: var(--muted); font-size: 13px; }
.c-select {
  height: 32px;
  border-radius: 8px;
  border: 1px solid rgba(148, 163, 184, 0.3);
  background: #0f2530;
  color: #e2e8f0;
  font-size: 13px;
  padding: 0 6px;
}
.c-sep { width: 1px; height: 20px; background: rgba(148, 163, 184, 0.25); margin: 0 4px; }
.strip {
  flex: none;
  display: flex;
  gap: 6px;
  padding: 6px 14px 10px;
  background: #0b1a22;
  overflow-x: auto;
}
.strip-item {
  flex: none;
  width: 112px;
  cursor: pointer;
  border-radius: 6px;
  overflow: hidden;
  border: 2px solid transparent;
  background: #132a35;
  position: relative;
}
.strip-item img { width: 100%; aspect-ratio: 16 / 9; object-fit: cover; display: block; }
.strip-item span {
  display: block;
  font-size: 11px;
  padding: 2px 4px;
  color: #cbd5e1;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.strip-item.locked::after {
  content: '定稿';
  position: absolute;
  top: 3px;
  left: 3px;
  font-size: 10px;
  background: #16a34a;
  color: #fff;
  padding: 0 4px;
  border-radius: 4px;
}
.strip-item.now { border-color: #ffc85a; }
</style>
