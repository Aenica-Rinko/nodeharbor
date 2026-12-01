"""Presentation and lifecycle adapter around the existing NodeHarbor services."""
from __future__ import annotations

import hashlib
import json
import queue
import re
import threading
from collections import deque
from copy import deepcopy
from pathlib import Path
from urllib.parse import urlsplit

from .. import __version__
from .. import pipeline
from ..client_exports import CLIENTS, filename, freshness, instructions, prepared, report_section
from ..config import UI_THEMES, core_kind, find_core, load_settings, validate_core, validate_settings, window_settings
from ..diagnostic_report import error_category, export_report, source_record
from ..export_locations import relocate_exports
from ..fetcher import fetch_all
from ..github_search import discover
from ..initialize import initialize
from ..node_history import read_history, recent_results, stability_text
from ..node_library import read_library
from ..nodes import identity
from ..progress import STAGES, TASKS, TaskProgress
from ..public_links import link_kind, node_hosting, pool_hosting
from ..public_sources import GITHUB_POOLS, PRESETS, selected_pools
from ..source_catalog import add_pool, pool_health, remove_pool, replace_pool, update_catalog, user_pools
from ..source_plan import nonnegative, read_mapping, source_key
from ..storage import AppError, app_lock, write_yaml
from ..subscription import create_server
from ..task_runner import TaskRunner
from ..ui.presentation import (needs_attention, next_action, node_evidence, onboarding_steps,
                               quality_label, repeatedly_failing_sources, source_evidence)
from ..uri_export import export_uris

OFFICIAL = {
    'Mihomo': 'https://github.com/MetaCubeX/mihomo/releases',
    'Clash-Verge-Rev': 'https://github.com/clash-verge-rev/clash-verge-rev/releases',
    'v2rayN': 'https://github.com/2dust/v2rayN/releases',
}
ERRORS = {
    'network': ('下载连接失败，请检查来源状态或下载代理。', ['retry', 'proxy']),
    'rate_limit': ('公开服务暂时限制访问频率，请稍后重试。', ['retry', 'proxy']),
    'timeout': ('任务超过时限，请查看当前阶段和来源状态。', ['retry', 'proxy']),
    'core': ('检测核心未能正常运行，请核对所选客户端及核心文件。', ['core']),
    'format': ('来源或配置格式有误，请检查任务详情。', ['sources']),
    'permission': ('无法访问所需文件，请检查目录权限。', ['settings']),
    'other': ('任务未完成，请打开任务详情查看执行阶段。', ['activity']),
}
LOG_RULES = tuple(re.compile(rule) for rule in (
    r'检测核心：(mihomo|xray)，身份检查通过',
    r'获取 \d+ 个公开来源；最多同时下载 \d+ 个，随后按来源分配检测名额',
    r'检测计划：本轮检查 \d+ 个，沿用 10 分钟内结果 \d+ 个，失败退避 \d+ 个。',
    r'节点库已更新：\d+ 个。请到“订阅导出”生成 / 更新导出文件。',
    r'免费节点已导出：\d+ 个',
    r'任务完成',
    r'本轮所有来源均未取得数据，将重新检测历史免费节点；不会宣称取得新节点。',
    r'使用现有免费节点，重新生成全部客户端格式',
))


