<template>
  <div class="project-detail">
    <loading-container :loading="loading && !shots.length">
      <div class="project-canvas-container">
        <!-- 顶部信息条（与原分集画布一致：标题切换 / 状态 / 资产 / 运行流程） -->
        <div
          v-if="kase && node"
          class="project-info-node"
        >
          <div class="project-info-main">
            <div class="ui-chip-block ui-action-chip">
              <button
                class="btn btn-ghost btn-sm"
                title="返回病例"
                @click="$router.push({ name: 'CaseDetail', params: { id: kase.id } })"
              >
                ← {{ kase.code }}
              </button>
            </div>
            <div class="project-title-switcher ui-chip-block is-title-chip">
              <button
                class="project-title-trigger"
                type="button"
                @click.stop="showNodeMenu = !showNodeMenu"
              >
                <span class="project-name text-lg font-bold">{{ node.phase }} · {{ node.node_name }}</span>
                <svg
                  xmlns="http://www.w3.org/2000/svg"
                  class="title-chevron"
                  :class="{ open: showNodeMenu }"
                  fill="none"
                  viewBox="0 0 24 24"
                  stroke="currentColor"
                ><path
                  stroke-linecap="round"
                  stroke-linejoin="round"
                  stroke-width="2"
                  d="M19 9l-7 7-7-7"
                /></svg>
              </button>
              <transition name="episode-dropdown">
                <div
                  v-if="showNodeMenu"
                  class="episode-dropdown prevent-canvas-wheel"
                  @click.stop
                >
                  <div class="episode-dropdown-header">
                    快速切换节点
                  </div>
                  <div class="episode-options">
                    <button
                      v-for="n in nodes"
                      :key="n.order"
                      type="button"
                      class="episode-option"
                      :class="{ active: n.order === node.order }"
                      :disabled="n.order === node.order"
                      @click="switchNode(n)"
                    >
                      <div class="episode-option-main">
                        <span class="episode-option-title">{{ n.node_name }}</span>
                        <span class="episode-option-series">{{ n.phase }} · {{ n.shots.length }} 个画面</span>
                      </div>
                      <span class="episode-option-status">{{ n.locked }}/{{ n.shots.length }} 定稿</span>
                    </button>
                  </div>
                </div>
              </transition>
            </div>
            <div class="ui-chip-block ui-chip-inline">
              <span
                class="status-pill"
                :class="node.locked === node.shots.length ? 'status-pill--ok' : 'status-pill--accent'"
              >{{ node.locked }}/{{ node.shots.length }} 已定稿</span>
            </div>
            <div class="meta-item ui-chip-block">
              <span class="meta-value">{{ kase.topic_type_name || '未设置题目类型' }}</span>
            </div>
            <div class="ui-chip-block ui-action-chip">
              <button
                class="btn btn-ghost btn-sm gap-2"
                @click.stop="showAssetDrawer = !showAssetDrawer"
              >
                <svg
                  xmlns="http://www.w3.org/2000/svg"
                  class="h-4 w-4"
                  fill="none"
                  viewBox="0 0 24 24"
                  stroke="currentColor"
                ><path
                  stroke-linecap="round"
                  stroke-linejoin="round"
                  stroke-width="2"
                  d="M20 13V6a2 2 0 00-2-2H6a2 2 0 00-2 2v7m16 0v5a2 2 0 01-2 2H6a2 2 0 01-2-2v-5m16 0h-2.586a1 1 0 00-.707.293l-2.414 2.414a1 1 0 01-.707.293h-3.172a1 1 0 01-.707-.293l-2.414-2.414A1 1 0 006.586 13H4"
                /></svg>
                资产 {{ assetRows.length }}
              </button>
            </div>
            <div class="ui-chip-block ui-action-chip">
              <button
                class="btn btn-ghost btn-sm gap-2"
                :class="{ loading: running }"
                :disabled="running"
                @click="runPipeline"
              >
                <svg
                  v-if="!running"
                  xmlns="http://www.w3.org/2000/svg"
                  class="h-4 w-4"
                  fill="none"
                  viewBox="0 0 24 24"
                  stroke="currentColor"
                ><path
                  stroke-linecap="round"
                  stroke-linejoin="round"
                  stroke-width="2"
                  d="M14.752 11.168l-3.197-2.132A1 1 0 0010 9.87v4.263a1 1 0 001.555.832l3.197-2.132a1 1 0 000-1.664z"
                /><path
                  stroke-linecap="round"
                  stroke-linejoin="round"
                  stroke-width="2"
                  d="M21 12a9 9 0 11-18 0 9 9 0 0118 0z"
                /></svg>
                {{ running ? '运行中...' : '运行流程' }}
              </button>
            </div>
            <div class="ui-chip-block ui-action-chip">
              <button
                class="btn btn-ghost btn-sm"
                title="在这个节点里新增考题画面或补充场景，也可以新建节点"
                @click="openEditor(null)"
              >
                ＋ 新增画面
              </button>
            </div>
            <div class="ui-chip-block ui-action-chip">
              <button
                class="btn btn-ghost btn-sm"
                title="节点改名、换阶段、前移后移、删除节点"
                @click="nodeSettingsOpen = true"
              >
                ⚙ 节点设置
              </button>
            </div>
            <div class="ui-chip-block ui-action-chip">
              <button
                class="btn btn-ghost btn-sm"
                title="按游戏流程逐张查看（可开模拟游戏界面）"
                @click="$router.push({ name: 'CasePlayer', params: { id: kase.id }, query: { shot: node.shots[0].id } })"
              >
                ▶ 模拟游戏
              </button>
            </div>
            <div class="ui-chip-block ui-chip-inline">
              <select
                v-model="provider"
                class="select select-ghost select-xs"
                title="生图模型"
              >
                <option
                  v-for="p in providers"
                  :key="p.name"
                  :value="p.name"
                >
                  {{ p.label }}
                </option>
              </select>
            </div>
          </div>

          <!-- 资产抽屉 -->
          <transition name="episode-dropdown">
            <div
              v-if="showAssetDrawer"
              class="asset-drawer-card prevent-canvas-wheel"
              @click.stop
            >
              <div class="asset-drawer-header">
                <div>
                  <div class="asset-drawer-title">
                    本节点用到的资产
                  </div>
                  <div class="asset-drawer-subtitle">
                    定稿锚点后，生成时会作为参考图带上；未定稿的资产点击去处理
                  </div>
                </div>
                <button
                  class="btn btn-ghost btn-xs"
                  @click.stop="showAssetDrawer = false"
                >
                  关闭
                </button>
              </div>
              <div class="asset-drawer-list">
                <div
                  v-for="r in assetRows"
                  :key="r.key"
                  class="asset-drawer-item is-image"
                  @click="r.asset_id ? $router.push(`/assets/${r.asset_id}`) : $router.push({ path: '/assets/new', query: { code: r.code } })"
                >
                  <div class="asset-drawer-preview">
                    <img
                      v-if="r.thumb"
                      :src="r.thumb"
                      class="asset-drawer-preview-image"
                    >
                    <div
                      v-else
                      class="asset-drawer-preview-placeholder"
                    >
                      暂无锚点
                    </div>
                  </div>
                  <div class="asset-drawer-meta">
                    <div class="asset-drawer-key-row">
                      <code class="asset-drawer-key">{{ r.asset_name || r.code }}</code>
                      <span
                        class="mf-chip"
                        :class="'mf-chip--' + (STATUS_TONE[r.status] || '')"
                      >{{ STATUS_LABEL[r.status] || r.status }}</span>
                    </div>
                    <div class="asset-drawer-type">
                      {{ ROLE_KIND[r.role] || r.role }}{{ r.cast_role ? ' · ' + roleLabel(r.cast_role) : '' }}{{ r.variant ? ' · ' + poseLabel(r.variant) : '' }} · {{ SCOPE_LABEL[r.asset_scope] || '未建' }}
                    </div>
                    <div class="asset-drawer-description">
                      用于 {{ r.shots }} 个画面
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </transition>
        </div>

        <div
          class="canvas-wrapper"
          @click="showNodeMenu = false"
        >
          <flow-canvas
            v-if="node"
            ref="flowCanvas"
            :nodes="positions"
          >
            <svg
              class="mf-links"
              :width="canvasSize.w"
              :height="canvasSize.h"
            >
              <path
                v-for="l in links"
                :key="l.id"
                :d="l.d"
                class="mf-link"
                :class="{ done: l.done }"
              />
            </svg>

            <!-- ① 节点描述（原始文案） -->
            <base-node
              class="mf-node"
              title="① 节点描述"
              :status="mainShot.description ? 'completed' : 'pending'"
              :position="positions.desc"
              :width="positions.desc.width"
            >
              <div class="kv">
                <span class="mf-chip mf-chip--accent">{{ node.phase }}</span>
                <span class="mf-chip">{{ mainShot.scene_key }}</span>
                <span
                  v-if="mainShot.mirror"
                  class="mf-chip mf-chip--info"
                >游戏中水平镜像</span>
              </div>
              <div class="node-text">
                {{ mainShot.description || '（无描述）' }}
              </div>
              <details v-if="kase.patient_summary">
                <summary class="muted">
                  患者
                </summary>
                <div class="node-text">
                  {{ kase.patient_summary }}
                </div>
              </details>
            </base-node>

            <!-- ② 资产匹配（资产提取） -->
            <base-node
              class="mf-node"
              title="② ③ 资产匹配"
              :status="assetStatus"
              :position="positions.assets"
              :width="positions.assets.width"
            >
              <div class="asset-mini-list">
                <div
                  v-for="r in assetRows"
                  :key="r.key"
                  class="asset-mini"
                  @click="r.asset_id ? $router.push(`/assets/${r.asset_id}`) : $router.push({ path: '/assets/new', query: { code: r.code } })"
                >
                  <img
                    v-if="r.thumb"
                    :src="r.thumb"
                  >
                  <span
                    v-else
                    class="asset-mini-ph"
                  >?</span>
                  <span class="grow truncate">{{ r.cast_role ? roleLabel(r.cast_role) + '：' : '' }}{{ r.asset_name || r.code }}<span
                    v-if="r.variant"
                    class="muted"
                  > @{{ poseLabel(r.variant) }}</span></span>
                  <span
                    class="mf-chip"
                    :class="'mf-chip--' + (STATUS_TONE[r.status] || '')"
                  >{{ STATUS_LABEL[r.status] || r.status }}</span>
                </div>
              </div>
              <template #footer>
                <span class="muted grow">{{ missingCount ? `${missingCount} 个未定稿` : '全部已就绪' }}</span>
                <router-link
                  class="btn btn-ghost btn-xs"
                  :to="{ name: 'CaseDetail', params: { id: kase.id }, query: { tab: 'cast' } }"
                >
                  选角
                </router-link>
              </template>
            </base-node>

            <!-- 每个画面一行：规格 → 拼版 → 生成 → 定稿 -->
            <template v-for="(s, i) in node.shots">
              <base-node
                :key="'spec' + s.id"
                class="mf-node"
                :title="`④ 画面规格 · ${shotTail(s)}`"
                :status="Object.keys(s.spec || {}).length ? 'completed' : 'pending'"
                :position="positions['spec' + i]"
                :width="positions['spec' + i].width"
              >
                <div
                  v-if="s.question_text"
                  class="node-q"
                >
                  {{ s.question_text }}
                </div>
                <div class="spec-lines">
                  <div v-if="s.spec.camera">
                    <b>机位</b> {{ cameraLabel(s.spec.camera) }}
                  </div>
                  <div v-if="s.spec.style_preset">
                    <b>风格</b> {{ s.spec.style_preset }}
                  </div>
                  <div v-if="s.spec.action">
                    <b>动作</b> {{ s.spec.action }}
                  </div>
                  <div v-if="(s.spec.characters || []).length">
                    <b>人物</b> {{ s.spec.characters.map(charLabel).join('、') }}
                  </div>
                  <div v-if="(s.spec.items || []).length">
                    <b>器械</b> {{ s.spec.items.map((x) => (typeof x === 'string' ? x : x.code)).join('、') }}
                  </div>
                </div>
                <template #footer>
                  <span
                    v-if="s.stale"
                    class="mf-chip mf-chip--warn grow"
                  >资产已更新</span>
                  <button
                    class="btn btn-ghost btn-xs"
                    @click="replan(s)"
                  >
                    按模板重规划
                  </button>
                  <button
                    class="btn btn-ghost btn-xs"
                    @click="openEditor(s)"
                  >
                    编辑画面
                  </button>
                </template>
              </base-node>

              <base-node
                :key="'draft' + s.id"
                class="mf-node"
                title="⑤ 拼版草图"
                :status="busy['compose' + s.id] ? 'processing' : s.draft_url ? 'completed' : 'pending'"
                :position="positions['draft' + i]"
                :width="positions['draft' + i].width"
              >
                <div
                  class="media-box"
                  @click="s.draft_url && preview(s.draft_url)"
                >
                  <img
                    v-if="s.draft_url"
                    :src="s.draft_url"
                  >
                  <div
                    v-else
                    class="thumb-empty"
                  >
                    点「自动排版」生成：场景 + 演员姿态 + 患者状态 + 器械
                  </div>
                </div>
                <template #footer>
                  <span class="muted grow">{{ s.mode === 'collage' ? '拼版重绘' : '多参考图直出' }}</span>
                  <button
                    class="btn btn-ghost btn-xs"
                    @click="compose(s, true)"
                  >
                    自动排版
                  </button>
                  <button
                    class="btn btn-ghost btn-xs"
                    @click="openJson(s, 'layout')"
                  >
                    调整布局
                  </button>
                </template>
              </base-node>

              <base-node
                :key="'gen' + s.id"
                class="mf-node"
                title="⑥ 生成候选"
                :status="batches[s.id] ? 'processing' : (cands[s.id] || []).length ? 'completed' : 'pending'"
                :position="positions['gen' + i]"
                :width="positions['gen' + i].width"
              >
                <div
                  v-if="(cands[s.id] || []).length"
                  class="cand-grid"
                >
                  <div
                    v-for="c in (cands[s.id] || []).slice(0, 4)"
                    :key="c.id"
                    class="cand"
                    :class="{ 'is-locked': c.locked, 'is-rejected': c.rejected }"
                    @click="c.status === 'ok' && (reviewId = c.id)"
                  >
                    <img
                      v-if="c.status === 'ok'"
                      :src="c.thumbnail_url"
                    >
                    <div
                      v-else
                      class="thumb-empty"
                    >
                      {{ c.status === 'failed' ? '失败' : '生成中…' }}
                    </div>
                    <span
                      v-if="c.locked"
                      class="mf-chip mf-chip--ok cand-tag"
                    >定稿</span>
                    <span
                      v-else-if="c.batch_kind === 'edit'"
                      class="mf-chip cand-tag"
                    >局部修改</span>
                    <span
                      v-else-if="c.batch_kind === 'upload'"
                      class="mf-chip mf-chip--info cand-tag"
                    >{{ c.batch_provider === 'healthcaregame' ? '游戏原图' : '外部上传' }}</span>
                  </div>
                </div>
                <div
                  v-else
                  class="thumb-empty"
                >
                  还没有候选图
                </div>
                <batch-progress
                  v-if="batches[s.id]"
                  class="mt-2"
                  :batch="batches[s.id]"
                  @done="onBatchDone(s)"
                />
                <template #footer>
                  <span class="muted grow">共 {{ (cands[s.id] || []).length }} 张</span>
                  <label
                    class="btn btn-ghost btn-xs"
                    title="上传在别处做好的成品画面，作为这个画面的候选图"
                  >
                    {{ busy['upload' + s.id] ? '上传中…' : '上传成品' }}
                    <input
                      type="file"
                      accept="image/png,image/jpeg,image/webp"
                      multiple
                      hidden
                      @change="uploadFinished(s, $event)"
                    >
                  </label>
                  <button
                    class="btn btn-ghost btn-xs"
                    @click="openPrompt(s)"
                  >
                    提示词
                  </button>
                  <button
                    class="btn btn-primary btn-xs"
                    :disabled="!!batches[s.id]"
                    @click="generate(s)"
                  >
                    生成
                  </button>
                </template>
              </base-node>

              <base-node
                :key="'lock' + s.id"
                class="mf-node"
                title="⑦ 审核定稿"
                :status="s.status === 'locked' ? 'completed' : 'pending'"
                :position="positions['lock' + i]"
                :width="positions['lock' + i].width"
              >
                <div
                  v-if="s.locked_candidates.length"
                  class="cand-grid"
                >
                  <div
                    v-for="c in s.locked_candidates"
                    :key="c.id"
                    class="cand is-locked"
                    @click="reviewId = c.id"
                  >
                    <img :src="c.thumbnail_url">
                  </div>
                </div>
                <div
                  v-else
                  class="thumb-empty"
                >
                  点候选图进入审核：核对清单、框选问题、局部重画、定稿（可多张，游戏随机使用）
                </div>
                <div class="muted mt-2 truncate">
                  {{ s.game_dir }}
                </div>
                <template #footer>
                  <span class="muted grow">核对 {{ (s.checklist || []).length }} 项</span>
                  <button
                    class="btn btn-ghost btn-xs"
                    @click="openExamples(s)"
                  >
                    游戏现有图
                  </button>
                  <button
                    class="btn btn-ghost btn-xs"
                    title="用定稿画面作首帧生成短视频"
                    @click="videoShot = s"
                  >
                    🎬 视频
                  </button>
                </template>
              </base-node>
            </template>
          </flow-canvas>
        </div>
      </div>
    </loading-container>

    <video-dialog
      :shot="videoShot"
      :title="videoShot ? shotTail(videoShot) : ''"
      @close="videoShot = null"
    />

    <review-dialog
      :candidate-id="reviewId"
      @close="reviewId = null"
      @changed="reloadShots"
    />

    <modal-shell
      :open="!!jsonEdit"
      :title="jsonEdit ? (jsonEdit.field === 'spec' ? '编辑画面规格' : '调整拼版布局') : ''"
      width="860px"
      @close="jsonEdit = null"
    >
      <template v-if="jsonEdit">
        <p class="muted mb-2">
          {{ jsonEdit.field === 'spec'
            ? 'characters / items 写资产 code，状态用 state（如 patient 的 or_intubated）。保存后自动重新匹配资产。'
            : 'x = 中心、y = 底边、h = 高度，均为画面比例。保存后按布局重新拼版。' }}
        </p>
        <textarea
          v-model="jsonEdit.text"
          class="textarea textarea-bordered code-editor"
          style="min-height: 55vh"
        />
        <div class="modal-action">
          <button
            class="btn"
            @click="jsonEdit = null"
          >
            取消
          </button>
          <button
            class="btn btn-primary"
            @click="saveJson"
          >
            保存
          </button>
        </div>
      </template>
    </modal-shell>

    <modal-shell
      :open="!!promptView"
      title="生成设置与提示词预览"
      width="860px"
      @close="promptView = null"
    >
      <template v-if="promptView">
        <div class="row mb-3">
          <label class="muted">张数</label>
          <input
            v-model.number="promptView.n"
            type="number"
            min="1"
            max="8"
            class="input input-bordered input-sm w-20"
          >
          <select
            v-model="promptView.mode"
            class="select select-bordered select-sm"
          >
            <option value="collage">
              拼版重绘（推荐）
            </option>
            <option value="multi_ref">
              多参考图直出
            </option>
          </select>
          <span class="muted">{{ (promptView.data.references || []).length }} 张参考图</span>
        </div>
        <div
            class="pre"
            v-text="promptView.data.prompt || promptView.data.note || ''"
          />
        <label class="field mt-3">
          <span>自定义提示词（留空使用自动组装的提示词）</span>
          <textarea
            v-model="promptView.custom"
            class="textarea textarea-bordered"
            rows="3"
          />
        </label>
        <details
          v-if="promptView.shot.reference_prompt"
          class="mt-3"
        >
          <summary class="muted">
            游戏原提示词（对照）
          </summary>
          <div
            class="pre mt-2"
            v-text="promptView.shot.reference_prompt"
          />
        </details>
        <div class="modal-action">
          <button
            class="btn btn-primary"
            @click="generateFromPrompt"
          >
            生成候选
          </button>
        </div>
      </template>
    </modal-shell>

    <modal-shell
      :open="!!examples"
      title="游戏中现有图片（素材库）"
      width="960px"
      @close="examples = null"
    >
      <div
        v-if="examples && examples.length"
        class="thumb-grid"
      >
        <div
          v-for="l in examples"
          :key="l.id"
          class="thumb-card"
          title="点击：框出医生 / 器械提取为素材"
          @click="libId = l.id"
        >
          <img
            :src="l.thumbnail_url"
            loading="lazy"
          >
          <div class="thumb-cap">
            <span class="t">{{ l.title.split('/').pop() }}</span>
            <span
              v-if="l.used_as_candidate"
              class="mf-chip mf-chip--ok"
            >已在候选</span>
            <button
              v-else
              class="btn btn-primary btn-xs"
              title="把这张游戏原图放进这个画面的候选图，可以审核、定稿、导出"
              @click.stop="useExample(l)"
            >
              加入候选
            </button>
          </div>
        </div>
      </div>
      <p
        v-if="examples && examples.length"
        class="muted mt-3"
      >
        点图片：框出医生 / 器械提取为素材。点「加入候选」：把游戏原图作为这个画面的候选图，和工坊生成的图一起审核、定稿。
      </p>
      <p
        v-else
        class="muted"
      >
        此目录没有现有图片
      </p>
    </modal-shell>

    <shot-editor
      v-if="kase"
      :open="editorOpen"
      :case-id="kase.id"
      :shot="editorShot"
      :shots="shots"
      :nodes="nodes"
      :preset-node-order="node ? node.order : null"
      :casting="kase.casting || {}"
      @close="editorOpen = false"
      @saved="onShotSaved"
      @deleted="onShotDeleted"
    />

    <node-settings
      v-if="kase"
      :open="nodeSettingsOpen"
      :case-id="kase.id"
      :node="node"
      @close="nodeSettingsOpen = false"
      @changed="onNodeChanged"
      @deleted="$router.push({ name: 'CaseDetail', params: { id: kase.id } })"
    />

    <library-dialog
      :item-id="libId"
      @close="libId = null"
      @extracted="load"
    />

    <modal-shell
      :open="!!previewUrl"
      title="预览"
      width="1200px"
      @close="previewUrl = ''"
    >
      <img
        :src="previewUrl"
        style="width: 100%; border-radius: 12px"
      >
    </modal-shell>
  </div>
