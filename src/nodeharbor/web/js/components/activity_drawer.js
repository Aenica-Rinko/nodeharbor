import { api, native } from '../api.js';
import { byId, button, el, row } from '../dom.js';
import { store, task } from '../store.js';

const drawer = byId('activity');
const openButton = byId('dock-open');
const cancel = byId('dock-cancel');
const stages = { core: '检查核心', download: '下载 / 解析', precheck: '连通性预检',
  protocol: 'HTTP / HTTPS 检测', export: '生成导出', search: '公开来源搜索', diagnostic: '脱敏诊断' };
const statuses = { success: '任务已完成', failed: '任务未完成', cancelled: '任务已取消' };
const results = el('div', { class: 'stack' });
const logs = el('ol', { class: 'log-list' });
const sourceDetails = el('details', {}, el('summary', {}, '来源下载明细'));
const sourceList = el('div', { class: 'result-list' });
sourceDetails.append(sourceList);

function elapsed(seconds) {
  const pad = value => String(value).padStart(2, '0');
  return pad(Math.floor(seconds / 60)) + ':' + pad(seconds % 60);
}

export function setActivity(open) {
  drawer.inert = drawer.hidden = !open;
  openButton.setAttribute('aria-expanded', String(open));
  openButton.textContent = open ? '收起详情' : '任务详情';
  if (open) render();
}

function render() {
  const { busy, cancelling, progress: p } = store.activity;
  const current = p?.steps[p.stage];
  const duration = p ? p.elapsed + (busy ? Math.floor((performance.now() - receivedAt) / 1000) : 0) : 0;
  byId('dock-title').textContent = cancelling ? '正在取消任务…' : busy
    ? p.stage_label : (statuses[p?.status] ?? '就绪');
  byId('dock-dot').className = 'dot ' + (busy ? 'active' : p?.status === 'failed' ? 'failed' : 'ok');
  byId('dock-count').textContent = busy
    ? (current?.total ? current.completed + '/' + current.total + ' · ' : '') +
      '通过 ' + p.counters.passed + ' · ' + elapsed(duration)
    : p?.title ?? '';
  const meter = byId('dock-progress');
  meter.hidden = !busy;
  if (current?.total) {
    meter.max = current.total;
    meter.value = current.completed;
  } else meter.removeAttribute('value');
  cancel.hidden = !busy;
  cancel.disabled = cancelling;
  openButton.classList.toggle('primary', busy);
  diagnostic.disabled = busy;
  if (drawer.hidden) return;
  results.replaceChildren(p ? el('div', { class: 'steps' },
    Object.entries(p.steps).map(([key, stage]) => el('div', { class: 'step', 'data-state': stage.finished ? 'done'
      : key === p.stage ? 'active' : 'pending' }, el('strong', {}, stages[key]),
    el('small', {}, stage.total ? stage.completed + '/' + stage.total : stage.finished ? '完成' : '—'))))
    : el('p', { class: 'muted' }, '获取、重新检测或生成导出后，进度将显示在这里。'));
  const lines = store.activity.logs;
  const pinned = logs.scrollHeight - logs.scrollTop - logs.clientHeight < 28;
  logs.replaceChildren(...(lines.length ? lines : ['暂无任务日志。']).map(line => el('li', {}, line)));
  if (pinned) logs.scrollTop = logs.scrollHeight;
  const sources = p?.steps.download?.sources ?? [];
  sourceDetails.hidden = !sources.length;
  sourceList.replaceChildren(...sources.map(source => el('div', {},
    '来源 ', source.id, ' · 解析 ', source.nodes ?? 0, ' · 可用 ', source.verified ?? 0,
    source.error_category ? ' · ' + ({ network: '网络错误', timeout: '超时', rate_limit: '限流', format: '格式错误' }[source.error_category] ?? '下载未完成') : '')));
}

const diagnostic = button('导出脱敏诊断报告', () => task('diagnostics'));
drawer.append(el('div', { class: 'stack' },
  el('header', { class: 'row between' }, el('h2', {}, '任务与诊断'),
    button('×', () => { setActivity(false); openButton.focus(); }, 'icon ghost', { 'aria-label': '关闭活动抽屉' })),
  results, el('h3', {}, '实时任务日志'), logs, sourceDetails,
  row(diagnostic, button('打开诊断目录', () => native('open_export', 'diagnostics'), 'ghost'))));
openButton.addEventListener('click', () => setActivity(drawer.hidden));
cancel.addEventListener('click', () => api('task/cancel', {}).catch(() => {}));
let receivedAt = performance.now();
store.addEventListener('activity', () => { receivedAt = performance.now(); render(); });
setInterval(() => { if (store.activity.busy) {
  const p = store.activity.progress;
  const current = p.steps[p.stage];
  byId('dock-count').textContent = (current?.total ? current.completed + '/' + current.total + ' · ' : '') +
    '通过 ' + p.counters.passed + ' · ' + elapsed(p.elapsed + Math.floor((performance.now() - receivedAt) / 1000));
} }, 1000);
