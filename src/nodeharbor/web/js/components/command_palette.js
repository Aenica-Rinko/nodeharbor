import { byId, button, el, openDialog, row } from '../dom.js';

const dialog = byId('palette');
dialog.addEventListener('close', () => { dialog.returnValue = ''; });

function fuzzy(query, candidate) {
  const value = candidate.toLowerCase();
  let index = 0;
  for (const character of query.toLowerCase()) {
    index = value.indexOf(character, index) + 1;
    if (!index) return false;
  }
  return true;
}

export function palette(commands) {
  if (dialog.open) return;
  const input = el('input', { type: 'search', placeholder: '查找命令', 'aria-label': '查找命令', autofocus: true });
  const list = el('div', { class: 'result-list palette-list' });
  const draw = () => {
    const query = input.value.trim();
    const matches = commands.filter(([label, , terms = '', shortcut = '']) =>
      fuzzy(query, label + ' ' + terms + ' ' + shortcut));
    const items = matches.map(([label, run, , shortcut]) => {
      const command = button('', () => {
        dialog.close();
        return run();
      }, 'ghost palette-command');
      command.append(el('span', {}, label));
      if (shortcut) command.append(el('kbd', {}, shortcut));
      return command;
    });
    list.replaceChildren(...(items.length ? items : [el('p', { class: 'muted' }, '没有匹配命令。')]));
  };
  input.addEventListener('input', draw);
  dialog.onkeydown = event => {
    if (event.isComposing) return;
    if (event.key === 'Enter' && event.target === input) {
      event.preventDefault();
      list.querySelector('button')?.click();
    }
    if (!['ArrowDown', 'ArrowUp'].includes(event.key)) return;
    event.preventDefault();
    const controls = [input, ...list.querySelectorAll('button')];
    const index = Math.max(0, controls.indexOf(document.activeElement));
    controls[(index + (event.key === 'ArrowDown' ? 1 : controls.length - 1)) % controls.length].focus();
  };
  dialog.replaceChildren(el('div', { class: 'stack' },
    el('header', { class: 'row between' }, el('h2', { id: 'palette-title' }, '快速命令'),
      button('×', () => dialog.close(), 'ghost icon', { 'aria-label': '关闭快速命令' })),
    input, list, row(el('small', {}, '↑↓ 选择 · Enter 执行 · Esc 关闭'))));
  draw();
  openDialog(dialog);
}
