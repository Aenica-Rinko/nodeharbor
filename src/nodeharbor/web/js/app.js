import { api, hasNative, native } from './api.js';
import { byId, button, card, closeDialog, confirm, el, row, toast } from './dom.js';
import { connect, refresh, store, task } from './store.js';
import { setActivity } from './components/activity_drawer.js';
import { palette } from './components/command_palette.js';
import { closeInspector, closeMenu } from './components/inspector.js';
import { exportsPage } from './views/exports.js';
import { nodes } from './views/nodes.js';
import { overview } from './views/overview.js';
import { settings, themes } from './views/settings.js';
import { sources } from './views/sources.js';

const content = byId('content');
const view = byId('view');
const notice = byId('notice');
const pages = { overview, sources, nodes, exports: exportsPage, settings };
const names = { overview: '工作台', sources: '公开源', nodes: '节点库', exports: '订阅导出', settings: '应用设置' };
const mainPages = ['overview', 'sources', 'nodes', 'exports'];
const systemDark = matchMedia('(prefers-color-scheme: dark)');
const root = document.documentElement;
const scheme = document.querySelector('meta[name="color-scheme"]');
let page = 'overview';
let settingsView = null;
let updatingTheme = false;
let request = 0;

const context = { go, action, activity: setActivity, theme };

function syncChrome() {
  const preference = root.dataset.theme;
  const dark = preference === 'system' ? systemDark.matches : ['graphite', 'ocean'].includes(preference);
  scheme.content = preference === 'system' ? 'light dark' : dark ? 'dark' : 'light';
  if (hasNative()) native('titlebar', dark).catch(() => {});
}
systemDark.addEventListener('change', syncChrome);
window.addEventListener('pywebviewready', syncChrome);
syncChrome();

async function theme(id) {
  if (updatingTheme) return;
  updatingTheme = true;
  const previous = root.dataset.theme;
  root.dataset.theme = id;
  syncChrome();
  settingsView?.syncSwatches();
  try {
    if (settingsView) await settingsView.applyTheme(id);
    else await api('theme', { theme: id });
  } catch (error) {
    root.dataset.theme = previous;
    syncChrome();
    settingsView?.syncSwatches();
    throw error;
  } finally {
    updatingTheme = false;
  }
}

function busyControls() {
  for (const control of view.querySelectorAll('[data-idle-only]')) control.disabled = store.activity.busy;
}

async function draw() {
  if (!store.overview) return;
  const marker = ++request;
  const selected = page;
  byId('pending').hidden = !store.overview.export_pending;
  byId('version').textContent = 'v' + store.overview.version;
  if (page === 'settings' && settingsView) return;
  const data = selected === 'overview' ? null : await api(selected);
  if (request !== marker || page !== selected) return;
  const result = pages[selected](context, data);
  if (selected === 'settings') settingsView = result;
  view.replaceChildren(...(result.children ?? result).filter(Boolean));
  busyControls();
}

async function go(target) {
  if (target === 'subscriptions') target = 'exports';
  if (!Object.hasOwn(pages, target) || target === page) return;
  if (settingsView && !await settingsView.leave()) return;
  closeMenu();
  closeInspector(false);
  settingsView = null;
  page = target;
  content.scrollTop = 0;
  for (const nav of document.querySelectorAll('[data-route]')) {
    if (nav.dataset.route === page) nav.setAttribute('aria-current', 'page');
    else nav.removeAttribute('aria-current');
  }
  await draw();
}

async function action(target) {
  if (target === 'subscriptions' || Object.hasOwn(pages, target)) return go(target);
  if (target === 'check-core') {
    await go('settings');
    return settingsView?.check();
  }
  return task(target, { full: target === 'verify-library' });
}

