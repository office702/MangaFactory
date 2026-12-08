<template>
  <div class="page-shell">
    <div class="page-header">
      <div class="page-header-main">
        <button
          class="back-link"
          @click="$router.push('/cases')"
        >
          ← 返回病例列表
        </button>
        <h1 class="page-title">
          {{ kase ? (kase.surgery || kase.title) : '病例详情' }}
        </h1>
        <p
          v-if="kase"
          class="page-subtitle"
        >
          {{ kase.code }} · {{ kase.topic_type_name || '未设置题目类型' }} · {{ kase.patient_summary }}
        </p>
      </div>
      <div
        v-if="kase"
        class="header-actions"
      >
        <button
          class="primary-action play-action"
          @click="$router.push({ name: 'CasePlayer', params: { id: kase.id } })"
        >
          ▶ 模拟游戏流程
        </button>
        <button
          class="primary-action"
          @click="openInfo"
        >
          编辑病例
        </button>
        <button
          class="primary-action"
          @click="showNeeds"
        >
          资产需求
        </button>
        <button
          v-if="kase.has_card"
          class="primary-action"
          @click="showCard"
        >
          病例卡
        </button>
        <button
          class="primary-action"
          @click="exportCase"
        >
          导出定稿
        </button>
      </div>
    </div>

    <loading-container :loading="loading">
      <template v-if="kase">
        <div class="filter-bar">
          <div class="tab-switch">
            <button
              :class="{ active: tab === 'nodes' }"
              @click="tab = 'nodes'"
            >
              节点（{{ nodes.length }}）
            </button>
            <button
              :class="{ active: tab === 'cast' }"
              @click="tab = 'cast'"
            >
              选角与器械包
            </button>
          </div>
          <span class="grow" />
          <template v-if="tab === 'nodes'">
            <button
              class="btn btn-sm btn-primary"
              @click="editorOpen = true"
            >
              ＋ 新增画面 / 节点
            </button>
            <button
              class="btn btn-sm btn-ghost"
              :disabled="busy"
              @click="planAll"
            >
              全部按模板重新规划
            </button>
            <button
              class="btn btn-sm btn-ghost"
              :disabled="busy"
              @click="composeAll"
            >
              全部重新拼版
            </button>
            <button
              class="btn btn-sm btn-ghost"
              :disabled="busy"
              title="把 healthcaregame 里每个画面已有的图放进候选图，和工坊生成的图一起审核、定稿"
              @click="useGameExamples"
            >
              游戏原图加入候选
            </button>
          </template>
        </div>

        <!-- 节点 = 分集 -->
        <div
          v-if="tab === 'nodes'"
          class="node-sections"
        >
          <section
            v-for="phase in phases"
            :key="phase.name"
          >
            <h2 class="phase-title">
              {{ phase.name }}
            </h2>
            <div class="card-grid">
              <article
                v-for="n in phase.nodes"
                :key="n.order"
                class="data-card node-card"
                role="button"
                tabindex="0"
                @click="openNode(n)"
                @keyup.enter="openNode(n)"
              >
                <div class="node-cover">
                  <img
                    v-if="n.cover"
                    :src="n.cover"
                    loading="lazy"
                  >
                  <div
                    v-else
                    class="thumb-empty"
                  >
                    尚无草图
                  </div>
                </div>
                <div class="card-top">
                  <div>
                    <h2 class="card-title">
                      {{ n.node_name }}
                    </h2>
                    <p class="card-desc">
                      {{ n.questions ? `节点画面 + ${n.questions} 道考题` : '节点画面' }}
                    </p>
                  </div>
                  <span
                    class="status-pill"
                    :class="n.locked === n.shots.length ? 'status-pill--ok' : n.locked ? 'status-pill--warn' : ''"
                  >{{ n.locked === n.shots.length ? '已定稿' : n.locked ? '部分定稿' : '进行中' }}</span>
                </div>
                <div class="card-meta">
                  <div class="meta-item">
                    <span class="meta-label">画面进度</span>
                    <span class="meta-value">{{ n.locked }}/{{ n.shots.length }}</span>
                  </div>
                  <div class="meta-item">
                    <span class="meta-label">待更新</span>
                    <span class="meta-value">{{ n.stale }}</span>
                  </div>
                </div>
                <div class="card-footer">
                  <span class="meta-time">{{ n.shots[0].target_dir.split('/').slice(0, 2).join('/') }}</span>
                  <div class="project-card-actions">
                    <button
                      class="project-card-action"
                      title="和本阶段前一个节点交换顺序"
                      @click.stop="moveNode(n, -1)"
                    >
                      ↑
                    </button>
                    <button
                      class="project-card-action"
                      title="和本阶段后一个节点交换顺序"
                      @click.stop="moveNode(n, 1)"
                    >
                      ↓
                    </button>
                    <button
                      class="project-card-action"
                      @click.stop="settingsNode = n"
                    >
                      设置
                    </button>
                  </div>
                </div>
              </article>
            </div>
          </section>
        </div>

        <!-- 选角与器械包 -->
        <div v-else>
          <div class="section-card">
            <div class="section-head">
              <h3 class="section-title">
                选角（每个病例可自定义）
              </h3>
              <button
                class="btn btn-primary btn-sm"
                :disabled="busy"
                @click="saveCasting"
              >
                保存选角并重新拼版
              </button>
            </div>
            <table class="mf-table">
              <thead>
                <tr>
                  <th>角色</th>
                  <th>演员 / 人物（资产库）</th>
                  <th>出场画面数</th>
                </tr>
              </thead>
              <tbody>
                <tr
                  v-for="r in roles"
                  :key="r"
                >
                  <td>{{ roleLabel(r) }} <span class="muted">{{ r }}</span></td>
                  <td>
                    <select
                      v-model="casting[r]"
                      class="select select-bordered select-sm w-full"
                    >
                      <option value="">
                        （未选角）
                      </option>
                      <option
                        v-for="a in actorOptions(r)"
                        :key="a.code"
                        :value="a.code"
                      >
                        {{ a.name }}{{ a.scope === 'case' ? '（本病例）' : '' }}
                      </option>
                    </select>
                  </td>
                  <td>{{ appearances(r) }}</td>
                </tr>
              </tbody>
            </table>
            <p class="muted">
              演员是全局资产（目前为临时虚构人物，拿到肖像授权后在「资产管理」替换锚点即可）；患者和家属是本病例资产。
            </p>
          </div>
          <div class="section-card">
            <h3 class="section-title">
              器械包（{{ (kase.kit || []).length }} 件）
            </h3>
            <div class="kit-list">
              <span
                v-for="k in kase.kit"
                :key="k"
                class="mf-chip"
              >{{ k }}</span>
            </div>
            <details v-if="kase.reference_prompt">
              <summary class="muted">
                游戏原通用提示词（对照）
              </summary>
              <div
            class="pre mt-2"
            v-text="kase.reference_prompt"
          />
            </details>
          </div>
        </div>
      </template>
    </loading-container>

    <shot-editor
      v-if="kase"
      :open="editorOpen"
      :case-id="kase.id"
      :shots="shots"
      :nodes="nodes"
      :casting="kase.casting || {}"
      @close="editorOpen = false; load()"
      @saved="load"
    />

    <node-settings
      v-if="kase"
      :open="!!settingsNode"
      :case-id="kase.id"
      :node="settingsNode"
      @close="settingsNode = null"
      @changed="load"
      @deleted="load"
    />

    <modal-shell
      :open="!!info"
      title="编辑病例信息"
      width="640px"
      @close="info = null"
    >
      <template v-if="info">
        <div class="form-grid">
          <label class="field">
            <span>病例名称</span>
            <input
              v-model="info.title"
              class="input input-bordered input-sm"
            >
          </label>
          <label class="field">
            <span>手术名称</span>
            <input
              v-model="info.surgery"
              class="input input-bordered input-sm"
            >
          </label>
          <label class="field">
            <span>题目类型（手术类型）</span>
            <select
              v-model="info.topic_type"
              class="select select-bordered select-sm"
            >
              <option
                v-for="t in $store.state.studio.topicTypes"
                :key="t.id"
                :value="t.id"
              >{{ t.name }}</option>
            </select>
          </label>
        </div>
        <label class="field mt-3">
          <span>患者描述（性别、年龄、体型等，会写进提示词）</span>
          <textarea
            v-model="info.patient_summary"
            class="textarea textarea-bordered textarea-sm"
            rows="3"
          />
        </label>
        <p class="muted mt-2">
          病例编号 <code>{{ kase.code }}</code> 是导出目录名，不能改。换题目类型后，画面用「全部按模板重新规划」才会按新模板生成。
        </p>
        <div class="modal-action">
          <button
            class="btn"
            @click="info = null"
          >
            取消
          </button>
          <button
            class="btn btn-primary"
            @click="saveInfo"
          >
            保存
          </button>
        </div>
      </template>
    </modal-shell>

    <modal-shell
      :open="needs !== null"
      title="资产需求（先把出现次数多的资产定稿）"
      width="900px"
      @close="needs = null"
    >
      <table class="mf-table">
        <thead>
          <tr>
            <th>资产</th>
            <th>角色</th>
            <th>层级</th>
            <th>状态</th>
            <th>用到的画面数</th>
            <th />
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="(n, i) in needs || []"
            :key="i"
          >
            <td>{{ n.asset_name || n.code }} <span
              v-if="n.variant"
              class="muted"
            >@{{ n.variant }}</span></td>
            <td>{{ n.role }}</td>
            <td>{{ SCOPE_LABEL[n.asset_scope] || '' }}</td>
            <td>
              <span
                class="mf-chip"
                :class="'mf-chip--' + (STATUS_TONE[n.status] || '')"
              >{{ STATUS_LABEL[n.status] || n.status }}</span>
            </td>
            <td>{{ n.shots }}</td>
            <td>
              <router-link
                v-if="n.asset_id"
                class="link link-primary"
                :to="`/assets/${n.asset_id}`"
              >
                去处理
              </router-link>
              <router-link
                v-else
                class="link link-primary"
                :to="{ path: '/assets/new', query: { code: n.code } }"
              >
                新建
              </router-link>
            </td>
          </tr>
        </tbody>
      </table>
    </modal-shell>

    <modal-shell
      :open="card !== null"
      title="病例卡 JSON"
      width="960px"
      @close="card = null"
    >
      <p class="muted mb-2">
        格式说明见 docs/病例卡格式.md；修改后在「病例卡」页重新导入。
      </p>
      <textarea
        class="textarea textarea-bordered code-editor"
        style="min-height: 65vh"
        readonly
        :value="card ? JSON.stringify(card, null, 2) : ''"
      />
    </modal-shell>
  </div>
