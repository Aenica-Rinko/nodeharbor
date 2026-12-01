"""Exports desktop page controller with clean 3-client cards and zero comboboxes."""
from __future__ import annotations

import threading
import tkinter as tk
from tkinter import messagebox, ttk
from tkinter.font import Font

from ..client_exports import CLIENTS, export_count, filename, freshness, instructions, prepared, report_section
from ..config import find_core, load_settings
from ..node_library import read_library
from ..pipeline import status
from ..source_plan import read_mapping
from ..storage import AppError, read_yaml
from ..subscription import create_server
from .common import display_time, open_path


class ExportsPage:
    def __init__(self, app):
        self.app = app

    def render(self):
        app = self.app
        t = app.theme
        app.export_action_buttons = []
        for title, command, primary in [
            ('获取节点', lambda: app.prepare_export('acquire'), False),
            ('生成 / 更新导出文件', lambda: app.prepare_export('export'), True),
        ]:
            button = app.button(app.header_actions, title, command, primary=primary, task=True)
            button.pack(side='left', padx=(0, 8))
            app.export_action_buttons.append(button)

        snapshot = status(app.paths)
        hero_outer, first = app.card(app.main, padx=20, pady=16, beam=True, border=t['border_strong'])
        hero_outer.pack(fill='x', pady=(0, 14))
        head = tk.Frame(first, bg=t['surface'])
        head.pack(fill='x', pady=(0, 8))
        app.label(head, '待导出的节点库', 13, bold=True).pack(side='left')

        state_label = (
            '有更新待导出' if snapshot['export_pending']
            else '客户端文件已生成' if snapshot['export_dir']
            else '尚未生成客户端文件'
        )
        state_tone = (
            'info' if snapshot['export_pending']
            else 'ok' if snapshot['export_dir']
            else 'neutral'
        )
        app.badge(head, f"节点库 {snapshot['library_count']} 个 · {state_label}", tone=state_tone).pack(side='right')

        if snapshot['known_failed']:
            app.label(
                first,
                f"节点库中有 {snapshot['known_failed']} 个节点后续检测失败；原库因任务未成功而保留，建议重新检测后再导出。",
                size=9,
                color=t['warn_fg'],
                wraplength=760,
                justify='left',
            ).pack(anchor='w', pady=(4, 0))
        if snapshot['library_stale']:
            app.label(
                first,
                '检测结果已超过 60 分钟或时间未知；重新生成文件不会更新检测时间。',
                size=9,
                color=t['warn_fg'],
                wraplength=760,
                justify='left',
            ).pack(anchor='w', pady=(4, 0))
        if snapshot['library_stale'] or snapshot['known_failed']:
            app.button(first, '完整重新检测节点库', lambda: app.run('verify-library'), task=True).pack(anchor='w', pady=(8, 0))
        current_client = None
        try:
            settings = load_settings(app.paths)
            current_client = settings['verification']['core_client']
            find_core(app.paths, settings)
            core_hint = '检测核心已就绪，执行前会自动校验身份。需要更换核心时请前往“设置”。'
        except AppError:
            core_hint = '获取或检测前请先配置核心；已有节点仍可执行结构校验导出。'
        app.label(first, core_hint, size=9, color=t['muted'], wraplength=760, justify='left').pack(anchor='w', pady=(6, 0))

        try:
            report = read_mapping(app.paths.current() / 'report.json')
        except AppError:
            report = {}

        meta = tk.Frame(app.main, bg=t['bg'])
        meta.pack(fill='x', pady=(0, 12))
        app.label(
            meta,
            '导出结果 · ' + ('上次生成 ' + display_time(report.get('exported_at')) if report else '尚未生成'),
            size=9,
            color=t['muted'],
            bold=True,
        ).pack(anchor='w')
        if report:
            app.label(
                meta,
                '最近真实检测：'
                + display_time(report.get('verified_at'))
                + (' · Mihomo 配置校验通过' if report.get('config_validated') else ' · 仅结构校验')
                + ' · '
                + freshness(report),
                size=9,
                color=t['muted'],
                wraplength=760,
                justify='left',
            ).pack(anchor='w', pady=(2, 0))

        app.client_export_links = {}
        app.client_copy_buttons = {}
        cards = tk.Frame(app.main, bg=t['bg'])
        cards.pack(fill='x', pady=(0, 12))
        client_cards = []
        uri_summary = report_section(report_section(report, 'v2rayn'), 'free')
        total = export_count(report_section(report, 'counts'), 'free')
        for client in sorted(CLIENTS, key=lambda client: client != current_client):
            v2 = client == 'v2rayN'
            directory = app.paths.client_exports(client)
            count = export_count(uri_summary, 'exported') if v2 else total
            available = bool(report) and (directory / ('free.txt' if v2 else 'free.yaml')).is_file()
            card_border = t['ok_border'] if available and count and not snapshot['export_stale'] else t['border']
            outer, card = app.card(cards, padx=16, pady=16,
                                   border=t['accent'] if client == current_client else card_border)
            client_cards.append(outer)

            top = tk.Frame(card, bg=t['surface'])
            top.pack(fill='x', pady=(0, 8))
            app.label(top, client, 13, bold=True).pack(side='left')
            app.badge(top, 'TXT 链接' if v2 else 'YAML 配置', tone='neutral').pack(side='right')
            if client == current_client:
                app.badge(card, '★ 当前客户端', tone='info').pack(anchor='w', pady=(0, 6))

            count_text = f'免费节点 {count} 个' if available else ('链接订阅 · TXT' if v2 else '客户端配置 · YAML')
            app.label(card, count_text, size=10, color=t['ink_secondary'], bold=available, wraplength=300, justify='left').pack(anchor='w')

            if available and v2 and not count:
                pill_text, pill_tone = '无可转换节点', 'warn'
            elif available and snapshot['export_stale']:
                pill_text, pill_tone = '检测结果已过期', 'warn'
            elif snapshot['export_pending']:
                pill_text, pill_tone = '有新结果待导出', 'info'
            elif available:
                pill_text, pill_tone = '✓ 文件已生成', 'ok'
            else:
                pill_text, pill_tone = '○ 尚未生成', 'neutral'
            app.badge(card, pill_text, tone=pill_tone).pack(anchor='w', pady=(8, 0))

            actions = tk.Frame(card, bg=t['surface'])
            actions.pack(fill='x', pady=(12, 10))
            link = app.button(actions, '打开文件夹', lambda client=client: app.open_exports(client))
            link.pack(side='left')
            app.client_export_links[client] = link
            copy_file = app.button(
                actions,
                '复制节点链接' if v2 else '复制路径',
                app.copy_export_links if v2 else lambda client=client: app.copy_export_file(client),
                primary=available and bool(count),
            )
            copy_file.pack(side='left')
            app.client_copy_buttons[client] = copy_file
            app.flow(actions)
            if not available or not count:
                copy_file.configure(state='disabled')

            suffix = '.txt' if v2 else '.yaml'
            additional = '链接订阅：free.base64.txt' if v2 else '仅节点：free-nodes.yaml'
            file_box = tk.Frame(card, bg=t['surface_alt'], padx=10, pady=8, highlightthickness=1, highlightbackground=t['divider'])
            file_box.pack(fill='x', pady=(0, 8))
            app.label(file_box, f'免费订阅：free{suffix}\n{additional}', size=9, color=t['ink_secondary'], wraplength=280, justify='left').pack(anchor='w')
            if client == 'Mihomo':
                standalone = read_yaml(directory / 'free.yaml', {}) if available else {}
                port = standalone.get('mixed-port') if isinstance(standalone, dict) else None
                proxy_hint = f'本机代理：127.0.0.1:{port}' if type(port) is int and 1 <= port <= 65535 else '本机代理端口：生成文件后显示'
                app.label(file_box, proxy_hint, size=9, color=t['accent_text']).pack(anchor='w', pady=(4, 0))

            help_body = tk.Frame(card, bg=t['surface_alt'], padx=10, pady=8, highlightthickness=1, highlightbackground=t['divider'])
            app.label(help_body, instructions(client)[0], size=9, color=t['muted'], wraplength=280, justify='left').pack(anchor='w')

            def toggle_help(body=help_body):
                if body.winfo_manager():
                    body.pack_forget()
                else:
                    body.pack(fill='x', pady=(6, 0))

            app.button(card, '如何导入 ▾', toggle_help, variant='ghost').pack(anchor='w', pady=(2, 0))
            if v2:
                skipped = export_count(uri_summary, 'skipped')
                if skipped:
                    reasons = '；'.join(f'{reason}（{number}）' for reason, number in report_section(uri_summary, 'reasons').items()
                                       if isinstance(reason, str) and type(number) is int and number > 0)
                    app.label(
                        card,
                        f"跳过 {skipped} 个无法转换的节点。{reasons} 完整节点仍在 YAML 中。",
                        size=9,
                        color=t['warn_fg'],
                        wraplength=300,
                        justify='left',
                    ).pack(anchor='w', pady=(6, 0))
            elif report.get('export_warning'):
                app.label(
                    card,
                    'YAML 仅完成结构校验，未执行 Mihomo 语法检查。',
                    size=9,
                    color=t['muted'],
                    wraplength=300,
                    justify='left',
                ).pack(anchor='w', pady=(6, 0))

        minimum = max(250, Font(family='Microsoft YaHei UI', size=13, weight='bold').measure('Clash-Verge-Rev') + 96)
        app.card_grid(cards, client_cards, minimum=minimum)
        app.label(
            app.main,
            '打开对应客户端的文件夹即可导入。文件可离线使用；如需本地订阅 URL，请前往“设置”页开启。',
            size=9,
            color=t['muted'],
            wraplength=760,
            justify='left',
        ).pack(anchor='w', pady=(4, 0))

    def copy_export_file(self, client):
        app = self.app
        name = 'free.txt' if client == 'v2rayN' else 'free.yaml'
        path = app.paths.client_exports(client) / name
        if not path.is_file():
            raise AppError('此客户端文件尚未生成，请先生成导出。')
        app.copy(str(path))
        app.button_feedback(getattr(app, 'client_copy_buttons', {}).get(client), '✓ 已复制')
        app.state_text.set('文件路径已复制。')

    def copy_export_links(self):
        app = self.app
        file, _, count = prepared(app.paths, 'v2rayN')
        text = file.read_text(encoding='utf-8')
        if not text.strip():
            raise AppError('链接文件为空，请重新生成导出。')
        app.copy(text)
        app.button_feedback(getattr(app, 'client_copy_buttons', {}).get('v2rayN'), '✓ 已复制')
        app.state_text.set(f'已复制 {count} 个节点链接；在 v2rayN 节点列表按 Ctrl+V。粘贴会追加，旧节点不会自动删除。')

    def prepare_export(self, action):
        app = self.app
        if app.busy:
            return
        try:
            if action != 'export':
                find_core(app.paths, load_settings(app.paths))
            if action == 'export':
                nodes, _ = read_library(app.paths)
                if not nodes:
                    raise AppError('还没有免费节点，请先点击“获取节点”。')
        except AppError as exc:
            messagebox.showinfo('准备导出', str(exc), parent=app.root)
            if '核心' in str(exc) or 'Mihomo' in str(exc):
                app.show('settings')
            return
        app.run(action)

    def copy_subscription(self, client=None):
        app = self.app
        if app.busy:
            return
        try:
            client = client or app.export_client
            prepared(app.paths, client)
            if not app.server:
                port = load_settings(app.paths)['subscription']['port']
                server = create_server(app.paths, port)
                try:
                    threading.Thread(target=server.serve_forever, daemon=True).start()
                except RuntimeError:
                    server.server_close()
                    raise AppError('无法启动本地订阅线程，请重试。') from None
                app.server = server
            url = f'http://127.0.0.1:{app.server.server_port}/' + filename(client, subscription=True)
            app.copy(url)
            app.state_text.set('服务已启动，地址已复制。' + instructions(client)[1])
            if hasattr(app, 'service_note'):
                app.service_note.set('本地服务运行中，关闭应用后地址不可访问。')
        except (AppError, OSError) as exc:
            messagebox.showerror(
                '无法复制订阅',
                str(exc) if isinstance(exc, AppError) else '端口被占用，请在设置中修改本地订阅端口。',
                parent=app.root,
            )

    def open_exports(self, client=None):
        app = self.app
        try:
            app.paths.current()
            folder = app.paths.client_exports(client or app.export_client)
            if not folder.is_dir():
                raise AppError('请先生成导出，以创建客户端文件夹。')
            open_path(folder)
        except AppError as exc:
            messagebox.showinfo('暂无导出', str(exc), parent=app.root)

    def stop_service(self):
        app = self.app
        if app.server:
            app.server.shutdown()
            app.server.server_close()
            app.server = None
            app.state_text.set('本地订阅服务已停止')
        if hasattr(app, 'service_note'):
            app.service_note.set('本地服务未启动。')

    def show_subscription_tools(self):
        app = self.app
        t = app.theme
        outer, panel = app.card(app.main, padx=22, pady=18)
        outer.pack(fill='x', pady=(12, 0))
        head = tk.Frame(panel, bg=t['surface'])
        head.pack(fill='x', pady=(0, 8))
        app.label(head, '本地订阅地址（可选）', 13, bold=True).pack(side='left')
        app.badge(head, '● 运行中' if app.server else '○ 未启动', tone='ok' if app.server else 'neutral').pack(side='right')
        app.label(
            panel,
            '先在“订阅导出”生成文件，再使用本地地址。地址仅监听本机回环，更新订阅时需保持 NodeHarbor 运行。',
            size=9,
            color=t['muted'],
            wraplength=700,
            justify='left',
        ).pack(anchor='w', pady=(0, 10))
        row = tk.Frame(panel, bg=t['surface'])
        row.pack(fill='x')
        app.subscription_client_value = tk.StringVar(value=app.export_client)
        ttk.Combobox(row, textvariable=app.subscription_client_value, values=CLIENTS, state='readonly', width=18).pack(side='left')
        app.button(row, '启动服务并复制地址', lambda: app.copy_subscription(app.subscription_client_value.get()), task=True).pack(side='left', padx=8)
        app.button(row, '停止本地服务', app.stop_service, variant='ghost').pack(side='left')
        app.flow(row)
        app.service_note = tk.StringVar(value='本地服务运行中。' if app.server else '本地服务未启动。')
        tk.Label(panel, textvariable=app.service_note, bg=t['surface'], fg=t['muted'], font=('Microsoft YaHei UI', 9)).pack(anchor='w', pady=(8, 0))
