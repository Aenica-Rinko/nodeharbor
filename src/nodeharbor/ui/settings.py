"""Settings desktop page controller with guided core setup and appearance controls."""
from __future__ import annotations

from copy import deepcopy
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from ..client_exports import CLIENTS
from ..config import core_kind, find_core, load_settings, validate_core, validate_settings
from ..public_sources import selected_pools
from ..source_catalog import enabled_urls
from ..storage import AppError, app_lock, write_yaml
from .common import input_actions, open_help, open_path, trace_while_mounted


EDITABLE_FIELDS = (
    'core_client_value', 'v2rayn_core_value', 'core_path', 'download_proxy_value',
    'auto_local_proxy_value', 'port_value', 'mihomo_port_value', 'export_directory_value',
)


class SettingsPage:
    def __init__(self, app):
        self.app = app
        self.form_ready = False
        self.checking_core = None
        self.checked_core = None
        self.show_core_next = False

    def capture_draft(self):
        if not self.form_ready:
            return None
        app = self.app
        return {
            'snapshot': deepcopy(app.settings_snapshot),
            'values': {name: getattr(app, name).get() for name in EDITABLE_FIELDS},
            'core_profiles': dict(app.core_profiles),
            'editing_core_client': app.editing_core_client,
        }

    def render(self, draft=None):
        app = self.app
        t = app.theme
        self.form_ready = False
        settings = draft['snapshot'] if draft is not None else load_settings(app.paths)
        app.settings_snapshot = deepcopy(settings)

        app.save_settings_button = app.button(app.header_actions, '保存设置', app.save_settings, True, True)
        app.save_settings_button.pack(side='right')
        self.saved_core_found = self._core_located(settings)
        self.saved_core_input = self._stored_core_input(settings)

        # 1. Guided Core Setup Card (with Top Beam)
        outer, panel = app.card(app.main, padx=22, pady=18, beam=True, border=t['border_strong'])
        outer.pack(fill='x')
        header = tk.Frame(panel, bg=t['surface'])
        header.pack(fill='x', pady=(0, 8))
        app.label(header, '用于检测节点的客户端与核心', 13, bold=True).pack(side='left')
        self.core_badge_frame = header
        app.core_badge = None

        guide_box = tk.Frame(panel, bg=t['surface_alt'], padx=12, pady=8, highlightthickness=1, highlightbackground=t['divider'])
        guide_box.pack(fill='x', pady=(0, 12))
        app.label(
            guide_box,
            '配置步骤：① 选择常用客户端 → ② 选主程序或核心 .exe → ③ 点击“检查核心是否可用” → ④ 点击右上角“保存设置”。',
            size=9,
            color=t['accent_text'],
            wraplength=700,
            justify='left',
        ).pack(anchor='w')

        app.core_client_value = tk.StringVar(value=settings['verification']['core_client'])
        selector = ttk.Combobox(panel, textvariable=app.core_client_value, values=CLIENTS, state='readonly', width=22)
        selector.pack(anchor='w', pady=(0, 10))
        app.core_selector = selector
        app.core_profiles = dict(settings['verification']['core_paths'])
        if not app.core_profiles['Mihomo']:
            app.core_profiles['Mihomo'] = settings['verification']['mihomo_path']
        app.editing_core_client = app.core_client_value.get()
        app.v2rayn_core_value = tk.StringVar(value=settings['verification']['v2rayn_core'])
        app.core_type_row = tk.Frame(panel, bg=t['surface'])
        app.label(app.core_type_row, 'v2rayN 检测核心', size=9, color=t['muted']).pack(side='left', padx=(0, 10))
        ttk.Combobox(app.core_type_row, textvariable=app.v2rayn_core_value, values=('xray', 'mihomo'), state='readonly', width=12).pack(side='left')

        app.core_hint_value = tk.StringVar()
        app.label(panel, '核心 / 客户端路径（各客户端单独保存）', bold=True).pack(anchor='w', pady=(4, 8))
        row = tk.Frame(panel, bg=t['surface'])
        row.pack(fill='x')
        app.core_path = tk.StringVar(value=app.core_profiles[app.editing_core_client])
        input_actions(row, app.core_path, app.button, [('选择客户端 / 核心', app.pick_core, {})])
        app.label(
            panel,
            '选择 Clash Verge.exe、v2rayN.exe 或 mihomo.exe。选客户端主程序时，只在该安装目录内定位内置核心。',
            size=9,
            color=t['muted'],
            wraplength=680,
            justify='left',
            anchor='w',
        ).pack(fill='x', pady=(8, 0))
        app.core_hint_label = tk.Label(
            panel,
            textvariable=app.core_hint_value,
            bg=t['surface'],
            fg=t['muted'],
            wraplength=680,
            justify='left',
            anchor='w',
            font=('Microsoft YaHei UI', 9),
        )
        app.core_hint_label.pack(fill='x', pady=(6, 10))
        app.button(panel, '检查核心是否可用', app.check_selected_core, task=True).pack(anchor='w')
        selector.bind('<<ComboboxSelected>>', app.change_core_client)
        trace_while_mounted(selector, app.v2rayn_core_value, lambda *_: app.update_core_hint())
        app.update_core_hint()

        app.core_next_row = tk.Frame(panel, bg=t['info_bg'], padx=10, pady=5)
        app.core_next_button = app.button(app.core_next_row, '下一步：前往公开源获取节点 →',
                                          lambda: app.show('sources'), variant='ghost')
        app.core_next_button.pack(anchor='w')

        # 2. Appearance Theme Card
        theme_panel = self._section('界面外观')
        app.label(theme_panel, '即时切换深色或浅色主题，偏好会自动保存在本地配置中。', size=9, color=t['muted'], wraplength=700, justify='left').pack(anchor='w', pady=(0, 10))
        theme_row = tk.Frame(theme_panel, bg=t['surface'])
        theme_row.pack(fill='x')
        app.button(
            theme_row,
            '暗夜黑曜 (Obsidian)',
            lambda: app.set_theme('obsidian'),
            primary=app.theme_name == 'obsidian',
        ).pack(side='left')
        app.button(
            theme_row,
            '晨光晴岚 (Daylight)',
            lambda: app.set_theme('daylight'),
            primary=app.theme_name == 'daylight',
        ).pack(side='left')
        app.flow(theme_row)

        # 3. Download & Sources Card
        panel = self._section('下载与来源')
        chosen_count = len(selected_pools(settings['fetch'])) + len(enabled_urls(settings['fetch']))
        top = tk.Frame(panel, bg=t['surface'])
        top.pack(fill='x', pady=(0, 8))
        app.badge(top, f'已启用 {chosen_count} 个公开来源', tone='info' if chosen_count else 'warn').pack(side='left')
        app.button(top, '管理公开源', lambda: app.show('sources'), variant='ghost').pack(side='right')
        app.label(
            panel,
            '打开应用不会自动联网；获取时才按需下载公开源并去重实测。',
            size=9,
            color=t['muted'],
            wraplength=700,
            justify='left',
        ).pack(anchor='w')
        app.label(panel, '下载代理（可选，例如 http://127.0.0.1:7890）', bold=True).pack(anchor='w', pady=(14, 6))
        app.download_proxy_value = tk.StringVar(value=settings['fetch']['proxy'])
        self.download_proxy_entry = ttk.Entry(panel, textvariable=app.download_proxy_value)
        self.download_proxy_entry.pack(fill='x')
        app.label(
            panel,
            '用于公开源搜索和订阅下载；留空使用环境 / 系统代理。网络受限时可填正在运行的本地代理端口。',
            size=9,
            color=t['muted'],
            wraplength=700,
            justify='left',
        ).pack(anchor='w', pady=(6, 0))
        app.auto_local_proxy_value = tk.BooleanVar(value=settings['fetch']['auto_local_proxy'])
        tk.Checkbutton(
            panel,
            text='公开源连接失败时，自动尝试本机客户端的 HTTP 代理',
            variable=app.auto_local_proxy_value,
            bg=t['surface'],
            activebackground=t['surface'],
            fg=t['ink'],
            activeforeground=t['ink'],
            selectcolor=t['input_bg'],
        ).pack(anchor='w', pady=(10, 0))
        app.label(
            panel,
            '仅影响本应用下载请求，不修改系统代理。明确填写下载代理时以填写值为准。',
            size=9,
            color=t['muted'],
            wraplength=700,
            justify='left',
        ).pack(anchor='w', pady=(4, 0))

        # 4. Export & Ports Card
        panel = self._section('导出与端口')
        app.label(panel, '本地订阅端口', bold=True).pack(anchor='w', pady=(0, 6))
        app.port_value = tk.StringVar(value=str(settings['subscription']['port']))
        ttk.Entry(panel, textvariable=app.port_value, width=15).pack(anchor='w')
        app.label(panel, 'Mihomo 独立运行的代理端口', bold=True).pack(anchor='w', pady=(14, 6))
        app.mihomo_port_value = tk.StringVar(value=str(settings['exports']['mihomo_port']))
        ttk.Entry(panel, textvariable=app.mihomo_port_value, width=15).pack(anchor='w')
        app.label(panel, '仅写入 Mihomo 独立配置，不修改其他客户端或系统代理。', size=9, color=t['muted']).pack(anchor='w', pady=(4, 0))
        app.label(panel, '导出根目录（留空使用默认位置）', bold=True).pack(anchor='w', pady=(14, 6))
        app.export_directory_value = tk.StringVar(value=settings['exports']['directory'])
        row = tk.Frame(panel, bg=t['surface'])
        row.pack(fill='x')
        input_actions(row, app.export_directory_value, app.button, [('选择文件夹', app.pick_export_directory, {'task': True})])
        app.label(
            panel,
            '自动按 Mihomo、clash-verge-Rev、v2rayN 分文件夹保存。更换目录时会复制已有导出，原文件保留。',
            size=9,
            color=t['muted'],
            wraplength=700,
            justify='left',
        ).pack(anchor='w', pady=(6, 0))

        # 5. Local Subscription Service & Tools
        app.show_subscription_tools()

        tools_panel = self._section('工具与帮助')
        tool_row = tk.Frame(tools_panel, bg=t['surface'])
        tool_row.pack(fill='x')
        app.button(tool_row, '打开配置文件夹', lambda: open_path(app.paths.config)).pack(side='left')
        app.button(tool_row, '使用说明', lambda: open_help(app.paths)).pack(side='left')
        app.button(tool_row, '导出脱敏诊断报告', app.export_diagnostics, task=True).pack(side='left')
        app.flow(tool_row)

        spacer = tk.Frame(app.main, bg=t['bg'], height=12)
        spacer.pack(fill='x')
        app.show_downloads(app.main)

        if draft is not None:
            app.core_profiles = draft['core_profiles']
            app.editing_core_client = draft['editing_core_client']
            for name, value in draft['values'].items():
                getattr(app, name).set(value)
            app.update_core_hint()
        self.form_ready = True
        for variable in (app.core_client_value, app.core_path, app.v2rayn_core_value):
            trace_while_mounted(selector, variable, lambda *_: self._refresh_core_badge())
        self._refresh_core_badge()
        if self.show_core_next and self.saved_core_found and app.refresh_export_pending().get('library_count') == 0:
            app.core_next_row.pack(after=self.core_badge_frame, fill='x', pady=(0, 10))

    def _section(self, title: str):
        outer, panel = self.app.card(self.app.main, padx=22, pady=18)
        outer.pack(fill='x', pady=(12, 0))
        self.app.label(panel, title, 13, bold=True).pack(anchor='w', pady=(0, 10))
        return panel

    def pick_core(self):
        chosen = filedialog.askopenfilename(
            title='选择 Clash Verge.exe / v2rayN.exe / mihomo.exe 或对应核心',
            filetypes=[('可执行程序', '*.exe'), ('所有文件', '*')],
        )
        if chosen:
            self.app.core_path.set(chosen)

    def pick_export_directory(self):
        app = self.app
        if app.busy:
            return
        chosen = filedialog.askdirectory(parent=app.root, title='选择导出根目录', initialdir=str(app.paths.export_root))
        if chosen:
            app.export_directory_value.set(chosen)

    def change_core_client(self, event=None):
        app = self.app
        app.core_profiles[app.editing_core_client] = app.core_path.get().strip()
        app.editing_core_client = app.core_client_value.get()
        app.core_path.set(app.core_profiles[app.editing_core_client])
        app.update_core_hint()

    def update_core_hint(self):
        app = self.app
        client = app.core_client_value.get()
        if client == 'v2rayN':
            app.core_type_row.pack(after=app.core_selector, anchor='w', pady=(0, 8))
            app.core_hint_value.set('Xray 请选择 xray.exe；Mihomo 请选择 mihomo.exe。也可选择 v2rayN.exe 自动查找对应核心。sing-box 暂不作为检测后端。')
        else:
            app.core_type_row.pack_forget()
            app.core_hint_value.set('请选择 Clash Verge.exe、mihomo.exe 或 verge-mihomo.exe。客户端主程序只用于定位同一安装目录内的核心。')

    def check_selected_core(self):
        app = self.app
        if app.busy:
            return
        settings = deepcopy(load_settings(app.paths))
        app.core_profiles[app.editing_core_client] = app.core_path.get().strip()
        settings['verification'].update(
            core_client=app.core_client_value.get(),
            core_paths=dict(app.core_profiles),
            v2rayn_core=app.v2rayn_core_value.get(),
        )
        self.checking_core = self._core_input()
        self.checked_core = None
        self._refresh_core_badge()
        app.start_task('check-core', lambda control: app.inspect_core(settings, control), refresh=False)

    def _core_input(self):
        app = self.app
        return app.core_client_value.get(), app.core_path.get().strip(), app.v2rayn_core_value.get()

    def _stored_core_input(self, settings):
        options = settings['verification']
        client = options['core_client']
        path = options['core_paths'][client] or (options['mihomo_path'] if client == 'Mihomo' else '')
        return client, path, options['v2rayn_core']

    def _core_located(self, settings):
        try:
            find_core(self.app.paths, settings)
        except (AppError, OSError):
            return False
        return True

    def _refresh_core_badge(self):
        app = self.app
        if app.page != 'settings' or not self.core_badge_frame.winfo_exists():
            return
        current = self._core_input()
        if self.checked_core == current:
            text, tone = '✓ 检查通过 · 请保存', 'info'
        elif self.saved_core_input != current:
            text, tone = '● 核心设置未保存', 'warn'
        elif self.saved_core_found:
            text, tone = '✓ 核心已定位', 'ok'
        else:
            text, tone = '● 待配置核心', 'warn'
        if app.core_badge is not None:
            if self.core_badge_text == text:
                return
            app.core_badge.destroy()
        self.core_badge_text = text
        app.core_badge = app.badge(self.core_badge_frame, text, tone=tone)
        app.core_badge.pack(side='right')

    def finish_core_check(self, success):
        self.checked_core = self.checking_core if success else None
        self.checking_core = None
        if self.form_ready:
            self._refresh_core_badge()

    def focus_download_proxy(self):
        if not self.form_ready:
            return
        app = self.app
        entry = self.download_proxy_entry
        entry.focus_set()
        bounds = app.canvas.bbox('all')
        if bounds and bounds[3]:
            top = entry.winfo_rooty() - app.main.winfo_rooty()
            app.canvas.yview_moveto(max(0, top - 50) / bounds[3])

    def inspect_core(self, settings, control):
        control.emit('core', 0, 1, '定位并检查核心；不会启动客户端代理或修改系统设置')
        core = find_core(self.app.paths, settings)
        validate_core(core, core_kind(settings), control)
        control.emit('core', 1, 1, f'{core_kind(settings)} 核心检查通过，请保存设置后获取节点。')

    def save_settings(self):
        app = self.app
        if app.busy:
            return
        if app.server:
            messagebox.showinfo('服务运行中', '请先停止本地订阅服务，再修改设置。', parent=app.root)
            return
        try:
            value = int(app.port_value.get())
            if not 1024 <= value <= 65535:
                raise ValueError()
            core = app.core_path.get().strip()
            if core and not (Path(core) if Path(core).is_absolute() else app.paths.root / core).is_file():
                raise AppError('选择的核心文件不存在。')
            original = load_settings(app.paths)
            if original != app.settings_snapshot:
                raise AppError('配置已被另一项操作修改，请重新打开设置后再保存。')
            settings = deepcopy(original)
            if app.core_client_value.get() == 'Mihomo':
                settings['verification']['mihomo_path'] = core
            app.core_profiles[app.editing_core_client] = core
            settings['verification'].update(
                core_client=app.core_client_value.get(),
                core_paths=dict(app.core_profiles),
                v2rayn_core=app.v2rayn_core_value.get(),
            )
            settings['subscription']['port'] = value
            settings['exports']['mihomo_port'] = int(app.mihomo_port_value.get())
            if not 1024 <= settings['exports']['mihomo_port'] <= 65535:
                raise ValueError()
            from urllib.parse import urlsplit
            proxy = app.download_proxy_value.get().strip()
            if proxy:
                try:
                    parsed = urlsplit(proxy)
                    if parsed.scheme not in {'http', 'https'} or not parsed.hostname or not parsed.port:
                        raise ValueError()
                except ValueError:
                    raise AppError('下载代理应为完整的 HTTP/HTTPS 地址与端口，例如 http://127.0.0.1:7890。')
            settings['fetch']['proxy'] = proxy
            settings['fetch']['auto_local_proxy'] = app.auto_local_proxy_value.get()
            settings.setdefault('ui', {})['theme'] = app.theme_preference
            settings = validate_settings(app.paths, settings)
            directory = app.export_directory_value.get().strip()
            if directory != settings['exports']['directory']:
                from ..export_locations import relocate_exports
                relocate_exports(app.paths, directory, settings, expected=original)
            else:
                with app_lock(app.paths):
                    if load_settings(app.paths) != original:
                        raise AppError('配置已被另一项操作修改，请重新打开设置后再保存。')
                    write_yaml(app.paths.config / 'settings.yaml', settings)
            app.export_client = app.core_client_value.get()
            app.settings_snapshot = load_settings(app.paths)
            app.state_text.set('设置已保存')
            self.checked_core = None
            self.saved_core_found = self._core_located(app.settings_snapshot)
            self.saved_core_input = self._stored_core_input(app.settings_snapshot)
            self._refresh_core_badge()
            app.button_feedback(app.save_settings_button, '✓ 已保存')
            old_core = self._stored_core_input(original)[1]
            if (not old_core and self.saved_core_found and core
                    and app.refresh_export_pending().get('library_count') == 0):
                self.show_core_next = True
                app.core_next_row.pack(after=self.core_badge_frame, fill='x', pady=(0, 10))
                if app.canvas.winfo_width() > 1:
                    app.main.update_idletasks()
                    app.resize_content()
        except ValueError:
            messagebox.showerror('端口无效', '请输入 1024–65535 的整数。', parent=app.root)
        except (AppError, OSError) as exc:
            messagebox.showerror('保存失败', str(exc) if isinstance(exc, AppError) else '无法写入或迁移导出，请检查目录权限。', parent=app.root)
