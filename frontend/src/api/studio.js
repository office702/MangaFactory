/**
 * 画面工坊后端 API（Django /api/）。
 * 后端未设置 API_TOKEN 时无需登录；设置后在「模型管理」页保存 Token。
 */
import axios from 'axios';

const TOKEN_KEY = 'mf_token';

export const getToken = () => {
  try {
    return localStorage.getItem(TOKEN_KEY) || '';
  } catch (e) {
    return '';
  }
};

export const setToken = (t) => {
  try {
    localStorage.setItem(TOKEN_KEY, t || '');
  } catch (e) {
    /* ignore */
  }
};

const http = axios.create({ baseURL: '/api/', timeout: 600000 });

http.interceptors.request.use((config) => {
  const t = getToken();
  if (t) config.headers.Authorization = `Bearer ${t}`;
  return config;
});

function errorText(data, status) {
  if (data && typeof data === 'object') {
    return Object.entries(data)
      .map(([k, v]) => {
        const prefix = k === 'detail' || k === 'non_field_errors' ? '' : `${k}：`;
        const val = Array.isArray(v) ? v.join('；') : typeof v === 'object' ? JSON.stringify(v) : v;
        return prefix + val;
      })
      .join('\n');
  }
  return data ? String(data).slice(0, 300) : `HTTP ${status}`;
}

/** 页面内的令牌输入框（不用 window.prompt：部分浏览器 / 内嵌页面会禁用它）。返回输入的令牌，取消返回空串。 */
function tokenDialog() {
  return new Promise((resolve) => {
    const wrap = document.createElement('div');
    wrap.style.cssText = 'position:fixed;inset:0;z-index:5000;background:rgba(15,23,42,.45);display:flex;align-items:center;justify-content:center;';
    wrap.innerHTML = `
      <form style="background:#fff;border-radius:18px;padding:24px 28px;width:min(380px,92vw);box-shadow:0 24px 60px rgba(15,23,42,.25);font-family:inherit;color:#0f172a">
        <div style="font-size:18px;font-weight:600;margin-bottom:6px">需要访问令牌</div>
        <div style="font-size:13px;color:#64748b;margin-bottom:14px">向启动服务的同事要（启动窗口里显示的「访问令牌」），输入一次后本浏览器会记住。</div>
        <input name="t" autocomplete="off" style="width:100%;border:1px solid #cbd5e1;border-radius:10px;padding:9px 12px;font-size:15px;outline:none" placeholder="访问令牌">
        <div style="display:flex;justify-content:flex-end;gap:8px;margin-top:16px">
          <button type="button" data-cancel style="padding:7px 16px;border-radius:999px;border:1px solid #cbd5e1;background:#fff">取消</button>
          <button type="submit" style="padding:7px 18px;border-radius:999px;border:none;background:#14b8a6;color:#fff;font-weight:600">进入</button>
        </div>
      </form>`;
    const form = wrap.querySelector('form');
    const input = form.querySelector('input');
    input.value = getToken();
    const done = (v) => {
      wrap.remove();
      resolve(v);
    };
    form.addEventListener('submit', (e) => {
      e.preventDefault();
      done(input.value.trim());
    });
    form.querySelector('[data-cancel]').addEventListener('click', () => done(''));
    document.body.appendChild(wrap);
    input.focus();
  });
}

// 页面一次会发多个请求：同时失败时只弹一次输入框
let tokenPrompt = null;
function askToken() {
  if (!tokenPrompt) {
    tokenPrompt = tokenDialog().then((t) => {
      if (t) {
        setToken(t);
        return true;
      }
      return false;
    }).finally(() => {
      setTimeout(() => {
        tokenPrompt = null;
      }, 1000);
    });
  }
  return tokenPrompt;
}

http.interceptors.response.use(
  (res) => res.data,
  (err) => {
    const res = err.response;
    // 服务器设置了访问令牌（局域网共享时）：问一次令牌，记在本浏览器里，然后重试
    if (res && (res.status === 401 || res.status === 403) && !err.config.__retried) {
      return askToken().then((ok) => {
        if (ok) return http({ ...err.config, __retried: true });
        const e = new Error('需要访问令牌');
        e.status = res.status;
        throw e;
      });
    }
    const e = new Error(res ? errorText(res.data, res.status) : err.message);
    e.status = res ? res.status : 0;
    return Promise.reject(e);
  },
);

const get = (url, params) => http.get(url, { params });
const post = (url, body) => http.post(url, body || {});
const patch = (url, body) => http.patch(url, body);
const del = (url) => http.delete(url);
const upload = (url, form) => http.post(url, form, { headers: { 'Content-Type': 'multipart/form-data' } });