</template>

<script>
import { mapGetters, mapState } from 'vuex';
import api from '@/api/studio';
import LoadingContainer from '@/components/common/LoadingContainer.vue';
import FlowCanvas from '@/components/canvas/FlowCanvas.vue';
import BaseNode from '@/components/canvas/BaseNode.vue';
import ModalShell from '@/components/studio/ModalShell.vue';
import ReviewDialog from '@/components/studio/ReviewDialog.vue';
import BatchProgress from '@/components/studio/BatchProgress.vue';
import LibraryDialog from '@/components/studio/LibraryDialog.vue';
import VideoDialog from '@/components/studio/VideoDialog.vue';
import ShotEditor from '@/components/studio/ShotEditor.vue';
import NodeSettings from '@/components/studio/NodeSettings.vue';
import { groupNodes, qLabel, ROLE_KIND, SCOPE_LABEL, STATUS_LABEL, STATUS_TONE } from '@/utils/labels';

const COL = { desc: 0, spec: 420, draft: 780, gen: 1180, lock: 1580 };
const W = { desc: 360, assets: 360, spec: 320, draft: 360, gen: 360, lock: 320 };
const ROW_H = 400;

export default {
  name: 'NodeCanvas',
  components: { LoadingContainer, FlowCanvas, BaseNode, ModalShell, ReviewDialog, BatchProgress, LibraryDialog, ShotEditor, NodeSettings, VideoDialog },
  data() {
    return {
      loading: false, kase: null, shots: [], cands: {}, batches: {}, busy: {}, caseAssets: {},
      showNodeMenu: false, showAssetDrawer: false, running: false, provider: '',
      reviewId: null, jsonEdit: null, promptView: null, examples: null, examplesShot: null, previewUrl: '', libId: null, editorOpen: false, editorShot: null, nodeSettingsOpen: false, videoShot: null,
      ROLE_KIND, SCOPE_LABEL, STATUS_LABEL, STATUS_TONE,
    };
  },
  computed: {
    ...mapState('studio', ['providers', 'meta']),
    ...mapGetters('studio', ['roleLabel', 'poseLabel', 'defaultProvider']),
    nodes() {
      return groupNodes(this.shots);
    },
    node() {
      return this.nodes.find((n) => String(n.order) === String(this.$route.params.order)) || null;
    },
    mainShot() {
      return this.node ? this.node.shots.find((s) => !s.question_number) || this.node.shots[0] : {};
    },
    assetRows() {
      if (!this.node) return [];
      const map = new Map();
      this.node.shots.forEach((s) => (s.reference_plan || []).forEach((r) => {
        const key = `${r.asset_id || r.code}@${r.variant || ''}`;
        if (!map.has(key)) {
          const a = this.caseAssets[r.asset_id] || {};
          map.set(key, { ...r, key, shots: 0, thumb: a.anchor_transparent_url || a.anchor_url || '' });
        }
        map.get(key).shots += 1;
      }));
      const order = { scene: 0, character: 1, item: 2 };
      return Array.from(map.values()).sort((a, b) => (order[a.role] ?? 3) - (order[b.role] ?? 3));
    },
    missingCount() {
      return this.assetRows.filter((r) => !['ready', 'over_limit'].includes(r.status)).length;
    },
    assetStatus() {
      if (!this.assetRows.length) return 'pending';
      return this.missingCount ? 'failed' : 'completed';
    },
    positions() {
      const pos = {
        desc: { x: COL.desc, y: 0, width: W.desc, height: 360 },
        assets: { x: COL.desc, y: 400, width: W.assets, height: 420 },
      };
      (this.node ? this.node.shots : []).forEach((s, i) => {
        const y = i * ROW_H;
        pos[`spec${i}`] = { x: COL.spec, y, width: W.spec, height: 340 };
        pos[`draft${i}`] = { x: COL.draft, y, width: W.draft, height: 320 };
        pos[`gen${i}`] = { x: COL.gen, y, width: W.gen, height: 340 };
        pos[`lock${i}`] = { x: COL.lock, y, width: W.lock, height: 320 };
      });
      return pos;
    },
    canvasSize() {
      const rows = this.node ? this.node.shots.length : 1;
      return { w: COL.lock + W.lock + 40, h: Math.max(860, rows * ROW_H + 40) };
    },
    links() {
      if (!this.node) return [];
      const p = this.positions;
      const out = [];
      const curve = (a, b, id, done) => {
        const x1 = a.x + a.width;
        const y1 = a.y + 60;
        const x2 = b.x;
        const y2 = b.y + 60;
        const mx = (x1 + x2) / 2;
        out.push({ id, done, d: `M${x1},${y1} C${mx},${y1} ${mx},${y2} ${x2},${y2}` });
      };
      out.push({
        id: 'desc-assets', done: true,
        d: `M${p.desc.x + 180},${p.desc.y + 360} L${p.assets.x + 180},${p.assets.y}`,
      });
      this.node.shots.forEach((s, i) => {
        curve(p.assets, p[`spec${i}`], `a${i}`, this.assetStatus === 'completed');
        curve(p[`spec${i}`], p[`draft${i}`], `s${i}`, !!s.draft_url);
        curve(p[`draft${i}`], p[`gen${i}`], `d${i}`, (this.cands[s.id] || []).length > 0);
        curve(p[`gen${i}`], p[`lock${i}`], `g${i}`, s.status === 'locked');
      });
      return out;
    },
  },
  watch: {
    '$route.params.order'() {
      this.showNodeMenu = false;
      this.loadCandidates();
    },
  },
  created() {
    this.load();
    this.onDocClick = () => {
      this.showNodeMenu = false;
    };
    document.addEventListener('click', this.onDocClick);
  },
  beforeDestroy() {
    document.removeEventListener('click', this.onDocClick);
  },
  methods: {
    qLabel,
    cameraLabel(c) {
      if (typeof c !== 'string') return JSON.stringify(c);
      return (this.meta.cameras || {})[c] || c;
    },
    charLabel(ch) {
      if (typeof ch === 'string') return ch;
      const who = ch.role ? this.roleLabel(ch.role) : ch.code;
      const pose = ch.pose || ch.state;
      return pose ? `${who}（${this.poseLabel(pose)}）` : who;
    },
    async load() {
      this.loading = true;
      try {
        await this.$store.dispatch('studio/loadCommon');
        this.provider = this.provider || this.defaultProvider;
        const id = this.$route.params.id;
        const [kase, shots, assets] = await Promise.all([api.case(id), api.shots(id), api.assets({ for_case: id })]);
        this.kase = kase;
        this.shots = shots;
        this.caseAssets = Object.fromEntries(assets.map((a) => [a.id, a]));
        await this.loadCandidates();
      } catch (e) {
        this.$message.error(`加载失败：${e.message}`);
      } finally {
        this.loading = false;
      }
    },
    async reloadShots() {
      this.shots = await api.shots(this.$route.params.id);
      await this.loadCandidates();
    },
    async loadCandidates() {
      if (!this.node) return;
      const entries = await Promise.all(this.node.shots.map(async (s) => [s.id, await api.shotCandidates(s.id)]));
      this.cands = { ...this.cands, ...Object.fromEntries(entries) };
    },
    switchNode(n) {
      this.$router.push({ name: 'NodeCanvas', params: { id: this.kase.id, order: n.order } });
    },
    preview(url) {
      this.previewUrl = url;
    },
    async replan(s) {
      const ok = await this.$confirm('按题目类型模板 / 病例卡重新规划这个画面？手工修改的规格会被覆盖。', '重新规划', { tone: 'warning' });
      if (!ok) return;
      try {
        await api.planShot(s.id, true);
        this.$message.success('已重新规划');
        await this.reloadShots();
      } catch (e) {
        this.$message.error(e.message);
      }
    },
    async compose(s, relayout) {
      this.$set(this.busy, 'compose' + s.id, true);
      try {
        await api.composeShot(s.id, relayout);
        await this.reloadShots();
      } catch (e) {
        this.$message.error(e.message);
      } finally {
        this.$set(this.busy, 'compose' + s.id, false);
      }
    },
    openJson(s, field) {
      this.jsonEdit = { shot: s, field, text: JSON.stringify(field === 'spec' ? s.spec : s.layout || [], null, 2) };
    },
    async saveJson() {
      let value;
      try {
        value = JSON.parse(this.jsonEdit.text);
      } catch (e) {
        this.$message.error(`JSON 格式错误：${e.message}`);
        return;
      }
      try {
        await api.saveShot(this.jsonEdit.shot.id, { [this.jsonEdit.field]: value });
        this.$message.success(this.jsonEdit.field === 'spec' ? '已保存并重新匹配资产' : '已按布局重新拼版');
        this.jsonEdit = null;
        await this.reloadShots();
      } catch (e) {
        this.$message.error(e.message);
      }
    },
    async openPrompt(s) {
      try {
        const data = await api.shotPrompt(s.id);
        this.promptView = { shot: s, data, custom: '', n: (s.spec && s.spec.variants) || 2, mode: s.mode || 'collage' };
      } catch (e) {
        this.$message.error(e.message);
      }
    },
    async generateFromPrompt() {
      const v = this.promptView;
      this.promptView = null;
      await this.generate(v.shot, { n: v.n, mode: v.mode, prompt: v.custom });
    },
    async generate(s, opts = {}) {
      try {
        const b = await api.generateShot(s.id, {
          n: opts.n || (s.spec && s.spec.variants) || 2,
          mode: opts.mode || s.mode || 'collage',
          prompt: opts.prompt || '',
          provider: this.provider,
        });
        this.$set(this.batches, s.id, b);
        return b;
      } catch (e) {
        this.$message.error(e.message);
        return null;
      }
    },
    async uploadFinished(s, ev) {
      const files = Array.from(ev.target.files || []);
      ev.target.value = '';
      if (!files.length) return;
      this.$set(this.busy, 'upload' + s.id, true);
      try {
        await api.uploadShot(s.id, files);
        this.$message.success(`已上传 ${files.length} 张成品，点开候选图审核后定稿`);
        await this.reloadShots();
      } catch (e) {
        this.$message.error(e.message);
      } finally {
        this.$set(this.busy, 'upload' + s.id, false);
      }
    },
    async onBatchDone(s) {
      this.$delete(this.batches, s.id);
      await this.reloadShots();
    },
    async runPipeline() {
      if (!this.node) return;
      this.running = true;
      try {
        for (const s of this.node.shots) {
          if (!s.draft_url && s.mode === 'collage') await api.composeShot(s.id, true);
          await this.generate(s);
        }
        this.$message.success('已为本节点全部画面提交生成任务');
        await this.reloadShots();
      } catch (e) {
        this.$message.error(e.message);
      } finally {
        this.running = false;
      }
    },
    shotTail(s) {
      if (s.question_number) return qLabel(s.question_number);
      const parts = s.target_dir.split('/');
      return parts.length > 2 ? parts[parts.length - 1] : '节点画面';
    },
    openEditor(s) {
      this.editorShot = s;
      this.editorOpen = true;
    },
    async onShotSaved(shot) {
      await this.reloadShots();
      if (this.node && shot.node_order !== this.node.order) {
        this.editorOpen = false;
        this.$router.push({ name: 'NodeCanvas', params: { id: this.kase.id, order: shot.node_order } });
      }
    },
    async onNodeChanged(order) {
      this.shots = await api.shots(this.$route.params.id);
      if (String(order) !== String(this.$route.params.order)) {
        this.$router.replace({ name: 'NodeCanvas', params: { id: this.kase.id, order } });
      } else {
        await this.loadCandidates();
      }
    },
    async onShotDeleted() {
      await this.reloadShots();
      if (!this.node) this.$router.push({ name: 'CaseDetail', params: { id: this.kase.id } });
    },
    async useExample(l) {
      try {
        await api.useExample(this.examplesShot.id, [l.id]);
        this.$message.success('已加入候选图，可在「⑥ 生成候选」里点开审核、定稿');
        this.examples = await api.shotExamples(this.examplesShot.id);
        await this.reloadShots();
      } catch (e) {
        this.$message.error(e.message);
      }
    },
    async openExamples(s) {
      try {
        this.examplesShot = s;
        this.examples = await api.shotExamples(s.id);
      } catch (e) {
        this.$message.error(e.message);
      }
    },
  },
};
</script>

