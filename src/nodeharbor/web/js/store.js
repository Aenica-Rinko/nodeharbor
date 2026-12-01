import { api, observe } from './api.js';

export const store = new EventTarget();
store.overview = null;
store.activity = { busy: false, progress: null, logs: [], notice: null };
let refreshNumber = 0;

export async function refresh() {
  const version = ++refreshNumber;
  const overview = await api('state');
  if (version !== refreshNumber) return;
  store.overview = overview;
  store.dispatchEvent(new Event('refresh'));
}

function updateActivity(info) {
  store.activity = info;
  store.dispatchEvent(new Event('activity'));
}

export function connect(onError) {
  observe((event, data) => {
    if (event === 'activity' || event === 'snapshot') updateActivity(data);
    if (event === 'refresh' || event === 'snapshot') refresh().catch(onError);
  });
}

export async function task(action, options = {}) {
  return api('task/start', { ...options, action });
}

export async function taskResult(action, options = {}) {
  await task(action, options);
  // Read the final state even if the task completed before the event arrived.
  let current = await api('activity');
  while (current.busy) {
    await new Promise(resolve => setTimeout(resolve, 220));
    current = await api('activity');
  }
  if (current.progress?.status === 'cancelled') return null;
  if (current.progress?.status !== 'success') throw new Error(current.notice?.message || '任务未完成。');
  return api('task/result');
}