def revision(settings):
    return hashlib.sha256(json.dumps(settings, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()


def text_field(payload, key, limit=4096):
    value = payload.get(key, '')
    if not isinstance(value, str) or len(value) > limit or '\x00' in value:
        raise AppError('输入内容无效或过长。')
    return value.strip()


def string_list(payload, key):
    values = payload.get(key, [])
    if not isinstance(values, list) or len(values) > 100 or any(
            not isinstance(value, str) or len(value) > 2048 for value in values):
        raise AppError('请选择有效的订阅链接。')
    return values


def core_input(settings):
    options = settings['verification']
    client = options['core_client']
    path = options['core_paths'][client] or (options['mihomo_path'] if client == 'Mihomo' else '')
    return client, path, options['v2rayn_core']


class WebState:
    def __init__(self, paths):
        self.paths = paths
        initialize(paths)
        self.condition = threading.Condition()
        self.queue = queue.Queue()
        self.runner = TaskRunner(self.queue)
        self.monitor = self.control = self.progress = None
        self.notice = self.result = self.checked_core = None
        self.closed = False
        self.sequence = 0
        self.events = deque(maxlen=256)
        self.logs = deque(maxlen=120)
        self.subscription = self.subscription_thread = None
        self.diagnostic_path = None

    @property
    def busy(self):
        return self.control is not None

    def _publish(self, event, data):
        self.sequence += 1
        self.events.append((self.sequence, event, data))
        self.condition.notify_all()

    def event_batch(self, cursor, timeout=10):
        with self.condition:
            if cursor is None or cursor > self.sequence or (self.events and cursor < self.events[0][0] - 1):
                return [(self.sequence, 'snapshot', self.activity())]
            self.condition.wait_for(lambda: self.closed or self.sequence > cursor, timeout)
            if self.events and cursor < self.events[0][0] - 1:
                return [(self.sequence, 'snapshot', self.activity())]
            return [entry for entry in self.events if entry[0] > cursor]

    def activity(self):
        with self.condition:
            p = self.progress
            progress = None if p is None else {
                'action': p.action, 'title': TASKS[p.action], 'stage': p.stage, 'stage_label': STAGES[p.stage],
                'status': p.status, 'elapsed': p.elapsed, 'message': p.message,
                'counters': p.counters, 'steps': deepcopy(p.steps),
            }
            return {'busy': self.busy, 'cancelling': bool(self.control and self.control.event.is_set()),
                    'progress': progress, 'logs': list(self.logs), 'notice': self.notice}

    def overview(self):
        settings = load_settings(self.paths)
        current = pipeline.status(self.paths)
        core_ready = self._core_ready(settings)
        options = settings['fetch']
        enabled = len(selected_pools(options)) + sum(p['enabled'] for p in user_pools(options))
        action, label, hint = next_action(current, core_ready, bool(enabled))
        last = report_section(current, 'last_run')
        return {
            'version': __version__, 'core_ready': core_ready, 'client': settings['verification']['core_client'],
            'library_count': current['library_count'], 'known_failed': current['known_failed'],
            'library_stale': current['library_stale'], 'export_pending': current['export_pending'],
            'has_export': bool(current['export_dir']), 'enabled_sources': enabled,
            'last': {'action': TASKS.get(last.get('action')), 'status': last.get('status')
                     if last.get('status') in ('running', 'success', 'failed', 'cancelled') else None},
            'freshness': freshness(current['library_report']) if current['library_count'] else '',
            'next': {'action': action, 'label': label, 'hint': hint},
            'onboarding': onboarding_steps(current, core_ready, bool(enabled)),
            'official': OFFICIAL,
        }

    def settings(self):
        values = load_settings(self.paths)
        client, path, engine = core_input(values)
        fetch = values['fetch']
        fields = {key: fetch[key] for key in ('auto_local_proxy', 'max_candidates', 'nodes_per_source')}
        fields.update(core_client=client, core_path=path,
                      core_paths={**values['verification']['core_paths'], client: path},
                      v2rayn_core=engine, proxy_configured=bool(fetch['proxy']),
                      subscription_port=values['subscription']['port'], mihomo_port=values['exports']['mihomo_port'],
                      directory=values['exports']['directory'], theme=values['ui']['theme'])
        return {'fields': fields, 'revision': revision(values), 'core_ready': self._core_ready(values)}

    def _core_ready(self, settings):
        try:
            find_core(self.paths, settings)
            return True
        except (AppError, OSError):
            return False

    def _core_settings(self, values, body):
        client = body.get('core_client')
        engine = body.get('v2rayn_core')
        if client not in CLIENTS or engine not in ('xray', 'mihomo'):
            raise AppError('请选择检测客户端和可用核心。')
        profiles = body.get('core_paths', {})
        if not isinstance(profiles, dict) or any(key not in CLIENTS for key in profiles):
            raise AppError('核心路径配置无效。')
        profiles = {key: text_field(profiles, key) for key in profiles}
        path = text_field(body, 'core_path')
        values['verification']['core_paths'].update(profiles, **{client: path})
        values['verification'].update(core_client=client, v2rayn_core=engine)
        if 'Mihomo' in profiles or client == 'Mihomo':
            values['verification']['mihomo_path'] = values['verification']['core_paths']['Mihomo']
        return values

    def save_settings(self, body):
        if self.subscription:
            raise AppError('请先停止本地订阅服务，再保存设置。')
        original = load_settings(self.paths)
        if body.get('revision') != revision(original):
            raise AppError('设置已被其他操作修改，请重新加载后再保存。')
        values = self._core_settings(deepcopy(original), body)
        _, path, _ = core_input(values)
        if path and not (self.paths.root / path).is_file():
            raise AppError('选择的核心文件不存在。')
        for key in ('auto_local_proxy', 'max_candidates', 'nodes_per_source'):
            values['fetch'][key] = body.get(key)
        if 'proxy' in body:
            proxy = text_field(body, 'proxy')
            if proxy:
                try:
                    parsed = urlsplit(proxy)
                    if parsed.scheme not in ('http', 'https') or not parsed.hostname or not parsed.port:
                        raise ValueError()
                except ValueError:
                    raise AppError('请输入带端口的 HTTP / HTTPS 下载代理。') from None
            values['fetch']['proxy'] = proxy
        values['subscription']['port'] = body.get('subscription_port')
        values['exports']['mihomo_port'] = body.get('mihomo_port')
        values = validate_settings(self.paths, values)
        directory = text_field(body, 'directory')
        if directory != original['exports']['directory']:
            if body.get('confirm_directory') is not True:
                raise AppError('请确认迁移导出目录。')
            relocate_exports(self.paths, directory, values, expected=original)
        else:
            self._write_settings(values, original)
        self.checked_core = None
        result = self.settings()
        result['next_sources'] = bool(path and not core_input(original)[1] and result['core_ready']
                                      and not pipeline.status(self.paths)['library_count'])
        return result

    def _write_settings(self, values, original):
        with app_lock(self.paths):
            if load_settings(self.paths) != original:
                raise AppError('设置已被其他操作修改，请重新加载后再保存。')
            write_yaml(self.paths.config / 'settings.yaml', validate_settings(self.paths, values))

    def change_theme(self, body):
        name = body.get('theme')
        if name not in UI_THEMES:
            raise AppError('请选择可用主题。')
        original = load_settings(self.paths)
        values = deepcopy(original)
        values['ui']['theme'] = name
        if values != original:
            self._write_settings(values, original)
        # Advance a draft only if no other setting changed since it was opened.
        return {'theme': name, 'revision': revision(values) if body.get('revision') == revision(original) else None}

    def save_window(self, geometry):
        original = load_settings(self.paths)
        values = deepcopy(original)
        values['ui']['window'] = window_settings(geometry)
        if values != original:
            self._write_settings(values, original)

    def _catalog(self, settings=None):
        options = (settings or load_settings(self.paths))['fetch']
        selected = {name for name, _ in selected_pools(options)}
        custom = user_pools(options)
        health = read_mapping(self.paths.data / 'source-cache/health.json')
        return options, selected, custom, health

    def sources(self):
        options, selected, custom, health = self._catalog()
        failing = repeatedly_failing_sources(GITHUB_POOLS, selected, custom, health)
        builtins = [dict(name=name, urls=[url], enabled=name in selected) for name, url in GITHUB_POOLS]
        rows = []
        for pool in builtins + custom:
            facts, records = pool_health(pool, health)
            row = dict(pool, custom=pool in custom, hosting=pool_hosting(pool['urls']),
                       status=facts['status'], needs_attention=not records or any(needs_attention(r) for r in records),
                       nodes=nonnegative(facts.get('nodes')), verified=nonnegative(facts.get('verified')),
                       evidence=source_evidence(facts),
                       files=[dict(url=url, hosting=link_kind(url), **source_record(index, record))
                              for index, (url, record) in enumerate(zip(pool['urls'], records), 1)])
            rows.append(row)
        return {'rows': rows, 'failing': [*failing[0], *failing[1]],
                'presets': list(PRESETS), 'candidate_budget': options['max_candidates']}

    def change_sources(self, body):
        operation = body.get('operation')
        name = text_field(body, 'name', 220)
        urls = string_list(body, 'urls')
        if operation in ('add', 'remove', 'replace'):
            def change(options):
                if operation == 'add':
                    return add_pool(options, {'name': name, 'branch': text_field(body, 'branch', 250) or 'main'}, urls)[0]
                if operation == 'remove':
                    return remove_pool(options, name)
                expected = body.get('expected')
                if not isinstance(expected, dict):
                    raise AppError('请重新打开来源详情再替换文件。')
                return replace_pool(options, name, urls, expected)
            update_catalog(self.paths, change)
        elif operation in ('toggle', 'preset', 'disable-failing'):
            original = load_settings(self.paths)
            values = deepcopy(original)
            options, selected, custom, health = self._catalog(values)
            if operation == 'preset':
                if name not in PRESETS:
                    raise AppError('请选择来源预设。')
                names, limit, per_source = PRESETS[name]
                selected = set(names)
                options.update(max_candidates=limit, nodes_per_source=per_source)
            elif operation == 'disable-failing':
                builtin_failures, custom_failures = repeatedly_failing_sources(GITHUB_POOLS, selected, custom, health)
                selected.difference_update(builtin_failures)
                for pool in custom:
                    if pool['name'] in custom_failures:
                        pool['enabled'] = False
            elif name in dict(GITHUB_POOLS):
                selected.symmetric_difference_update({name})
            else:
                pool = next((item for item in custom if item['name'] == name), None)
                if pool is None or not pool['urls']:
                    raise AppError('请先为来源选择订阅文件。')
                pool['enabled'] = not pool['enabled']
            options.update(github_sources=sorted(selected), node_pools=custom, public_sources=[])
            self._write_settings(values, original)
        else:
            raise AppError('未知的来源操作。')
        return {'name': name}

    def _node(self, key):
        for node in read_library(self.paths)[0]:
            if identity(node) == key:
                return node
        raise AppError('节点库已经更新，请重新选择节点。')

    def nodes(self):
        nodes, report = read_library(self.paths)
        checks = report_section(report, 'verification')
        delays = report_section(checks, 'delays_ms')
        quality = report_section(checks, 'quality')
        origins = report_section(report, 'node_sources')
        hosting = node_hosting(report)
        history = {**report_section(report, 'stability'), **read_history(self.paths)}
        rows = []
        for node in nodes:
            key = identity(node)
            record = report_section(history, key)
            result = report_section(quality, key)
            recent = recent_results(record)
            label = quality_label(result if recent[-1:] != [False] else {'quality': 'failed'})
            rows.append({'id': key, 'name': node['name'], 'type': node['type'], 'delay': delays.get(key),
                         'server': f'••••:{node["port"]}', 'quality': label, 'hosting': hosting.get(key, []),
                         'origins': [origin for origin in origins.get(key, []) if isinstance(origin, str)]
                         if isinstance(origins.get(key), list) else [],
                         'recent': recent, 'stability': stability_text(record), 'evidence': node_evidence(result, record)})
        return {'rows': rows, 'freshness': freshness(report) if rows else ''}

    def node_copy(self, body):
        node = self._node(text_field(body, 'id', 128))
        if body.get('kind') == 'server':
            server = node['server']
            return {'text': f'[{server}]:{node["port"]}' if ':' in server else f'{server}:{node["port"]}'}
        if body.get('kind') == 'uri':
            content, _ = export_uris([node])
            if content.strip():
                return {'text': content.strip()}
            raise AppError('这种节点暂不能转换成单节点链接。')
        raise AppError('未知的复制操作。')

    def export_file(self, client):
        original, report, count = prepared(self.paths, client)
        folder = self.paths.client_exports(client)
        file = folder / ('free.txt' if client == 'v2rayN' else 'free.yaml')
        if file.is_file() and not file.is_symlink() and file.resolve() == file:
            return file, report, count
        return original, report, count

    def exports(self):
        settings = load_settings(self.paths)
        current = settings['verification']['core_client']
        rows = []
        for client in (current, *(item for item in CLIENTS if item != current)):
            file, count = None, 0
            try:
                file, _, count = self.export_file(client)
            except (AppError, OSError):
                pass
            file_help, address_help = instructions(client)
            rows.append({'client': client, 'count': count, 'file': file.name if file else None,
                         'file_help': file_help, 'address_help': address_help, 'current': client == current})
        return {'rows': rows, 'subscription_running': self.subscription is not None}

    def export_copy(self, body):
        client, kind = body.get('client'), body.get('kind')
        file, _, _ = self.export_file(client)
        if kind == 'path':
            return {'text': str(file)}
        if kind == 'links' and client == 'v2rayN':
            # Use the checked generation, not the mutable copy in the client folder.
            return {'text': prepared(self.paths, client)[0].read_text(encoding='utf-8')}
        raise AppError('请选择受支持的客户端复制操作。')

    def subscription_action(self, body):
        operation = body.get('operation')
        if operation == 'stop':
            self._stop_subscription()
            return {'running': False}
        client = body.get('client')
        if operation != 'address' or client not in CLIENTS:
            raise AppError('请选择要启用本地订阅的客户端。')
        prepared(self.paths, client)
        if self.subscription is None:
            port = load_settings(self.paths)['subscription']['port']
            try:
                self.subscription = create_server(self.paths, port)
            except OSError:
                raise AppError('本地订阅端口不可用，请在设置中更换端口。') from None
            self.subscription_thread = threading.Thread(target=self.subscription.serve_forever,
                                                        name='nodeharbor-subscription', daemon=True)
            self.subscription_thread.start()
        return {'running': True, 'address': f'http://127.0.0.1:{self.subscription.server_port}/{filename(client, True)}'}

    def _stop_subscription(self):
        if self.subscription is not None:
            self.subscription.shutdown()
            self.subscription.server_close()
            self.subscription_thread.join()
            self.subscription = self.subscription_thread = None

    def start(self, body):
        action = body.get('action')
        if action in ('acquire', 'verify-library', 'export'):
            operation = lambda control: pipeline.execute(self.paths, action, self._log, control,
                                                         full_check=body.get('full') is True)
        elif action == 'check-core':
            settings = self._core_settings(load_settings(self.paths), body)
            settings = validate_settings(self.paths, settings)
            self.checked_core = None
            def operation(control):
                control.emit('core', 0, 1)
                validate_core(find_core(self.paths, settings), core_kind(settings), control)
                control.emit('core', 1, 1)
                return {'checked_core': list(core_input(settings))}
        elif action == 'search-sources':
            mode, value = body.get('mode'), body.get('value')
            if mode not in ('search', 'search-cloudflare', 'files', 'preview'):
                raise AppError('未知的搜索类型。')
            choices = load_settings(self.paths)['fetch']
            def operation(control):
                control.emit('search', 0, 1)
                result = discover(mode, value, choices, control)
                control.emit('search', 1, 1)
                return result
        elif action in ('test-sources', 'retry-sources'):
            settings = load_settings(self.paths)
            _, selected, custom, health = self._catalog(settings)
            pairs = [(name, url) for name, url in GITHUB_POOLS if name in selected]
            pairs.extend((p['name'], url) for p in custom if p['enabled'] for url in p['urls'])
            if action == 'retry-sources':
                keys = {source_key(url) for _, url in pairs if needs_attention(health.get(source_key(url), {}))}
            else:
                name = text_field(body, 'name', 220)
                builtin = dict(GITHUB_POOLS)
                pool = next((p for p in custom if p['name'] == name), None)
                if name in builtin:
                    settings['fetch'].update(github_sources=[name], node_pools=[], public_sources=[])
                    urls = [builtin[name]]
                elif pool and pool['urls']:
                    settings['fetch'].update(github_sources=[], node_pools=[dict(pool, enabled=True)], public_sources=[])
                    urls = pool['urls']
                else:
                    raise AppError('请为来源添加订阅文件后再测试。')
                keys = {source_key(url) for url in urls}
            if not keys:
                raise AppError('已启用的来源没有需要重试的下载记录。')
            settings['fetch'].update(_cache_folder=str(self.paths.data / 'source-cache'), _force=True,
                                     _only_source_keys=sorted(keys))
            def operation(control):
                with app_lock(self.paths):
                    fetch_all(settings, self._log, control, public_only=True)
            action = 'test-sources'
        elif action == 'diagnostics':
            previous = self.progress
            def operation(control):
                control.emit('diagnostic', 0, 1)
                control.check()
                self.diagnostic_path = export_report(self.paths, previous)
                control.emit('diagnostic', 1, 1)
                return {'diagnostic': self.diagnostic_path.name}
        else:
            raise AppError('未知的任务类型。')
        self.notice = self.result = None
        self.logs.clear()
        self.progress = TaskProgress(action)

        def work(control):
            control.limit(1800)
            result = operation(control)
            if isinstance(result, dict):
                self.queue.put(('result', result))

        self.control = self.runner.start(work)
        self.monitor = threading.Thread(target=self._monitor, name='nodeharbor-web-events', daemon=True)
        self.monitor.start()
        self._publish('activity', self.activity())
        return {'action': action}

    def _log(self, line):
        # Raw log strings can contain arbitrary URLs, paths, or exceptions.
        safe = next((line for rule in LOG_RULES if rule.fullmatch(line)), None)
        self.queue.put(('log', safe or '收到新的任务记录。具体阶段与下载结果见下方明细。'))

    def _monitor(self):
        while True:
            kind, payload = self.queue.get()
            if kind in ('done', 'error', 'cancelled'):
                self.runner.thread.join()
            with self.condition:
                if kind == 'progress':
                    stage = payload.get('stage')
                    if stage not in STAGES:
                        continue
                    event = {key: nonnegative(payload.get(key)) for key in (
                        'completed', 'total', 'parsed', 'tested', 'unique', 'passed', 'stable',
                        'tcp_passed', 'unsupported', 'candidates')}
                    event.update(stage=stage, message=STAGES[stage])
                    if isinstance(payload.get('summary'), dict):
                        event['summary'] = {'selected': nonnegative(payload['summary'].get('selected'))}
                    if isinstance(payload.get('sources'), list):
                        event['sources'] = [source_record(i, item) for i, item in enumerate(payload['sources'][:256], 1)]
                    self.progress.update(event)
                elif kind == 'log':
                    if not self.logs or self.logs[-1] != payload:
                        self.logs.append(payload)
                    self._publish('log', {'text': payload})
                elif kind == 'result':
                    self.result = payload
                else:
                    self._finish(kind, payload)
                self._publish('activity', self.activity())
                if not self.busy:
                    self._publish('refresh', {})
                    return

    def _finish(self, kind, payload):
        action = self.progress.action
        if kind == 'error':
            category = error_category(payload) or 'other'
            message, recover = ERRORS.get(category, ERRORS['other'])
            self.notice = {'type': 'error', 'message': message, 'actions': recover}
            self.progress.finish('failed', message)
        elif kind == 'cancelled':
            self.progress.finish('cancelled', '任务已取消。')
        else:
            self.progress.finish('success', '任务完成')
            if action == 'check-core' and self.result:
                self.checked_core = self.result.get('checked_core')
            if action in ('acquire', 'verify-library'):
                try:
                    current = pipeline.status(self.paths)
                    if current['library_count'] and current['export_pending']:
                        self.notice = {'type': 'success', 'message': f"已更新 {current['library_count']} 个可用节点。",
                                       'actions': ['exports']}
                except (AppError, OSError):
                    pass
        self.control = None

    def query(self, endpoint):
        controls = {'state': self.overview, 'activity': self.activity, 'sources': self.sources,
                    'nodes': self.nodes, 'exports': self.exports, 'settings': self.settings,
                    'task/result': lambda: self.result if not self.busy else None}
        with self.condition:
            return controls[endpoint]()

    def command(self, endpoint, body):
        controls = {'task/start': self.start, 'sources': self.change_sources, 'settings': self.save_settings,
                    'theme': self.change_theme, 'subscription': self.subscription_action,
                    'node/copy': self.node_copy, 'export/copy': self.export_copy}
        with self.condition:
            if self.closed:
                raise AppError('应用正在关闭。')
            if endpoint == 'task/cancel':
                if self.control:
                    self.control.cancel()
                    self._publish('activity', self.activity())
                return {}
            if endpoint == 'notice/dismiss':
                self.notice = None
                self._publish('activity', self.activity())
                return {}
            if self.busy and endpoint not in ('node/copy', 'export/copy'):
                raise AppError('另一项任务尚未结束，请等待或取消。')
            return controls[endpoint](body)

    def close(self):
        with self.condition:
            self.closed = True
            if self.control:
                self.control.cancel()
            self.condition.notify_all()
            monitor = self.monitor
        if monitor:
            monitor.join()
        self._stop_subscription()