<style scoped>
/* 以下样式沿用 AI Story 分集画布（ProjectCanvas.vue），CC BY-NC-SA 4.0 */
.project-canvas-container {
  position: relative;
  width: 100%;
  height: 100%;
  display: flex;
  flex-direction: column;
  min-height: 0;
  flex: 1;
}

.canvas-wrapper {
  flex: 1;
  min-height: 0;
  position: relative;
  display: flex;
}

.project-info-node {
  position: absolute;
  top: 1rem;
  left: 1rem;
  right: 1rem;
  z-index: 200;
  background: transparent;
  border: none;
  padding: 0;
  box-shadow: none;
  backdrop-filter: none;
  pointer-events: none;
}

.project-info-main {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  flex-wrap: wrap;
}

.ui-chip-block {
  position: relative;
  pointer-events: auto;
  background: transparent;
  border: 1px solid transparent;
  border-radius: 999px;
  box-shadow: none;
  backdrop-filter: none;
}

.layout-shell.theme-dark .ui-chip-block {
  background: transparent;
  border-color: transparent;
  box-shadow: none;
}

.is-title-chip {
  background: rgba(255, 255, 255, 0.72);
  border-color: rgba(148, 163, 184, 0.18);
  box-shadow: 0 10px 24px rgba(15, 23, 42, 0.08);
  backdrop-filter: blur(10px);
}

