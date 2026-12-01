import { api, native } from '../api.js';
import { byId, button, confirm, el, field, openDialog, row, select, toast } from '../dom.js';
import { store, taskResult } from '../store.js';

const dialog = byId('source-modal');
let unsaved = false;
dialog.addEventListener('close', () => { dialog.returnValue = ''; unsaved = false; });
dialog.addEventListener('cancel', event => {
  if (!unsaved) return;
  event.preventDefault();
  askToDiscard();
});
async function askToDiscard() {
  if (!unsaved || await confirm('放弃编辑？', '尚未保存的来源修改将被清除。', '放弃编辑')) dialog.close();
}

function renderModal(title, ...content) {
  dialog.replaceChildren(el('div', { class: 'stack' },
    el('header', { class: 'row between' }, el('h2', { id: 'source-modal-title' }, title),
      button('×', askToDiscard, 'ghost icon', { 'aria-label': '关闭来源窗口' })), ...content));
  openDialog(dialog);
}

export function editSource(pool, onSaved) {
  const name = el('input', { placeholder: '维护者/仓库名', value: pool?.name ?? '', readonly: !!pool, autofocus: true });
  const links = el('textarea', { rows: 5, placeholder: '每行一个公开 HTTPS 订阅链接' }, pool?.urls.join('\n') ?? '');
  const save = button(pool ? '保存文件更改' : '加入 NodeHarbor 节点池', async () => {
    const body = { operation: pool ? 'replace' : 'add', name: name.value,
      urls: links.value.split(/\r?\n/).map(link => link.trim()).filter(Boolean) };
    if (pool) body.expected = { name: pool.name, branch: pool.branch, enabled: pool.enabled, urls: pool.urls };
    if (!body.name) throw new Error('请填写 GitHub 仓库名称。');
    await api('sources', body);
    dialog.close('saved');
    await onSaved(body.name);
  }, 'primary');
  name.addEventListener('input', () => { unsaved = true; });
  links.addEventListener('input', () => { unsaved = true; });
  renderModal(pool ? '编辑来源文件' : '手动添加来源',
    el('p', { class: 'muted' }, '新增来源默认停用。替换订阅文件后需重新启用。'),
    field('GitHub 仓库', name), field('公开订阅地址', links), row(save));
}

export function searchSources(onSaved, existing) {
  const type = select([['search', 'GitHub 节点池'], ['search-cloudflare', 'Cloudflare 托管（第三方）']], 'search', '搜索范围');
  const query = el('input', { type: 'search', placeholder: '例如 免费节点、clash subscription',
    'aria-label': '节点池关键词', autofocus: true, class: 'stretch' });
  const message = el('p', { class: 'muted', role: 'status' }, '搜索公开仓库及其订阅文件。');
  const repos = el('div', { class: 'result-list' });
  const files = el('div', { class: 'result-list' }, el('small', {}, '选择仓库后查看订阅文件。'));
  let selected = null;
  let fileChoices = {};
  let checked = [];
  let busy = false;
  let active = true;
  const stop = button('取消搜索', () => api('task/cancel', {}), '', { disabled: true });
  const showFiles = button('查看订阅文件', async () => {
    const result = fileChoices[selected.name] ? { files: fileChoices[selected.name] }
      : await run('files', selected);
    if (result) displayFiles(result);
  }, '', { disabled: true });
  const openRepo = button('打开仓库', () => native('open_external', 'https://github.com/' + selected.name),
    '', { disabled: true });
  const add = button('加入 NodeHarbor 节点池', async () => {
    await api('sources', { operation: 'add', name: selected.name, branch: selected.branch,
      urls: checked.filter(input => input.checked).map(input => input.value) });
    dialog.close('saved');
    await onSaved(selected.name);
  }, 'primary', { disabled: true });
  const search = button('搜索', async () => {
    if (!query.value.trim() && type.value === 'search') throw new Error('请输入搜索关键词。');
    selected = null;
    fileChoices = {};
    displayFiles(null);
    syncControls();
    const result = await run(type.value, query.value);
    if (!result) return;
    fileChoices = result.files_by_repository ?? {};
    const found = result.repositories ?? [];
    repos.replaceChildren(...found.map(repo => button('', control => {
      selected = repo;
      for (const item of repos.querySelectorAll('button')) item.setAttribute('aria-pressed', String(item === control));
      displayFiles(fileChoices[repo.name] ? { files: fileChoices[repo.name] } : null);
      syncControls();
    }, 'row between', { 'aria-pressed': 'false' })));
    [...repos.children].forEach((control, index) => {
      const repo = found[index];
      control.append(el('strong', {}, repo.name), el('small', {}, repo.updated ?? ''));
    });
    message.textContent = result.warnings?.join(' ') || (found.length ? '找到 ' + found.length + ' 个公开仓库。' : '本次搜索没有匹配仓库。');
  }, 'primary');
  function syncControls() {
    search.disabled = busy;
    stop.disabled = !busy;
    showFiles.disabled = busy || !selected;
    openRepo.disabled = !selected;
    add.disabled = busy || !selected || existing.has(selected.name.toLowerCase());
  }
  async function run(mode, value) {
    busy = true;
    syncControls();
    message.textContent = '正在查找公开资料…';
    try {
      const result = await taskResult('search-sources', { mode, value });
      if (!active) return null;
      if (result?.error) throw new Error(({ rate_limit: 'GitHub 搜索暂时限流。', network: '无法连接 GitHub。',
        timeout: '搜索超时。', query: '请修改搜索关键词。' })[result.error] || '无法读取搜索结果。');
      if (!result) message.textContent = '已取消搜索。';
      return result;
    } catch (error) {
      if (active) message.textContent = error.message;
      return null;
    } finally {
      busy = false;
      syncControls();
    }
  }
  function displayFiles(result) {
    checked = [];
    files.replaceChildren(...(result?.files ?? []).slice(0, 100).map(file => {
      const input = el('input', { type: 'checkbox', value: file.url });
      checked.push(input);
      return el('div', { class: 'row between' }, el('label', { class: 'row' }, input,
        el('span', { class: 'mono' }, file.path ?? file.url),
        el('small', {}, file.kind ?? '公开订阅')),
      button('预览解析', async () => {
        const preview = await run('preview', file.url);
        if (preview) message.textContent = preview.warning || '可解析 ' + preview.count + ' 个节点，仍需实测。';
      }, 'ghost'));
    }));
    if (!files.childElementCount) files.append(el('small', {}, result ? '没有候选订阅文件。' : '选择仓库后查看订阅文件。'));
    if (result) message.textContent = result.readme_warning || '勾选需要加入的订阅文件。';
  }
  query.addEventListener('keydown', event => { if (event.key === 'Enter') search.click(); });
  dialog.addEventListener('close', () => {
    active = false;
    if (busy && store.activity.busy) api('task/cancel', {}).catch(error => toast(error.message));
  }, { once: true });
  renderModal('搜索节点池', row(type, query, search, stop), message, repos,
    row(showFiles, openRepo, add), files);
}
