<template>
  <div class="page-shell">
    <div class="page-header">
      <div class="page-header-main">
        <h1 class="page-title">
          模型与任务
        </h1>
        <p class="page-subtitle">
          生图模型、版面规格与生成任务。真实模型（Gemini / Seedream / FLUX Kontext 等）接入后出现在这里，API Key 写在 .env
        </p>
      </div>
      <button
        class="primary-action"
        @click="load"
      >
        <span>刷新</span>
      </button>
    </div>

    <loading-container :loading="loading">
      <div class="card-grid">
        <article
          v-for="p in providers"
          :key="p.name"
          class="data-card"
        >
          <div class="card-top">
            <div>
              <h2 class="card-title">
                {{ p.label }}
              </h2>
              <p class="card-desc">
                {{ p.name }} · {{ p.supports_mask ? '支持局部重画（蒙版）' : '指令式修改' }}
              </p>
            </div>
            <span
              v-if="p.default"
              class="status-pill status-pill--ok"
            >默认</span>
          </div>
          <div class="card-meta">
            <div class="meta-item">
              <span class="meta-label">参考图上限</span>
              <span class="meta-value">{{ p.max_references }}</span>
            </div>
            <div class="meta-item">
              <span class="meta-label">外部服务</span>
              <span class="meta-value">{{ p.external ? '是（隐私审核生效）' : '否（本地）' }}</span>
            </div>
          </div>
        </article>
        <article
          v-for="l in layouts"
          :key="'l' + l.id"
          class="data-card"
        >
          <div class="card-top">
            <div>
              <h2 class="card-title">
                版面 · {{ l.name }}
              </h2>
              <p class="card-desc">
                左上留空 {{ pct(l.left_top_clear_w) }}×{{ pct(l.left_top_clear_h) }}（监护），右侧安静 {{ pct(l.right_quiet) }}（答题栏）
              </p>
            </div>
            <span class="pill">{{ l.output_format }}</span>
          </div>
          <div class="card-meta">
            <div class="meta-item">
              <span class="meta-label">尺寸</span>
              <span class="meta-value">{{ l.width }}×{{ l.height }}</span>
            </div>
            <div class="meta-item">
              <span class="meta-label">执行方式</span>
              <span class="meta-value">{{ overview ? overview.task_runner : '' }}</span>
            </div>
          </div>
        </article>
      </div>

      <div class="section-card mt-8">
        <div class="section-head">
          <h3 class="section-title">
            生成任务
          </h3>
          <span class="muted">最近 {{ batches.length }} 个</span>
        </div>
        <table class="mf-table">
          <thead>
            <tr>
              <th>#</th>
              <th>类型</th>
              <th>对象</th>
              <th>模型</th>
              <th>进度</th>
              <th>时间</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="b in batches"
              :key="b.id"
            >
              <td>{{ b.id }}</td>
              <td>{{ b.kind_label }}</td>
              <td>
                <router-link
                  v-if="b.target && b.target.type === 'asset'"
                  class="link link-primary"
                  :to="`/assets/${b.target.id}`"
                >
                  {{ b.target.name }}
                </router-link>
                <span v-else-if="b.target">{{ b.target.name }}</span>
              </td>
              <td>{{ b.provider }}</td>
              <td style="min-width: 220px">
                <batch-progress
                  v-if="['queued', 'running'].includes(b.status)"
                  :batch="b"
                  @done="load"
                />
                <span
                  v-else
                  class="mf-chip"
                  :class="b.status === 'done' ? 'mf-chip--ok' : b.status === 'failed' ? 'mf-chip--bad' : 'mf-chip--warn'"
                >{{ b.status_label }} {{ b.progress }}/{{ b.n }}</span>
              </td>
              <td class="muted">
                {{ (b.created_at || '').slice(0, 19).replace('T', ' ') }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <div class="section-card">
        <h3 class="section-title">
          访问令牌
        </h3>
        <p class="muted">
          后端 .env 设置了 API_TOKEN 时，在这里填写同一个值（保存在本浏览器）。
        </p>
        <div class="row">
          <input
            v-model="token"
            type="password"
            class="input input-bordered input-sm w-80"
            placeholder="API Token"
          >
          <button
            class="btn btn-sm"
            @click="saveToken"
          >
            保存
          </button>
        </div>
      </div>
    </loading-container>
  </div>
</template>

<script>
import api, { getToken, setToken } from '@/api/studio';
import LoadingContainer from '@/components/common/LoadingContainer.vue';
import BatchProgress from '@/components/studio/BatchProgress.vue';

export default {
  name: 'ModelList',
  components: { LoadingContainer, BatchProgress },
  data() {
    return { loading: false, providers: [], layouts: [], batches: [], overview: null, token: getToken() };
  },
  created() {
    this.load();
  },
  methods: {
    pct(v) {
      return `${Math.round(v * 100)}%`;
    },
    async load() {
      this.loading = !this.providers.length;
      try {
        [this.providers, this.layouts, this.batches, this.overview] = await Promise.all([
          api.providers(), api.layouts(), api.batches(80), api.overview(),
        ]);
      } catch (e) {
        this.$message.error(e.message);
      } finally {
        this.loading = false;
      }
    },
    saveToken() {
      setToken(this.token.trim());
      this.$message.success('已保存');
    },
  },
};
</script>