.layout-shell.theme-dark .is-title-chip {
  background: rgba(15, 23, 42, 0.68);
  border-color: rgba(148, 163, 184, 0.2);
  box-shadow: 0 10px 24px rgba(2, 6, 23, 0.45);
}

.ui-chip-inline {
  display: inline-flex;
  align-items: center;
  padding: 0.15rem 0.25rem;
}

.ui-action-chip {
  padding: 0.2rem;
}

.project-title-switcher {
  position: relative;
}

.project-title-trigger {
  display: inline-flex;
  align-items: center;
  gap: 0.45rem;
  padding: 0.55rem 0.85rem;
  border: none;
  background: transparent;
  cursor: pointer;
}

.project-name {
  max-width: 260px;
  cursor: pointer;
  margin: 0;
  color: #0f172a;
}

.layout-shell.theme-dark .project-name {
  color: #e2e8f0;
}

.title-chevron {
  width: 1rem;
  height: 1rem;
  color: #64748b;
  transition: transform 0.2s ease;
}

.title-chevron.open {
  transform: rotate(180deg);
}

.episode-dropdown {
  position: absolute;
  top: calc(100% + 0.5rem);
  left: 0;
  width: 340px;
  max-height: 360px;
  overflow-y: auto;
  padding: 0.75rem;
  border-radius: 16px;
  background: rgba(255, 255, 255, 0.96);
  border: 1px solid rgba(148, 163, 184, 0.18);
  box-shadow: 0 18px 36px rgba(15, 23, 42, 0.16);
  backdrop-filter: blur(10px);
}

