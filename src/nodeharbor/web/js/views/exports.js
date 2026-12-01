import { api, clipboard, native } from '../api.js';
import { badge, button, card, el, feedback, heading, row, select } from '../dom.js';
import { store } from '../store.js';

export function exportsPage(context, data) {
  const cards = data.rows.map(item => {
    const copy = kind => async control => {
      await clipboard((await api('export/copy', { client: item.client, kind })).text);
      feedback(control);
    };
    const client = card(
      el('h2', {}, item.client),
      item.current ? badge('★ 当前客户端', 'accent') : null,
      row(badge(item.file ? '文件就绪' : '待生成', item.file ? 'ok' : ''),
        el('span', { class: 'mono' }, item.count + ' 个节点')),
      el('p', { class: 'mono muted' }, item.file ?? '尚无导出文件'),
      row(button('打开文件夹', () => native('open_export', item.client), '', { disabled: !item.file }),
        button('复制路径', copy('path'), '', { disabled: !item.file }),
        item.client === 'v2rayN' ? button('复制节点链接', copy('links'), '', { disabled: !item.file }) : null),
      el('details', {}, el('summary', {}, '导入帮助'), el('p', { class: 'muted' }, item.file_help)));
    client.classList.add('client-card');
    client.dataset.current = String(item.current);
    return client;
  });
  const client = select(data.rows.map(item => item.client), store.overview.client, '本地订阅客户端');
  const status = badge(data.subscription_running ? '服务运行中' : '服务已停止', data.subscription_running ? 'ok' : '');
  const help = el('p', { class: 'muted' });
  const updateHelp = () => { help.textContent = data.rows.find(item => item.client === client.value).address_help; };
  const stop = button('停止服务', async () => {
    await api('subscription', { operation: 'stop' });
    status.textContent = '服务已停止';
    status.classList.remove('ok');
    stop.disabled = true;
  }, '', { disabled: !data.subscription_running });
  client.addEventListener('change', updateHelp);
  updateHelp();
  return [
    heading('订阅导出', '一次生成三种客户端文件，按对应说明导入。'),
    row(button('获取节点', () => context.action('acquire'), '', { 'data-idle-only': '' }),
      button('生成 / 更新导出文件', () => context.action('export'), 'primary',
        { disabled: !store.overview.library_count, 'data-idle-only': store.overview.library_count ? '' : null }),
      store.overview.export_pending ? badge('● 节点库已更新，文件待同步', 'warn') : null),
    el('div', { class: 'client-layout' }, cards),
    card(el('div', { class: 'row between' }, el('h2', {}, '本地回环订阅服务'), status),
      el('p', { class: 'muted' }, '地址仅供本机使用。客户端更新订阅时，请保持 NodeHarbor 运行。'),
      row(client, button('启动并复制地址', async control => {
        const result = await api('subscription', { operation: 'address', client: client.value });
        status.textContent = '服务运行中';
        status.classList.add('ok');
        stop.disabled = false;
        await clipboard(result.address);
        feedback(control);
      }, 'primary', { disabled: !data.rows.some(item => item.file) }), stop),
      el('details', {}, el('summary', {}, '用订阅地址导入'), help)),
  ];
}
