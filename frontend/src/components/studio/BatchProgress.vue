<template>
  <div
    v-if="current"
    class="batch-progress"
  >
    <div class="row">
      <span class="muted">#{{ current.id }} {{ current.kind_label }} · {{ current.status_label }} {{ current.progress }}/{{ current.n }}</span>
    </div>
    <div class="progress-line">
      <i :style="{ width: pct + '%' }" />
    </div>
    <div
      v-if="current.error"
      class="muted"
    >
      {{ current.error }}
    </div>
  </div>
</template>

<script>
import { watchBatch } from '@/api/studio';

const DONE_TEXT = { done: '完成', partial: '部分失败（其余结果已保留）', failed: '失败', error: '连接中断' };

export default {
  name: 'BatchProgress',
  props: {
    batch: { type: Object, default: null },
  },
  data() {
    return { current: this.batch, stop: null };
  },
  computed: {
    pct() {
      return this.current ? Math.round((this.current.progress / Math.max(1, this.current.n)) * 100) : 0;
    },
  },
  watch: {
    batch: {
      immediate: true,
      handler(b) {
        if (this.stop) this.stop();
        this.stop = null;
        this.current = b;
        if (!b || !['queued', 'running'].includes(b.status)) return;
        this.$store.commit('studio/BATCH_DELTA', 1);
        this.stop = watchBatch(b.id, {
          onProgress: (nb) => {
            this.current = nb;
          },
          onDone: (st) => {
            this.$store.commit('studio/BATCH_DELTA', -1);
            this.stop = null;
            const msg = `生成任务 #${b.id} ${DONE_TEXT[st] || st}`;
            if (st === 'failed' || st === 'error') this.$message.error(msg);
            else this.$message.success(msg);
            this.$emit('done', st);
          },
        });
      },
    },
  },
  beforeDestroy() {
    if (this.stop) {
      this.stop();
      this.$store.commit('studio/BATCH_DELTA', -1);
    }
  },
};
</script>

<style scoped>
.batch-progress {
  display: flex;
  flex-direction: column;
  gap: 0.3rem;
  min-width: 180px;
}
</style>