.layout-shell.theme-dark .episode-dropdown {
  background: rgba(15, 23, 42, 0.96);
  border-color: rgba(148, 163, 184, 0.2);
  box-shadow: 0 18px 36px rgba(2, 6, 23, 0.65);
}

.episode-dropdown-header {
  margin-bottom: 0.5rem;
  padding: 0 0.25rem;
  font-size: 0.78rem;
  font-weight: 600;
  color: #64748b;
}

.episode-search-box {
  position: relative;
  margin-bottom: 0.65rem;
}

.episode-search-icon {
  position: absolute;
  left: 0.85rem;
  top: 50%;
  width: 0.95rem;
  height: 0.95rem;
  color: #94a3b8;
  transform: translateY(-50%);
}

.episode-search-input {
  width: 100%;
  padding: 0.75rem 0.85rem 0.75rem 2.45rem;
  border: 1px solid rgba(148, 163, 184, 0.3);
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.88);
  color: #0f172a;
  outline: none;
}

.layout-shell.theme-dark .episode-search-input {
  background: rgba(15, 23, 42, 0.92);
  border-color: rgba(148, 163, 184, 0.24);
  color: #e2e8f0;
}

.episode-search-input:focus {
  border-color: rgba(20, 184, 166, 0.5);
  box-shadow: 0 0 0 3px rgba(20, 184, 166, 0.14);
}

