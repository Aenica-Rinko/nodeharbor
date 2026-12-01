import { byId, button, el, row } from '../dom.js';

const drawer = byId('inspector');
const menu = byId('row-menu');
let returnFocus;

export function closeInspector(restoreFocus = true) {
  if (drawer.hidden) return false;
  drawer.inert = drawer.hidden = true;
  if (restoreFocus && returnFocus?.isConnected) returnFocus.focus();
  return true;
}

export function inspector(title, content, trigger) {
  returnFocus = trigger;
  drawer.replaceChildren(el('div', { class: 'stack' },
    el('header', { class: 'row between' }, el('h2', {}, title),
      button('×', () => closeInspector(), 'ghost icon', { 'aria-label': '关闭详情' })),
    content));
  drawer.hidden = drawer.inert = false;
  drawer.querySelector('button').focus({ preventScroll: true });
}

export function closeMenu() {
  if (!menu.matches(':popover-open')) return false;
  menu.hidePopover();
  return true;
}

function showMenu(source, actions, event) {
  closeMenu();
  menu.replaceChildren(actions.map(([label, run, disabled]) => button(label, () => {
    closeMenu();
    return run();
  }, 'ghost', { disabled })));
  const anchored = !event && CSS.supports('top: anchor(bottom)') &&
    CSS.supports('position-try-fallbacks: flip-block');
  menu.classList.toggle('anchored', anchored);
  menu.style.removeProperty('top');
  menu.style.removeProperty('left');
  menu.showPopover({ source });
  if (!anchored) {
    const box = source.getBoundingClientRect();
    const bounds = menu.getBoundingClientRect();
    const x = event?.clientX ?? box.right - bounds.width;
    const y = event?.clientY ?? box.bottom + 4;
    menu.style.left = Math.max(8, Math.min(x, innerWidth - bounds.width - 8)) + 'px';
    menu.style.top = Math.max(8, Math.min(y, innerHeight - bounds.height - 8)) + 'px';
  }
  menu.querySelector('button:not(:disabled)')?.focus({ preventScroll: true });
}

export function rowTools(tableRow, actions, detail, label) {
  const names = () => [['查看详情', () => detail(more)], ...actions()];
  const more = button('⋯', control => showMenu(control, names()), 'icon ghost',
    { 'aria-label': label + '操作', 'aria-haspopup': 'true' });
  tableRow.addEventListener('contextmenu', event => {
    event.preventDefault();
    showMenu(more, names(), event);
  });
  tableRow.addEventListener('click', event => {
    if (!event.target.closest('button')) detail(more);
  });
  return el('td', {}, row(more));
}
