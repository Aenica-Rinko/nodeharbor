"""Tk application shell: navigation, theme system, shared widgets, and page coordination."""
from __future__ import annotations

import os
import queue
import tkinter as tk
from tkinter import messagebox, ttk

from . import __version__
from .config import LEGACY_THEMES, UI_THEMES, load_settings, validate_settings
from .initialize import initialize
from .pipeline import status
from .storage import AppError, Paths, app_lock, write_yaml
from .task_runner import TaskRunner
from .ui.activity import ActivityView
from .ui.common import open_path
from .ui.exports import ExportsPage
from .ui.nodes import NodesPage
from .ui.overview import OverviewPage
from .ui.settings import SettingsPage
from .ui.sources import SourcesPage
from .ui.theme import (
    DEFAULT_THEME,
    apply_window_chrome,
    configure_styles,
    get_theme,
    legacy_theme,
    make_badge,
    make_card,
    style_button,
)

NAV_ITEMS = (
    ('overview', '✦', '工作台'),
    ('sources', '◉', '公开源'),
    ('nodes', '◈', '免费节点'),
    ('subscriptions', '⇪', '订阅导出'),
    ('settings', '⚙', '设置'),
    ('logs', '▤', '任务与诊断'),
)

PAGE_META = {
    'overview': ('工作台', '配置核心 → 启用来源 → 获取并检测节点 → 导出客户端文件'),
    'sources': ('公开订阅来源', '管理内置与自选节点池。启停自动保存，新加入的节点池默认停用。'),
    'nodes': ('免费节点库', '查看已验证的免费节点与跨轮证据。认证信息不会显示在列表中。'),
    'subscriptions': ('订阅导出', '一键生成三个客户端的专用配置，按应用分目录保存。'),
    'settings': ('应用设置', '配置统一保存在本地 config 文件夹，修改后按需重新导出。'),
    'logs': ('任务与诊断', '查看任务阶段进度与运行日志，或生成离线脱敏诊断报告。'),
}