.episode-options {
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
}

.episode-option {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
  padding: 0.8rem 0.9rem;
  border: 1px solid transparent;
  border-radius: 14px;
  background: transparent;
  cursor: pointer;
  transition: all 0.2s ease;
  text-align: left;
}

.episode-option:hover:not(:disabled),
.episode-option.highlighted:not(:disabled) {
  background: rgba(148, 163, 184, 0.08);
  border-color: rgba(20, 184, 166, 0.28);
  transform: translateY(-1px);
}

.layout-shell.theme-dark .episode-option:hover:not(:disabled),
.layout-shell.theme-dark .episode-option.highlighted:not(:disabled) {
  background: rgba(148, 163, 184, 0.12);
}

.episode-option.active {
  background: rgba(20, 184, 166, 0.12);
  border-color: rgba(20, 184, 166, 0.35);
}

.layout-shell.theme-dark .episode-option.active {
  background: rgba(94, 234, 212, 0.15);
  border-color: rgba(94, 234, 212, 0.35);
}

.episode-option:disabled {
  cursor: default;
}

.episode-option-main {
  display: flex;
  flex-direction: column;
  gap: 0.2rem;
  min-width: 0;
}

.episode-option-title {
  font-size: 0.9rem;
  font-weight: 600;
  color: #0f172a;
}

