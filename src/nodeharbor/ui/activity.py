"""Activity desktop page controller: task lifecycle, progress panel, and console log."""
from __future__ import annotations

import queue
import tkinter as tk
from tkinter import messagebox, ttk

from ..diagnostic_report import error_category, export_report
from ..pipeline import execute
from ..progress import STAGES, TASKS, TaskProgress
from ..source_plan import summary_text
from ..storage import AppError
from .common import open_path
from .theme import style_text


class ActivityView:
    def __init__(self, app):
        self.app = app

    def render(self):
        app = self.app
        t = app.theme
        app.button(app.header_actions, '打开日志文件夹', lambda: open_path(app.paths.logs)).pack(side='left', padx=(0, 8))
        app.button(app.header_actions, '导出诊断报告', app.export_diagnostics, primary=True, task=True).pack(side='left')
        app.label(
            app.main,
            '诊断报告仅包含状态、统计和匿名来源编号，保存在本机，不会自动上传。',
            size=9,
            color=t['muted'],
            wraplength=740,
            justify='left',
        ).pack(anchor='w', pady=(0, 12))

        log_outer, frame = app.card(app.main, padx=0, pady=0)
        log_outer.pack(fill='both', expand=True)
        head = tk.Frame(frame, bg=t['table_head'], padx=14, pady=8)
        head.pack(fill='x')
        app.label(head, '运行日志（最近 60 KB）', size=9, color=t['muted'], bold=True).pack(side='left')
        app.badge(head, '本机 app.log', tone='neutral').pack(side='right')

        body = tk.Frame(frame, bg=t['input_bg'])
        body.pack(fill='both', expand=True)
        app.log_widget = tk.Text(body, height=11, padx=16, pady=14, font=('Consolas', 10), wrap='word', state='normal')
        style_text(app.log_widget, t, bg=t['input_bg'], fg=t['ink_secondary'])
        app.log_widget.configure(highlightthickness=0)
        scrollbar = ttk.Scrollbar(body, orient='vertical', command=app.log_widget.yview)
        app.log_widget.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side='right', fill='y')
        app.log_widget.pack(fill='both', expand=True)

        path = app.paths.logs / 'app.log'
        if path.exists():
            with path.open('rb') as stream:
                stream.seek(0, 2)
                stream.seek(max(0, stream.tell() - 60000))
                content = stream.read().decode('utf-8', errors='replace')[-30000:]
        else:
            content = '尚无运行日志。\n'
        app.log_widget.insert('end', content)
        app.log_widget.see('end')
        app.log_widget.config(state='disabled')

    def export_diagnostics(self):
        app = self.app
        if app.busy:
            return
        previous_task = getattr(app, 'last_operational_task', None) or app.task_progress

        def work(control):
            control.emit('diagnostic', 0, 1, '正在生成脱敏诊断报告')
            control.check()
            target = export_report(app.paths, previous_task)
            control.emit('diagnostic', 1, 1, '诊断报告已保存在本机，未上传')
            app.events.put(('diagnostic-saved', target))
            return '脱敏诊断报告已生成，可在日志文件夹的 diagnostics 中查看。'

        app.start_task('diagnostics', work, refresh=False)

    def run(self, action, full_check=False):
        app = self.app
        app.start_task(
            action,
            lambda control: execute(
                app.paths,
                action,
                callback=lambda line: app.events.put(('log', line)),
                control=control,
                full_check=full_check,
            ),
        )

    def set_task_actions(self, disabled):
        app = self.app
        app.actions = [widget for widget in app.actions if widget.winfo_exists()]
        for widget in app.actions:
            widget.configure(state='disabled' if disabled else 'readonly' if isinstance(widget, ttk.Combobox) else 'normal')

    def start_task(self, action, operation, refresh=True):
        app = self.app
        if app.busy:
            return
        app.set_task_notice(None)
        app.busy = True
        app.task_progress = TaskProgress(action)
        if action != 'diagnostics':
            app.last_operational_task = app.task_progress
        app.refresh_after_task = refresh
        app.control = None
        app.cancel_button.config(state='normal')
        app.set_task_actions(True)
        app.state_text.set(TASKS.get(action, action) + '：准备中')
        if hasattr(app, 'status_dot'):
            app.status_dot.configure(fg=app.theme['info_fg'])
        if refresh:
            app.show(app.page)
        else:
            if app.progress_panel and app.progress_panel.winfo_exists():
                app.progress_panel.destroy()
            if app.page == 'logs':
                app.show_task_progress()
        app.render_task_progress()
        try:
            app.control = app.runner.start(operation)
        except (AppError, RuntimeError):
            app.busy = False
            app.task_progress.finish('failed', '后台任务未能启动，请重试。')
            app.set_task_notice(('err', '后台任务未能启动。', (('查看任务详情', lambda: app.show('logs')),)))
            app.cancel_button.config(state='disabled')
            app.set_task_actions(False)
            app.render_task_progress()
            raise AppError('后台任务未能启动，请重试。') from None

    def show_task_progress(self):
        app = self.app
        t = app.theme
        existing = app.main.winfo_children()
        outer, inner = app.card(app.main, padx=18, pady=14, beam=True, border=t['border_strong'])
        app.progress_panel = outer
        options = {'fill': 'x', 'pady': (0, 14)}
        if app.task_notice_frame is not None:
            options['after'] = app.task_notice_frame
        elif len(existing) > 2:
            options['before'] = existing[2]
        app.progress_panel.pack(**options)

        row = tk.Frame(inner, bg=t['surface'])
        row.pack(fill='x')
        app.progress_title = tk.StringVar()
        tk.Label(row, textvariable=app.progress_title, bg=t['surface'], fg=t['ink'], font=('Microsoft YaHei UI', 12, 'bold')).pack(side='left')
        app.progress_elapsed = tk.StringVar()
        tk.Label(row, textvariable=app.progress_elapsed, bg=t['surface_alt'], fg=t['muted'], padx=8, pady=2, font=('Microsoft YaHei UI', 9)).pack(side='right')

        actions = tk.Frame(inner, bg=t['surface'])
        actions.pack(fill='x', pady=(8, 4))
        app.progress_cancel_button = app.button(actions, '取消当前任务', app.cancel_task, variant='danger')
        app.progress_cancel_button.pack(side='right', padx=(8, 0))
        app.progress_details = tk.Frame(inner, bg=t['surface'])
        app.progress_details_open = app.page == 'logs'
        app.progress_toggle = app.button(actions, '收起详情' if app.progress_details_open else '展开详情', app.toggle_progress_details, variant='ghost')
        app.progress_toggle.pack(side='right')

        app.progress_steps = tk.StringVar()
        tk.Label(
            app.progress_details,
            textvariable=app.progress_steps,
            bg=t['surface_alt'],
            fg=t['ink_secondary'],
            anchor='w',
            wraplength=660,
            justify='left',
            padx=10,
            pady=6,
            font=('Microsoft YaHei UI', 9),
        ).pack(fill='x', pady=(8, 6))

        app.progress_bar = ttk.Progressbar(inner, style='NodeHarbor.Horizontal.TProgressbar', mode='indeterminate', length=500)
        app.progress_bar_running = False
        app.progress_bar.pack(fill='x', pady=(4, 8))
        app.progress_detail = tk.StringVar()
        tk.Label(inner, textvariable=app.progress_detail, bg=t['surface'], fg=t['accent_text'], anchor='w', wraplength=660, justify='left', font=('Microsoft YaHei UI', 10, 'bold')).pack(fill='x')

        app.progress_counts = tk.StringVar()
        tk.Label(app.progress_details, textvariable=app.progress_counts, bg=t['surface'], fg=t['muted'], anchor='w', wraplength=660, justify='left', font=('Microsoft YaHei UI', 9)).pack(fill='x', pady=(6, 0))
        app.progress_sources = tk.StringVar()
        tk.Label(app.progress_details, textvariable=app.progress_sources, bg=t['surface'], fg=t['muted'], anchor='w', justify='left', wraplength=660, font=('Microsoft YaHei UI', 9)).pack(fill='x', pady=(6, 0))
        app.progress_guidance = tk.StringVar()
        tk.Label(app.progress_details, textvariable=app.progress_guidance, bg=t['surface'], fg=t['ink_secondary'], wraplength=660, justify='left', anchor='w', font=('Microsoft YaHei UI', 9)).pack(fill='x', pady=(6, 0))

        app.progress_recovery = tk.Frame(inner, bg=t['surface'])
        app.button(app.progress_recovery, '查看来源 / 失败详情', lambda: app.show('sources')).pack(side='left', padx=(0, 8))
        app.button(app.progress_recovery, '检查核心 / 下载代理', lambda: app.show('settings')).pack(side='left', padx=(0, 8))
        app.button(app.progress_recovery, '重试失败来源下载', app.retry_failed_sources).pack(side='left')
        app.flow(app.progress_recovery)
        if app.progress_details_open:
            app.progress_details.pack(fill='x', pady=(8, 0))
        app.render_task_progress()

    def toggle_progress_details(self):
        app = self.app
        app.progress_details_open = not app.progress_details_open
        if app.progress_details_open:
            app.progress_details.pack(fill='x', pady=(8, 0))
        else:
            app.progress_details.pack_forget()
        app.progress_toggle.configure(text='收起详情' if app.progress_details_open else '展开详情')

    def render_task_progress(self):
        app = self.app
        model = app.task_progress
        if not model:
            return
        t = app.theme
        app.highlight_task_details(model.status == 'running')
        if hasattr(app, 'status_dot'):
            dot_color = {
                'running': t['info_fg'],
                'success': t['ok_fg'],
                'failed': t['err_fg'],
                'cancelled': t['warn_fg'],
            }.get(model.status, t['ok_fg'])
            app.status_dot.configure(fg=dot_color)

        current = model.steps.get(model.stage, {})
        done, total = current.get('completed', 0), current.get('total', 0)
        brief = STAGES.get(model.stage, '准备中') + (f' {done}/{total}' if total else '')
        if model.stage == 'protocol':
            brief += f" · 通过 {model.counters['passed']}"
        cancelling = app.busy and app.control and app.control.event.is_set()
        if model.status == 'running' and not total:
            if not app.footer_progress_running:
                app.footer_progress.configure(mode='indeterminate')
                app.footer_progress.start(25)
                app.footer_progress_running = True
        else:
            if app.footer_progress_running:
                app.footer_progress.stop()
                app.footer_progress_running = False
            app.footer_progress.configure(
                mode='determinate',
                maximum=total or 1,
                value=min(done, total) if total else int(model.status == 'success'),
            )
        if model.status == 'running':
            app.state_text.set(('正在取消 · ' if cancelling else '') + brief + f' · {model.elapsed // 60:02}:{model.elapsed % 60:02}')
        app._fit_footer_progress()
        if not app.progress_panel or not app.progress_panel.winfo_exists():
            return
        state = {'running': '进行中', 'success': '完成', 'failed': '未完成', 'cancelled': '已取消'}[model.status]
        if cancelling:
            state = '正在取消'
        app.progress_cancel_button.config(
            state='normal' if app.busy and not cancelling else 'disabled',
            text='正在取消…' if cancelling else '取消当前任务',
        )
        app.progress_title.set(TASKS.get(model.action, model.action) + ' · ' + state)
        app.progress_elapsed.set(f'已用时 {model.elapsed // 60:02}:{model.elapsed % 60:02}')
        labels = []
        for key, value in model.steps.items():
            mark = '✓' if value.get('finished') else '●' if key == model.stage else '○'
            labels.append(mark + ' ' + STAGES[key])
        app.progress_steps.set('  →  '.join(labels))
        current = model.steps.get(model.stage, {})
        done, total = current.get('completed', 0), current.get('total', 0)
        if total:
            if app.progress_bar_running:
                app.progress_bar.stop()
                app.progress_bar_running = False
            app.progress_bar.configure(mode='determinate', maximum=total, value=min(done, total))
        elif model.status == 'running':
            if not app.progress_bar_running:
                app.progress_bar.configure(mode='indeterminate')
                app.progress_bar.start(20)
                app.progress_bar_running = True
        else:
            if app.progress_bar_running:
                app.progress_bar.stop()
                app.progress_bar_running = False
            app.progress_bar.configure(mode='determinate', maximum=1, value=1 if model.status == 'success' else 0)
        app.progress_detail.set(brief if model.status == 'running' else model.message)
        if model.status == 'failed' and model.action in {'acquire', 'refresh', 'refresh-github', 'test-sources', 'verify-library', 'check-core'}:
            if not app.progress_recovery.winfo_manager():
                app.progress_recovery.pack(fill='x', pady=(10, 0))
        else:
            app.progress_recovery.pack_forget()
        c = model.counters
        app.progress_counts.set(
            f"解析 {c['parsed']} · 去重 {c['unique']} · 送检 {c['selected']} · TCP 通过 {c['precheck_passed']} · "
            f"实测 {c['tested']} · 不兼容 {c['skipped']} · 通过 {c['passed']}（多次通过 {c['stable']}）"
        )
        if 'fresh_passed' in model.acquisition:
            s = model.acquisition
            app.progress_counts.set(
                f"解析 {c['parsed']} · 去重 {c['unique']} · 本轮检查 {s.get('checked_this_run', 0)} · 实测 {c['tested']} · "
                f"本轮通过 {s['fresh_passed']} · 沿用历史 {s.get('reused', 0)} · 失败退避 {s.get('node_deferred', 0)}"
            )
        sources = model.steps.get('download', {}).get('sources', [])
        app.progress_sources.set(
            '\n'.join(
                f"{source['name']}：{source['status']} · {source['nodes']} 个节点"
                + (' · ' + source['route'] if source.get('route') else '')
                for source in sources[:5]
            )
            + (f'\n另有 {len(sources) - 5} 个来源，可在“公开源”查看全部结果。' if len(sources) > 5 else '')
        )
        guidance = (
            'HTTP 和 HTTPS 各检测至少两轮，失败会复试。通过不代表长期稳定或带宽速度，可随时取消。'
            if model.status == 'running'
            else '三个客户端的文件已自动导出；到“订阅导出”查看检测时间和校验状态，再打开对应目录导入。'
            if model.status == 'success' and model.action not in {'check-core', 'test-sources'}
            else '公开源下载测试完成；尚未检测节点连通性。请启用需要的节点池，再获取节点。'
            if model.status == 'success' and model.action == 'test-sources'
            else '核心检查通过。请保存设置，再获取节点。'
            if model.status == 'success'
            else '核心相关问题请到设置检查客户端与核心；下载问题请查看各源状态和下载代理。已有订阅未被失败任务替换。'
        )
        if model.acquisition:
            guidance = summary_text(model.acquisition) + '\n' + guidance
        if model.action == 'search-sources':
            app.progress_counts.set('')
            guidance = '搜索只查找公开仓库与候选文件。加入节点池后默认停用；选择文件并手动启用后，才能获取节点。'
        if model.action in {'acquire', 'verify-library'} and model.status == 'success':
            guidance = '节点库已更新，客户端导出尚未改变。请到“订阅导出”点击“生成 / 更新导出文件”。'
        if model.action == 'diagnostics':
            app.progress_counts.set('')
            guidance = '报告仅保存在本机日志目录的 diagnostics 文件夹，不会自动上传。'
        app.progress_guidance.set(model.message + '\n' + guidance)

    def cancel_task(self):
        app = self.app
        if app.busy and app.control:
            app.control.cancel()
            app.cancel_button.config(state='disabled')
            app.state_text.set('正在取消任务并回收进程…')

    @staticmethod
    def _failure_notice_text(prefix: str, reason: str, advice: str) -> str:
        detail = {
            'rate_limit': '请求频率受限', 'network': '网络连接失败', 'timeout': '操作超时',
            'core': '核心未通过验证', 'format': '响应或配置格式无效', 'permission': '访问被拒绝',
        }.get(error_category(reason), '详细原因见任务详情')
        return f'{prefix}：{detail}。{advice}'

    def completion_notice(self, kind, snapshot):
        app = self.app
        model = app.task_progress
        if kind == 'done' and model.action in {'acquire', 'verify-library'}:
            count = snapshot.get('library_count', 0)
            if count and snapshot.get('export_pending'):
                return ('ok', f'已更新 {count} 个可用节点。生成客户端文件后即可导入。',
                        (('前往订阅导出 →', lambda: app.show('subscriptions')),))
        if kind != 'error':
            return None
        if model.action == 'check-core' or (model.stage == 'core' and model.steps['core'].get('total')
                                            and not model.steps['core'].get('completed')):
            return ('err', self._failure_notice_text('检测核心未通过检查', model.message, '请核对所选客户端与核心文件。'),
                    (('前往设置检查核心', lambda: app.show('settings')),))
        if model.stage in {'download', 'search'}:
            return ('err', self._failure_notice_text('来源访问未完成', model.message, '可以重试失败来源或查看下载代理。'),
                    (('重试失败来源', app.retry_failed_sources),
                     ('检查下载代理', self.show_download_proxy)))
        return ('err', self._failure_notice_text('任务未完成', model.message, '请查看任务详情中的最近阶段和错误信息。'),
                (('查看任务详情', lambda: app.show('logs')),))

    def show_download_proxy(self):
        app = self.app
        app.show('settings')
        app.controller('settings').focus_download_proxy()

    def poll(self):
        app = self.app
        sources_changed = False
        try:
            for _ in range(100):
                kind, message = app.events.get_nowait()
                if kind == 'progress':
                    app.task_progress.update(message)
                    if app.task_progress.action == 'search-sources' and app.search_dialog and app.search_dialog.exists():
                        app.search_dialog.note.set(message.get('message', '正在搜索…'))
                    if message.get('sources'):
                        if app.page == 'sources':
                            app.cached_source_states = {source['name']: source for source in message.get('sources', [])}
                            sources_changed = True
                    app.state_text.set(message.get('message', '') + (f" · {message['completed']}/{message['total']}" if message.get('total') else ''))
                elif kind == 'discovery':
                    dialog, result = message
                    if dialog.exists():
                        dialog.receive(result)
                elif kind == 'diagnostic-saved':
                    app.last_diagnostic_path = message
                    if not app.closing:
                        messagebox.showinfo('脱敏诊断报告已保存', f'{message}\n\n报告未上传，可自行查看后分享。', parent=app.root)
                elif kind == 'log' and app.page == 'logs':
                    app.state_text.set(message)
                    widget = getattr(app, 'log_widget', None)
                    if widget is not None and widget.winfo_exists():
                        widget.config(state='normal')
                        widget.insert('end', message + '\n')
                        widget.see('end')
                        widget.config(state='disabled')
                elif kind in {'done', 'error', 'cancelled'}:
                    app.task_progress.finish({'done': 'success', 'error': 'failed', 'cancelled': 'cancelled'}[kind], message)
                    app.state_text.set(message)
                    app.busy = False
                    app.control = None
                    app.cancel_button.config(state='disabled')
                    if app.search_dialog and app.search_dialog.exists() and kind != 'done':
                        app.search_dialog.note.set(message)
                    if app.closing:
                        app.close()
                        return
                    snapshot = app.refresh_export_pending()
                    if app.task_progress.action == 'check-core':
                        app.controller('settings').finish_core_check(kind == 'done')
                    app.set_task_notice(self.completion_notice(kind, snapshot))
                    if app.refresh_after_task:
                        app.show(app.page)
                    else:
                        app.set_task_actions(False)
                    if kind == 'error':
                        messagebox.showerror('任务未完成', message, parent=app.root)
        except queue.Empty:
            pass
        if sources_changed and app.page == 'sources':
            app.fill_public_sources()
        app.render_task_progress()
        if app.search_dialog and app.search_dialog.exists():
            app.search_dialog.update_busy()
        app.poll_id = app.root.after(100, app.poll)
