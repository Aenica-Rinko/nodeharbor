import { api, clipboard } from '../api.js';
import { badge, button, card, el, empty, feedback, filter, heading, row, searchBox, toast } from '../dom.js';
import { inspector, rowTools } from '../components/inspector.js';

const filters = { query: '', protocol: '', hosting: '', quality: '' };
const order = { key: 'delay', direction: 1 };
const columns = [['name', '节点名称'], ['type', '协议'], ['quality', '检测结果'], ['delay', '延迟']];
const labels = ['多次通过', '部分轮次通过', '沿用历史结果', '最近检测失败', '旧检测结果'];
const formatter = new Intl.Collator('zh-CN', { numeric: true, sensitivity: 'base' });

async function copy(id, kind, control) {
  await clipboard((await api('node/copy', { id, kind })).text);
  if (control) feedback(control);
  else toast('✓ 已复制');
}

function show(node, trigger) {
  inspector(node.name, el('div', { class: 'stack' },
    row(badge(node.type), badge(node.quality, node.quality === '多次通过' ? 'ok' : '')),
    card(el('h3', {}, '服务器'), el('p', { class: 'mono' }, node.server),
      row(button('复制服务器', control => copy(node.id, 'server', control)),
        button('复制单节点 URI', control => copy(node.id, 'uri', control), 'primary'))),
    card(el('h3', {}, '跨轮稳定性'),
      el('div', { class: 'history', role: 'img', 'aria-label': node.stability },
        node.recent.map(passed => el('i', { class: 'dot ' + (passed ? 'ok' : 'failed'),
          title: passed ? '通过' : '失败', 'aria-hidden': 'true' }))),
      el('small', {}, node.stability), el('p', { class: 'preline muted' }, node.evidence)),
    card(el('h3', {}, '订阅出处'), el('p', { class: 'preline' }, node.origins.join('\n') || '历史来源未记录'),
      el('small', {}, node.hosting.join(' / ') || '托管类型未记录'))), trigger);
}

export function nodes(context, data) {
  const toolbar = card();
  toolbar.classList.add('sticky');
  const output = el('div', { class: 'stack' });
  const protocols = [...new Set(data.rows.map(node => node.type))].sort();
  const hosting = [...new Set(data.rows.flatMap(node => node.hosting))].sort();
  function controls() {
    toolbar.replaceChildren(searchBox('搜索节点名称、协议或出处', filters.query, value => {
      filters.query = value; draw();
    }), row(filter('协议', [['', '全部协议'], ...protocols], filters.protocol, value => { filters.protocol = value; draw(); }),
    filter('托管', [['', '全部托管'], ...hosting, ['unknown', '托管未记录']], filters.hosting, value => { filters.hosting = value; draw(); }),
    filter('稳定性', [['', '全部结果'], ...labels], filters.quality, value => { filters.quality = value; draw(); })));
  }
  function reset() {
    Object.assign(filters, { query: '', protocol: '', hosting: '', quality: '' });
    controls();
    draw();
    toolbar.querySelector('input').focus();
  }
  function draw() {
    const query = filters.query.trim().toLowerCase();
    const shown = data.rows.filter(node =>
      [node.name, node.type, ...node.origins].some(value => value.toLowerCase().includes(query)) &&
      (!filters.protocol || filters.protocol === node.type) && (!filters.quality || filters.quality === node.quality) &&
      (!filters.hosting || (filters.hosting === 'unknown' ? !node.hosting.length : node.hosting.includes(filters.hosting))));
    shown.sort((a, b) => {
      const left = a[order.key], right = b[order.key];
      if (order.key === 'delay') {
        if (left == null || right == null) return Number(left == null) - Number(right == null);
        return (left - right) * order.direction;
      }
      return formatter.compare(left, right) * order.direction;
    });
    if (!shown.length) {
      output.replaceChildren(data.rows.length
        ? empty('没有符合筛选条件的节点。', button('重置筛选', reset))
        : empty('节点库为空。启用公开来源后即可获取免费节点。', button('前往公开源', () => context.go('sources'))));
      return;
    }
    const table = el('table', { 'aria-label': '免费节点列表' });
    const heads = columns.map(([key, title]) => {
      const active = key === order.key;
      return el('th', { scope: 'col', 'aria-sort': active ? (order.direction === 1 ? 'ascending' : 'descending') : null },
        button(title + (active ? (order.direction === 1 ? ' ↑' : ' ↓') : ''), () => {
          order.direction = active ? -order.direction : 1;
          order.key = key;
          draw();
          output.querySelector('[aria-sort] button')?.focus();
        }, 'ghost'));
    });
    table.append(el('thead', {}, el('tr', {}, heads, el('th', { scope: 'col' }, '操作'))));
    const body = el('tbody');
    for (const node of shown) {
      const line = el('tr');
      line.append(el('td', {}, button(node.name, control => show(node, control), 'ghost row-name', { title: node.name })),
        el('td', {}, node.type), el('td', {}, badge(node.quality, node.quality === '多次通过' ? 'ok' : '')),
        el('td', { class: 'mono' }, node.delay != null ? node.delay + ' ms' : '—'),
        rowTools(line, () => [['复制服务器', () => copy(node.id, 'server')], ['复制单节点 URI', () => copy(node.id, 'uri')]],
          control => show(node, control), node.name));
      body.append(line);
    }
    table.append(body);
    output.replaceChildren(el('div', { class: 'table-wrap' }, table),
      el('small', {}, '显示 ' + shown.length + ' / ' + data.rows.length + ' 个节点'));
  }
  controls();
  draw();
  return [heading('节点库', data.freshness || '浏览已保存的免费节点和检测依据。'),
    row(button('重新检测节点库', () => context.action('verify-library'), 'primary',
      { disabled: !data.rows.length, 'data-idle-only': data.rows.length ? '' : null }),
    el('small', {}, '延迟反映最近检测结果。')), toolbar, output];
}
