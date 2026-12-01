"""Nodes desktop page controller with click-to-sort headings and rich status tags."""
from __future__ import annotations

from datetime import datetime, timezone
import tkinter as tk
from tkinter import ttk

from ..client_exports import freshness
from ..node_history import read_history, recent_results, stability_order, stability_text
from ..node_library import read_library
from ..nodes import identity
from ..public_links import HOSTING_TYPES, UNKNOWN_HOSTING, node_hosting
from ..source_plan import nonnegative
from ..storage import AppError
from .common import display_time, trace_while_mounted
from .presentation import node_evidence, quality_label
from .theme import configure_tree_tags, style_text

SORT_HEADINGS = {
    'name': ('节点名称', '名称'),
    'delay': ('延迟 ms', '延迟优先'),
    'quality': ('检测结果', '稳定性优先'),
    'hosting': ('订阅托管类型', '托管类型'),
}


class NodesPage:
    def __init__(self, app):
        self.app = app

    def render(self):
        app = self.app
        t = app.theme
        app.button(app.header_actions, '刷新列表', app.fill_nodes).pack(side='left', padx=(0, 8))
        app.button(app.header_actions, '重新检测', lambda: app.run('verify-library'), primary=True, task=True).pack(side='left')

        # Status & Filter Toolbar Card
        toolbar_outer, toolbar = app.card(app.main, padx=16, pady=12)
        toolbar_outer.pack(fill='x', pady=(0, 12))

        app.node_hint = tk.StringVar()
        tk.Label(
            toolbar,
            textvariable=app.node_hint,
            bg=t['surface'],
            fg=t['accent_text'],
            anchor='w',
            justify='left',
            wraplength=760,
            font=('Microsoft YaHei UI', 9, 'bold'),
        ).pack(fill='x', pady=(0, 10))

        tools = tk.Frame(toolbar, bg=t['surface'])
        tools.pack(fill='x', pady=(0, 10))
        app.search = tk.StringVar()
        app.label(tools, '搜索节点', size=9, color=t['muted']).pack(side='left', padx=(0, 8))
        entry = ttk.Entry(tools, textvariable=app.search)
        app.button(tools, '更多筛选', app.toggle_node_filters).pack(side='right')
        app.sort_nodes = tk.StringVar(value='稳定性优先')
        order = ttk.Combobox(
            tools,
            textvariable=app.sort_nodes,
            values=('稳定性优先', '延迟优先', '名称', '来源', '托管类型'),
            state='readonly',
            width=10,
        )
        order.pack(side='right', padx=(0, 8))
        order.bind('<<ComboboxSelected>>', lambda event: app.fill_nodes(reload=False))
        entry.pack(side='left', fill='x', expand=True, padx=(0, 10))

        filters = tk.Frame(toolbar, bg=t['surface'])
        filters.pack(fill='x')
        app.node_extra_filters = tk.Frame(app.main, bg=t['bg'])
        app.node_filters = {}
        app.node_filter_boxes = {}
        for key, title, values, width in [
            ('hosting', '订阅托管', ('全部', *HOSTING_TYPES, UNKNOWN_HOSTING), 24),
            ('protocol', '协议', ('全部',), 10),
            ('quality', '结果', ('全部', '多次通过', '部分轮次通过', '沿用历史结果', '最近检测失败', '旧检测结果'), 14),
            ('source', '来源', ('全部',), 22),
        ]:
            parent = app.node_extra_filters if key in ('source', 'protocol') else filters
            group = tk.Frame(parent, bg=parent.cget('bg'))
            group.pack(side='left')
            app.label(group, title, size=9, color=t['muted']).pack(side='left', padx=(0, 6))
            variable = tk.StringVar(value='全部')
            app.node_filters[key] = variable
            box = ttk.Combobox(group, textvariable=variable, values=values, width=width, state='readonly')
            app.node_filter_boxes[key] = box
            box.pack(side='left', padx=(0, 10))
            box.bind('<<ComboboxSelected>>', lambda _: app.fill_nodes(reload=False))
        app.flow(filters)
        app.flow(app.node_extra_filters)
        app.node_extra_filters.pack_forget()

        # Table Card
        table_outer, frame = app.card(app.main, padx=0, pady=0)
        table_outer.pack(fill='both', expand=True)
        app.node_table_frame = table_outer
        columns = ('name', 'protocol', 'server', 'delay', 'quality', 'source', 'stability', 'last_passed', 'failures', 'hosting')
        app.tree = ttk.Treeview(
            frame,
            columns=columns,
            displaycolumns=('name', 'protocol', 'quality', 'delay', 'hosting'),
            show='headings',
            selectmode='browse',
            height=6,
        )
        configure_tree_tags(app.tree, t)

        app.tree.heading('hosting', command=lambda: self._sort_by('托管类型'))
        app.tree.column('hosting', width=210, minwidth=100)
        for key, label_text, width in [
            ('name', '节点名称', 180),
            ('protocol', '协议', 65),
            ('server', '服务器', 130),
            ('delay', '延迟 ms', 75),
            ('quality', '检测结果', 100),
            ('source', '来源', 180),
        ]:
            cmd = (lambda mode=SORT_HEADINGS[key][1]: self._sort_by(mode)) if key in SORT_HEADINGS else None
            if cmd:
                app.tree.heading(key, text=label_text, command=cmd)
            else:
                app.tree.heading(key, text=label_text)
            app.tree.column(key, width=width, minwidth=60, stretch=key in {'name', 'server'})
        for key, label_text, width in [('stability', '最近 20 轮稳定性', 220), ('last_passed', '最后通过时间', 160), ('failures', '连续失败', 80)]:
            app.tree.heading(key, text=label_text)
            app.tree.column(key, width=width, minwidth=60)

        scroll = ttk.Scrollbar(frame, orient='vertical', command=app.tree.yview)
        app.tree.configure(yscrollcommand=scroll.set)
        horizontal = ttk.Scrollbar(frame, orient='horizontal', command=app.tree.xview)
        app.tree.configure(xscrollcommand=horizontal.set)
        frame.grid_columnconfigure(0, weight=1)
        frame.grid_rowconfigure(0, weight=1)
        app.tree.grid(row=0, column=0, sticky='nsew')
        scroll.grid(row=0, column=1, sticky='ns')
        horizontal.grid(row=1, column=0, sticky='ew')

        meta_bar = tk.Frame(app.main, bg=t['bg'])
        meta_bar.pack(fill='x', pady=(8, 8))
        app.node_count = tk.StringVar()
        tk.Label(meta_bar, textvariable=app.node_count, bg=t['bg'], fg=t['muted'], font=('Microsoft YaHei UI', 9)).pack(side='left')
        app.label(meta_bar, '点击表头可快速排序 · 认证凭据已脱敏', size=9, color=t['muted']).pack(side='right')
        app.node_reset_row = tk.Frame(app.main, bg=t['bg'])
        app.node_reset_button = app.button(app.node_reset_row, '重置筛选', self.reset_filters)
        app.node_reset_button.pack(side='left', pady=(0, 8))

        detail_outer, detail = app.card(app.main, padx=16, pady=12)
        detail_outer.pack(fill='x')
        detail_head = tk.Frame(detail, bg=t['surface'])
        detail_head.pack(fill='x', pady=(0, 6))
        app.label(detail_head, '节点详情与检测依据', bold=True).pack(side='left')
        app.copy_server_button = app.button(detail_head, '复制服务器', self._copy_selected_server, variant='ghost')
        app.copy_server_button.pack(side='right')
        detail_wrap = tk.Frame(detail, bg=t['surface'])
        detail_wrap.pack(fill='x')
        app.node_detail = tk.Text(detail_wrap, height=5, wrap='word', state='disabled', padx=8, pady=4)
        style_text(app.node_detail, t, bg=t['surface_alt'], fg=t['ink_secondary'])
        scrollbar = ttk.Scrollbar(detail_wrap, orient='vertical', command=app.node_detail.yview)
        app.node_detail.configure(yscrollcommand=scrollbar.set)
        app.node_detail.pack(side='left', fill='both', expand=True)
        scrollbar.pack(side='right', fill='y')

        app.tree.bind('<<TreeviewSelect>>', lambda _: app.describe_node())
        trace_while_mounted(entry, app.search, lambda *_: app.fill_nodes(reload=False))
        app.fill_nodes()

    def _sort_by(self, mode: str):
        self.app.sort_nodes.set(mode)
        self.app.fill_nodes(reload=False)

    def reset_filters(self):
        app = self.app
        for variable in app.node_filters.values():
            variable.set('全部')
        if app.search.get():
            app.search.set('')
        else:
            app.fill_nodes(reload=False)

    def _copy_selected_server(self):
        app = self.app
        selection = app.tree.selection()
        if not selection:
            app.state_text.set('请先在列表中选择一个节点。')
            return
        node = app.node_rows.get(selection[0])
        if node:
            app.copy(f"{node['server']}:{node['port']}")
            app.button_feedback(app.copy_server_button, '✓ 已复制')
            app.state_text.set('节点服务器地址已复制（不含认证凭据）。')

    def toggle_node_filters(self):
        app = self.app
        if app.node_extra_filters.winfo_manager():
            app.node_extra_filters.pack_forget()
        else:
            app.node_extra_filters.pack(before=app.node_table_frame, fill='x', pady=(0, 12))

    def describe_node(self):
        app = self.app
        selection = app.tree.selection()
        if selection:
            row = app.tree.item(selection[0], 'values')
            text = (
                f'{row[0]} · {row[1]} · {row[4]}\n'
                f'服务器：{row[2]} · 最后通过：{row[7]} · 连续失败：{row[8]}\n'
                f'跨轮记录：{row[6]}\n公开出处：{row[5]}\n订阅托管：{row[9]}（不代表节点出口）'
            )
            node = app.node_rows.get(selection[0])
            if node:
                key = identity(node)
                checks = app.cached_node_report.get('verification', {})
                quality = checks.get('quality', {}) if isinstance(checks, dict) else {}
                quality = quality if isinstance(quality, dict) else {}
                stored = app.cached_node_report.get('stability', {})
                history = dict(stored) if isinstance(stored, dict) else {}
                history.update(getattr(app, 'cached_node_history', {}))
                text += '\n\n检测依据：\n' + node_evidence(quality.get(key), history.get(key))
        else:
            text = '选择节点查看服务器、公开出处和跨轮检测记录。认证信息不会显示。'
        app.node_detail.configure(state='normal')
        app.node_detail.delete('1.0', 'end')
        app.node_detail.insert('1.0', text)
        app.node_detail.configure(state='disabled')

    def _quality_tone(self, label_text: str) -> str:
        if label_text == '多次通过':
            return 'ok'
        if label_text == '部分轮次通过':
            return 'info'
        if label_text == '最近检测失败':
            return 'err'
        if label_text == '沿用历史结果':
            return 'warn'
        return 'muted'

    def fill_nodes(self, reload=True):
        app = self.app
        selected = app.tree.selection()
        selected_node = getattr(app, 'node_rows', {}).get(selected[0]) if selected else None
        selected_id = identity(selected_node) if selected_node else None
        if reload or not hasattr(app, 'cached_nodes'):
            try:
                app.cached_nodes, app.cached_node_report = read_library(app.paths)
                app.cached_node_history = read_history(app.paths)
                app.node_hint.set(
                    '最近检测：'
                    + display_time(app.cached_node_report.get('verified_at'))
                    + ' · '
                    + freshness(app.cached_node_report)
                    + '。延迟不是速度，地区标签未经验证。'
                )
            except (AppError, OSError):
                app.cached_nodes, app.cached_node_report, app.cached_node_history = [], {}, {}
                app.node_hint.set('尚无免费节点，请先从已启用的公开源获取节点。')
        if not app.cached_nodes:
            app.node_hint.set('节点库为空。请在“公开源”启用来源并获取节点。')
        nodes, report = app.cached_nodes, app.cached_node_report
        hosting = node_hosting(report)
        verification = report.get('verification', {})
        verification = verification if isinstance(verification, dict) else {}
        delays, results, origins = verification.get('delays_ms', {}), verification.get('quality', {}), report.get('node_sources', {})
        delays = delays if isinstance(delays, dict) else {}
        results = {k: v for k, v in results.items() if isinstance(v, dict)} if isinstance(results, dict) else {}
        origins = {k: [s for s in v if isinstance(s, str)] for k, v in origins.items() if isinstance(v, list)} if isinstance(origins, dict) else {}
        key = lambda n: (nonnegative(delays.get(identity(n)), float('inf')), n['name'])
        stability = report.get('stability', {})
        stability = {k: v for k, v in stability.items() if isinstance(v, dict)} if isinstance(stability, dict) else {}
        stability.update(getattr(app, 'cached_node_history', {}))
        for node_id, item in stability.items():
            if recent_results(item)[-1:] == [False]:
                results[node_id] = {'quality': 'failed'}
        if app.sort_nodes.get() == '稳定性优先':
            key = lambda n: (stability_order(stability.get(identity(n), {})), nonnegative(delays.get(identity(n)), float('inf')), n['name'])
        if app.sort_nodes.get() == '名称':
            key = lambda n: n['name'].casefold()
        elif app.sort_nodes.get() == '来源':
            key = lambda n: ' / '.join(origins.get(identity(n), []))
        elif app.sort_nodes.get() == '托管类型':
            key = lambda n: ' / '.join(hosting.get(identity(n)) or [UNKNOWN_HOSTING])
        for column, (label, mode) in SORT_HEADINGS.items():
            app.tree.heading(column, text=label + (' ↓' if app.sort_nodes.get() == mode else ''))
        if reload:
            for name, values in [
                ('protocol', sorted({n['type'] for n in nodes})),
                (
                    'source',
                    sorted(
                        {s for names in origins.values() for s in names}
                        | ({'历史来源未记录'} if any(not origins.get(identity(n)) for n in nodes) else set())
                    ),
                ),
            ]:
                app.node_filter_boxes[name].configure(values=['全部'] + values)
                if app.node_filters[name].get() not in ['全部'] + values:
                    app.node_filters[name].set('全部')
        nodes = sorted(nodes, key=key)
        query = app.search.get().strip().casefold()
        app.node_rows = {
            str(i): p
            for i, p in enumerate(nodes)
            if query in ' '.join(str(p.get(k, '')) for k in ['name', 'type', 'server', 'port']).casefold()
            and app.node_filters['protocol'].get() in ('全部', p['type'])
            and app.node_filters['quality'].get() in ('全部', quality_label(results.get(identity(p), {})))
            and (app.node_filters['hosting'].get() == '全部' or app.node_filters['hosting'].get() in (hosting.get(identity(p)) or [UNKNOWN_HOSTING]))
            and (app.node_filters['source'].get() == '全部' or app.node_filters['source'].get() in (origins.get(identity(p)) or ['历史来源未记录']))
        }
        app.tree.delete(*app.tree.get_children())
        for row_idx, (index, p) in enumerate(app.node_rows.items()):
            item = stability.get(identity(p), {})
            stamp = nonnegative(item.get('last_passed'))
            last_passed = display_time(datetime.fromtimestamp(stamp, timezone.utc).isoformat()) if 0 < stamp < 253402300800 else '尚无记录'
            q_label = quality_label(results.get(identity(p), {}))
            stripe = 'even' if row_idx % 2 else 'odd'
            app.tree.insert(
                '',
                'end',
                iid=index,
                tags=(stripe, self._quality_tone(q_label)),
                values=(
                    p['name'],
                    p['type'],
                    p['server'],
                    delays.get(identity(p), '—'),
                    q_label,
                    ' / '.join(origins.get(identity(p), [])) or '历史来源未记录',
                    stability_text(item),
                    last_passed,
                    item.get('failures', '—'),
                    ' / '.join(hosting.get(identity(p)) or [UNKNOWN_HOSTING]),
                ),
            )
        app.node_count.set(f'显示 {len(app.node_rows)} / {len(nodes)} 个节点')
        if nodes and not app.node_rows:
            app.node_reset_row.pack(after=app.node_table_frame, fill='x', pady=(8, 0))
        else:
            app.node_reset_row.pack_forget()
        for index, node in app.node_rows.items():
            if identity(node) == selected_id:
                app.tree.selection_set(index)
                break
        app.describe_node()
