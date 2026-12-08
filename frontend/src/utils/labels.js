export const STATUS_LABEL = { ready: '已就绪', unlocked: '未定稿', missing: '缺失', over_limit: '超出参考图上限', uncast: '未选角' };
export const STATUS_TONE = { ready: 'ok', unlocked: 'warn', missing: 'bad', over_limit: 'info', uncast: 'bad' };
export const SCOPE_LABEL = { global: '全局', topic_type: '题目类型', case: '病例' };
export const TYPE_LABEL = { character: '人物立绘', item: '道具', scene: '场景' };
export const ROLE_KIND = { scene: '场景', character: '人物', item: '道具' };
export const ISSUES = [
  ['anatomy', '人体结构'], ['airway', '气道/插管'], ['wound', '伤口/术野'], ['instrument', '器械'],
  ['text', '文字/数字'], ['layout', '版面'], ['identity', '人物一致性'], ['other', '其他'],
];
export const LIB_KIND = { example_cg: '范例画面', reference_photo: '参考照片', overlay: '叠加层', problem_example: '问题示例', other: '其他' };
export const SHOT_TONE = { pending: '', planned: 'info', generating: 'accent', reviewing: 'warn', locked: 'ok' };
export const ASSET_TONE = { draft: '', generating: 'accent', candidate: 'warn', locked: 'ok' };
export const PHASE_ORDER = { 术前: 0, 术中: 1, 术后: 2 };

export const shortQ = (t) => (t || '').replace(/[？?。].*$/, '').slice(0, 16);
export const qLabel = (n) => `q${String(n).padStart(2, '0')}`;

/** 把一个病例的画面按节点分组（节点画面 + 该节点下的考题画面），即「分集」。 */
export function groupNodes(shots) {
  const map = new Map();
  shots.forEach((s) => {
    const key = s.node_order;
    if (!map.has(key)) map.set(key, { order: key, phase: s.phase, node_name: s.node_name, node_key: s.node_key, scene_key: s.scene_key, shots: [] });
    map.get(key).shots.push(s);
  });
  const nodes = Array.from(map.values());
  nodes.forEach((n) => {
    // 节点画面（目录最短）在前，其次是补充场景，再按题号
    n.shots.sort((a, b) => (a.question_number || 0) - (b.question_number || 0) || a.target_dir.length - b.target_dir.length);
    const main = n.shots.find((s) => !s.question_number) || n.shots[0];
    n.node_name = main.node_name;
    n.cover = (main.locked_candidates[0] || {}).thumbnail_url || main.draft_url
      || (n.shots.find((s) => s.locked_candidates.length) || { locked_candidates: [{}] }).locked_candidates[0].thumbnail_url || '';
    n.locked = n.shots.filter((s) => s.status === 'locked').length;
    n.stale = n.shots.filter((s) => s.stale).length;
    n.questions = n.shots.filter((s) => s.question_number).length;
  });
  return nodes.sort((a, b) => a.order - b.order);
}