export default {
  overview: () => get('overview/'),
  meta: () => get('meta/'),
  providers: () => get('providers/'),

  topicTypes: () => get('topic-types/'),
  saveTopicType: (id, body) => patch(`topic-types/${id}/`, body),
  stylePresets: () => get('style-presets/'),
  saveStylePreset: (id, body) => patch(`style-presets/${id}/`, body),
  layouts: () => get('layouts/'),

  cases: () => get('cases/'),
  case: (id) => get(`cases/${id}/`),
  saveCase: (id, body) => patch(`cases/${id}/`, body),
  deleteCase: (id) => del(`cases/${id}/`),
  caseCard: (id) => get(`cases/${id}/card/`),
  caseNeeds: (id) => get(`cases/${id}/asset-needs/`),
  casePlanAll: (id, reset = true) => post(`cases/${id}/plan-all/`, { reset }),
  caseComposeAll: (id) => post(`cases/${id}/compose-all/`, { relayout: true }),
  caseExport: (id) => post(`cases/${id}/export/`, {}),
  importGame: (body) => post('cases/import/', body),
  planIntake: (intake, useLlm = true) => post('cases/plan-intake/', { intake, use_llm: useLlm }),
  importCardJson: (card) => post('cases/import-card/', { card }),
  importCard: (file, gameImages) => {
    const form = new FormData();
    form.append('file', file);
    return upload(`cases/import-card/?game_images=${gameImages ? 1 : 0}`, form);
  },

  shots: (caseId) => get('shots/', { case: caseId }),
  shot: (id) => get(`shots/${id}/`),
  addShot: (caseId, body) => post(`cases/${caseId}/add-shot/`, body),
  updateNode: (caseId, body) => post(`cases/${caseId}/update-node/`, body),
  moveNode: (caseId, nodeOrder, direction) => post(`cases/${caseId}/move-node/`, { node_order: nodeOrder, direction }),
  deleteNode: (caseId, nodeOrder) => post(`cases/${caseId}/delete-node/`, { node_order: nodeOrder }),
  relocateShot: (id, body) => post(`shots/${id}/relocate/`, body),
  deleteShot: (id) => del(`shots/${id}/`),
  saveShot: (id, body) => patch(`shots/${id}/`, body),
  planShot: (id, reset) => post(`shots/${id}/plan/`, { reset }),
  composeShot: (id, relayout) => post(`shots/${id}/compose/`, { relayout }),
  shotPrompt: (id) => get(`shots/${id}/prompt-preview/`),
  generateShot: (id, body) => post(`shots/${id}/generate/`, body),
  shotCandidates: (id) => get(`shots/${id}/candidates/`),
  shotExamples: (id) => get(`shots/${id}/examples/`),
  shotVideos: (id) => get(`shots/${id}/videos/`),
  createShotVideo: (id, body) => post(`shots/${id}/videos/`, body),
  videoProviders: () => get('video-providers/'),
  resumeVideo: (id) => post(`videos/${id}/resume/`, {}),
  deleteVideo: (id) => del(`videos/${id}/`),
  useExample: (id, libraryImageIds, lock = false) => post(`shots/${id}/use-example/`, { library_image_ids: libraryImageIds, lock }),
  useGameExamples: (caseId) => post(`cases/${caseId}/use-game-examples/`, {}),
  uploadShot: (id, files, lock = false) => {
    const form = new FormData();
    files.forEach((f) => form.append('images', f));
    if (lock) form.append('lock', '1');
    return upload(`shots/${id}/upload/`, form);
  },

  candidate: (id) => get(`candidates/${id}/`),
  saveCandidate: (id, body) => patch(`candidates/${id}/`, body),
  lockCandidate: (id, locked) => post(`candidates/${id}/lock/`, { locked }),
  editCandidate: (id, body) => post(`candidates/${id}/edit/`, body),
  reviseCandidate: (id, body) => post(`candidates/${id}/revise/`, body),
  addAnnotation: (id, body) => post(`candidates/${id}/annotations/`, body),
  deleteAnnotation: (id) => del(`annotations/${id}/`),

  assets: (params) => get('assets/', params),
  asset: (id) => get(`assets/${id}/`),
  createAsset: (body) => post('assets/', body),
  saveAsset: (id, body) => patch(`assets/${id}/`, body),
  deleteAsset: (id) => del(`assets/${id}/`),
  assetCandidates: (id) => get(`assets/${id}/candidates/`),
  assetPrompt: (id) => get(`assets/${id}/prompt-preview/`),
  generateAsset: (id, body) => post(`assets/${id}/generate/`, body),
  createVariant: (id, body) => post(`assets/${id}/create-variant/`, body),
  extractAsset: (id, body) => post(`assets/${id}/extract/`, body),
  extractPreview: (id, body) => post(`assets/${id}/extract-preview/`, body),
  lockFromLibrary: (id, libraryImageId) => post(`assets/${id}/lock-from-library/`, { library_image_id: libraryImageId }),
  uploadAnchor: (id, file) => {
    const form = new FormData();
    form.append('image', file);
    return upload(`assets/${id}/upload-anchor/`, form);
  },

  library: (params) => get('library/', params),
  libraryFacets: () => get('library/facets/'),
  libraryItem: (id) => get(`library/${id}/`),
  saveLibraryItem: (id, body) => patch(`library/${id}/`, body),
  deleteLibraryItem: (id) => del(`library/${id}/`),
  uploadLibrary: (file) => {
    const form = new FormData();
    form.append('image', file);
    form.append('title', file.name);
    return upload('library/', form);
  },

  batches: (limit = 80) => get('batches/', { limit }),
  batch: (id) => get(`batches/${id}/`),
};

/**
 * 订阅生成任务进度（SSE）。返回取消函数。
 * onProgress(batch) 每次进度更新；onDone(status) 任务结束。
 */
export function watchBatch(batchId, { onProgress, onDone } = {}) {
  const t = getToken();
  const qs = t ? `?token=${encodeURIComponent(t)}` : '';
  const es = new EventSource(`/api/batches/${batchId}/events/${qs}`);
  es.addEventListener('progress', (ev) => {
    if (onProgress) onProgress(JSON.parse(ev.data).batch);
  });
  es.addEventListener('done', (ev) => {
    es.close();
    if (onDone) onDone(JSON.parse(ev.data).status);
  });
  es.onerror = () => {
    es.close();
    if (onDone) onDone('error');
  };
  return () => es.close();
}
