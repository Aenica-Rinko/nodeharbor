const session = document.querySelector('meta[name="nodeharbor-token"]').content;

export async function api(path, body) {
  const headers = { 'X-NodeHarbor-Token': session };
  const options = { headers, cache: 'no-store' };
  if (body !== undefined) {
    headers['Content-Type'] = 'application/json';
    options.method = 'POST';
    options.body = JSON.stringify(body);
  }
  const response = await fetch('/api/' + path, options);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || '无法完成操作。');
  return data;
}

export function observe(receive) {
  const channel = new EventSource('/api/events');
  for (const type of ['snapshot', 'activity', 'log', 'refresh']) {
    channel.addEventListener(type, event => receive(type, JSON.parse(event.data)));
  }
  window.addEventListener('pagehide', () => channel.close(), { once: true });
}

export const hasNative = () => !!window.chrome?.webview;
const pending = new Map();
let nextId = 0;
if (hasNative()) window.chrome.webview.addEventListener('message', ({ data }) => {
  const request = pending.get(data.id);
  if (!request) return;
  pending.delete(data.id);
  clearTimeout(request.timeout);
  if (data.error) request.reject(new Error(data.error));
  else request.resolve(data.value);
});

export async function native(operation, ...args) {
  if (!hasNative()) throw new Error('请在 NodeHarbor 桌面窗口中使用此操作。');
  return new Promise((resolve, reject) => {
    const id = ++nextId;
    const timeout = setTimeout(() => {
      pending.delete(id);
      reject(new Error('桌面操作未响应。'));
    }, operation === 'choose' ? 600000 : 6000);
    pending.set(id, { resolve, reject, timeout });
    window.chrome.webview.postMessage({ token: session, id, operation, args });
  });
}

export async function clipboard(value) {
  if (hasNative()) await native('clipboard', value);
  else await navigator.clipboard.writeText(value);
}
