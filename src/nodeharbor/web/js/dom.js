export const byId = id => document.getElementById(id);

export function el(tag, attributes = {}, ...children) {
  const element = document.createElement(tag);
  for (const [name, value] of Object.entries(attributes)) {
    if (value == null || value === false) continue;
    if (name === 'class') element.className = value;
    else if (value === true) element.setAttribute(name, '');
    else element.setAttribute(name, String(value));
  }
  for (const child of children.flat(Infinity)) {
    if (child != null) element.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return element;
}

export function button(label, click, variant = '', attributes = {}) {
  const control = el('button', { type: 'button', class: variant, ...attributes }, label);
  if (click) control.addEventListener('click', event => {
    Promise.resolve().then(() => click(control, event)).catch(error => toast(error.message));
  });
  return control;
}

export function heading(title, description = '') {
  return el('header', { class: 'heading' }, el('h1', {}, title),
    description ? el('p', { class: 'muted' }, description) : null);
}

export function card(...children) {
  return el('section', { class: 'card stack' }, ...children);
}

export function row(...children) {
  return el('div', { class: 'row' }, ...children);
}

export function badge(label, tone = '') {
  return el('span', { class: 'badge ' + tone }, label);
}

export function empty(label, action) {
  return el('div', { class: 'card stack empty' }, el('p', { class: 'muted' }, label), action);
}

export function select(items, value, label) {
  const control = el('select', { 'aria-label': label },
    items.map(item => {
      const [key, text] = Array.isArray(item) ? item : [item, item];
      return el('option', { value: key }, text);
    }));
  control.value = value;
  return control;
}

export function field(label, control) {
  return el('label', { class: 'field' }, el('span', {}, label), control);
}

export function filter(label, items, value, update) {
  const control = select(items, value, label);
  control.addEventListener('change', () => update(control.value));
  return el('label', { class: 'filter' }, el('small', {}, label), control);
}

export function searchBox(label, value, update) {
  const input = el('input', { type: 'search', placeholder: label, 'aria-label': label, 'data-search': '' });
  const clear = button('×', () => {
    input.value = '';
    input.dispatchEvent(new Event('input'));
    input.focus();
  }, 'ghost icon', { 'aria-label': '清空搜索' });
  input.value = value;
  clear.hidden = !value;
  input.addEventListener('input', () => {
    clear.hidden = !input.value;
    update(input.value);
  });
  return el('div', { class: 'search-box' }, input, clear);
}

let toastTimer;
export function toast(message) {
  const target = byId('toast');
  target.textContent = message;
  target.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { target.hidden = true; }, 3400);
}

const feedbacks = new WeakMap();
export function feedback(target, message = '✓ 已复制') {
  const old = feedbacks.get(target);
  if (old) clearTimeout(old.timer);
  const label = old?.label ?? target.textContent;
  target.textContent = message;
  target.classList.add('feedback');
  const timer = setTimeout(() => {
    target.textContent = label;
    target.classList.remove('feedback');
    feedbacks.delete(target);
  }, 1500);
  feedbacks.set(target, { label, timer });
}

export function openDialog(dialog) {
  dialog.returnValue = '';
  dialog.showModal();
}

export function confirm(title, message, accept = '确认') {
  const dialog = byId('confirmation');
  if (dialog.open) return Promise.resolve(false);
  dialog.replaceChildren(
    el('div', { class: 'stack' }, el('h2', { id: 'confirmation-title' }, title),
      el('p', { class: 'muted preline' }, message),
      row(button(accept, () => dialog.close('confirm'), 'primary'),
        button('返回', () => dialog.close('cancel'), '', { autofocus: true }))));
  return new Promise(resolve => {
    dialog.addEventListener('close', () => {
      const accepted = dialog.returnValue === 'confirm';
      dialog.returnValue = '';
      resolve(accepted);
    }, { once: true });
    openDialog(dialog);
  });
}

export function closeDialog(dialog) {
  if (dialog.requestClose) dialog.requestClose();
  else if (dialog.dispatchEvent(new Event('cancel', { cancelable: true }))) dialog.close();
}