.layout-shell.theme-dark .episode-option-title {
  color: #e2e8f0;
}

.episode-option-series,
.episode-option-status,
.episode-empty {
  font-size: 0.78rem;
  color: #64748b;
}

.episode-empty {
  padding: 0.75rem 0.5rem 0.25rem;
  text-align: center;
}

.template-chip {
  border: 1px solid rgba(15, 23, 42, 0.08);
  background: rgba(255, 255, 255, 0.82);
  transition: border-color 0.2s ease, box-shadow 0.2s ease, transform 0.2s ease;
}

.template-chip:hover {
  border-color: rgba(20, 184, 166, 0.45);
  box-shadow: 0 12px 24px rgba(20, 184, 166, 0.14);
  transform: translateY(-1px);
}

.layout-shell.theme-dark .template-chip {
  background: rgba(15, 23, 42, 0.86);
  border-color: rgba(148, 163, 184, 0.2);
}

.template-drawer-card,
.asset-drawer-card {
  position: absolute;
  top: calc(100% + 0.35rem);
  right: 0;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  padding: 0.85rem;
  border-radius: 18px;
  background: rgba(255, 255, 255, 0.96);
  border: 1px solid rgba(148, 163, 184, 0.2);
  box-shadow: 0 20px 40px rgba(15, 23, 42, 0.18);
  backdrop-filter: blur(12px);
  z-index: 260;
  pointer-events: auto;
}

.template-drawer-card {
  width: min(720px, calc(100vw - 2.5rem));
  max-height: min(82vh, 920px);
}

.asset-drawer-card {
  width: 360px;
  max-height: 420px;
}

.layout-shell.theme-dark .template-drawer-card,
.layout-shell.theme-dark .asset-drawer-card {
  background: rgba(15, 23, 42, 0.96);
  border-color: rgba(148, 163, 184, 0.2);
  box-shadow: 0 20px 40px rgba(2, 6, 23, 0.72);
}

.template-drawer-header,
.asset-drawer-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 0.75rem;
  margin-bottom: 0.75rem;
}

.template-drawer-title,
.asset-drawer-title {
  font-size: 0.95rem;
  font-weight: 700;
  color: #0f172a;
}

.layout-shell.theme-dark .template-drawer-title,
.layout-shell.theme-dark .asset-drawer-title {
  color: #e2e8f0;
}

.template-drawer-subtitle,
.asset-drawer-subtitle {
  margin-top: 0.2rem;
  font-size: 0.76rem;
  color: #64748b;
}

.template-drawer-stage-tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 0.45rem;
  margin-bottom: 0.8rem;
}

.template-stage-tab {
  display: inline-flex;
  flex-direction: column;
  gap: 0.08rem;
  align-items: flex-start;
  min-width: 92px;
  padding: 0.5rem 0.65rem;
  border-radius: 12px;
  border: 1px solid rgba(148, 163, 184, 0.16);
  background: rgba(255, 255, 255, 0.72);
  color: #0f172a;
  transition: all 0.2s ease;
  font-size: 0.82rem;
}

.template-stage-tab:hover {
  border-color: rgba(20, 184, 166, 0.28);
  box-shadow: 0 10px 22px rgba(20, 184, 166, 0.1);
  transform: translateY(-1px);
}

.template-stage-tab.active {
  border-color: rgba(20, 184, 166, 0.38);
  background: linear-gradient(135deg, rgba(240, 253, 250, 0.92), rgba(236, 253, 245, 0.8));
  box-shadow: 0 12px 28px rgba(20, 184, 166, 0.14);
}

.layout-shell.theme-dark .template-stage-tab {
  background: rgba(15, 23, 42, 0.84);
  color: #e2e8f0;
  border-color: rgba(148, 163, 184, 0.16);
}

.layout-shell.theme-dark .template-stage-tab.active {
  background: linear-gradient(135deg, rgba(15, 118, 110, 0.32), rgba(17, 94, 89, 0.28));
  border-color: rgba(94, 234, 212, 0.36);
}

.template-stage-status {
  font-size: 0.64rem;
  line-height: 1.1;
  color: #64748b;
}

.template-drawer-empty,
.asset-drawer-empty {
  font-size: 0.76rem;
  color: #64748b;
}

.template-drawer-empty {
  padding: 1rem 0.25rem 0.75rem;
  text-align: center;
}

.template-drawer-empty.is-error {
  color: #dc2626;
}

.template-drawer-card :deep(.prompt-template-form) {
  overflow: auto;
  padding-right: 0.2rem;
}

.template-drawer-card :deep(.card) {
  margin-bottom: 0;
  border-radius: 18px;
}

.template-drawer-card :deep(.template-form-toolbar) {
  margin-bottom: 0.1rem;
}


.asset-drawer-list {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  overflow-y: auto;
  padding-right: 0.15rem;
}

.asset-drawer-item {
  display: flex;
  align-items: flex-start;
  gap: 0.75rem;
  padding: 0.75rem 0.8rem;
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.72);
  border: 1px solid rgba(148, 163, 184, 0.14);
  cursor: pointer;
  transition: all 0.2s ease;
}

.asset-drawer-item.is-image {
  align-items: stretch;
}

.asset-drawer-preview {
  width: 84px;
  min-width: 84px;
  height: 84px;
  border-radius: 12px;
  overflow: hidden;
  background: rgba(226, 232, 240, 0.55);
  border: 1px solid rgba(148, 163, 184, 0.16);
  cursor: zoom-in;
}

.layout-shell.theme-dark .asset-drawer-preview {
  background: rgba(30, 41, 59, 0.9);
  border-color: rgba(148, 163, 184, 0.14);
}

.asset-drawer-preview-image,
.asset-drawer-preview-placeholder {
  width: 100%;
  height: 100%;
}

.asset-drawer-preview-image {
  display: block;
  object-fit: cover;
}

.asset-drawer-preview-placeholder {
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 0.6rem;
  color: #64748b;
  font-size: 0.72rem;
  text-align: center;
}