const recovery = {
  retry: ['重试失败来源', () => task('retry-sources')],
  proxy: ['检查下载代理', async () => { await go('settings'); settingsView?.focusProxy(); }],
  core: ['前往设置检查核心', () => go('settings')],
  settings: ['打开设置', () => go('settings')],
  sources: ['检查公开源', () => go('sources')],
  activity: ['查看任务详情', () => setActivity(true)],
  exports: ['前往订阅导出 →', () => go('exports')],
};
let lastNotice = '';
function renderNotice() {
  const item = store.activity.notice;
  const current = JSON.stringify(item);
  if (lastNotice === current) return;
  lastNotice = current;
  notice.hidden = !item;
  if (!item) {
    notice.replaceChildren();
    return;
  }
  const panel = card(el('div', { class: 'row between' },
    el('p', {}, item.message), button('×', () => api('notice/dismiss', {}), 'ghost icon', { 'aria-label': '关闭提示' })),
  row(...item.actions.map((id, index) => button(recovery[id][0], recovery[id][1], index ? '' : 'primary'))));
  panel.classList.add('notice', item.type);
  panel.setAttribute('role', 'status');
  notice.replaceChildren(panel);
}

const focusPageSearch = () => view.querySelector('[data-search]')?.focus();

function openPalette() {
  palette([
    ...Object.entries(names).map(([id, title]) =>
      ['前往' + title, () => go(id), id, id === 'settings' ? 'Ctrl+,' : 'Ctrl+' + (mainPages.indexOf(id) + 1)]),
    ...(view.querySelector('[data-search]') ? [['查找当前页', focusPageSearch, 'find search', 'Ctrl+F']] : []),
    ['获取已启用来源的节点', () => action('acquire'), 'fetch download'],
    ['重新检测节点库', () => action('verify-library'), 'verify check'],
    ['生成 / 更新导出文件', () => action('export'), 'export'],
    ['检查核心', () => action('check-core'), 'core'],
    ['打开导出目录', () => native('open_export', 'root'), 'folder'],
    ['查看任务与诊断', () => setActivity(true), 'activity'],
    ...themes.map(([id, title]) => ['切换主题 · ' + title, () => theme(id), id]),
  ]);
}

const safe = callback => Promise.resolve().then(callback).catch(error => toast(error.message));
for (const nav of document.querySelectorAll('[data-route]')) {
  nav.setAttribute('aria-label', names[nav.dataset.route]);
  nav.addEventListener('click', () => safe(() => go(nav.dataset.route)));
}
document.querySelector('[data-route="overview"]').setAttribute('aria-current', 'page');
byId('commands').addEventListener('click', openPalette);
byId('appearance').addEventListener('click', () => safe(() => {
  const index = themes.findIndex(([id]) => id === root.dataset.theme);
  return theme(themes[(index + 1) % themes.length][0]);
}));
store.addEventListener('refresh', () => safe(draw));
store.addEventListener('activity', () => {
  busyControls();
  renderNotice();
});
document.addEventListener('keydown', event => {
  if (event.isComposing) return;
  if (event.key === 'Escape') {
    const dialogs = [...document.querySelectorAll('dialog[open]')];
    const dialog = byId('confirmation').open ? byId('confirmation') : dialogs.at(-1);
    if (dialog) closeDialog(dialog);
    else if (closeMenu()) { /* The row menu is the topmost non-modal layer. */ }
    else if (!byId('activity').hidden) setActivity(false);
    else if (!closeInspector()) {
      const search = view.querySelector('[data-search]');
      if (!search?.value) return;
      search.value = '';
      search.dispatchEvent(new Event('input'));
    }
    event.preventDefault();
    return;
  }
  if (!event.ctrlKey || event.altKey || event.metaKey || document.querySelector('dialog[open]')) return;
  const key = event.key.toLowerCase();
  const handlers = {
    k: openPalette,
    f: focusPageSearch,
    s: () => settingsView?.save(),
    ',': () => go('settings'),
  };
  const run = ['1', '2', '3', '4'].includes(key) ? () => go(mainPages[Number(key) - 1]) : handlers[key];
  if (run) {
    event.preventDefault();
    safe(run);
  }
});

window.addEventListener('nodeharbor-close-request', event => safe(async () => {
  const { busy, dirty } = event.detail;
  const message = busy ? '后台任务仍在运行。关闭后会请求取消，并等待任务安全结束。' : '应用设置有未保存的草稿。';
  if ((busy || dirty) && !await confirm('关闭 NodeHarbor？', message, busy ? '取消任务并关闭' : '放弃草稿并关闭')) {
    await native('close_request', false);
    return;
  }
  await native('close_request', true);
}));

connect(error => toast(error.message));
refresh().catch(error => {
  view.textContent = error.message;
});
