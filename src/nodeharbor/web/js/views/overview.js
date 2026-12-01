import { native } from '../api.js';
import { badge, button, card, el, heading, row } from '../dom.js';
import { store } from '../store.js';

export function overview(context) {
  const data = store.overview;
  const primary = data.next;
  const recommended = { settings: '1', sources: '2', acquire: '3', 'verify-library': '3', subscriptions: '4' }[primary.action];
  const steps = data.onboarding.map(step => {
    const current = step.number === recommended && step.status !== 'done';
    const control = button('', () => context.go(step.target), 'step',
      { 'data-state': step.status, 'aria-current': current ? 'step' : null });
    control.append(step.status === 'done' ? badge('✓ 已完成', 'ok step-complete')
      : el('span', { class: 'step-number' }, '0' + step.number),
    el('strong', {}, step.title), el('small', {}, step.detail));
    return control;
  });
  const hero = card(
    el('div', { class: 'stack hero-summary' },
      el('h2', {}, primary.label), el('p', { class: 'muted' }, primary.hint)),
    el('div', { class: 'steps', 'aria-label': '使用流程' }, steps),
    row(button(primary.label + ' →', () => context.action(primary.action), 'primary')));
  hero.classList.add('hero');
  const stats = [
    ['已启用来源', data.enabled_sources], ['可用节点', data.library_count],
    ['检测客户端', data.client], ['订阅文件', data.export_pending ? '待更新' : data.has_export ? '已就绪' : '待生成'],
  ];
  const statuses = { success: '已完成', running: '进行中', failed: '未完成', cancelled: '已取消' };
  return [
    heading('工作台', '管理公开订阅来源、实测节点与三个客户端的导出。'),
    hero,
    el('div', { class: 'stats' }, stats.map(([label, value]) =>
      el('div', { class: 'card stat' }, el('small', {}, label), el('strong', {}, value)))),
    card(el('div', { class: 'row between' }, el('h2', {}, '最近任务'),
      data.last.status ? badge(statuses[data.last.status], data.last.status === 'success' ? 'ok' : '') : ''),
    el('p', { class: 'muted' }, data.last.action || '还没有获取或检测记录。'),
    data.freshness ? el('small', {}, data.freshness) : null,
    row(button('查看任务详情', () => context.activity(true), 'ghost'))),
    card(el('h2', {}, '客户端官方下载'), row(...Object.entries(data.official)
      .map(([client, url]) => button(client + ' ↗', () => native('open_external', url))))),
  ];
}