.layout-shell.theme-dark .asset-drawer-item {
  background: rgba(15, 23, 42, 0.84);
  border-color: rgba(148, 163, 184, 0.18);
}

.asset-drawer-item:hover {
  border-color: rgba(20, 184, 166, 0.28);
  box-shadow: 0 10px 22px rgba(20, 184, 166, 0.1);
  transform: translateY(-1px);
}

.asset-drawer-meta {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 0.25rem;
  min-width: 0;
}

.asset-drawer-key-row {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  flex-wrap: wrap;
}

.asset-drawer-key {
  font-size: 0.82rem;
  font-weight: 700;
  color: #0f172a;
}

.layout-shell.theme-dark .asset-drawer-key {
  color: #e2e8f0;
}

.asset-drawer-group {
  padding: 0.1rem 0.45rem;
  border-radius: 999px;
  background: rgba(20, 184, 166, 0.12);
  color: #0f766e;
  font-size: 0.68rem;
}

.layout-shell.theme-dark .asset-drawer-group {
  color: #99f6e4;
}

.asset-drawer-type {
  font-size: 0.76rem;
  color: #64748b;
}

.asset-drawer-description {
  font-size: 0.74rem;
  color: #64748b;
  line-height: 1.45;
}

.meta-item {
  display: flex;
  align-items: center;
  gap: 0.35rem;
  font-size: 0.75rem;
  color: #64748b;
  padding: 0.55rem 0.8rem;
}

.layout-shell.theme-dark .meta-item {
  color: #cbd5e1;
}

.meta-label {
  font-weight: 600;
}

.meta-value {
  color: inherit;
}

.draft-info {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  padding: 0.55rem 0.85rem;
  color: #0f766e;
  font-size: 0.75rem;
}

.layout-shell.theme-dark .draft-info {
  color: #99f6e4;
}

.project-info-node :deep(.btn.btn-ghost),
.project-info-node :deep(.btn.btn-primary),
.project-info-node :deep(.btn.btn-outline) {
  border-radius: 999px;
}

.project-info-node :deep(.btn.btn-ghost) {
  background: #ffffff;
  color: #0f172a;
  border: 1px solid rgba(15, 23, 42, 0.12);
}

.project-info-node :deep(.btn.btn-ghost:hover) {
  border-color: rgba(20, 184, 166, 0.6);
  box-shadow: 0 12px 24px rgba(20, 184, 166, 0.18);
  transform: translateY(-1px);
}

.layout-shell.theme-dark .project-info-node :deep(.btn.btn-ghost) {
  background: rgba(15, 23, 42, 0.9);
  color: #e2e8f0;
  border-color: rgba(148, 163, 184, 0.25);
}

.empty-canvas {
  position: absolute;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 1rem;
  color: hsl(var(--bc) / 0.4);
  z-index: 10;
}

.empty-icon {
  opacity: 0.5;
}

.empty-text {
  font-size: 1.125rem;
  font-weight: 600;
}

.empty-hint {
  font-size: 0.875rem;
}

.episode-dropdown-enter-active,
.episode-dropdown-leave-active {
  transition: all 0.18s ease;
}

.episode-dropdown-enter,
.episode-dropdown-leave-to {
  opacity: 0;
  transform: translateY(-6px);
}

@media (max-width: 768px) {
  .project-info-node {
    left: 0.75rem;
    right: 0.75rem;
    top: 0.75rem;
  }

  .project-name {
    max-width: none;
    width: 100%;
  }

  .episode-dropdown {
    width: min(340px, calc(100vw - 2.5rem));
  }

  .template-drawer-card {
    width: calc(100vw - 2.5rem);
    max-height: 78vh;
  }

  .asset-drawer-card {
    width: min(360px, calc(100vw - 2.5rem));
    right: 0;
  }
}
</style>

<style scoped>
.project-detail {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}
.project-canvas-container {
  position: relative;
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: calc(100vh - 220px);
}
.mf-links {
  position: absolute;
  left: 0;
  top: 0;
  overflow: visible;
  pointer-events: none;
  z-index: 1;
}
.mf-link {
  fill: none;
  stroke: rgba(148, 163, 184, 0.55);
  stroke-width: 2;
  stroke-dasharray: 6 6;
}
.mf-link.done {
  stroke: rgba(20, 184, 166, 0.75);
  stroke-dasharray: none;
}
.mf-node ::v-deep .node-body {
  max-height: none;
  display: flex;
  flex-direction: column;
  gap: 0.6rem;
}
.kv {
  display: flex;
  flex-wrap: wrap;
  gap: 0.3rem;
}
.kv .mf-chip + .mf-chip {
  margin-left: 0;
}
.node-text {
  white-space: pre-wrap;
  font-size: 0.8rem;
  line-height: 1.6;
  max-height: 210px;
  overflow: auto;
}
.node-q {
  font-weight: 600;
  font-size: 0.82rem;
  color: hsl(var(--bc));
}
.spec-lines {
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
  font-size: 0.78rem;
  line-height: 1.5;
  max-height: 220px;
  overflow: auto;
}
.spec-lines b {
  color: #64748b;
  font-weight: 600;
  margin-right: 0.3rem;
}
.asset-mini-list {
  display: flex;
  flex-direction: column;
  gap: 0.3rem;
  max-height: 330px;
  overflow: auto;
}
.asset-mini {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  font-size: 0.78rem;
  padding: 0.25rem 0.35rem;
  border-radius: 8px;
  cursor: pointer;
}
.asset-mini:hover {
  background: rgba(148, 163, 184, 0.14);
}
.asset-mini img,
.asset-mini-ph {
  width: 28px;
  height: 28px;
  border-radius: 6px;
  object-fit: contain;
  background: rgba(148, 163, 184, 0.18);
  flex-shrink: 0;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: #94a3b8;
}
.media-box {
  border-radius: 10px;
  overflow: hidden;
  background: rgba(148, 163, 184, 0.14);
  cursor: zoom-in;
}
.media-box img {
  width: 100%;
  aspect-ratio: 16 / 9;
  object-fit: cover;
  display: block;
}
.cand-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0.4rem;
}
.cand {
  position: relative;
  border-radius: 8px;
  overflow: hidden;
  border: 2px solid transparent;
  cursor: pointer;
  background: rgba(148, 163, 184, 0.14);
}
.cand.is-locked {
  border-color: #22c55e;
}
.cand.is-rejected {
  opacity: 0.4;
}
.cand img {
  width: 100%;
  aspect-ratio: 16 / 9;
  object-fit: cover;
  display: block;
}
.cand .thumb-empty {
  aspect-ratio: 16 / 9;
}
.cand-tag {
  position: absolute;
  top: 0.25rem;
  left: 0.25rem;
}
</style>
