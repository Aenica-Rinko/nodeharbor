"""Sources desktop page controller with lifecycle health governance."""
from __future__ import annotations

import tkinter as tk
from copy import deepcopy
from tkinter import messagebox, ttk
import webbrowser

from ..config import load_settings
from ..fetcher import fetch_all
from ..public_links import HOSTING_TYPES, pool_hosting
from ..public_sources import GITHUB_POOLS, LARGE_POOLS, PRESETS, RECOMMENDED, github_file_url, source_note
from ..source_catalog import (
    add_pool,
    pool_health,
    remove_pool,
    replace_pool,
    repository_of,
    update_catalog,
    user_pools,
    validate_pools,
)
from ..source_plan import read_mapping, source_key
from ..storage import AppError, app_lock, write_yaml
from ..tasks import NETWORK_ERRORS
from .common import display_time, input_actions, trace_while_mounted
from .presentation import needs_attention, repeatedly_failing_sources, source_evidence, source_matches
from .theme import apply_window_chrome, configure_tree_tags, style_text


class SourcesPage:
    def __init__(self, app):
        self.app = app

    def render(self):
        app = self.app
        self.skip_checkbox_release = False
        t = app.theme
        settings = load_settings(app.paths)
        chosen = settings['fetch']['github_sources']
        app.selected_public_sources = set(RECOMMENDED if chosen is None else chosen)
        app.custom_pools = user_pools(settings['fetch'])
        cached = read_mapping(app.paths.data / 'state/public-sources.json')
        records = cached.get('sources', [])
        states = {s['name']: s for s in records if isinstance(s, dict) and isinstance(s.get('name'), str)} if isinstance(records, list) else {}
        app.cached_source_states = states
        app.source_health = read_mapping(app.paths.data / 'source-cache/health.json')

        app.source_selection_hint = tk.StringVar()
        app.source_query = tk.StringVar()
        app.source_filter = tk.StringVar(value='全部')
        app.source_hosting = tk.StringVar(value='全部')

        app.button(app.header_actions, '搜索节点池', app.open_source_search, task=True).pack(side='left', padx=(0, 8))
        app.button(app.header_actions, '获取节点', app.fetch_public_sources, True, True).pack(side='left')

        # Lifecycle Governance Banner when enabled sources fail repeatedly (>=3 times)
        fail_builtin, fail_custom = repeatedly_failing_sources(
            GITHUB_POOLS, app.selected_public_sources, app.custom_pools, app.source_health
        )
        fail_total = len(fail_builtin) + len(fail_custom)
        if fail_total:
            banner_outer, banner = app.card(app.main, padx=16, pady=12, border=t['warn_border'], bg=t['warn_bg'])
            banner_outer.pack(fill='x', pady=(0, 12))
            top = tk.Frame(banner, bg=t['warn_bg'])
            top.pack(fill='x')
            tk.Label(
                top,
                text=f'来源健康提醒：{fail_total} 个已启用来源连续下载失败 ≥3 次，建议停用以缩短获取耗时（保留节点库与既有导出）。',
                bg=t['warn_bg'],
                fg=t['warn_fg'],
                font=('Microsoft YaHei UI', 9, 'bold'),
                wraplength=680,
                justify='left',
                anchor='w',
            ).pack(side='left', fill='x', expand=True)
            action_row = tk.Frame(banner, bg=t['warn_bg'])
            action_row.pack(fill='x', pady=(8, 0))
            app.button(action_row, '一键停用连续失败来源', app.disable_failing_sources, task=True).pack(side='left')
            app.button(action_row, '重试失败来源下载', app.retry_failed_sources, task=True, variant='ghost').pack(side='left')
            app.flow(action_row)

        # Unified Search & Filter Card
        toolbar_outer, toolbar = app.card(app.main, padx=16, pady=12)
        toolbar_outer.pack(fill='x', pady=(0, 12))
        top_row = tk.Frame(toolbar, bg=t['surface'])
        top_row.pack(fill='x', pady=(0, 8))
        app.label(top_row, '来源搜索与筛选', size=9, color=t['muted'], bold=True).pack(side='left')
        tk.Label(
            top_row,
            textvariable=app.source_selection_hint,
            bg=t['accent_soft'],
            fg=t['accent_text'],
            font=('Microsoft YaHei UI', 9, 'bold'),
            padx=9,
            pady=2,
        ).pack(side='right')
        search_row = tk.Frame(toolbar, bg=t['surface'])
        search_row.pack(fill='x', pady=(0, 10))
        input_actions(search_row, app.source_query, app.button, [('更多选项', app.toggle_source_advanced, {})], width=18)

        filters = tk.Frame(toolbar, bg=t['surface'])
        filters.pack(fill='x')
        g1 = tk.Frame(filters, bg=t['surface'])
        g1.pack(side='left')
        app.label(g1, '状态', size=9, color=t['muted']).pack(side='left', padx=(0, 6))
        category = ttk.Combobox(g1, textvariable=app.source_filter, values=('全部', '已启用', '未启用', '需处理'), state='readonly', width=9)
        category.pack(side='left')
        category.bind('<<ComboboxSelected>>', lambda _: app.fill_public_sources())
        g2 = tk.Frame(filters, bg=t['surface'])
        g2.pack(side='left')
        app.label(g2, '托管类型', size=9, color=t['muted']).pack(side='left', padx=(8, 6))
        hosting_box = ttk.Combobox(g2, textvariable=app.source_hosting, values=('全部', *HOSTING_TYPES, '待选择文件'), state='readonly', width=22)
        hosting_box.pack(side='left')
        hosting_box.bind('<<ComboboxSelected>>', lambda _: app.fill_public_sources())
        app.flow(filters)
        app.source_reset_button = app.button(toolbar, '重置筛选', self.reset_filters)

        # Collapsible Advanced Panel (kept unmapped until toggled)
        app.source_advanced = tk.Frame(
            app.main,
            bg=t['surface'],
            padx=18,
            pady=14,
            highlightthickness=1,
            highlightbackground=t['border_strong'],
        )
        preset_row = tk.Frame(app.source_advanced, bg=t['surface'])
        preset_row.pack(fill='x', pady=(0, 10))
        app.label(preset_row, '内置方案', size=9, color=t['muted'], bold=True).pack(side='left', padx=(0, 8))
        app.source_preset = tk.StringVar(value='自定义')
        preset = ttk.Combobox(preset_row, textvariable=app.source_preset, values=tuple(PRESETS), state='readonly', width=10)
        preset.pack(side='left')
        preset.bind('<<ComboboxSelected>>', lambda _: app.choose_source_preset(app.source_preset.get()))
        app.actions.append(preset)
        if app.busy:
            preset.configure(state='disabled')

        tools = tk.Frame(app.source_advanced, bg=t['surface'])
        tools.pack(fill='x', pady=(0, 10))
        app.button(tools, '重试失败来源下载', app.retry_failed_sources, task=True).pack(side='left', padx=(0, 8))
        app.button(tools, '停用连续失败来源', app.disable_failing_sources, task=True).pack(side='left', padx=(0, 8))
        app.button(tools, '测试全部启用来源下载', app.test_public_sources, task=True).pack(side='left', padx=(0, 8))
        app.button(tools, '获取并完整检测（忽略历史复用 / 退避）', lambda: app.fetch_public_sources(full_check=True), task=True).pack(side='left')
        app.flow(tools)

        app.source_budget_value = tk.StringVar(value=str(settings['fetch']['max_candidates']))
        app.per_source_budget_value = tk.StringVar(value=str(settings['fetch']['nodes_per_source']))
        budget = tk.Frame(app.source_advanced, bg=t['surface'])
        budget.pack(fill='x', pady=(0, 10))
        for title, variable in [('单轮送检上限', app.source_budget_value), ('每源新增名额', app.per_source_budget_value)]:
            grp = tk.Frame(budget, bg=t['surface'])
            grp.pack(side='left')
            app.label(grp, title, size=9, color=t['muted']).pack(side='left', padx=(0, 6))
            entry = ttk.Entry(grp, textvariable=variable, width=7)
            entry.pack(side='left', padx=(0, 10))
            entry.bind('<FocusOut>', lambda _: app.persist_source_choices())
        app.flow(budget)

        app.label(
            app.source_advanced,
            '手动添加：每行一个 GitHub raw / blob 文件地址，新来源默认停用。',
            size=9,
            color=t['muted'],
            wraplength=760,
            justify='left',
        ).pack(anchor='w')
        app.extra_public_sources_text = tk.Text(app.source_advanced, height=3, wrap='word', padx=10, pady=8)
        style_text(app.extra_public_sources_text, t, bg=t['input_bg'], fg=t['ink'])
        app.extra_public_sources_text.pack(fill='x', pady=8)
        app.button(app.source_advanced, '添加文件到节点池', app.add_manual_sources, task=True).pack(anchor='w')

        # Main Table + Selection Detail
        app.source_body = tk.Frame(app.main, bg=t['bg'])
        app.source_body.pack(fill='both', expand=True)
        app.source_body.grid_rowconfigure(0, weight=1)
        app.source_body.grid_columnconfigure(0, weight=1)

        table_outer, table = app.card(app.source_body, padx=0, pady=0)
        app.source_table = table_outer
        table_outer.grid(row=0, column=0, sticky='nsew')
        app.sources_tree = ttk.Treeview(
            table,
            columns=('enabled', 'name', 'status', 'nodes', 'eligible', 'verified', 'hosting'),
            displaycolumns=('enabled', 'name', 'hosting', 'status', 'verified'),
            show='headings',
            selectmode='browse',
            height=6,
        )
        configure_tree_tags(app.sources_tree, t)
        for key, title, width in [
            ('enabled', '启用', 60),
            ('name', '公开仓库', 220),
            ('status', '下载状态', 145),
            ('nodes', '解析', 55),
            ('eligible', '送检', 55),
            ('verified', '通过', 65),
        ]:
            app.sources_tree.heading(key, text=title)
            app.sources_tree.column(key, width=width, minwidth=50, stretch=key in {'name', 'status'})
        app.sources_tree.heading('hosting', text='托管类型')
        app.sources_tree.column('hosting', width=175, minwidth=100)
        scrollbar = ttk.Scrollbar(table, orient='vertical', command=app.sources_tree.yview)
        horizontal = ttk.Scrollbar(table, orient='horizontal', command=app.sources_tree.xview)
        app.sources_tree.configure(yscrollcommand=scrollbar.set, xscrollcommand=horizontal.set)
        table.grid_columnconfigure(0, weight=1)
        table.grid_rowconfigure(0, weight=1)
        app.sources_tree.grid(row=0, column=0, sticky='nsew')
        scrollbar.grid(row=0, column=1, sticky='ns')
        horizontal.grid(row=1, column=0, sticky='ew')
        app.sources_tree.bind('<ButtonRelease-1>', self._source_click)
        app.sources_tree.bind('<Double-1>', self._source_double_click)
        app.sources_tree.bind('<space>', lambda _: app.toggle_public_source())
        app.sources_tree.bind('<<TreeviewSelect>>', lambda _: app.describe_public_source())
        trace_while_mounted(app.sources_tree, app.source_query, lambda *_: app.fill_public_sources())

        app.public_source_description = tk.StringVar()
        detail_outer, app.source_detail = app.card(app.source_body, padx=16, pady=12)
        detail_outer.grid(row=1, column=0, sticky='nsew', pady=(10, 0))
        detail_actions = tk.Frame(app.source_detail, bg=t['surface'])
        detail_actions.pack(fill='x')
        app.label(detail_actions, '选择详情', bold=True).pack(side='left')
        app.button(detail_actions, '打开仓库', self._open_selected_repository, variant='ghost').pack(side='right')
        app.source_menu = tk.Menu(
            app.source_detail,
            tearoff=False,
            bg=t['surface'],
            fg=t['ink'],
            activebackground=t['table_select_bg'],
            activeforeground=t['table_select_fg'],
        )
        app.source_menu.add_command(label='启用 / 停用', command=app.toggle_public_source)
        app.source_menu.add_command(label='编辑订阅文件', command=lambda: self._source_maintenance('edit'))
        app.source_menu.add_command(label='删除自选来源', command=lambda: self._source_maintenance('remove'))
        app.button(detail_actions, '维护来源 ▾', self._show_source_menu, task=True).pack(side='right', padx=8)

        detail_body = tk.Frame(app.source_detail, bg=t['surface'])
        detail_body.pack(fill='x', pady=(8, 0))
        app.source_detail_text = tk.Text(detail_body, width=22, height=4, wrap='word', state='disabled', padx=8, pady=4)
        style_text(app.source_detail_text, t, bg=t['surface_alt'], fg=t['ink_secondary'])
        detail_scroll = ttk.Scrollbar(detail_body, orient='vertical', command=app.source_detail_text.yview)
        app.source_detail_text.configure(yscrollcommand=detail_scroll.set)
        app.source_detail_text.pack(side='left', fill='both', expand=True)
        detail_scroll.pack(side='right', fill='y')
        trace_while_mounted(app.source_detail_text, app.public_source_description, lambda *_: self._update_source_detail())

        app.label(
            app.main,
            f'内置 {len(GITHUB_POOLS)} 个公开来源。点击勾选框、双击来源行或按空格即可启停。',
            size=9,
            color=t['muted'],
            wraplength=760,
            justify='left',
        ).pack(anchor='w', pady=(10, 0))
        app.fill_public_sources()

    def _row_tone(self, state: dict) -> str:
        status = str(state.get('status', ''))
        if state.get('failure_reason') or '失败' in status:
            return 'err'
        if state.get('stale') or state.get('deferred') or '退避' in status or '待选择' in status:
            return 'warn'
        if status in ('成功', '缓存命中'):
            return 'ok'
        return 'muted'

    def open_source_search(self, repository=None, replace=False):
        app = self.app
        if app.busy:
            return
        if app.search_dialog and app.search_dialog.exists():
            app.search_dialog.window.lift()
            return
        from ..source_search_dialog import SourceSearchDialog
        app.search_dialog = SourceSearchDialog(app, repository, replace=replace)

    def fill_public_sources(self):
        app = self.app
        selected = app.sources_tree.selection()
        app.sources_tree.delete(*app.sources_tree.get_children())
        row_index = 0
        for index, (name, url) in enumerate(GITHUB_POOLS):
            state = app.cached_source_states.get(name, {})
            if app.source_hosting.get() not in ('全部', 'GitHub 文件'):
                continue
            if not source_matches(name, name in app.selected_public_sources, state, app.source_query.get(), app.source_filter.get()):
                continue
            stripe = 'even' if row_index % 2 else 'odd'
            tags = (stripe, self._row_tone(state))
            app.sources_tree.insert(
                '',
                'end',
                iid=str(index),
                tags=tags,
                values=(
                    '☑' if name in app.selected_public_sources else '☐',
                    name,
                    state.get('status', '尚未测试'),
                    state.get('nodes', '—'),
                    state.get('eligible', '—'),
                    state.get('verified') if state.get('verified') is not None else '未检测',
                    'GitHub 文件',
                ),
            )
            row_index += 1
        app.custom_source_states = {}
        health = dict(getattr(app, 'source_health', {}))
        for record in app.cached_source_states.values():
            if isinstance(record, dict) and record.get('key'):
                health[record['key']] = record
        for index, pool in enumerate(app.custom_pools):
            state, records = pool_health(pool, health)
            state['files'] = records
            app.custom_source_states[pool['name']] = state
            kinds = pool_hosting(pool['urls']) or ['待选择文件']
            if app.source_hosting.get() != '全部' and app.source_hosting.get() not in kinds:
                continue
            if not source_matches(pool['name'], pool['enabled'], state, app.source_query.get(), app.source_filter.get(), bool(pool['urls'])):
                continue
            stripe = 'even' if row_index % 2 else 'odd'
            tags = (stripe, self._row_tone(state))
            app.sources_tree.insert(
                '',
                'end',
                iid='pool-' + str(index),
                tags=tags,
                values=(
                    '☑' if pool['enabled'] else '☐',
                    pool['name'],
                    state.get('status', '尚未测试' if pool['urls'] else '待选择订阅文件'),
                    state.get('nodes', '—'),
                    state.get('eligible', '—'),
                    state.get('verified') if state.get('verified') is not None else '未检测',
                    ' / '.join(kinds),
                ),
            )
            row_index += 1
        selected = [item for item in selected if app.sources_tree.exists(item)]
        if selected:
            app.sources_tree.selection_set(selected)
        enabled = len(app.selected_public_sources) + sum(pool['enabled'] for pool in app.custom_pools)
        app.source_selection_hint.set(f'启用 {enabled} / {len(GITHUB_POOLS) + len(app.custom_pools)} · 显示 {len(app.sources_tree.get_children())}')
        if app.sources_tree.get_children():
            app.source_reset_button.pack_forget()
        else:
            app.source_reset_button.pack(anchor='w', pady=(8, 0))
        for title, (names, limit, per_source) in PRESETS.items():
            if (
                set(names) == app.selected_public_sources
                and str(limit) == app.source_budget_value.get()
                and str(per_source) == app.per_source_budget_value.get()
            ):
                app.source_preset.set(title)
                break
        else:
            app.source_preset.set('自定义')
        if selected:
            app.describe_public_source()
        else:
            app.public_source_description.set('选择来源查看最近成功时间、失败原因和各文件状态。内置来源可停用；自选来源可编辑或删除。')

    def reset_filters(self):
        app = self.app
        app.source_filter.set('全部')
        app.source_hosting.set('全部')
        if app.source_query.get():
            app.source_query.set('')
        else:
            app.fill_public_sources()

    def reveal_custom_source(self, name):
        app = self.app
        row = next((f'pool-{i}' for i, pool in enumerate(app.custom_pools)
                    if pool['name'].casefold() == name.casefold()), None)
        app.fill_public_sources()
        if row is None:
            return
        if not app.sources_tree.exists(row):
            self.reset_filters()
        if app.sources_tree.exists(row):
            app.sources_tree.selection_set(row)
            app.sources_tree.focus(row)
            app.sources_tree.see(row)
            app.describe_public_source()

    def describe_public_source(self):
        app = self.app
        selected = app.sources_tree.selection()
        if not selected:
            return
        name = app.sources_tree.item(selected[0], 'values')[1]
        state = app.custom_source_states.get(name, {}) if selected[0].startswith('pool-') else app.cached_source_states.get(name, {})
        text = 'https://github.com/' + name.split(' · ')[0] + ' · ' + source_note(name)
        text += f"\n解析 {state.get('nodes', '—')} · 送检 {state.get('eligible', '—')} · 通过 {state.get('verified', '未检测')}"
        if state.get('unique') is not None:
            text += f"\n去重 {state['unique']} · 独有 {state.get('exclusive', 0)} · 送检 {state.get('eligible', 0)}"
        if state.get('last_verified_at'):
            text += ' · 最近协议检测：' + display_time(state['last_verified_at'])
        if name in LARGE_POOLS:
            text += ' · 大型来源，检测时间较长'
        if state.get('route'):
            text += ' · ' + state['route']
        if selected[0].startswith('pool-'):
            pool = app.custom_pools[int(selected[0][5:])]
            text += f" · 自选节点池，已选择 {len(pool['urls'])} 个订阅文件"
            for number, (url, record) in enumerate(zip(pool['urls'], state.get('files', [])), 1):
                from ..public_links import link_kind
                text += '\n来源类型：' + link_kind(url)
                text += f"\n文件 {number}：{url}\n  {record.get('status', '尚未测试')} · 最近下载成功：{display_time(record.get('last_success'))}"
                if record.get('failure_reason'):
                    text += ' · 原因：' + str(record['failure_reason'])
                if record.get('next_retry'):
                    text += ' · 下次重试：' + display_time(record['next_retry'])
        text += '\n最近下载成功：' + display_time(state.get('last_success')) + f" · 连续失败 {state.get('failures', 0)} 次"
        if selected[0].startswith('pool-'):
            for number, record in enumerate(state.get('files', []), 1):
                text += f'\n文件 {number} 的贡献依据：' + source_evidence(record)
        else:
            text += '\n贡献依据：' + source_evidence(state)
        if state.get('next_retry'):
            text += ' · 下次重试：' + display_time(state['next_retry'])
        attempts = state.get('attempts')
        attempts = [item for item in attempts[:20] if isinstance(item, dict)] if isinstance(attempts, list) else []
        if attempts:
            text += '\n' + '；'.join(
                f"{a.get('channel', '未知通道')} / {a.get('route', '未知路径')}："
                + (f"HTTP {a['http_status']}" if type(a.get('http_status')) is int
                   else NETWORK_ERRORS.get(str(a.get('error_code', '')), str(a.get('result') or '未记录')))
                for a in attempts
            )
        app.public_source_description.set(text)

    def toggle_public_source(self):
        app = self.app
        if app.busy or not app.sources_tree.selection():
            return
        selected = app.sources_tree.selection()[0]
        if selected.startswith('pool-'):
            pool = app.custom_pools[int(selected[5:])]
            if not pool['enabled'] and not pool['urls']:
                app.state_text.set('请先选择订阅文件；添加后再回来手动启用。')
                app.open_source_search(pool)
                return
            pool['enabled'] = not pool['enabled']
        else:
            name, _ = GITHUB_POOLS[int(selected)]
            if name in app.selected_public_sources:
                app.selected_public_sources.remove(name)
            else:
                app.selected_public_sources.add(name)
        app.persist_source_choices()

    def choose_public_sources(self, names):
        app = self.app
        if app.busy:
            return
        app.selected_public_sources = set(names)
        app.persist_source_choices()

    def choose_source_preset(self, title):
        app = self.app
        if app.busy:
            return
        names, limit, per_source = PRESETS[title]
        app.source_budget_value.set(str(limit))
        app.per_source_budget_value.set(str(per_source))
        app.choose_public_sources(names)

    def public_source_settings(self):
        app = self.app
        settings = deepcopy(load_settings(app.paths))
        try:
            limit, per_source = int(app.source_budget_value.get()), int(app.per_source_budget_value.get())
            if not 1 <= limit <= 10000 or not 1 <= per_source <= 2000:
                raise ValueError()
        except ValueError:
            raise AppError('送检上限请输入 1–10000，每源名额请输入 1–2000。') from None
        settings['fetch'].update(max_candidates=limit, nodes_per_source=per_source)
        settings['fetch']['github_sources'] = [name for name, _ in GITHUB_POOLS if name in app.selected_public_sources]
        settings['fetch']['node_pools'] = validate_pools(app.custom_pools)
        settings['fetch']['public_sources'] = []
        return settings

    def persist_source_choices(self):
        app = self.app
        if app.busy or app.page != 'sources':
            return False
        try:
            with app_lock(app.paths):
                write_yaml(app.paths.config / 'settings.yaml', app.public_source_settings())
            app.fill_public_sources()
            app.state_text.set('来源选择已自动记住。获取节点只更新节点库，导出请到“订阅导出”。')
            return True
        except (AppError, OSError) as error:
            settings = load_settings(app.paths)
            chosen = settings['fetch']['github_sources']
            app.selected_public_sources = set(RECOMMENDED if chosen is None else chosen)
            app.custom_pools = user_pools(settings['fetch'])
            app.fill_public_sources()
            app.state_text.set(str(error) if isinstance(error, AppError) else '无法记住来源选择，请检查配置目录权限。')
            return False

    def disable_failing_sources(self):
        """Safely disable enabled sources that failed >=3 consecutive downloads."""
        app = self.app
        if app.busy:
            return 0
        health = read_mapping(app.paths.data / 'source-cache/health.json')
        with app_lock(app.paths):
            settings = load_settings(app.paths)
            chosen = settings['fetch']['github_sources']
            selected = set(RECOMMENDED if chosen is None else chosen)
            pools = user_pools(settings['fetch'])
            fail_builtin, fail_custom = repeatedly_failing_sources(GITHUB_POOLS, selected, pools, health)
            total = len(fail_builtin) + len(fail_custom)
            if not total:
                if hasattr(app, 'state_text'):
                    app.state_text.set('当前没有连续下载失败 ≥3 次的已启用来源。')
                return 0
            selected -= set(fail_builtin)
            fail_custom_folded = {n.casefold() for n in fail_custom}
            for pool in pools:
                if pool['name'].casefold() in fail_custom_folded:
                    pool['enabled'] = False
            settings['fetch']['github_sources'] = [name for name, _ in GITHUB_POOLS if name in selected]
            settings['fetch']['node_pools'] = validate_pools(pools)
            settings['fetch']['public_sources'] = []
            write_yaml(app.paths.config / 'settings.yaml', settings)
        app.selected_public_sources = selected
        app.custom_pools = pools
        if getattr(app, 'page', None) == 'sources' and hasattr(app, 'root'):
            app.show('sources')
        if hasattr(app, 'state_text'):
            app.state_text.set(f'已停用 {total} 个连续失败来源；节点库与既有导出保持不变。')
        return total

    def add_catalog_repository(self, repository, urls=()):
        app = self.app
        if repository['name'].casefold() in {name.casefold() for name, _ in GITHUB_POOLS}:
            message = '该节点池已在内置列表中，沿用内置订阅文件；启用状态保持不变。'
            app.state_text.set(message)
            return message
        added = []

        def change(options):
            pools, new = add_pool(options, repository, urls)
            added.append(new)
            return pools

        pools = update_catalog(app.paths, change)
        app.custom_pools = pools
        self.reveal_custom_source(repository['name'])
        message = (
            '已定位新来源，默认停用。选好订阅文件后，点击前方勾选框或双击该行即可启用。'
            if added[0]
            else '已定位该来源。新增文件后会停用，可点击勾选框或双击该行启用。'
        )
        app.state_text.set(message)
        return message

    def add_manual_sources(self):
        app = self.app
        if app.busy:
            return
        urls = list(dict.fromkeys(github_file_url(line) for line in app.extra_public_sources_text.get('1.0', 'end').splitlines() if line.strip()))
        if not urls:
            raise AppError('请先填写 GitHub 公开订阅文件地址。')

        def change(options):
            options = deepcopy(options)
            for url in urls:
                pools, _ = add_pool(options, {'name': repository_of(url)}, [url])
                options.update(node_pools=pools, public_sources=[])
            return user_pools(options)

        existing = {pool['name'].casefold() for pool in app.custom_pools}
        app.custom_pools = update_catalog(app.paths, change)
        app.extra_public_sources_text.delete('1.0', 'end')
        names = [repository_of(url) for url in urls]
        self.reveal_custom_source(next((name for name in names if name.casefold() not in existing), names[0]))
        app.state_text.set('已定位添加的来源。新来源默认停用，点击前方勾选框或双击该行即可启用。')

    def selected_custom_pool(self):
        app = self.app
        selected = app.sources_tree.selection()
        if not selected:
            raise AppError('请先在列表中选择一个自选来源。')
        if not selected[0].startswith('pool-'):
            raise AppError('内置来源请使用启用 / 停用；编辑和删除仅适用于自己添加的来源。')
        return deepcopy(app.custom_pools[int(selected[0][5:])])

    def remove_public_source(self):
        app = self.app
        if app.busy:
            return
        pool = app.selected_custom_pool()
        if not messagebox.askyesno('删除自选来源', f"从来源列表移除 {pool['name']}？\n已有节点和导出文件保留。以后可重新添加。", parent=app.root):
            return
        app.custom_pools = update_catalog(app.paths, lambda options: remove_pool(options, pool['name']))
        app.sources_tree.selection_remove(*app.sources_tree.selection())
        app.fill_public_sources()
        app.state_text.set('自选来源已删除；已有节点和导出文件保留。')

    def replace_catalog_files(self, pool, urls):
        app = self.app
        app.custom_pools = update_catalog(app.paths, lambda options: replace_pool(options, pool['name'], urls, expected=pool))
        app.fill_public_sources()
        message = '订阅文件已保存；文件有变化的来源已停用，请检查后手动启用。'
        app.state_text.set(message)
        return message

    def edit_public_source(self):
        app = self.app
        if app.busy:
            return
        t = app.theme
        pool = app.selected_custom_pool()
        window = tk.Toplevel(app.root)
        window.title('编辑自选订阅文件')
        window.geometry('760x460')
        window.minsize(620, 350)
        window.configure(bg=t['bg'])
        apply_window_chrome(window, t)
        window.transient(app.root)
        window.grab_set()
        body = tk.Frame(window, bg=t['bg'], padx=20, pady=18)
        body.pack(fill='both', expand=True)
        app.label(body, pool['name'], 13, bold=True).pack(anchor='w')
        app.label(
            body,
            '每行一个该仓库的文件地址，或维护者在仓库说明中公开分享的 HTTPS 订阅链接。\n文件改变后自动停用，需回到列表手动启用；清空后保留来源供以后选择文件。',
            size=9,
            color=t['muted'],
            wraplength=680,
            justify='left',
        ).pack(anchor='w', pady=10)
        editor = tk.Text(body, wrap='word', height=10, padx=10, pady=8)
        style_text(editor, t, bg=t['input_bg'], fg=t['ink'])
        editor.pack(fill='both', expand=True)
        editor.insert('1.0', '\n'.join(pool['urls']))
        error = tk.StringVar()
        tk.Label(body, textvariable=error, bg=t['bg'], fg=t['err_fg'], wraplength=680, justify='left', anchor='w').pack(anchor='w', pady=8)

        def close():
            window.grab_release()
            window.destroy()

        def save():
            try:
                app.replace_catalog_files(pool, [line.strip() for line in editor.get('1.0', 'end').splitlines() if line.strip()])
                close()
            except (AppError, OSError) as exc:
                error.set(str(exc) if isinstance(exc, AppError) else '无法保存，请检查配置目录权限。')

        def search():
            close()
            app.open_source_search(pool, replace=True)

        row = tk.Frame(body, bg=t['bg'])
        row.pack(fill='x')
        app.button(row, '保存文件列表', save, primary=True).pack(side='left')
        app.button(row, '重新搜索候选文件', search).pack(side='left', padx=8)
        app.button(row, '取消', close, variant='ghost').pack(side='right')
        window.protocol('WM_DELETE_WINDOW', close)

    def test_public_sources(self):
        app = self.app
        if app.busy or not app.persist_source_choices():
            return
        settings = app.public_source_settings()
        settings['fetch'].update(_cache_folder=str(app.paths.data / 'source-cache'), _force=True)

        def work(control):
            with app_lock(app.paths):
                return fetch_all(settings, lambda line: app.events.put(('log', line)), control, public_only=True)

        app.start_task('test-sources', work, refresh=False)

    def fetch_public_sources(self, full_check=False):
        app = self.app
        if app.busy or not app.persist_source_choices():
            return
        if full_check:
            app.run('acquire', full_check=True)
        else:
            app.prepare_export('acquire')

    def toggle_source_advanced(self):
        app = self.app
        if app.source_advanced.winfo_manager():
            app.source_advanced.pack_forget()
        else:
            app.source_advanced.pack(before=app.source_body, fill='x', pady=(0, 12))

    def _update_source_detail(self):
        app = self.app
        app.source_detail_text.configure(state='normal')
        app.source_detail_text.delete('1.0', 'end')
        app.source_detail_text.insert('1.0', app.public_source_description.get())
        app.source_detail_text.configure(state='disabled')

    def _source_click(self, event):
        app = self.app
        if self.skip_checkbox_release:
            self.skip_checkbox_release = False
            return
        if app.sources_tree.identify_region(event.x, event.y) != 'cell':
            return
        if app.sources_tree.identify_column(event.x) == '#1':
            row = app.sources_tree.identify_row(event.y)
            if row:
                app.sources_tree.selection_set(row)
                app.toggle_public_source()

    def _source_double_click(self, event):
        app = self.app
        tree = app.sources_tree
        row = tree.identify_row(event.y)
        if not row or tree.identify_region(event.x, event.y) != 'cell':
            return
        if tree.identify_column(event.x) == '#1':
            # The first release already handled the checkbox.
            self.skip_checkbox_release = True
        elif not app.busy:
            tree.selection_set(row)
            app.toggle_public_source()
        return 'break'

    def _open_selected_repository(self):
        app = self.app
        selected = app.sources_tree.selection()
        if not selected:
            app.state_text.set('请先选择一个来源。')
            return
        item = selected[0]
        name = app.custom_pools[int(item[5:])]['name'] if item.startswith('pool-') else GITHUB_POOLS[int(item)][0]
        webbrowser.open('https://github.com/' + name.split(' · ')[0])

    def _show_source_menu(self):
        app = self.app
        selected = app.sources_tree.selection()
        if not selected:
            app.state_text.set('请先选择一个来源。')
            return
        custom = selected[0].startswith('pool-')
        for index in (1, 2):
            app.source_menu.entryconfigure(index, state='normal' if custom else 'disabled')
        try:
            app.source_menu.tk_popup(app.root.winfo_pointerx(), app.root.winfo_pointery())
        finally:
            app.source_menu.grab_release()

    def _source_maintenance(self, action):
        app = self.app
        try:
            if action == 'edit':
                app.edit_public_source()
            else:
                app.remove_public_source()
        except (AppError, OSError) as error:
            messagebox.showerror(
                '操作未完成',
                str(error) if isinstance(error, AppError) else '无法更新来源，请检查目录权限。',
                parent=app.root,
            )

    def retry_failed_sources(self):
        app = self.app
        if app.busy:
            return
        settings = load_settings(app.paths)
        from ..source_catalog import enabled_urls
        from ..public_sources import selected_pools
        health = read_mapping(app.paths.data / 'source-cache/health.json')
        urls = [url for _, url in selected_pools(settings['fetch'])] + enabled_urls(settings['fetch'])
        keys = {source_key(url) for url in urls if needs_attention(health.get(source_key(url), {}))}
        if not keys:
            app.state_text.set('当前启用的来源没有下载失败记录。需选择文件或协议检测失败的问题，请查看来源详情。')
            return
        settings['fetch'].update(_cache_folder=str(app.paths.data / 'source-cache'), _force=True, _only_source_keys=sorted(keys))

        def work(control):
            with app_lock(app.paths):
                return fetch_all(settings, lambda line: app.events.put(('log', line)), control, public_only=True)

        app.start_task('test-sources', work)