class Desktop:
    """Modular desktop shell coordinating independent page controllers."""

    def __init__(self, root: tk.Tk, paths: Paths):
        self.root, self.paths = root, paths
        initialization_error = None
        try:
            initialize(paths)
        except AppError as error:
            initialization_error = str(error)
        except OSError:
            initialization_error = '无法初始化本机数据，请检查数据目录权限。'
        self.events = queue.Queue()
        self.runner = TaskRunner(self.events)
        self.busy = False
        self.control = None
        self.closing = False
        self.server = None
        self.actions = []
        self.page = 'overview'
        try:
            self.export_client = load_settings(paths)['verification']['core_client']
        except (AppError, OSError):
            self.export_client = 'Clash-Verge-Rev'
        self.log_lines = []
        self.task_progress = None
        self.progress_panel = None
        self.search_dialog = None
        self.button_feedbacks = {}
        self.task_notice = None
        self.task_notice_frame = None
        self.export_pending = False
        self._controllers: dict[str, object] = {}

        self.theme_preference = self._initial_theme()
        self.theme_name = legacy_theme(self.theme_preference)
        self.theme = get_theme(self.theme_name)

        root.title('NodeHarbor · 节点港')
        self.scale = max(1.0, float(root.tk.call('tk', 'scaling')) / (96 / 72))
        width = min(round(1140 * self.scale), root.winfo_screenwidth() - 40)
        height = min(round(760 * self.scale), root.winfo_screenheight() - 80)
        root.geometry(f'{width}x{height}')
        root.minsize(min(round(940 * self.scale), width), min(round(620 * self.scale), height))

        configure_styles(root, self.theme, self.scale)
        apply_window_chrome(root, self.theme)

        root.grid_columnconfigure(1, weight=1)
        root.grid_rowconfigure(0, weight=1)

        sidebar_width = min(round(196 * self.scale), max(164, round(width * 0.22)))
        self.sidebar_wrap = tk.Frame(root, bg=self.theme['border'], width=sidebar_width + 1)
        self.sidebar_wrap.grid(row=0, column=0, sticky='nsew')
        self.sidebar_wrap.pack_propagate(False)
        self.sidebar = tk.Frame(self.sidebar_wrap, bg=self.theme['sidebar'])
        self.sidebar.pack(side='left', fill='both', expand=True, padx=(0, 1))

        self.brand_frame = tk.Frame(self.sidebar, bg=self.theme['sidebar'])
        self.brand_frame.pack(fill='x', padx=16, pady=(20, 18))
        self.brand_title = tk.Label(
            self.brand_frame,
            text='◈  NodeHarbor',
            bg=self.theme['sidebar'],
            fg=self.theme['ink'],
            font=('Segoe UI', 14, 'bold'),
            anchor='w',
        )
        self.brand_title.pack(anchor='w')
        self.brand_sub = tk.Label(
            self.brand_frame,
            text='节点港 · 公开节点本地管理',
            bg=self.theme['sidebar'],
            fg=self.theme['muted'],
            font=('Microsoft YaHei UI', 9),
            anchor='w',
        )
        self.brand_sub.pack(anchor='w', pady=(3, 0))

        self.nav: dict[str, tk.Button] = {}
        self.nav_bars: dict[str, tk.Frame] = {}
        self.nav_rows: dict[str, tk.Frame] = {}
        for key, icon, title in NAV_ITEMS:
            row = tk.Frame(self.sidebar, bg=self.theme['sidebar'])
            row.pack(fill='x', padx=10, pady=2)
            bar = tk.Frame(row, width=3, bg=self.theme['sidebar'])
            bar.pack(side='left', fill='y', pady=4)
            btn = tk.Button(
                row,
                text=f'{icon}  {title}',
                anchor='w',
                relief='flat',
                bd=0,
                cursor='hand2',
                padx=12,
                pady=10,
                takefocus=True,
                highlightthickness=0,
                bg=self.theme['sidebar'],
                fg=self.theme['muted'],
                activebackground=self.theme['nav_active_bg'],
                activeforeground=self.theme['nav_active_fg'],
                font=('Microsoft YaHei UI', 10),
                command=lambda k=key: self.show(k),
            )
            btn.pack(side='left', fill='x', expand=True)
            btn.bind('<Return>', lambda _, b=btn: (b.invoke(), 'break')[-1])
            btn.bind('<Enter>', lambda _, k=key: self._nav_hover(k, True), add='+')
            btn.bind('<Leave>', lambda _, k=key: self._nav_hover(k, False), add='+')
            self.nav[key] = btn
            self.nav_bars[key] = bar
            self.nav_rows[key] = row

        self.sidebar_bottom = tk.Frame(self.sidebar, bg=self.theme['sidebar'])
        self.sidebar_bottom.pack(side='bottom', fill='x', padx=12, pady=(8, 16))
        self.sidebar_divider = tk.Frame(self.sidebar_bottom, height=1, bg=self.theme['divider'])
        self.sidebar_divider.pack(fill='x', pady=(0, 10))
        self.theme_button = tk.Button(
            self.sidebar_bottom,
            text=self.theme['toggle_label'],
            command=self.toggle_theme,
            font=('Microsoft YaHei UI', 9),
        )
        style_button(self.theme_button, self.theme, 'ghost')
        self.theme_button.configure(pady=5, padx=10)
        self.theme_button.pack(fill='x', pady=(0, 8))
        self.version_label = tk.Label(
            self.sidebar_bottom,
            text=f'v{__version__} · 数据仅存本机',
            justify='left',
            anchor='w',
            bg=self.theme['sidebar'],
            fg=self.theme['muted'],
            font=('Microsoft YaHei UI', 8),
        )
        self.version_label.pack(anchor='w', padx=4)

        self.content = tk.Frame(root, bg=self.theme['bg'])
        self.content.grid(row=0, column=1, sticky='nsew')
        self.canvas = tk.Canvas(self.content, bg=self.theme['bg'], highlightthickness=0, bd=0)
        scrollbar = ttk.Scrollbar(self.content, orient='vertical', command=self.canvas.yview)
        self.page_scrollbar = scrollbar
        self.canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side='right', fill='y')
        self.canvas.pack(side='left', fill='both', expand=True)
        self.main = tk.Frame(self.canvas, bg=self.theme['bg'], padx=24, pady=20)
        self.content_id = self.canvas.create_window((0, 0), window=self.main, anchor='nw')
        self.main.bind('<Configure>', lambda _: self.canvas.configure(scrollregion=self.canvas.bbox('all')))
        self.canvas.bind('<Configure>', self.resize_content)
        root.bind('<MouseWheel>', self.scroll_content)

        self.state_text = tk.StringVar(value='就绪')
        self.footer_wrap = tk.Frame(root, bg=self.theme['footer_border'])
        self.footer_wrap.grid(row=1, column=0, columnspan=2, sticky='ew')
        self.footer = tk.Frame(self.footer_wrap, bg=self.theme['footer_bg'])
        self.footer.pack(fill='x', pady=(1, 0))
        self.cancel_button = tk.Button(
            self.footer,
            text='取消任务',
            command=self.cancel_task,
            state='disabled',
            font=('Microsoft YaHei UI', 9),
        )
        style_button(self.cancel_button, self.theme, 'ghost')
        self.cancel_button.configure(padx=12, pady=5)
        self.cancel_button.pack(side='right', padx=(4, 12), pady=5)
        self.footer_detail_button = self.button(self.footer, '任务详情', lambda: self.show('logs'), variant='ghost')
        self.footer_detail_active = False
        self.footer_detail_button.configure(padx=10, pady=5, font=('Microsoft YaHei UI', 9))
        self.footer_detail_button.pack(side='right', padx=4, pady=5)
        self.footer_progress = ttk.Progressbar(
            self.footer,
            style='NodeHarbor.Horizontal.TProgressbar',
            length=round(156 * self.scale),
        )
        self.footer_progress.pack(side='right', padx=10, pady=5)
        self.footer_progress_running = False
        self.status_dot = tk.Label(
            self.footer,
            text='●',
            bg=self.theme['footer_bg'],
            fg=self.theme['ok_fg'],
            font=('Segoe UI', 8),
        )
        self.status_dot.pack(side='left', padx=(14, 0), pady=6)
        self.status_label = tk.Label(
            self.footer,
            textvariable=self.state_text,
            bg=self.theme['footer_bg'],
            fg=self.theme['muted'],
            anchor='w',
            padx=8,
            pady=6,
            font=('Microsoft YaHei UI', 9),
        )
        self.status_label.pack(side='left', fill='x', expand=True)
        self.footer.bind('<Configure>', self._fit_footer_progress)

        self.root.protocol('WM_DELETE_WINDOW', self.close)
        self.show('overview')
        if initialization_error:
            self.set_task_notice(('err', initialization_error,
                                  (('打开配置文件夹', lambda: open_path(self.paths.config)),)))
        self.poll_id = root.after(100, self.poll)

    def _initial_theme(self) -> str:
        try:
            return load_settings(self.paths).get('ui', {}).get('theme', DEFAULT_THEME)
        except (AppError, OSError):
            return DEFAULT_THEME

    def controller(self, name: str):
        controllers = getattr(self, '_controllers', None)
        if controllers is None:
            controllers = {}
            self._controllers = controllers
        if name not in controllers:
            mapping = {
                'overview': OverviewPage,
                'sources': SourcesPage,
                'nodes': NodesPage,
                'subscriptions': ExportsPage,
                'settings': SettingsPage,
                'logs': ActivityView,
            }
            controllers[name] = mapping[name](self)
        return controllers[name]

    def _nav_hover(self, key: str, entering: bool):
        if key == self.page:
            return
        t = self.theme
        bg = t['nav_hover_bg'] if entering else t['sidebar']
        fg = t['ink'] if entering else t['muted']
        pending = key == 'subscriptions' and self.export_pending
        if pending:
            fg = t['warn_fg']
        self.nav[key].configure(bg=bg, fg=fg)
        self.nav_rows[key].configure(bg=bg)
        self.nav_bars[key].configure(bg=t['warn_border'] if pending else bg)

    def _apply_shell_theme(self):
        t = self.theme
        configure_styles(self.root, t, self.scale)
        apply_window_chrome(self.root, t)
        self.sidebar_wrap.configure(bg=t['border'])
        self.sidebar.configure(bg=t['sidebar'])
        self.brand_frame.configure(bg=t['sidebar'])
        self.brand_title.configure(bg=t['sidebar'], fg=t['ink'])
        self.brand_sub.configure(bg=t['sidebar'], fg=t['muted'])
        self.sidebar_bottom.configure(bg=t['sidebar'])
        self.sidebar_divider.configure(bg=t['divider'])
        self.theme_button.configure(text=t['toggle_label'])
        style_button(self.theme_button, t, 'ghost')
        self.theme_button.configure(pady=5, padx=10)
        self.version_label.configure(bg=t['sidebar'], fg=t['muted'])
        self.content.configure(bg=t['bg'])
        self.canvas.configure(bg=t['bg'])
        self.main.configure(bg=t['bg'])
        self.footer_wrap.configure(bg=t['footer_border'])
        self.footer.configure(bg=t['footer_bg'])
        self.status_dot.configure(bg=t['footer_bg'], fg=t['info_fg'] if self.busy else t['ok_fg'])
        self.status_label.configure(bg=t['footer_bg'], fg=t['muted'])
        style_button(self.cancel_button, t, 'ghost')
        self.cancel_button.configure(padx=12, pady=5)
        self.highlight_task_details(self.busy, force=True)

    def set_theme(self, name: str, persist: bool = True):
        name = LEGACY_THEMES.get(name, name)
        if name not in UI_THEMES:
            return
        draft = self.controller('settings').capture_draft() if self.page == 'settings' else None
        scroll_position = self.canvas.yview()[0]
        self.theme_preference = name
        self.theme_name = legacy_theme(name)
        self.theme = get_theme(name)
        if persist and not self.busy:
            try:
                with app_lock(self.paths):
                    settings = load_settings(self.paths)
                    if settings.get('ui', {}).get('theme') != name:
                        settings.setdefault('ui', {})['theme'] = name
                        settings = validate_settings(self.paths, settings)
                        write_yaml(self.paths.config / 'settings.yaml', settings)
                    if draft is not None:
                        # Preserve the baseline for all other fields so save still detects external edits.
                        draft['snapshot']['ui']['theme'] = name
            except (AppError, OSError):
                pass
        self._apply_shell_theme()
        self.show(self.page, settings_draft=draft)
        self.canvas.yview_moveto(scroll_position)
        self.render_task_progress()

    def toggle_theme(self):
        self.set_theme('daylight' if self.theme_name == 'obsidian' else 'obsidian')

    def card(self, parent, padx=20, pady=16, beam=False, border=None, bg=None):
        return make_card(parent, self.theme, padx=padx, pady=pady, beam=beam, border=border, bg=bg)

    def badge(self, parent, text, tone='neutral'):
        return make_badge(parent, text, self.theme, tone=tone)

    def label(self, parent, text, size=10, color=None, bold=False, **kwargs):
        fg = color or self.theme['ink']
        label = tk.Label(
            parent,
            text=text,
            bg=parent.cget('bg'),
            fg=fg,
            font=('Microsoft YaHei UI', size, 'bold' if bold else 'normal'),
            **kwargs,
        )
        if kwargs.get('wraplength'):
            maximum = kwargs['wraplength']
            padding = 2 * parent.winfo_pixels(parent.cget('padx'))
            binding = parent.bind(
                '<Configure>',
                lambda event: label.config(wraplength=min(maximum, max(160, event.width - padding)))
                if label.winfo_exists()
                else None,
                add='+',
            )
            label.bind(
                '<Destroy>',
                lambda event: parent.unbind('<Configure>', binding) if parent.winfo_exists() else None,
            )
        return label

    def button(self, parent, title, command, primary=False, task=False, variant=None):
        def invoke():
            try:
                command()
            except (AppError, OSError) as error:
                message = str(error) if isinstance(error, AppError) else '无法访问本地文件或目录，请检查权限。'
                messagebox.showerror('操作未完成', message, parent=self.root)

        kind = variant or ('primary' if primary else 'secondary')
        button = tk.Button(parent, text=title, command=invoke, font=('Microsoft YaHei UI', 10, 'bold' if kind == 'primary' else 'normal'))
        style_button(button, self.theme, kind)
        button.bind('<Return>', lambda _: (button.invoke(), 'break')[-1])
        if task:
            self.actions.append(button)
            if self.busy:
                button.config(state='disabled')
        return button

    def _relayout_flow(self, parent):
        relayout = getattr(parent, '_flow_relayout', None)
        if callable(relayout) and parent.winfo_exists():
            relayout()

    def button_feedback(self, button, text, duration=1500):
        if button is None or not button.winfo_exists():
            return
        if button in self.button_feedbacks:
            timer, original = self.button_feedbacks.pop(button)
            self.root.after_cancel(timer)
        else:
            original = button.cget('text')
        if not getattr(button, '_feedback_bound', False):
            button.bind('<Destroy>', lambda event: self._cancel_button_feedback(event.widget), add='+')
            button._feedback_bound = True

        def restore():
            self.button_feedbacks.pop(button, None)
            if button.winfo_exists():
                button.configure(text=original)
                self._relayout_flow(button.master)

        button.configure(text=text)
        self._relayout_flow(button.master)
        self.button_feedbacks[button] = (self.root.after(duration, restore), original)

    def _cancel_button_feedback(self, button, restore=False):
        feedback = self.button_feedbacks.pop(button, None)
        if feedback:
            timer, original = feedback
            self.root.after_cancel(timer)
            if restore and button.winfo_exists():
                button.configure(text=original)
                self._relayout_flow(button.master)

    def _fit_footer_progress(self, event=None):
        width = event.width if event is not None else self.footer.winfo_width()
        required = sum(widget.winfo_reqwidth() for widget in (
            self.status_dot, self.status_label, self.footer_detail_button, self.cancel_button,
        ))
        # Reserve the controls' horizontal packing gaps and leave room for the task numbers.
        length = max(65, min(round(156 * self.scale), width // 6, width - required - 64))
        if int(self.footer_progress.cget('length')) != length:
            self.footer_progress.configure(length=length)

    def highlight_task_details(self, active, *, force=False):
        if active == self.footer_detail_active and not force:
            return
        self.footer_detail_active = active
        button = self.footer_detail_button
        style_button(button, self.theme, 'primary' if active else 'ghost')
        button.configure(padx=10, pady=5)

    def refresh_export_pending(self, snapshot=None):
        if snapshot is None:
            try:
                snapshot = status(self.paths)
            except (AppError, OSError):
                snapshot = {}
        self.export_pending = bool(snapshot.get('export_pending'))
        self.nav['subscriptions'].configure(text='⇪  订阅导出' + (' ●' if self.export_pending else ''))
        self._update_nav_selection(self.page)
        return snapshot

    def set_task_notice(self, notice):
        self.task_notice = notice
        self._render_task_notice()

    def _render_task_notice(self):
        if self.task_notice_frame is not None and self.task_notice_frame.winfo_exists():
            self.task_notice_frame.destroy()
        self.task_notice_frame = None
        if self.task_notice is not None:
            tone, message, actions = self.task_notice
            outer, panel = self.card(self.main, padx=14, pady=9, bg=self.theme[f'{tone}_bg'],
                                     border=self.theme[f'{tone}_border'])
            self.task_notice_frame = outer
            outer.pack(after=self.page_subtitle, fill='x', pady=(0, 10))
            self.label(panel, message, size=9, color=self.theme[f'{tone}_fg'],
                       bold=True, wraplength=700, justify='left').pack(anchor='w')
            row = tk.Frame(panel, bg=panel.cget('bg'))
            row.pack(fill='x', pady=(4, 0))
            for index, (title, action) in enumerate(actions):
                self.button(row, title, action, primary=(index == 0)).pack(side='left', padx=(0, 6))
            self.button(row, '关闭提示', lambda: self.set_task_notice(None), variant='ghost').pack(side='left')
            self.flow(row)
        if self.canvas.winfo_width() > 1:
            self.main.update_idletasks()
            self.resize_content()

    def flow(self, parent):
        """Wrap an action row when text scaling or a narrow window needs it."""
        children = parent.winfo_children()
        for child in children:
            child.pack_forget()
        parent.pack_configure(fill='x')
        parent.pack_propagate(False)

        def layout(event=None):
            available = event.width if event is not None else parent.winfo_width()
            if available <= 1:
                return
            x, y, height = 0, 0, 0
            for child in children:
                width = min(child.winfo_reqwidth(), max(available, 1))
                if x and x + width > available:
                    x = 0
                    y += height + 6
                    height = 0
                child.place(x=x, y=y, width=width, height=child.winfo_reqheight())
                x += width + 8
                height = max(height, child.winfo_reqheight())
            requested = y + height
            if parent.winfo_reqheight() != requested:
                parent.configure(height=requested)

        parent._flow_relayout = layout
        parent.bind('<Configure>', layout)

    def card_grid(self, parent, cards, minimum=240):
        previous = None

        def layout(event):
            nonlocal previous
            columns = min(len(cards), max(1, event.width // minimum))
            if columns == previous:
                return
            previous = columns
            for column in range(len(cards)):
                parent.grid_columnconfigure(
                    column,
                    weight=1 if column < columns else 0,
                    uniform='cards' if column < columns else '',
                )
            for index, card in enumerate(cards):
                card.grid(
                    row=index // columns,
                    column=index % columns,
                    sticky='nsew',
                    padx=(0, 10 if index % columns < columns - 1 else 0),
                    pady=(0, 10),
                )

        parent.bind('<Configure>', layout)

    def _update_nav_selection(self, page: str):
        t = self.theme
        for key, button in self.nav.items():
            active = key == page
            bg = t['nav_active_bg'] if active else t['sidebar']
            fg = t['nav_active_fg'] if active else t['muted']
            bar_color = t['nav_indicator'] if active else t['sidebar']
            if key == 'subscriptions' and self.export_pending:
                fg = t['warn_fg']
                bar_color = t['warn_border']
            self.nav_rows[key].configure(bg=bg)
            self.nav_bars[key].configure(bg=bar_color)
            button.configure(
                bg=bg,
                fg=fg,
                activebackground=t['nav_active_bg'],
                activeforeground=t['nav_active_fg'],
                font=('Microsoft YaHei UI', 10, 'bold' if active else 'normal'),
            )

    def show(self, page: str, *, settings_draft=None):
        for button in tuple(self.button_feedbacks):
            self._cancel_button_feedback(button, restore=True)
        self.page = page
        self.actions = []
        for child in self.main.winfo_children():
            child.destroy()
        self.refresh_export_pending()

        t = self.theme
        title, subtitle = PAGE_META[page]
        header = tk.Frame(self.main, bg=t['bg'])
        header.pack(fill='x', pady=(0, 4))
        self.header_actions = tk.Frame(header, bg=t['bg'])
        self.header_actions.pack(side='right', anchor='e')
        self.label(header, title, 18, bold=True).pack(side='left', anchor='w')
        self.page_subtitle = self.label(self.main, subtitle, size=9, color=t['muted'], wraplength=880, justify='left')
        self.page_subtitle.pack(anchor='w', pady=(0, 14))
        self._render_task_notice()

        self.progress_panel = None
        if self.task_progress and page == 'logs':
            self.show_task_progress()
        try:
            controller = self.controller(page)
            if settings_draft is None:
                controller.render()
            else:
                controller.render(draft=settings_draft)
        except (AppError, OSError) as error:
            message = str(error) if isinstance(error, AppError) else '无法读取本地文件，请检查目录权限。'
            card, body = self.card(self.main, padx=18, pady=14, border=t['err_border'])
            card.pack(fill='x', pady=(8, 0))
            self.badge(body, '配置读取异常', tone='err').pack(anchor='w', pady=(0, 8))
            self.label(body, message, color=t['ink'], wraplength=740, justify='left').pack(anchor='w', pady=(0, 10))
            self.button(body, '打开配置文件夹', lambda: open_path(self.paths.config)).pack(anchor='w')
            self.state_text.set(message)

        # Wrap header actions onto a new row if header becomes too tight at 200% scaling.
        def fit_header(event, frame=header, actions=self.header_actions):
            if not frame.winfo_exists() or not actions.winfo_exists():
                return
            title_w = frame.winfo_children()[1].winfo_reqwidth() if len(frame.winfo_children()) > 1 else 120
            if event.width < title_w + actions.winfo_reqwidth() + 24:
                if actions.pack_info().get('side') != 'bottom':
                    actions.pack_configure(side='bottom', anchor='w', pady=(8, 0))
            else:
                if actions.pack_info().get('side') != 'right':
                    actions.pack_configure(side='right', anchor='e', pady=0)

        header.bind('<Configure>', fit_header)
        self.main.update_idletasks()
        self.resize_content()
        self.canvas.yview_moveto(0)

    def resize_content(self, event=None):
        width = event.width if event else self.canvas.winfo_width()
        height = event.height if event else self.canvas.winfo_height()
        self.canvas.itemconfigure(self.content_id, width=max(width, 1), height=max(height, self.main.winfo_reqheight()))
        self.canvas.configure(scrollregion=self.canvas.bbox('all'))

    def scroll_content(self, event):
        if (self.canvas.yview() != (0.0, 1.0) and event.widget.winfo_toplevel() == self.root
                and not isinstance(event.widget, (tk.Text, ttk.Treeview, ttk.Combobox))):
            self.canvas.yview_scroll(int(-event.delta / 120), 'units')

    def copy(self, value):
        self.root.clipboard_clear()
        self.root.clipboard_append(value)
        self.state_text.set('地址已复制' + ('；请先启动本地服务' if not self.server and '127.0.0.1' in value else ''))

    def close(self):
        for button in tuple(self.button_feedbacks):
            self._cancel_button_feedback(button)
        if self.busy:
            self.closing = True
            self.cancel_task()
            return
        if self.server:
            self.server.shutdown()
            self.server.server_close()
        self.root.after_cancel(self.poll_id)
        self.root.destroy()
        self._controllers.clear()

    # --- Explicit delegation facade preserving backwards-compatible Desktop API ---
    def show_overview(self): return self.controller('overview').render()
    def show_downloads(self, parent): return self.controller('overview').show_downloads(parent)

    def show_sources(self): return self.controller('sources').render()
    def open_source_search(self, repository=None, replace=False): return self.controller('sources').open_source_search(repository, replace=replace)
    def fill_public_sources(self): return self.controller('sources').fill_public_sources()
    def describe_public_source(self): return self.controller('sources').describe_public_source()
    def toggle_public_source(self): return self.controller('sources').toggle_public_source()
    def choose_public_sources(self, names): return self.controller('sources').choose_public_sources(names)
    def choose_source_preset(self, title): return self.controller('sources').choose_source_preset(title)
    def public_source_settings(self): return self.controller('sources').public_source_settings()
    def persist_source_choices(self): return self.controller('sources').persist_source_choices()
    def add_catalog_repository(self, repository, urls=()): return self.controller('sources').add_catalog_repository(repository, urls)
    def add_manual_sources(self): return self.controller('sources').add_manual_sources()
    def selected_custom_pool(self): return self.controller('sources').selected_custom_pool()
    def remove_public_source(self): return self.controller('sources').remove_public_source()
    def replace_catalog_files(self, pool, urls): return self.controller('sources').replace_catalog_files(pool, urls)
    def edit_public_source(self): return self.controller('sources').edit_public_source()
    def test_public_sources(self): return self.controller('sources').test_public_sources()
    def fetch_public_sources(self, full_check=False): return self.controller('sources').fetch_public_sources(full_check=full_check)
    def toggle_source_advanced(self): return self.controller('sources').toggle_source_advanced()
    def retry_failed_sources(self): return self.controller('sources').retry_failed_sources()
    def disable_failing_sources(self): return self.controller('sources').disable_failing_sources()

    def show_nodes(self): return self.controller('nodes').render()
    def toggle_node_filters(self): return self.controller('nodes').toggle_node_filters()
    def describe_node(self): return self.controller('nodes').describe_node()
    def fill_nodes(self, reload=True): return self.controller('nodes').fill_nodes(reload=reload)

    def show_subscriptions(self): return self.controller('subscriptions').render()
    def copy_export_file(self, client): return self.controller('subscriptions').copy_export_file(client)
    def copy_export_links(self): return self.controller('subscriptions').copy_export_links()
    def prepare_export(self, action): return self.controller('subscriptions').prepare_export(action)
    def copy_subscription(self, client=None): return self.controller('subscriptions').copy_subscription(client)
    def open_exports(self, client=None): return self.controller('subscriptions').open_exports(client)
    def stop_service(self): return self.controller('subscriptions').stop_service()
    def show_subscription_tools(self): return self.controller('subscriptions').show_subscription_tools()

    def show_settings(self): return self.controller('settings').render()
    def pick_core(self): return self.controller('settings').pick_core()
    def pick_export_directory(self): return self.controller('settings').pick_export_directory()
    def change_core_client(self, event=None): return self.controller('settings').change_core_client(event)
    def update_core_hint(self): return self.controller('settings').update_core_hint()
    def check_selected_core(self): return self.controller('settings').check_selected_core()
    def inspect_core(self, settings, control): return self.controller('settings').inspect_core(settings, control)
    def save_settings(self): return self.controller('settings').save_settings()

    def show_logs(self): return self.controller('logs').render()
    def export_diagnostics(self): return self.controller('logs').export_diagnostics()
    def run(self, action, full_check=False): return self.controller('logs').run(action, full_check=full_check)
    def set_task_actions(self, disabled): return self.controller('logs').set_task_actions(disabled)
    def start_task(self, action, operation, refresh=True): return self.controller('logs').start_task(action, operation, refresh=refresh)
    def show_task_progress(self): return self.controller('logs').show_task_progress()
    def toggle_progress_details(self): return self.controller('logs').toggle_progress_details()
    def render_task_progress(self): return self.controller('logs').render_task_progress()
    def cancel_task(self): return self.controller('logs').cancel_task()
    def poll(self): return self.controller('logs').poll()


def main(paths=None, legacy_ui=False):
    paths = paths or Paths.discover()
    if os.name == 'nt' and not legacy_ui:
        from .webui.host import TITLE, UNAVAILABLE, run_desktop, show_error
        if run_desktop(paths):
            return
        show_error(TITLE, UNAVAILABLE)
    root = tk.Tk()
    Desktop(root, paths)
    root.mainloop()


def launch(argv=None):
    import argparse
    parser = argparse.ArgumentParser(prog='NodeHarbor')
    parser.add_argument('--legacy-ui', action='store_true', help='使用 Tk 兼容界面')
    parser.add_argument('--check-installation', metavar='REPORT', help='使用临时数据验收安装')
    options = parser.parse_args(argv)
    if options.check_installation is not None:
        from .install_check import check_installation
        return check_installation(options.check_installation)
    try:
        main(legacy_ui=options.legacy_ui)
    except Exception as error:
        from .webui.host import show_error
        show_error('NodeHarbor 启动失败',
                   f'{type(error).__name__}\n请完整解压发布包，或用 --legacy-ui 打开兼容界面。')
        return 1
    return 0