</template>

<script>
import { mapGetters } from 'vuex';
import api from '@/api/studio';
import LoadingContainer from '@/components/common/LoadingContainer.vue';
import ModalShell from '@/components/studio/ModalShell.vue';
import ShotEditor from '@/components/studio/ShotEditor.vue';
import NodeSettings from '@/components/studio/NodeSettings.vue';
import { groupNodes, PHASE_ORDER, SCOPE_LABEL, STATUS_LABEL, STATUS_TONE } from '@/utils/labels';

export default {
  name: 'CaseDetail',
  components: { LoadingContainer, ModalShell, ShotEditor, NodeSettings },
  data() {
    return {
      loading: false, busy: false, kase: null, shots: [], chars: [], casting: {},
      tab: this.$route.query.tab === 'cast' ? 'cast' : 'nodes', needs: null, card: null, editorOpen: false, settingsNode: null, info: null,
      SCOPE_LABEL, STATUS_LABEL, STATUS_TONE,
    };
  },
  computed: {
    ...mapGetters('studio', ['roleLabel']),
    nodes() {
      return groupNodes(this.shots);
    },
    phases() {
      const out = [];
      this.nodes.forEach((n) => {
        let p = out.find((x) => x.name === n.phase);
        if (!p) {
          p = { name: n.phase, nodes: [] };
          out.push(p);
        }
        p.nodes.push(n);
      });
      return out.sort((a, b) => (PHASE_ORDER[a.name] ?? 9) - (PHASE_ORDER[b.name] ?? 9));
    },
    roles() {
      const used = new Set();
      this.shots.forEach((s) => ((s.spec && s.spec.characters) || []).forEach((ch) => ch.role && used.add(ch.role)));
      return Array.from(new Set([...Object.keys((this.kase && this.kase.casting) || {}), ...used]));
    },
  },
  watch: {
    tab(t) {
      this.$router.replace({ query: t === 'cast' ? { tab: 'cast' } : {} }).catch(() => {});
    },
  },
  created() {
    this.load();
  },
  methods: {
    async load() {
      this.loading = true;
      try {
        await this.$store.dispatch('studio/loadCommon');
        const id = this.$route.params.id;
        const [kase, shots, chars] = await Promise.all([
          api.case(id), api.shots(id), api.assets({ asset_type: 'character', base_only: 1, for_case: id }),
        ]);
        this.kase = kase;
        this.shots = shots;
        this.chars = chars;
        this.casting = { ...this.roles.reduce((o, r) => ({ ...o, [r]: '' }), {}), ...(kase.casting || {}) };
      } catch (e) {
        this.$message.error(`加载失败：${e.message}`);
      } finally {
        this.loading = false;
      }
    },
    openNode(n) {
      this.$router.push({ name: 'NodeCanvas', params: { id: this.kase.id, order: n.order } });
    },
    actorOptions(role) {
      const cats = (this.$store.state.studio.meta.role_categories || {})[role];
      const current = this.casting[role];
      return this.chars.filter((a) => !cats || cats.includes(a.category) || a.code === current);
    },
    appearances(r) {
      return this.shots.filter((s) => ((s.spec && s.spec.characters) || []).some((ch) => ch.role === r)).length;
    },
    async saveCasting() {
      const casting = {};
      Object.entries(this.casting).forEach(([k, v]) => {
        if (v) casting[k] = v;
      });
      this.busy = true;
      try {
        await api.saveCase(this.kase.id, { casting });
        this.$message.success('选角已保存，相关画面已重新匹配和拼版');
        await this.load();
      } catch (e) {
        this.$message.error(e.message);
      } finally {
        this.busy = false;
      }
    },
    async planAll() {
      const ok = await this.$confirm('按模板重新规划全部画面？已手工修改的规格会被覆盖。', '重新规划', { tone: 'warning' });
      if (!ok) return;
      await this.runBusy(() => api.casePlanAll(this.kase.id), '已重新规划');
    },
    async moveNode(n, direction) {
      try {
        await api.moveNode(this.kase.id, n.order, direction);
        await this.load();
      } catch (e) {
        this.$message.error(e.message);
      }
    },
    openInfo() {
      const k = this.kase;
      this.info = { title: k.title, surgery: k.surgery, topic_type: k.topic_type, patient_summary: k.patient_summary };
    },
    async saveInfo() {
      try {
        await api.saveCase(this.kase.id, this.info);
        this.$message.success('病例信息已保存');
        this.info = null;
        await this.load();
        this.$store.dispatch('studio/refreshCases');
      } catch (e) {
        this.$message.error(e.message);
      }
    },
    async useGameExamples() {
      this.busy = true;
      try {
        const r = await api.useGameExamples(this.kase.id);
        this.$message.success(r.added ? `已把 ${r.added} 张游戏原图加入 ${r.shots} 个画面的候选图` : '游戏原图都已经在候选图里了');
        await this.load();
      } catch (e) {
        this.$message.error(e.message);
      } finally {
        this.busy = false;
      }
    },
    async composeAll() {
      await this.runBusy(() => api.caseComposeAll(this.kase.id), '已重新拼版全部画面');
    },
    async runBusy(fn, msg) {
      this.busy = true;
      try {
        await fn();
        this.$message.success(msg);
        await this.load();
      } catch (e) {
        this.$message.error(e.message);
      } finally {
        this.busy = false;
      }
    },
    async showNeeds() {
      try {
        this.needs = await api.caseNeeds(this.kase.id);
      } catch (e) {
        this.$message.error(e.message);
      }
    },
    async showCard() {
      try {
        this.card = await api.caseCard(this.kase.id);
      } catch (e) {
        this.$message.error(e.message);
      }
    },
    async exportCase() {
      try {
        const r = await api.caseExport(this.kase.id);
        await this.$alert(`目录：${r.case_dir}\n写入 ${r.written.length} 张，移除旧导出 ${r.removed.length} 张。`, '导出完成');
      } catch (e) {
        this.$message.error(e.message);
      }
    },
  },
};
</script>

<style scoped>
.play-action {
  background: #0f172a;
  color: #fff;
  border-color: #0f172a;
}
.layout-shell.theme-dark .play-action {
  background: #14b8a6;
  border-color: #14b8a6;
}
.phase-title {
  font-size: 1rem;
  font-weight: 600;
  color: #64748b;
  margin: 0.5rem 0 1rem;
}
.node-sections section + section {
  margin-top: 2rem;
}
.node-card {
  gap: 1rem;
  padding-top: 1rem;
}
.node-cover {
  border-radius: 12px;
  overflow: hidden;
  background: rgba(148, 163, 184, 0.14);
}
.node-cover img {
  width: 100%;
  aspect-ratio: 16 / 9;
  object-fit: cover;
  display: block;
}
.kit-list {
  display: flex;
  flex-wrap: wrap;
  gap: 0.4rem;
}
.kit-list .mf-chip + .mf-chip {
  margin-left: 0;
}
</style>
