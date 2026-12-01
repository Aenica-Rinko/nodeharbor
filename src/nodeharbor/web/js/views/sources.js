import { api, clipboard, native } from '../api.js';
import { badge, button, card, confirm, el, empty, feedback, filter, heading, row, searchBox, toast } from '../dom.js';
import { refresh, store, task } from '../store.js';
import { closeInspector, inspector, rowTools } from '../components/inspector.js';
import { editSource, searchSources } from '../components/source_search_modal.js';

const filters = { query: '', status: '', hosting: '' };
let highlighted = '';
const types = [['', '全部托管'], 'GitHub 文件', 'Cloudflare 托管（第三方）', '其他公开订阅', ['unknown', '未选择文件']];
const reasons = { network: '网络错误', timeout: '下载超时', rate_limit: '请求限流',
  format: '格式或解析错误', permission: '访问被拒绝', other: '下载异常' };

export function sources(context, data) {
  const output = el('div', { class: 'stack' });
  const search = () => searchSources(reveal, new Set(data.rows.map(pool => pool.name.toLowerCase())));
  const toolbar = card();
  toolbar.classList.add('sticky');
  function controls() {
    toolbar.replaceChildren(row(searchBox('搜索来源名称', filters.query, value => {
      filters.query = value; draw();
    }), button('搜索节点池', search), button('手动添加', () => editSource(null, reveal), 'ghost')),
    row(filter('状态', [['', '全部状态'], ['enabled', '已启用'], ['disabled', '已停用'], ['attention', '需处理']],
      filters.status, value => { filters.status = value; draw(); }),
    filter('托管', types, filters.hosting, value => { filters.hosting = value; draw(); }),
    el('span', { class: 'spacer' }), el('small', {}, '预设'),
    ...data.presets.map(name => button(name === '推荐均衡' ? '推荐' : name,
      () => change({ operation: 'preset', name }), 'ghost'))));
  }
  function reset() {
    Object.assign(filters, { query: '', status: '', hosting: '' });
    controls();
    draw();
    toolbar.querySelector('input').focus();
  }
  async function change(body) {
    await api('sources', body);
    closeInspector(false);
    await refresh();
  }
  async function reveal(name) {
    Object.assign(filters, { query: '', status: '', hosting: '' });
    highlighted = name;
    await refresh();
    toast('来源已保存。使用行内开关启用。');
  }
  async function toggle(pool) {
    if (pool.custom && !pool.urls.length) return editSource(pool, reveal);
    await change({ operation: 'toggle', name: pool.name });
  }
  async function remove(pool) {
    if (await confirm('移除此来源？', pool.name + ' 将从公开源列表移除。', '移除来源')) {
      await change({ operation: 'remove', name: pool.name });
    }
  }
  function actions(pool) {
    return [[pool.enabled ? '停用来源' : '启用来源', () => toggle(pool), store.activity.busy],
      ['单独测试下载', () => task('test-sources', { name: pool.name }), !pool.urls.length || store.activity.busy],
      ['打开仓库 ↗', () => native('open_external', 'https://github.com/' + pool.name)],
      ...(pool.custom ? [['编辑 / 替换文件', () => editSource(pool, reveal), store.activity.busy],
        ['移除来源', () => remove(pool), store.activity.busy]] : [])];
  }
  function show(pool, trigger) {
    inspector(pool.name, el('div', { class: 'stack' },
      row(badge(pool.enabled ? '已启用' : '已停用', pool.enabled ? 'ok' : ''),
        ...pool.hosting.map(value => badge(value))),
      el('p', { class: 'muted' }, pool.status),
      el('p', { class: 'preline' }, pool.evidence),
      el('h3', {}, '订阅文件'),
      pool.files.length ? pool.files.map(file => card(el('strong', {}, file.hosting),
        el('small', { class: 'mono' }, file.url),
        el('p', { class: 'muted' }, file.error_category ? (reasons[file.error_category] ?? '下载失败') +
          ' · 连续失败 ' + (file.failures ?? 0) + ' 次' : '解析 ' + (file.nodes ?? 0) + ' · 可用 ' + (file.verified ?? 0)),
        row(button('复制文件地址', async control => { await clipboard(file.url); feedback(control); }, 'ghost'))))
        : el('p', { class: 'muted' }, '请添加订阅文件以启用此来源。'),
      row(...actions(pool).map(([label, action, disabled]) => button(label, action, '', { disabled })))),
    trigger);
  }
  function draw() {
    const shown = data.rows.filter(pool =>
      pool.name.toLowerCase().includes(filters.query.trim().toLowerCase()) &&
      (!filters.status || ({ enabled: pool.enabled, disabled: !pool.enabled, attention: pool.needs_attention })[filters.status]) &&
      (!filters.hosting || (filters.hosting === 'unknown' ? !pool.hosting.length : pool.hosting.includes(filters.hosting))));
    if (!shown.length) {
      output.replaceChildren(empty('没有符合筛选条件的来源。', button('重置筛选', reset)));
      return;
    }
    const columns = ['公开仓库', '启用', '来源状态', '解析', '可用', '操作'];
    const body = el('tbody');
    let selected;
    for (const pool of shown) {
      const line = el('tr', { 'data-selected': pool.name === highlighted ? 'true' : null });
      const name = button(pool.name, control => show(pool, control), 'ghost row-name', { title: pool.name });
      const enabled = button('', () => toggle(pool), 'switch', { role: 'switch', 'aria-checked': String(pool.enabled),
        'aria-label': '启用 ' + pool.name, 'data-idle-only': '' });
      line.append(el('td', {}, name), el('td', {}, enabled), el('td', { title: pool.status }, pool.status),
        el('td', { class: 'mono' }, pool.nodes), el('td', { class: 'mono' }, pool.verified),
        rowTools(line, () => actions(pool), trigger => show(pool, trigger), pool.name));
      if (pool.name === highlighted) selected = name;
      body.append(line);
    }
    output.replaceChildren(el('div', { class: 'table-wrap' }, el('table', { 'aria-label': '公开源列表' },
      el('thead', {}, el('tr', {}, columns.map(value => el('th', { scope: 'col' }, value)))), body)),
    el('small', { class: 'muted' }, '显示 ' + shown.length + ' / ' + data.rows.length + ' 个来源'));
    if (selected) requestAnimationFrame(() => {
      selected.scrollIntoView({ block: 'nearest' });
      selected.focus({ preventScroll: true });
    });
  }
  controls();
  draw();
  return [
    heading('公开源', '启用要使用的公开订阅，获取后在本机检测节点可用性。'),
    row(button('获取节点', () => context.action('acquire'), 'primary', { 'data-idle-only': '' }),
      el('small', {}, '单轮候选上限 ' + data.candidate_budget)),
    data.failing.length ? card(el('div', { class: 'row between' },
      badge(data.failing.length + ' 个启用的来源连续失败至少 3 次', 'warn'),
      button('停用连续失败来源', async () => {
        if (await confirm('停用连续失败来源？', '稍后仍可以在公开源列表重新启用。', '停用来源')) {
          await change({ operation: 'disable-failing' });
        }
      }, '', { 'data-idle-only': '' }))) : null,
    toolbar, output,
  ];
}
