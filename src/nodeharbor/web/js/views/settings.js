import { api, native } from '../api.js';
import { badge, button, card, confirm, el, feedback, field, heading, row, select } from '../dom.js';
import { refresh, store, task, taskResult } from '../store.js';

export const themes = [
  ['system', '跟随系统'], ['graphite', '暗夜石墨'], ['paper', '晨光纸白'], ['ocean', '深海幽蓝'], ['sage', '护眼浅绿'],
];

export function settings(context, model) {
  let baseline = model.fields;
  let revision = model.revision;
  let located = model.core_ready;
  let checked = null;
  let dirty = false;
  let proxyChanged = false;
  const profiles = { ...baseline.core_paths };
  const client = select(['Mihomo', 'Clash-Verge-Rev', 'v2rayN'], baseline.core_client, '检测客户端');
  const engine = select([['xray', 'Xray'], ['mihomo', 'Mihomo']], baseline.v2rayn_core, 'v2rayN 核心类型');
  const path = el('input', { value: baseline.core_path, class: 'stretch mono', 'aria-label': '检测核心路径' });
  const proxy = el('input', { type: 'password', autocomplete: 'off', class: 'mono',
    placeholder: baseline.proxy_configured ? '已配置 · 留空保留' : 'http://127.0.0.1:7890' });
  const auto = el('input', { type: 'checkbox', checked: baseline.auto_local_proxy });
  const number = (value, min, max) => el('input', { type: 'number', min, max, value, class: 'mono', required: true });
  const candidates = number(baseline.max_candidates, 1, 10000);
  const perSource = number(baseline.nodes_per_source, 1, 2000);
  const subscription = number(baseline.subscription_port, 1024, 65535);
  const mihomo = number(baseline.mihomo_port, 1024, 65535);
  const directory = el('input', { value: baseline.directory, placeholder: '使用应用默认目录',
    class: 'stretch mono', 'aria-label': '导出目录' });
  const coreBadge = badge('', 'accent');
  const saveStatus = el('span', { class: 'settings-save-status', role: 'status' });
  const next = button('前往公开源获取节点 →', () => context.go('sources'), 'primary');
  next.hidden = true;
  const engineField = field('v2rayN 核心', engine);
  let previousClient = client.value;
  function coreValues() {
    return { core_client: client.value, core_path: path.value.trim(),
      core_paths: { ...profiles, [client.value]: path.value.trim() }, v2rayn_core: engine.value };
  }
  function coreKey() {
    return JSON.stringify([client.value, path.value.trim(), engine.value]);
  }
  function updateBadge() {
    engineField.hidden = client.value !== 'v2rayN';
    const saved = coreKey() === JSON.stringify([baseline.core_client, baseline.core_path, baseline.v2rayn_core]);
    coreBadge.textContent = checked === coreKey() ? '✓ 检查通过 · 请保存' :
      saved && located ? '✓ 核心已定位' : saved ? '待配置核心' : '未保存 · 请检查核心';
    coreBadge.classList.toggle('ok', checked === coreKey() || (saved && located));
  }
  function markDirty() {
    if (!dirty) {
      native('dirty', true).catch(() => {});
      saveStatus.replaceChildren(badge('有未保存修改', 'warn'));
    }
    dirty = true;
    updateBadge();
  }
  client.addEventListener('change', () => {
    profiles[previousClient] = path.value.trim();
    path.value = profiles[client.value] ?? '';
    previousClient = client.value;
    markDirty();
  });
  for (const input of [engine, path, auto, candidates, perSource, subscription, mihomo, directory, proxy]) {
    input.addEventListener('input', markDirty);
  }
  proxy.addEventListener('input', () => { proxyChanged = !!proxy.value; });
  const check = button('检查核心是否可用', async () => {
    const checkKey = coreKey();
    checked = null;
    updateBadge();
    if (await taskResult('check-core', coreValues())) {
      checked = checkKey;
      updateBadge();
    }
  }, '', { 'data-idle-only': '' });
  const save = button('保存设置', async control => {
    if (!dirty) return feedback(control, '✓ 已保存');
    const valid = [candidates, perSource, subscription, mihomo].every(input => input.reportValidity());
    if (!valid) return;
    const isMoving = directory.value.trim() !== baseline.directory;
    if (isMoving && !await confirm('迁移导出目录？',
      '历史导出会复制到新目录，旧导出会保留。目标存在不一致的同名数据时，迁移会停止。', '确认迁移')) return;
    const payload = { ...coreValues(), revision, directory: directory.value.trim(), confirm_directory: isMoving,
      auto_local_proxy: auto.checked, max_candidates: candidates.valueAsNumber, nodes_per_source: perSource.valueAsNumber,
      subscription_port: subscription.valueAsNumber, mihomo_port: mihomo.valueAsNumber };
    if (proxyChanged) payload.proxy = proxy.value;
    const result = await api('settings', payload);
    baseline = result.fields;
    located = result.core_ready;
    revision = result.revision;
    dirty = proxyChanged = false;
    saveStatus.replaceChildren();
    native('dirty', false).catch(() => {});
    proxy.value = '';
    proxy.placeholder = baseline.proxy_configured ? '已配置 · 留空保留' : 'http://127.0.0.1:7890';
    checked = null;
    next.hidden = !result.next_sources;
    updateBadge();
    feedback(control, '✓ 已保存');
    await refresh();
  }, 'primary', { 'data-idle-only': '' });
  const swatches = el('div', { class: 'swatches' });
  function syncSwatches() {
    for (const item of swatches.children) item.setAttribute('aria-pressed',
      String(item.dataset.theme === document.documentElement.dataset.theme));
  }
  for (const [id, label] of themes) {
    const swatch = button('', () => context.theme(id), 'swatch', { 'data-theme': id });
    swatch.append(el('i', { 'aria-hidden': 'true' }), el('span', {}, label));
    swatches.append(swatch);
  }
  updateBadge();
  syncSwatches();
  return {
    leave: async () => {
      if (!dirty || await confirm('放弃设置草稿？', '离开设置后，未保存的修改将被清除。', '放弃修改')) {
        native('dirty', false).catch(() => {});
        return true;
      }
      return false;
    },
    save: () => save.click(),
    focusProxy: () => { proxy.scrollIntoView({ block: 'center' }); proxy.focus(); },
    check: () => check.click(),
    applyTheme: async theme => {
      const response = await api('theme', { theme, revision });
      if (response.revision) revision = response.revision;
      else if (!dirty) revision = (await api('settings')).revision;
    },
    syncSwatches,
    children: [
      el('div', { class: 'row between settings-heading' },
        heading('应用设置', '配置检测核心、外观、下载参数与导出位置。'),
        row(saveStatus, save)),
      card(el('div', { class: 'row between' }, el('h2', {}, '检测核心'), coreBadge),
        el('p', { class: 'muted' }, '① 选择客户端　② 选择程序　③ 检查核心　④ 保存设置'),
        el('div', { class: 'form-grid' }, field('检测客户端', client), engineField),
        el('div', { class: 'field' }, el('span', {}, '程序路径'), row(path, button('选择程序…', async () => {
          const result = await native('choose', 'core');
          if (result) { path.value = result; markDirty(); }
        }))),
        el('small', {}, '可选择 Clash Verge.exe、v2rayN.exe 或 mihomo.exe，也可直接选择 xray.exe。'),
        row(check, next)),
      card(el('h2', {}, '外观'), swatches),
      card(el('h2', {}, '下载与候选预算'), field('HTTP / HTTPS 下载代理', proxy),
        row(button('清除已保存的代理', control => {
          proxy.value = '';
          proxyChanged = true;
          markDirty();
          feedback(control, '保存后清除');
        }, 'ghost'), el('label', { class: 'row' }, auto, '自动尝试本地代理')),
        el('div', { class: 'form-grid' }, field('单轮候选上限', candidates), field('每源新增名额', perSource))),
      card(el('h2', {}, '导出与本地订阅'),
        el('div', { class: 'field' }, el('span', {}, '导出目录'), row(directory, button('选择文件夹…', async () => {
          const result = await native('choose', 'directory');
          if (result) { directory.value = result; markDirty(); }
        }))),
        el('div', { class: 'form-grid' }, field('回环订阅端口', subscription), field('导出 Mihomo 代理端口', mihomo))),
      card(el('h2', {}, '关于 NodeHarbor'), el('p', { class: 'mono muted' }, 'v' + store.overview.version),
        row(button('导出脱敏诊断报告', () => task('diagnostics'), '', { 'data-idle-only': '' }))),
    ],
  };
}
