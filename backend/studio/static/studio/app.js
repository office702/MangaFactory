/* 画面工坊 workbench — plain JS, no build step. */
(() => {
  "use strict";

  // ---------- utilities ----------
  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));
  const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const app = $("#app");
  const S = { route: [], overview: null, providers: [], topicTypes: [], cases: [], cache: {}, review: null };

  const token = () => { try { return localStorage.getItem("mf_token") || ""; } catch { return ""; } };
  const setToken = (t) => { try { localStorage.setItem("mf_token", t); } catch { /* ignore */ } };

  async function api(path, { method = "GET", body, form } = {}) {
    const headers = {};
    if (token()) headers.Authorization = `Bearer ${token()}`;
    let payload;
    if (form) payload = form;
    else if (body !== undefined) { headers["Content-Type"] = "application/json"; payload = JSON.stringify(body); }
    const res = await fetch(`/api/${path}`, { method, headers, body: payload });
    if (res.status === 401 || res.status === 403) {
      const t = prompt("需要 API Token（见 .env 的 API_TOKEN）：", token());
      if (t !== null) { setToken(t.trim()); return api(path, { method, body, form }); }
    }
    const text = await res.text();
    let data = null;
    try { data = text ? JSON.parse(text) : null; } catch { data = text; }
    if (!res.ok) {
      const msg = typeof data === "object" && data ? Object.entries(data).map(([k, v]) => (k === "detail" || k === "non_field_errors" ? "" : k + "：") + (Array.isArray(v) ? v.join("；") : typeof v === "object" ? JSON.stringify(v) : v)).join("\n") : String(data);
      throw new Error(msg || `HTTP ${res.status}`);
    }
    return data;
  }

  function toast(msg, kind = "") {
    const el = document.createElement("div");
    el.className = `toast ${kind}`;
    el.textContent = msg;
    $("#toasts").appendChild(el);
    setTimeout(() => el.remove(), kind === "bad" ? 8000 : 3500);
  }

  async function run(fn, okMsg) {
    try { const r = await fn(); if (okMsg) toast(okMsg, "ok"); return r; }
    catch (e) { toast(e.message || String(e), "bad"); throw e; }
  }

  const chip = (text, cls = "") => `<span class="chip ${esc(cls)}">${esc(text)}</span>`;
  const STATUS_LABEL = { ready: "已就绪", unlocked: "未定稿", missing: "缺失", over_limit: "超出参考图上限", uncast: "未选角" };
  const SCOPE_LABEL = { global: "全局", topic_type: "题目类型", case: "病例" };
  const TYPE_LABEL = { character: "人物立绘", item: "道具", scene: "场景" };
  const ISSUES = [["anatomy", "人体结构"], ["airway", "气道/插管"], ["wound", "伤口/术野"], ["instrument", "器械"], ["text", "文字/数字"], ["layout", "版面"], ["identity", "人物一致性"], ["other", "其他"]];
  const providerOptions = () => S.providers.map((p) => `<option value="${esc(p.name)}" ${p.default ? "selected" : ""}>${esc(p.label)}</option>`).join("");

  function openModal(html, onClose) {
    $("#modal-box").innerHTML = `<button class="close" data-act="close-modal">关闭</button>${html}`;
    $("#modal").hidden = false;
    S.onModalClose = onClose;
  }
  function closeModal() {
    $("#modal").hidden = true;
    $("#modal-box").innerHTML = "";
    const cb = S.onModalClose; S.onModalClose = null; S.review = null;
    if (cb) cb();
  }

  // ---------- batch progress (SSE) ----------
  const watching = new Set();
  function watchBatch(batch, onDone) {
    if (watching.has(batch.id)) return;
    watching.add(batch.id);
    refreshBadge();
    const qs = token() ? `?token=${encodeURIComponent(token())}` : "";
    const es = new EventSource(`/api/batches/${batch.id}/events/${qs}`);
    es.addEventListener("progress", (ev) => {
      const d = JSON.parse(ev.data);
      const el = $(`[data-batch-progress="${batch.id}"]`);
      if (el) el.innerHTML = batchProgress(d.batch);
    });
    es.addEventListener("done", (ev) => {
      es.close(); watching.delete(batch.id); refreshBadge();
      const st = JSON.parse(ev.data).status;
      toast(`生成任务 #${batch.id} ${st === "done" ? "完成" : st === "partial" ? "部分失败（其余结果已保留）" : "失败"}`, st === "failed" ? "bad" : "ok");
      if (onDone) onDone(st);
    });
    es.onerror = () => { es.close(); watching.delete(batch.id); refreshBadge(); };
  }
  function batchProgress(b) {
    const pct = Math.round((b.progress / Math.max(1, b.n)) * 100);
    return `<div class="row"><span>#${b.id} ${esc(b.kind_label)} · ${esc(b.status_label)} ${b.progress}/${b.n}</span></div><div class="progress"><i style="width:${pct}%"></i></div>${b.error ? `<div class="muted">${esc(b.error)}</div>` : ""}`;
  }
  function refreshBadge() {
    const n = watching.size;
    const el = $("#active-badge");
    el.hidden = n === 0; el.textContent = n;
  }

  // ---------- router ----------
  function parseRoute() { return (location.hash.replace(/^#\/?/, "") || "overview").split("/"); }
  async function render() {
    S.route = parseRoute();
    const view = S.route[0];
    $$("#nav a").forEach((a) => a.classList.toggle("active", a.dataset.view === view));
    const views = { overview: viewOverview, cases: viewCases, assets: viewAssets, library: viewLibrary, tasks: viewTasks, settings: viewSettings };
    try { await (views[view] || viewOverview)(); }
    catch (e) { app.innerHTML = `<div class="panel empty">加载失败：${esc(e.message)}</div>`; }
  }
  window.addEventListener("hashchange", render);

  // ---------- overview ----------
  async function viewOverview() {
    const o = (S.overview = await api("overview/"));
    app.innerHTML = `
      <h2>总览</h2>
      <div class="cards">
        <div class="panel stat"><span class="muted">素材库图片</span><b>${o.library}</b></div>
        <div class="panel stat"><span class="muted">资产（已定稿 / 全部）</span><b>${o.assets_locked} / ${o.assets}</b></div>
        <div class="panel stat"><span class="muted">病例</span><b>${o.cases}</b></div>
        <div class="panel stat"><span class="muted">画面（已定稿 / 全部）</span><b>${o.shots_locked} / ${o.shots}</b></div>
        <div class="panel stat"><span class="muted">待更新画面</span><b>${o.shots_stale}</b></div>
        <div class="panel stat"><span class="muted">进行中的任务</span><b>${o.batches_active}</b></div>
      </div>
      <div class="panel" style="margin-top:16px">
        <h3>工作流程</h3>
        <ol>
          <li><b>导入病例</b>：在「病例与节点」从 healthcaregame 导入 <code>case.js</code>，每个节点和每道题生成一个画面（对应游戏图片目录），现有游戏图片进入素材库。</li>
          <li><b>补齐资产</b>：在病例页查看「资产需求」，到「资产圣经」为缺失或未定稿的人物、道具、场景生成候选并定稿；也可以直接把素材库里的现有图片设为定稿锚点。差分（如患者已插管状态）基于已定稿主资产生成。</li>
          <li><b>逐个画面出图</b>：① 解析描述 → ② 资产匹配 → ③ 补齐缺失资产 → ④ 风格与机位 → ⑤ 合成 CG → ⑥ 审核（核对清单、框选局部重画）→ ⑦ 定稿导出。</li>
          <li><b>导出</b>：写入 <code>${esc(o.export_dir)}</code>，目录结构与游戏一致。</li>
        </ol>
        <p class="muted">当前生图模型：${esc(o.default_provider)}（未接入真实 API 时为本地占位图）；任务执行方式：${esc(o.task_runner)}。</p>
      </div>`;
  }

  // ---------- cases & shots ----------
  async function loadCommon() {
    if (!S.providers.length) S.providers = await api("providers/");
    if (!S.meta) S.meta = await api("meta/");
    S.topicTypes = await api("topic-types/");
    S.cases = await api("cases/");
  }

  async function viewCases() {
    await loadCommon();
    const caseId = S.route[1] || (S.cases[0] && String(S.cases[0].id));
    const shotId = S.route[2] === "shots" ? S.route[3] : null;
    if (!caseId) {
      app.innerHTML = `<h2>病例与节点</h2><div class="panel">${importForm()}</div>`;
      return;
    }
    const kase = S.cases.find((c) => String(c.id) === String(caseId));
    const shots = await api(`shots/?case=${caseId}`);
    app.innerHTML = `
      <div class="split">
        <div class="side panel">
          <div class="row between"><b>病例</b><button class="small" data-act="show-import">导入</button></div>
          <select data-change="pick-case" style="width:100%;margin:6px 0">${S.cases.map((c) => `<option value="${c.id}" ${String(c.id) === String(caseId) ? "selected" : ""}>${esc(c.code)} · ${esc(c.surgery || c.title)}</option>`).join("")}</select>
          <div class="row"><button class="small" data-act="case-needs" data-id="${caseId}">资产需求</button><button class="small" data-act="case-plan" data-id="${caseId}">全部重新规划</button><button class="small primary" data-act="case-export" data-id="${caseId}">导出定稿</button></div>
          ${shotTree(shots, shotId, caseId)}
        </div>
        <div id="shot-pane"><div class="panel empty">加载中…</div></div>
      </div>`;
    if (shotId) await renderShot(shotId);
    else await renderCaseSummary(kase, shots);
  }

  function importForm() {
    return `
      <h3>从 healthcaregame 导入病例</h3>
      <div class="fields">
        <label class="field"><span>游戏病例 id</span><input id="imp-code" value="lmx-liver"></label>
        <label class="field"><span>题目类型（手术类型）</span><select id="imp-topic">${S.topicTypes.map((t) => `<option value="${t.id}">${esc(t.name)}</option>`).join("")}</select></label>
        <label class="field"><span>healthcaregame 目录（留空用 .env）</span><input id="imp-dir" placeholder="E:/Project/healthcaregame"></label>
      </div>
      <p class="muted">读取 <code>anesthesia-game/cases/&lt;id&gt;/case.js</code> 和 <code>cases/&lt;id&gt;/case.json</code>；现有游戏图片导入素材库，实拍照片目录自动跳过。重复导入只会更新，不会删除已有工作。</p>
      <button class="primary" data-act="do-import">从游戏导入</button>
      <h3>导入病例卡（JSON）</h3>
      <p class="muted">病例卡描述患者、选角、器械包和每个画面的出场人物与器械，格式见 docs/病例卡格式.md。</p>
      <div class="row"><input type="file" id="card-file" accept=".json,application/json"><label><input type="checkbox" id="card-images" checked> 同时导入游戏现有图片到素材库</label>
        <button class="primary" data-act="do-import-card">导入病例卡</button></div>`;
  }

  function shotTree(shots, selId, caseId) {
    let html = "", phase = "", node = "";
    for (const s of shots) {
      if (s.phase !== phase) { phase = s.phase; html += `<div class="tree-phase">${esc(phase)}</div>`; }
      const isNode = !s.question_number;
      if (isNode) node = s.node_name;
      const label = isNode ? `${esc(s.node_name)} <span class="muted">节点画面</span>` : `q${String(s.question_number).padStart(2, "0")} ${esc(shortQ(s.question_text))}`;
      html += `<ul class="list"><li class="${isNode ? "" : "indent"} ${String(s.id) === String(selId) ? "sel" : ""}" data-act="open-shot" data-case="${caseId}" data-id="${s.id}">
        <span>${label}</span><span>${s.stale ? chip("待更新", "warn") : ""}${chip(s.status_label, "s-" + s.status)}</span></li></ul>`;
    }
    return html || '<div class="empty">没有画面</div>';
  }
  const shortQ = (t) => (t || "").replace(/[？?。].*$/, "").slice(0, 14);

  const roleLabel = (r) => (S.meta && S.meta.roles[r]) || r;
  const poseLabel = (p) => (S.meta && S.meta.poses[p]) || p;

  async function renderCaseSummary(c, shots) {
    const chars = await api(`assets/?asset_type=character&base_only=1&for_case=${c.id}`);
    const used = new Set();
    shots.forEach((s) => ((s.spec && s.spec.characters) || []).forEach((ch) => ch.role && used.add(ch.role)));
    const roles = Array.from(new Set([...Object.keys(c.casting || {}), ...used]));
    const done = shots.filter((s) => s.status === "locked").length;
    const actorOpts = (role, current) => {
      const cats = (S.meta.role_categories || {})[role];
      const list = chars.filter((a) => !cats || cats.includes(a.category) || a.code === current);
      return `<option value="">（未选角）</option>` + list.map((a) => `<option value="${esc(a.code)}" ${a.code === current ? "selected" : ""}>${esc(a.name)}${a.scope === "case" ? "（本病例）" : ""}</option>`).join("");
    };
    const appearances = (r) => shots.filter((s) => ((s.spec && s.spec.characters) || []).some((ch) => ch.role === r)).length;
    $("#shot-pane").innerHTML = `<div class="panel stack">
      <h2>${esc(c.code)} · ${esc(c.surgery || c.title)}</h2>
      <dl class="kv"><dt>题目类型</dt><dd>${esc(c.topic_type_name || "未设置")}</dd><dt>患者</dt><dd>${esc(c.patient_summary)}</dd>
        <dt>画面</dt><dd>${done} / ${shots.length} 已定稿</dd><dt>病例卡</dt><dd>${c.has_card ? `<a href="#" data-act="case-card" data-id="${c.id}">查看 JSON</a>` : "无（由游戏 case.js 导入）"}</dd></dl>
      <p class="muted">流程：病例卡 → 选角 → 每个画面自动拼版（场景 + 演员姿态 + 患者状态 + 器械）→ 让 AI 重绘成写实照片 → 审核定稿 → 导出。</p>
    </div>
    <div class="panel stack" style="margin-top:12px">
      <div class="row between"><h3 style="margin:0">选角（每个病例可自定义）</h3><button class="primary small" data-act="casting-save" data-id="${c.id}">保存选角并重新拼版</button></div>
      <table><thead><tr><th>角色</th><th>演员 / 人物（素材库）</th><th>出场画面数</th></tr></thead><tbody>
      ${roles.map((r) => `<tr><td>${esc(roleLabel(r))} <span class="muted">${esc(r)}</span></td>
        <td><select class="cast-sel" data-role="${esc(r)}" style="width:100%">${actorOpts(r, (c.casting || {})[r])}</select></td>
        <td>${appearances(r)}</td></tr>`).join("")}
      </tbody></table>
      <div class="muted">演员是全局资产（目前为临时虚构人物，拿到肖像授权后在「资产圣经」替换锚点即可）；患者和家属是本病例资产。</div>
    </div>
    <div class="panel stack" style="margin-top:12px">
      <h3 style="margin:0">器械包（${(c.kit || []).length} 件）</h3>
      <div>${(c.kit || []).map((k) => chip(k)).join("")}</div>
      <details><summary>游戏原通用提示词（对照）</summary><div class="pre">${esc(c.reference_prompt || "")}</div></details>
      <div class="row"><button data-act="case-compose-all" data-id="${c.id}">全部重新拼版</button></div>
    </div>`;
  }

  async function renderShot(id) {
    const [shot, cands, examples, preview] = await Promise.all([
      api(`shots/${id}/`), api(`shots/${id}/candidates/`), api(`shots/${id}/examples/`), api(`shots/${id}/prompt-preview/`),
    ]);
    S.cache.shot = shot; S.cache.cands = cands;
    const plan = shot.reference_plan || [];
    const missing = plan.filter((r) => r.status === "missing" || r.status === "unlocked");
    const steps = [
      ["① 解析描述", !!Object.keys(shot.spec || {}).length],
      ["② 资产匹配", plan.length > 0],
      ["③ 补齐资产", plan.length > 0 && missing.length === 0],
      ["④ 风格机位", !!(shot.spec && shot.spec.style_preset)],
      ["⑤ 合成 CG", cands.length > 0],
      ["⑥ 审核修改", cands.some((c) => c.locked)],
      ["⑦ 定稿导出", shot.status === "locked"],
    ];
    $("#shot-pane").innerHTML = `
      <div class="panel stack">
        <div class="row between">
          <h2 style="margin:0">${esc(shot.phase)} · ${esc(shot.node_name)}${shot.question_number ? ` · 考题 ${shot.question_number}` : " · 节点画面"}</h2>
          <span>${shot.stale ? chip("引用资产已更新，建议重新生成", "warn") : ""}${chip(shot.status_label, "s-" + shot.status)}</span>
        </div>
        <div class="muted">游戏目录：<code>${esc(shot.game_dir)}</code>${shot.mirror ? " · 游戏中会水平镜像" : ""}</div>
        <div class="steps">${steps.map(([t, ok]) => `<span class="step ${ok ? "done" : "todo"}">${t}</span>`).join("")}</div>
        ${shot.question_text ? `<div><h4>考题</h4><div>${esc(shot.question_text)}</div></div>` : ""}
        <div><h4>节点描述（来自病例）</h4><div class="pre">${esc(shot.description || "（无）")}</div></div>
      </div>

      <div class="panel stack" style="margin-top:12px">
        <div class="row between"><h3 style="margin:0">① ④ 画面规格</h3>
          <div class="row"><button class="small" data-act="shot-plan" data-id="${shot.id}" data-reset="1">按模板重新规划</button><button class="small primary" data-act="shot-save-spec" data-id="${shot.id}">保存规格</button></div></div>
        <textarea id="spec-json" class="code">${esc(JSON.stringify(shot.spec, null, 2))}</textarea>
        <div class="muted">characters / items 写资产 code，状态用 <code>state</code>（如 patient 的 <code>or_intubated</code>）。保存后自动重新匹配资产。</div>
      </div>

      <div class="panel stack" style="margin-top:12px">
        <h3 style="margin:0">② ③ 资产匹配（参考图顺序）</h3>
        <table><thead><tr><th>#</th><th>类型</th><th>资产</th><th>层级</th><th>状态</th><th>姿态 / 动作</th><th></th></tr></thead><tbody>
        ${plan.map((r) => `<tr><td>${r.index ?? "—"}</td><td>${esc({ scene: "场景", character: "人物", item: "道具" }[r.role] || r.role)}${r.cast_role ? `<div class="muted">${esc(roleLabel(r.cast_role))}</div>` : ""}</td>
          <td>${esc(r.asset_name || r.code)}${r.variant ? ` <span class="muted">@${esc(r.variant)}</span>` : ""}${r.asset_id && !r.exact_variant && r.variant ? ' <span class="muted">（未找到该状态，用主资产）</span>' : ""}</td>
          <td>${esc(SCOPE_LABEL[r.asset_scope] || "")}</td><td>${chip(STATUS_LABEL[r.status] || r.status, "s-" + r.status)}</td><td>${r.visible === "hands_only" ? "只露双手 " : ""}${r.variant ? `<span class="muted">${esc(poseLabel(r.variant))}</span> ` : ""}${esc(r.action || "")}</td>
          <td>${r.asset_id ? `<a href="#/assets/${r.asset_id}">去处理</a>` : `<a href="#/assets/new/${encodeURIComponent(r.code)}">新建</a>`}</td></tr>`).join("") || '<tr><td colspan="7" class="empty">尚未规划</td></tr>'}
        </tbody></table>
        ${missing.length ? `<div class="muted">有 ${missing.length} 个资产未定稿：仍可生成 CG（缺少的参考图不会带上），但人物和器械一致性无法保证。</div>` : ""}
      </div>

      <div class="panel stack" style="margin-top:12px">
        <div class="row between"><h3 style="margin:0">⑤-a 拼版草图（场景 + 演员 + 患者 + 器械）</h3>
          <div class="row"><button class="small" data-act="shot-compose" data-id="${shot.id}" data-relayout="1">自动排版</button><button class="small" data-act="shot-compose" data-id="${shot.id}" data-relayout="0">按布局重新拼版</button></div></div>
        ${shot.draft_url ? `<img src="${esc(shot.draft_url)}" style="width:100%;border-radius:8px;border:1px solid var(--line)">` : '<div class="empty">还没有拼版草图，点「自动排版」生成</div>'}
        <details><summary>布局（x = 中心、y = 底边、h = 高度，均为画面比例；可手动调整）</summary>
          <textarea id="layout-json" class="code" style="min-height:160px">${esc(JSON.stringify(shot.layout || [], null, 1))}</textarea>
          <button class="small primary" data-act="shot-save-layout" data-id="${shot.id}">保存布局并重新拼版</button></details>
        ${shot.reference_prompt ? `<details><summary>游戏原提示词（对照）</summary><div class="pre">${esc(shot.reference_prompt)}</div></details>` : ""}
      </div>

      <div class="panel stack" style="margin-top:12px">
        <h3 style="margin:0">⑤-b 生成候选</h3>
        <details><summary>提示词预览（${(preview.references || []).length} 张参考图）</summary><div class="pre">${esc(preview.prompt || preview.note || "")}</div></details>
        <label class="field"><span>自定义提示词（留空使用自动组装的提示词）</span><textarea id="cg-prompt" placeholder="可选"></textarea></label>
        <div class="row"><label>张数 <input id="cg-n" type="number" min="1" max="8" value="${(shot.spec && shot.spec.variants) || 2}" style="width:60px"></label>
          <select id="cg-mode"><option value="collage" ${shot.mode === "collage" ? "selected" : ""}>拼版重绘（推荐）</option><option value="multi_ref" ${shot.mode === "multi_ref" ? "selected" : ""}>多参考图直出</option></select>
          <select id="cg-provider">${providerOptions()}</select>
          <button class="primary" data-act="shot-generate" data-id="${shot.id}">生成候选</button>
          <span class="grow" data-batch-progress="pending-${shot.id}"></span></div>
      </div>

      <div class="panel stack" style="margin-top:12px">
        <h3 style="margin:0">⑥ ⑦ 候选图（点击进入审核；可定稿多张，游戏随机使用）</h3>
        <div class="grid wide">${cands.map((c) => candCard(c)).join("") || '<div class="empty">还没有候选图</div>'}</div>
      </div>

      <div class="panel stack" style="margin-top:12px">
        <h3 style="margin:0">游戏中现有图片（素材库）</h3>
        <div class="grid">${examples.map((l) => `<div class="thumb" data-act="lib-detail" data-id="${l.id}"><img loading="lazy" src="${esc(l.thumbnail_url)}"><div class="cap"><div class="t">${esc(l.title.split("/").pop())}</div></div></div>`).join("") || '<div class="empty">此目录没有现有图片</div>'}</div>
      </div>

      <div class="panel stack" style="margin-top:12px">
        <h3 style="margin:0">临床核对清单</h3>
        <ul>${(shot.checklist || []).map((c) => `<li>${esc(c)}</li>`).join("")}</ul>
      </div>`;
  }

  function candCard(c) {
    const kind = { cg: "", edit: "局部修改", asset: "", variant: "差分" }[c.batch_kind] || "";
    return `<div class="thumb ${c.locked ? "locked" : ""} ${c.rejected ? "rejected" : ""}" data-act="${c.status === "ok" ? "review" : ""}" data-id="${c.id}">
      ${c.status === "ok" ? `<img loading="lazy" src="${esc(c.thumbnail_url)}">` : `<div class="empty">${c.status === "failed" ? "失败：" + esc(c.error) : "生成中…"}</div>`}
      <div class="corner">${c.locked ? chip("已定稿", "ok") : ""}${kind ? chip(kind) : ""}${c.annotations && c.annotations.some((a) => !a.resolved) ? chip("有标注", "warn") : ""}</div>
      <div class="cap row between"><span class="muted">#${c.id} · 批次 ${c.batch}</span>${c.status === "ok" ? `<button class="small" data-act="cand-lock" data-id="${c.id}" data-locked="${c.locked ? 0 : 1}">${c.locked ? "取消定稿" : "定稿"}</button>` : ""}</div>
    </div>`;
  }

  // ---------- review modal ----------
  async function openReview(candId) {
    const c = await api(`candidates/${candId}/`);
    const shot = c.shot ? await api(`shots/${c.shot}/`) : null;
    S.review = { c, shot, drafts: [] };
    drawReview();
  }

  function drawReview() {
    const { c, shot } = S.review;
    const layout = shot && shot.spec ? true : false;
    const checklist = shot ? shot.checklist : [];
    openModal(`
      <h2>审核候选 #${c.id} <span class="muted">${shot ? esc(shot.node_name) + (shot.question_number ? " · q" + shot.question_number : "") : ""}</span></h2>
      <div class="review">
        <div>
          <div class="canvas-wrap" id="cw">
            <img src="${esc(c.image_url)}" id="rv-img">
            ${layout ? `<div class="zone" style="left:0;top:0;width:30%;height:40%"></div><div class="zone" style="right:0;top:0;width:33%;height:100%"></div>` : ""}
            <div class="layer" id="rv-layer"></div>
          </div>
          <div class="muted" style="margin-top:6px">在图上拖拽框出问题区域；黄色虚线为游戏遮挡区（左上监护、右侧答题栏）。</div>
          <details style="margin-top:6px"><summary>本图提示词与参考图</summary><div class="pre">${esc(c.batch_prompt)}</div>
            <ul>${(c.batch_references || []).map((r) => `<li>参考图 ${r.index}：${esc(r.label)} <span class="muted">${esc(r.kind)} #${r.id} v${r.version}</span></li>`).join("")}</ul></details>
        </div>
        <div class="stack">
          <div class="row">
            <button class="primary" data-act="cand-lock" data-id="${c.id}" data-locked="${c.locked ? 0 : 1}">${c.locked ? "取消定稿" : (c.shot ? "定稿（可多张）" : "定稿为锚点")}</button>
            <button data-act="cand-reject" data-id="${c.id}" data-val="${c.rejected ? 0 : 1}">${c.rejected ? "取消淘汰" : "淘汰"}</button>
            <a class="btn" href="${esc(c.image_url)}" target="_blank">原图</a>
          </div>
          ${checklist.length ? `<div><h4>临床核对清单</h4><div class="checklist">${checklist.map((t, i) => `<label><input type="checkbox" data-change="check-item" data-i="${i}" ${c.checklist_result && c.checklist_result[i] ? "checked" : ""}> ${esc(t)}</label>`).join("")}</div></div>` : ""}
          <div><h4>问题标注</h4><div id="ann-list">${annList()}</div></div>
          <div class="stack">
            <h4>局部重画</h4>
            <textarea id="edit-instr" placeholder="补充修改说明（可选），例如：导管改为从右口角引出，白色胶布横贴两颊"></textarea>
            <div class="row"><label>张数 <input id="edit-n" type="number" min="1" max="4" value="1" style="width:56px"></label>
              <button class="primary" data-act="cand-edit" data-id="${c.id}">按未解决的标注重画</button></div>
            <div data-batch-progress="edit-${c.id}"></div>
          </div>
        </div>
      </div>`, () => { if (S.route[0] === "cases" && S.cache.shot) renderShot(S.cache.shot.id); else render(); });
    drawBoxes();
    bindDrawing();
  }

  function annList() {
    const { c, drafts } = S.review;
    const rows = c.annotations.map((a, i) => `<div class="row" style="margin-bottom:4px">${chip(i + 1)}${chip(a.issue_label, a.resolved ? "ok" : "bad")}<span class="grow">${esc(a.note)}</span>${a.resolved ? '<span class="muted">已处理</span>' : ""}<button class="small danger" data-act="ann-del" data-id="${a.id}">删除</button></div>`);
    const dr = drafts.map((d, i) => `<div class="stack panel" style="padding:8px">
      <div class="row">${chip("新标注 " + (i + 1), "warn")}<select data-change="draft-issue" data-i="${i}">${ISSUES.map(([k, v]) => `<option value="${k}" ${d.issue_type === k ? "selected" : ""}>${v}</option>`).join("")}</select></div>
      <input placeholder="问题说明，例如：钳子拿反了" data-change="draft-note" data-i="${i}" value="${esc(d.note)}">
      <div class="row"><button class="small primary" data-act="draft-save" data-i="${i}">保存标注</button><button class="small" data-act="draft-drop" data-i="${i}">放弃</button></div></div>`);
    return rows.join("") + dr.join("") || '<div class="muted">暂无标注</div>';
  }

  function drawBoxes() {
    const layer = $("#rv-layer");
    if (!layer) return;
    const { c, drafts } = S.review;
    layer.innerHTML = c.annotations.map((a, i) => box(a, i + 1, a.resolved ? "resolved" : "")).join("") + drafts.map((d, i) => box(d, "新" + (i + 1), "draft")).join("");
  }
  const box = (a, label, cls) => `<div class="box ${cls}" style="left:${a.x * 100}%;top:${a.y * 100}%;width:${a.w * 100}%;height:${a.h * 100}%"><span>${esc(label)}${a.issue_label ? " " + esc(a.issue_label) : ""}</span></div>`;

  function bindDrawing() {
    const layer = $("#rv-layer");
    let start = null, temp = null;
    const pos = (e) => { const r = layer.getBoundingClientRect(); return { x: Math.min(1, Math.max(0, (e.clientX - r.left) / r.width)), y: Math.min(1, Math.max(0, (e.clientY - r.top) / r.height)) }; };
    layer.addEventListener("mousedown", (e) => { start = pos(e); temp = document.createElement("div"); temp.className = "box draft"; layer.appendChild(temp); });
    window.addEventListener("mousemove", (e) => {
      if (!start || !temp) return;
      const p = pos(e);
      Object.assign(temp.style, { left: Math.min(p.x, start.x) * 100 + "%", top: Math.min(p.y, start.y) * 100 + "%", width: Math.abs(p.x - start.x) * 100 + "%", height: Math.abs(p.y - start.y) * 100 + "%" });
    });
    window.addEventListener("mouseup", (e) => {
      if (!start || !S.review) { start = null; return; }
      const p = pos(e);
      const b = { x: Math.min(p.x, start.x), y: Math.min(p.y, start.y), w: Math.abs(p.x - start.x), h: Math.abs(p.y - start.y), issue_type: "other", note: "" };
      start = null; temp = null;
      if (b.w > 0.01 && b.h > 0.01) S.review.drafts.push(b);
      $("#ann-list").innerHTML = annList();
      drawBoxes();
    });
  }

  // ---------- assets ----------
  async function viewAssets() {
    await loadCommon();
    const sel = S.route[1];
    const f = S.cache.assetFilter || { scope: "", asset_type: "", q: "", for_case: "" };
    const params = new URLSearchParams(Object.entries(f).filter(([, v]) => v));
    const assets = await api(`assets/?${params}`);
    const groups = {};
    for (const a of assets) (groups[a.asset_type] ||= []).push(a);
    app.innerHTML = `
      <div class="split">
        <div class="side panel">
          <div class="row between"><b>资产圣经</b><button class="small primary" data-act="asset-new">新建资产</button></div>
          <div class="stack" style="margin:8px 0">
            <input placeholder="搜索名称 / code" value="${esc(f.q)}" data-change="af-q" style="width:100%">
            <div class="row">
              <select data-change="af-scope"><option value="">全部层级</option>${Object.entries(SCOPE_LABEL).map(([k, v]) => `<option value="${k}" ${f.scope === k ? "selected" : ""}>${v}</option>`).join("")}</select>
              <select data-change="af-type"><option value="">全部类型</option>${Object.entries(TYPE_LABEL).map(([k, v]) => `<option value="${k}" ${f.asset_type === k ? "selected" : ""}>${v}</option>`).join("")}</select>
            </div>
            <select data-change="af-case" style="width:100%"><option value="">不限病例（全部资产）</option>${S.cases.map((c) => `<option value="${c.id}" ${String(f.for_case) === String(c.id) ? "selected" : ""}>病例 ${esc(c.code)} 可用的资产</option>`).join("")}</select>
          </div>
          ${Object.entries(groups).map(([t, list]) => `<div class="tree-phase">${TYPE_LABEL[t] || t}（${list.length}）</div><ul class="list">${list.map((a) => `<li class="${a.parent ? "indent" : ""} ${String(a.id) === String(sel) ? "sel" : ""}" data-act="open-asset" data-id="${a.id}"><span>${esc(a.parent ? a.name.replace(a.parent_name + " · ", "· ") : a.name)} <span class="muted">${esc(SCOPE_LABEL[a.scope])}</span></span>${chip(a.status_label, "s-" + a.status)}</li>`).join("")}</ul>`).join("") || '<div class="empty">没有资产</div>'}
        </div>
        <div id="asset-pane">${sel && sel !== "new" ? '<div class="panel empty">加载中…</div>' : sel === "new" ? "" : '<div class="panel empty">选择一个资产，或新建。</div>'}</div>
      </div>`;
    if (sel === "new") renderAssetForm({ code: decodeURIComponent(S.route[2] || ""), scope: "global", asset_type: "item" });
    else if (sel) await renderAsset(sel);
  }

  function assetFields(a) {
    const opt = (list, v) => list.map(([k, l]) => `<option value="${k}" ${v === k ? "selected" : ""}>${l}</option>`).join("");
    return `<div class="fields">
      <label class="field"><span>名称</span><input id="af-name" value="${esc(a.name)}"></label>
      <label class="field"><span>code（语义标识）</span><input id="af-code" value="${esc(a.code)}" ${a.id ? "disabled" : ""}></label>
      <label class="field"><span>类型</span><select id="af-type" ${a.id ? "disabled" : ""}>${opt(Object.entries(TYPE_LABEL), a.asset_type)}</select></label>
      <label class="field"><span>分类</span><input id="af-category" value="${esc(a.category)}" placeholder="anesthesiologist / airway / or …"></label>
      <label class="field"><span>层级</span><select id="af-scope" ${a.parent ? "disabled" : ""}>${opt(Object.entries(SCOPE_LABEL), a.scope)}</select></label>
      <label class="field"><span>题目类型（层级=题目类型时）</span><select id="af-topic"><option value="">—</option>${S.topicTypes.map((t) => `<option value="${t.id}" ${String(a.topic_type) === String(t.id) ? "selected" : ""}>${esc(t.name)}</option>`).join("")}</select></label>
      <label class="field"><span>病例（层级=病例时）</span><select id="af-case"><option value="">—</option>${S.cases.map((c) => `<option value="${c.id}" ${String(a.case) === String(c.id) ? "selected" : ""}>${esc(c.code)}</option>`).join("")}</select></label>
      <label class="field"><span>透明底（抠图）</span><select id="af-transparent"><option value="1" ${a.transparent ? "selected" : ""}>是</option><option value="0" ${a.transparent === false ? "selected" : ""}>否</option></select></label>
    </div>
    ${a.parent ? `<label class="field"><span>差分修改说明（相对主资产改什么）</span><textarea id="af-variant">${esc(a.variant_instruction)}</textarea></label>` : `<label class="field"><span>锁定外貌 / 材质描述</span><textarea id="af-appearance">${esc(a.locked_appearance)}</textarea></label>`}
    <label class="field"><span>临床正确要点（每行一条；会写入提示词和核对清单）</span><textarea id="af-notes">${esc(a.correctness_notes)}</textarea></label>
    <label class="field"><span>标签（逗号分隔）</span><input id="af-tags" value="${esc((a.tags || []).join(", "))}"></label>`;
  }

  function readAssetForm(a) {
    const v = (id) => ($(id) ? $(id).value : undefined);
    const body = {
      name: v("#af-name"), category: v("#af-category"), correctness_notes: v("#af-notes"),
      tags: (v("#af-tags") || "").split(/[,，]/).map((s) => s.trim()).filter(Boolean),
      transparent: v("#af-transparent") === "1",
    };
    if (!a.id) { body.code = v("#af-code"); body.asset_type = v("#af-type"); }
    if (!a.parent) { body.scope = v("#af-scope"); body.topic_type = v("#af-topic") || null; body.case = v("#af-case") || null; body.locked_appearance = v("#af-appearance"); }
    else body.variant_instruction = v("#af-variant");
    return body;
  }

  function renderAssetForm(a) {
    $("#asset-pane").innerHTML = `<div class="panel stack"><h2>新建资产</h2>${assetFields(a)}<div class="row"><button class="primary" data-act="asset-create">创建</button></div></div>`;
  }

  async function renderAsset(id) {
    const [a, cands, preview, variants] = await Promise.all([api(`assets/${id}/`), api(`assets/${id}/candidates/`), api(`assets/${id}/prompt-preview/`), api(`assets/?parent=${id}`)]);
    S.cache.asset = a;
    $("#asset-pane").innerHTML = `
      <div class="panel stack">
        <div class="row between"><h2 style="margin:0">${esc(a.name)} <span class="muted">${esc(a.code)}${a.variant_label ? "@" + esc(a.variant_label) : ""}</span></h2>
          <span>${chip(a.type_label)}${chip(a.scope_label + (a.topic_type_name ? "：" + a.topic_type_name : "") + (a.case_code ? "：" + a.case_code : ""))}${chip(a.status_label + (a.version ? " v" + a.version : ""), "s-" + a.status)}</span></div>
        ${a.parent ? `<div class="muted">差分自 <a href="#/assets/${a.parent}">${esc(a.parent_name)}</a>${a.parent_status !== "locked" ? "（主资产尚未定稿，需先定稿主资产）" : ""}</div>` : ""}
        <div class="row" style="align-items:flex-start">
          <div>${a.anchor_url ? `<img class="anchor" src="${esc(a.anchor_transparent_url || a.anchor_url)}">` : '<div class="empty panel" style="width:280px">尚无定稿锚点图</div>'}</div>
          <div class="stack grow">
            <div class="row"><button data-act="asset-pick-library" data-id="${a.id}">从素材库选为锚点</button>
              <label class="btn">上传人工精修图<input type="file" accept="image/*" hidden data-change="asset-upload" data-id="${a.id}"></label></div>
            <div class="muted">定稿锚点后，所有用到此资产的画面生成都会带上它作为参考图；重新定稿会把已定稿的相关画面标为「待更新」。</div>
          </div>
        </div>
        ${assetFields(a)}
        <div class="row"><button class="primary" data-act="asset-save" data-id="${a.id}">保存</button><button class="danger" data-act="asset-delete" data-id="${a.id}">删除</button></div>
      </div>
      ${!a.parent ? `<div class="panel stack" style="margin-top:12px">
        <div class="row between"><h3 style="margin:0">差分（状态 / 表情 / 动作 / 变体）</h3><button class="small" data-act="variant-new" data-id="${a.id}">新建差分</button></div>
        <ul class="list">${variants.map((v) => `<li data-act="open-asset" data-id="${v.id}"><span>${esc(v.name)} <span class="muted">@${esc(v.variant_label)}</span></span>${chip(v.status_label, "s-" + v.status)}</li>`).join("") || '<li class="muted">暂无差分</li>'}</ul>
      </div>` : ""}
      <div class="panel stack" style="margin-top:12px">
        <h3 style="margin:0">生成候选</h3>
        <details><summary>提示词预览</summary><div class="pre">${esc(preview.prompt || preview.note || "")}</div></details>
        <label class="field"><span>自定义提示词（留空用自动组装）</span><textarea id="as-prompt"></textarea></label>
        <div class="row"><label>张数 <input id="as-n" type="number" min="1" max="8" value="2" style="width:60px"></label><select id="as-provider">${providerOptions()}</select>
          <button class="primary" data-act="asset-generate" data-id="${a.id}">生成</button><span class="grow" data-batch-progress="asset-${a.id}"></span></div>
        <div class="grid">${cands.map((c) => `<div class="thumb tall ${c.locked ? "locked" : ""}" data-act="${c.status === "ok" ? "review" : ""}" data-id="${c.id}">
          ${c.status === "ok" ? `<img loading="lazy" src="${esc(c.thumbnail_url)}">` : `<div class="empty">${c.status === "failed" ? "失败：" + esc(c.error) : "生成中…"}</div>`}
          <div class="corner">${c.locked ? chip("当前锚点", "ok") : ""}</div>
          <div class="cap row between"><span class="muted">#${c.id}</span>${c.status === "ok" && !c.locked ? `<button class="small" data-act="cand-lock" data-id="${c.id}" data-locked="1">定稿</button>` : ""}</div></div>`).join("") || '<div class="empty">暂无候选</div>'}</div>
      </div>`;
  }

  // ---------- library ----------
  async function viewLibrary() {
    await loadCommon();
    const f = S.cache.libFilter || { kind: "", q: "", target_dir: "", privacy_status: "" };
    const params = new URLSearchParams(Object.entries(f).filter(([, v]) => v));
    const [items, facets] = await Promise.all([api(`library/?${params}`), api("library/facets/")]);
    const opt = (list, v) => list.map(([k, l]) => `<option value="${esc(k)}" ${v === k ? "selected" : ""}>${esc(l)}</option>`).join("");
    app.innerHTML = `
      <div class="panel stack">
        <div class="row between"><h2 style="margin:0">素材库 <span class="muted">${items.length} / ${facets.total}</span></h2>
          <label class="btn primary">上传图片<input type="file" accept="image/*" multiple hidden data-change="lib-upload"></label></div>
        <div class="row">
          <input placeholder="搜索标题 / 节点 / 备注" value="${esc(f.q)}" data-change="lf-q">
          <select data-change="lf-kind"><option value="">全部类别</option>${opt(facets.kinds, f.kind)}</select>
          <select data-change="lf-privacy"><option value="">全部隐私状态</option>${opt(facets.privacy, f.privacy_status)}</select>
          <select data-change="lf-dir"><option value="">全部游戏目录</option>${opt(facets.target_dirs.map((d) => [d, d]), f.target_dir)}</select>
        </div>
        <div class="muted">上传实拍照片会默认标为「待审核」：未审核的素材不会被发送给外部生图模型。</div>
      </div>
      <div class="grid" style="margin-top:12px">${items.map((l) => `<div class="thumb" data-act="lib-detail" data-id="${l.id}"><img loading="lazy" src="${esc(l.thumbnail_url)}">
        <div class="corner">${l.privacy_status !== "clean" ? chip(l.privacy_status === "needs_review" ? "待审核" : "已脱敏", l.privacy_status === "needs_review" ? "bad" : "warn") : ""}${chip({ example_cg: "范例画面", reference_photo: "参考照片", overlay: "叠加层", problem_example: "问题示例", other: "其他" }[l.kind] || l.kind)}</div>
        <div class="cap"><div class="t" title="${esc(l.title)}">${esc(l.title)}</div><div class="muted">${l.width}×${l.height}</div></div></div>`).join("") || '<div class="empty">没有素材</div>'}</div>`;
  }

  async function libDetail(id, pickForAsset) {
    const [l, facets] = await Promise.all([api(`library/${id}/`), api("library/facets/")]);
    const opt = (list, v) => list.map(([k, t]) => `<option value="${esc(k)}" ${v === k ? "selected" : ""}>${esc(t)}</option>`).join("");
    const assets = pickForAsset ? [] : await api("assets/?base_only=0");
    openModal(`
      <h2>${esc(l.title)}</h2>
      <div class="review">
        <div><img src="${esc(l.image_url)}" style="width:100%;border-radius:8px"><div class="muted">${l.width}×${l.height} · ${esc(l.source_path)}</div></div>
        <div class="stack">
          <label class="field"><span>标题</span><input id="lb-title" value="${esc(l.title)}"></label>
          <div class="fields">
            <label class="field"><span>类别</span><select id="lb-kind">${opt(facets.kinds, l.kind)}</select></label>
            <label class="field"><span>来源</span><select id="lb-source">${opt(facets.sources, l.source)}</select></label>
            <label class="field"><span>用途</span><select id="lb-usage">${opt(facets.usages, l.usage)}</select></label>
            <label class="field"><span>隐私</span><select id="lb-privacy">${opt(facets.privacy, l.privacy_status)}</select></label>
          </div>
          <label class="field"><span>标签</span><input id="lb-tags" value="${esc((l.tags || []).join(", "))}"></label>
          <label class="field"><span>备注</span><textarea id="lb-notes">${esc(l.notes)}</textarea></label>
          <div class="row"><button class="primary" data-act="lib-save" data-id="${l.id}">保存</button><button class="danger" data-act="lib-delete" data-id="${l.id}">删除</button></div>
          <h4>设为资产定稿锚点</h4>
          ${pickForAsset ? `<button class="primary" data-act="lib-to-asset" data-id="${l.id}" data-asset="${pickForAsset}">用作当前资产的锚点</button>`
            : `<div class="row"><select id="lb-asset" class="grow">${assets.map((a) => `<option value="${a.id}">${esc(a.name)}（${esc(SCOPE_LABEL[a.scope])}${a.variant_label ? " @" + esc(a.variant_label) : ""}）</option>`).join("")}</select><button data-act="lib-to-asset" data-id="${l.id}">设为锚点</button></div>`}
        </div>
      </div>`, () => { if (S.route[0] === "library") render(); });
  }

  async function pickLibraryForAsset(assetId) {
    const items = await api("library/");
    openModal(`<h2>从素材库选择锚点图</h2><div class="grid">${items.map((l) => `<div class="thumb" data-act="lib-pick" data-id="${l.id}" data-asset="${assetId}"><img loading="lazy" src="${esc(l.thumbnail_url)}"><div class="cap"><div class="t">${esc(l.title)}</div></div></div>`).join("")}</div>`);
  }

  // ---------- tasks ----------
  async function viewTasks() {
    const batches = await api("batches/?limit=80");
    app.innerHTML = `<div class="panel"><div class="row between"><h2 style="margin:0">生成任务</h2><button class="small" data-act="refresh">刷新</button></div>
      <table><thead><tr><th>#</th><th>类型</th><th>对象</th><th>模型</th><th>进度</th><th>时间</th></tr></thead><tbody>
      ${batches.map((b) => `<tr><td>${b.id}</td><td>${esc(b.kind_label)}</td><td>${b.target ? (b.target.type === "asset" ? `<a href="#/assets/${b.target.id}">${esc(b.target.name)}</a>` : esc(b.target.name)) : ""}</td><td>${esc(b.provider)}</td>
        <td style="min-width:220px" data-batch-progress="${b.id}">${batchProgress(b)}</td><td class="muted">${esc((b.created_at || "").slice(0, 19).replace("T", " "))}</td></tr>`).join("") || '<tr><td colspan="6" class="empty">暂无任务</td></tr>'}
      </tbody></table></div>`;
    batches.filter((b) => b.status === "queued" || b.status === "running").forEach((b) => watchBatch(b, () => viewTasks()));
  }

  // ---------- settings ----------
  async function viewSettings() {
    await loadCommon();
    const [presets, layouts] = await Promise.all([api("style-presets/"), api("layouts/")]);
    app.innerHTML = `
      <div class="panel stack">
        <h2>题目类型（手术类型）与步骤模板</h2>
        ${S.topicTypes.map((t) => `<details><summary><b>${esc(t.name)}</b> <span class="muted">${esc(t.code)}</span></summary>
          <p class="muted">${esc(t.description)}</p>
          <p class="muted">按 scene_key（ward / preparation / entry / induction / surgery / bloodloss / shock / icu）给出默认场景、人物状态、道具和风格；<code>_keywords</code> 按关键词追加道具；<code>_case_assets</code> 在导入病例时创建病例级资产（患者及其状态）。</p>
          <textarea class="code" id="tt-${t.id}" style="min-height:360px">${esc(JSON.stringify(t.step_template, null, 2))}</textarea>
          <button class="primary" data-act="tt-save" data-id="${t.id}">保存模板</button></details>`).join("")}
      </div>
      <div class="panel stack" style="margin-top:12px">
        <h2>阶段风格预设</h2>
        ${presets.map((p) => `<details><summary><b>${esc(p.name)}</b> <span class="muted">${esc(p.code)}</span></summary>
          <label class="field"><span>中文提示词</span><textarea id="sp-zh-${p.id}">${esc(p.prompt_zh)}</textarea></label>
          <label class="field"><span>禁止项（每行一条）</span><textarea id="sp-neg-${p.id}">${esc((p.negative_rules || []).join("\n"))}</textarea></label>
          <button class="primary" data-act="sp-save" data-id="${p.id}">保存</button></details>`).join("")}
      </div>
      <div class="panel stack" style="margin-top:12px">
        <h2>版面</h2>
        ${layouts.map((l) => `<div>${esc(l.name)}：${l.width}×${l.height}，左上留空 ${Math.round(l.left_top_clear_w * 100)}%×${Math.round(l.left_top_clear_h * 100)}%，右侧安静 ${Math.round(l.right_quiet * 100)}%，导出 ${esc(l.output_format)}</div>`).join("")}
        <h2>生图模型</h2>
        <ul>${S.providers.map((p) => `<li>${esc(p.label)} <span class="muted">${esc(p.name)} · 参考图上限 ${p.max_references} · ${p.supports_mask ? "支持局部重画" : "指令式修改"}</span>${p.default ? " " + chip("默认", "ok") : ""}</li>`).join("")}</ul>
        <p class="muted">真实模型（Gemini / Seedream / FLUX Kontext 等）接入后会出现在这里，API Key 写在 .env。</p>
        <div class="row"><span>浏览器保存的 API Token：</span><input id="tok" value="${esc(token())}"><button data-act="tok-save">保存</button></div>
      </div>`;
  }

  // ---------- actions ----------
  const actions = {
    "close-modal": () => closeModal(),
    refresh: () => render(),
    "show-import": () => openModal(importForm()),
    "do-import": async () => {
      const body = { case_code: $("#imp-code").value.trim(), topic_type: $("#imp-topic").value, game_dir: $("#imp-dir").value.trim() || undefined };
      const r = await run(() => api("cases/import/", { method: "POST", body }), "导入完成");
      closeModal();
      const lib = r.stats.library || {};
      toast(`画面：新增 ${r.stats.shots_created}、更新 ${r.stats.shots_updated}；素材库新增 ${lib.added ?? 0} 张，跳过实拍 ${lib.skipped_real_photos ?? 0} 张`, "ok");
      location.hash = `#/cases/${r.case.id}`;
      render();
    },
    "do-import-card": async () => {
      const f = $("#card-file").files[0];
      if (!f) { toast("请选择病例卡 JSON 文件", "bad"); return; }
      const form = new FormData(); form.append("file", f);
      const r = await run(() => api(`cases/import-card/?game_images=${$("#card-images").checked ? 1 : 0}`, { method: "POST", form }), "病例卡已导入");
      closeModal(); location.hash = `#/cases/${r.case.id}`; render();
    },
    "open-shot": (el) => { location.hash = `#/cases/${el.dataset.case}/shots/${el.dataset.id}`; },
    "case-plan": async (el) => { if (!confirm("按模板重新规划全部画面？已手工修改的规格会被覆盖。")) return; await run(() => api(`cases/${el.dataset.id}/plan-all/`, { method: "POST", body: { reset: true } }), "已重新规划"); render(); },
    "case-export": async (el) => {
      const r = await run(() => api(`cases/${el.dataset.id}/export/`, { method: "POST", body: {} }));
      openModal(`<h2>导出完成</h2><p>目录：<code>${esc(r.case_dir)}</code></p><p>写入 ${r.written.length} 张，移除旧导出 ${r.removed.length} 张。</p><div class="pre">${esc(r.written.join("\n") || "没有已定稿的画面")}</div>`);
    },
    "case-needs": async (el) => {
      const needs = await api(`cases/${el.dataset.id}/asset-needs/`);
      openModal(`<h2>资产需求（按状态排序）</h2><p class="muted">先把出现次数多的资产定稿，后面的画面一致性最好。</p>
        <table><thead><tr><th>资产</th><th>角色</th><th>层级</th><th>状态</th><th>用到的画面数</th><th></th></tr></thead><tbody>
        ${needs.map((n) => `<tr><td>${esc(n.asset_name || n.code)}${n.variant ? ` <span class="muted">@${esc(n.variant)}</span>` : ""}</td><td>${esc(n.role)}</td><td>${esc(SCOPE_LABEL[n.asset_scope] || "")}</td><td>${chip(STATUS_LABEL[n.status] || n.status, "s-" + n.status)}</td><td>${n.shots}</td>
          <td>${n.asset_id ? `<a href="#/assets/${n.asset_id}" data-act="close-modal">去处理</a>` : `<a href="#/assets/new/${encodeURIComponent(n.code)}" data-act="close-modal">新建</a>`}</td></tr>`).join("")}</tbody></table>`);
    },
    "case-card": async (el) => {
      const card = await api(`cases/${el.dataset.id}/card/`);
      openModal(`<h2>病例卡 JSON</h2><p class="muted">格式说明见 docs/病例卡格式.md；修改后可在「导入」中重新导入。</p><textarea class="code" style="min-height:70vh">${esc(JSON.stringify(card, null, 2))}</textarea>`);
    },
    "casting-save": async (el) => {
      const casting = {};
      document.querySelectorAll(".cast-sel").forEach((sel) => { if (sel.value) casting[sel.dataset.role] = sel.value; });
      await run(() => api(`cases/${el.dataset.id}/`, { method: "PATCH", body: { casting } }), "选角已保存，相关画面已重新匹配和拼版");
      render();
    },
    "case-compose-all": async (el) => { await run(() => api(`cases/${el.dataset.id}/compose-all/`, { method: "POST", body: { relayout: true } }), "已重新拼版全部画面"); },
    "shot-compose": async (el) => {
      await run(() => api(`shots/${el.dataset.id}/compose/`, { method: "POST", body: { relayout: el.dataset.relayout === "1" } }), "已拼版");
      renderShot(el.dataset.id);
    },
    "shot-save-layout": async (el) => {
      let layout;
      try { layout = JSON.parse($("#layout-json").value); } catch (e) { toast("JSON 格式错误：" + e.message, "bad"); return; }
      await run(() => api(`shots/${el.dataset.id}/`, { method: "PATCH", body: { layout } }), "已按布局重新拼版");
      renderShot(el.dataset.id);
    },
    "shot-plan": async (el) => { await run(() => api(`shots/${el.dataset.id}/plan/`, { method: "POST", body: { reset: el.dataset.reset === "1" } }), "已规划"); renderShot(el.dataset.id); },
    "shot-save-spec": async (el) => {
      let spec;
      try { spec = JSON.parse($("#spec-json").value); } catch (e) { toast("JSON 格式错误：" + e.message, "bad"); return; }
      await run(() => api(`shots/${el.dataset.id}/`, { method: "PATCH", body: { spec } }), "已保存并重新匹配资产");
      renderShot(el.dataset.id);
    },
    "shot-generate": async (el) => {
      const id = el.dataset.id;
      const b = await run(() => api(`shots/${id}/generate/`, { method: "POST", body: { n: +$("#cg-n").value, provider: $("#cg-provider").value, prompt: $("#cg-prompt").value, mode: $("#cg-mode").value } }));
      const slot = $(`[data-batch-progress="pending-${id}"]`);
      if (slot) { slot.dataset.batchProgress = b.id; slot.innerHTML = batchProgress(b); }
      watchBatch(b, () => { if (S.cache.shot && String(S.cache.shot.id) === String(id)) renderShot(id); });
    },
    review: (el) => { if (el.dataset.id) openReview(el.dataset.id); },
    "cand-lock": async (el, e) => {
      e.stopPropagation();
      const r = await run(() => api(`candidates/${el.dataset.id}/lock/`, { method: "POST", body: { locked: el.dataset.locked === "1" } }), el.dataset.locked === "1" ? "已定稿" : "已取消定稿");
      if (!$("#modal").hidden) closeModal();
      else if (r.asset) renderAsset(r.asset.id);
      else if (S.cache.shot) renderShot(S.cache.shot.id);
    },
    "cand-reject": async (el) => {
      await run(() => api(`candidates/${el.dataset.id}/`, { method: "PATCH", body: { rejected: el.dataset.val === "1" } }));
      closeModal();
    },
    "cand-edit": async (el) => {
      const id = el.dataset.id;
      const b = await run(() => api(`candidates/${id}/edit/`, { method: "POST", body: { instruction: $("#edit-instr").value, n: +$("#edit-n").value } }), "已提交局部重画");
      const slot = $(`[data-batch-progress="edit-${id}"]`);
      if (slot) { slot.dataset.batchProgress = b.id; slot.innerHTML = batchProgress(b); }
      watchBatch(b, () => { if (S.cache.shot) renderShot(S.cache.shot.id); });
    },
    "draft-save": async (el) => {
      const i = +el.dataset.i; const d = S.review.drafts[i];
      const a = await run(() => api(`candidates/${S.review.c.id}/annotations/`, { method: "POST", body: { x: d.x, y: d.y, w: d.w, h: d.h, issue_type: d.issue_type, note: d.note } }));
      S.review.c.annotations.push(a); S.review.drafts.splice(i, 1);
      $("#ann-list").innerHTML = annList(); drawBoxes();
    },
    "draft-drop": (el) => { S.review.drafts.splice(+el.dataset.i, 1); $("#ann-list").innerHTML = annList(); drawBoxes(); },
    "ann-del": async (el) => {
      await run(() => api(`annotations/${el.dataset.id}/`, { method: "DELETE" }));
      S.review.c.annotations = S.review.c.annotations.filter((a) => String(a.id) !== el.dataset.id);
      $("#ann-list").innerHTML = annList(); drawBoxes();
    },
    "open-asset": (el) => { location.hash = `#/assets/${el.dataset.id}`; },
    "asset-new": () => { location.hash = "#/assets/new"; },
    "asset-create": async () => {
      const body = readAssetForm({});
      const a = await run(() => api("assets/", { method: "POST", body }), "已创建");
      location.hash = `#/assets/${a.id}`;
    },
    "asset-save": async (el) => {
      await run(() => api(`assets/${el.dataset.id}/`, { method: "PATCH", body: readAssetForm(S.cache.asset) }), "已保存");
      render();
    },
    "asset-delete": async (el) => {
      if (!confirm("删除该资产及其全部候选图和差分？此操作不可撤销。")) return;
      await run(() => api(`assets/${el.dataset.id}/`, { method: "DELETE" }), "已删除");
      location.hash = "#/assets";
    },
    "asset-generate": async (el) => {
      const id = el.dataset.id;
      const b = await run(() => api(`assets/${id}/generate/`, { method: "POST", body: { n: +$("#as-n").value, provider: $("#as-provider").value, prompt: $("#as-prompt").value } }));
      const slot = $(`[data-batch-progress="asset-${id}"]`);
      if (slot) { slot.dataset.batchProgress = b.id; slot.innerHTML = batchProgress(b); }
      watchBatch(b, () => { if (S.route[0] === "assets" && S.route[1] === String(id)) renderAsset(id); });
    },
    "asset-pick-library": (el) => pickLibraryForAsset(el.dataset.id),
    "lib-pick": (el) => libDetail(el.dataset.id, el.dataset.asset),
    "lib-to-asset": async (el) => {
      const assetId = el.dataset.asset || $("#lb-asset").value;
      await run(() => api(`assets/${assetId}/lock-from-library/`, { method: "POST", body: { library_image_id: +el.dataset.id } }), "已设为定稿锚点");
      closeModal();
      location.hash = `#/assets/${assetId}`;
    },
    "variant-new": async (el) => {
      const label = prompt("差分标签（英文/拼音，如 or_intubated、smile、night）：");
      if (!label) return;
      const instr = prompt("相对主资产要改什么？（例如：全麻已插管，自然闭眼）") || "";
      const v = await run(() => api(`assets/${el.dataset.id}/create-variant/`, { method: "POST", body: { variant_label: label.trim(), variant_instruction: instr } }), "已创建差分");
      location.hash = `#/assets/${v.id}`;
    },
    "lib-detail": (el) => libDetail(el.dataset.id),
    "lib-save": async (el) => {
      const body = { title: $("#lb-title").value, kind: $("#lb-kind").value, source: $("#lb-source").value, usage: $("#lb-usage").value, privacy_status: $("#lb-privacy").value, notes: $("#lb-notes").value, tags: $("#lb-tags").value.split(/[,，]/).map((s) => s.trim()).filter(Boolean) };
      await run(() => api(`library/${el.dataset.id}/`, { method: "PATCH", body }), "已保存");
    },
    "lib-delete": async (el) => {
      if (!confirm("从素材库删除这张图片？已用它定稿的资产不受影响。")) return;
      await run(() => api(`library/${el.dataset.id}/`, { method: "DELETE" }), "已删除");
      closeModal();
    },
    "tt-save": async (el) => {
      let tpl;
      try { tpl = JSON.parse($(`#tt-${el.dataset.id}`).value); } catch (e) { toast("JSON 格式错误：" + e.message, "bad"); return; }
      await run(() => api(`topic-types/${el.dataset.id}/`, { method: "PATCH", body: { step_template: tpl } }), "模板已保存（对画面点「按模板重新规划」生效）");
    },
    "sp-save": async (el) => {
      const id = el.dataset.id;
      await run(() => api(`style-presets/${id}/`, { method: "PATCH", body: { prompt_zh: $(`#sp-zh-${id}`).value, negative_rules: $(`#sp-neg-${id}`).value.split("\n").map((s) => s.trim()).filter(Boolean) } }), "已保存");
    },
    "tok-save": () => { setToken($("#tok").value.trim()); toast("已保存", "ok"); },
  };

  const changes = {
    "pick-case": (el) => { location.hash = `#/cases/${el.value}`; },
    "af-q": (el) => { (S.cache.assetFilter ||= {}).q = el.value; render(); },
    "af-scope": (el) => { (S.cache.assetFilter ||= {}).scope = el.value; render(); },
    "af-type": (el) => { (S.cache.assetFilter ||= {}).asset_type = el.value; render(); },
    "af-case": (el) => { (S.cache.assetFilter ||= {}).for_case = el.value; render(); },
    "lf-q": (el) => { (S.cache.libFilter ||= {}).q = el.value; render(); },
    "lf-kind": (el) => { (S.cache.libFilter ||= {}).kind = el.value; render(); },
    "lf-privacy": (el) => { (S.cache.libFilter ||= {}).privacy_status = el.value; render(); },
    "lf-dir": (el) => { (S.cache.libFilter ||= {}).target_dir = el.value; render(); },
    "draft-issue": (el) => { S.review.drafts[+el.dataset.i].issue_type = el.value; },
    "draft-note": (el) => { S.review.drafts[+el.dataset.i].note = el.value; },
    "check-item": async (el) => {
      const r = { ...(S.review.c.checklist_result || {}) }; r[el.dataset.i] = el.checked;
      S.review.c = { ...S.review.c, ...(await api(`candidates/${S.review.c.id}/`, { method: "PATCH", body: { checklist_result: r } })) };
    },
    "lib-upload": async (el) => {
      for (const file of el.files) {
        const form = new FormData(); form.append("image", file); form.append("title", file.name);
        await run(() => api("library/", { method: "POST", form }));
      }
      toast(`已上传 ${el.files.length} 张`, "ok"); render();
    },
    "asset-upload": async (el) => {
      const form = new FormData(); form.append("image", el.files[0]);
      await run(() => api(`assets/${el.dataset.id}/upload-anchor/`, { method: "POST", form }), "已上传并定稿");
      renderAsset(el.dataset.id);
    },
  };

  document.addEventListener("click", (e) => {
    const el = e.target.closest("[data-act]");
    if (!el || !el.dataset.act || !actions[el.dataset.act]) return;
    if (el.tagName === "A" && el.getAttribute("href") && el.dataset.act === "close-modal") { closeModal(); return; }
    e.preventDefault();
    Promise.resolve(actions[el.dataset.act](el, e)).catch(() => {});
  });
  document.addEventListener("change", (e) => {
    const el = e.target.closest("[data-change]");
    if (el && changes[el.dataset.change]) Promise.resolve(changes[el.dataset.change](el, e)).catch(() => {});
  });
  $("#modal").addEventListener("click", (e) => { if (e.target.id === "modal") closeModal(); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !$("#modal").hidden) closeModal(); });

  render();
})();
