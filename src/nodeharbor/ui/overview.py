"""Overview desktop page controller with 4-step visual onboarding guide."""
from __future__ import annotations

import tkinter as tk
import webbrowser

from ..client_exports import freshness
from ..config import find_core, load_settings
from ..pipeline import status
from ..public_sources import selected_pools
from ..source_catalog import enabled_urls
from ..source_plan import summary_text
from ..storage import AppError
from .common import DOWNLOADS, display_time
from .presentation import next_action, onboarding_steps


class OverviewPage:
    def __init__(self, app):
        self.app = app

    def render(self):
        app = self.app
        t = app.theme
        snapshot = status(app.paths)
        report = snapshot['library_report']
        settings = load_settings(app.paths)
        try:
            find_core(app.paths, settings)
            core_ready = True
        except AppError:
            core_ready = False
        sources_ready = bool(selected_pools(settings['fetch']) or enabled_urls(settings['fetch']))

        # 1. Interactive 4-Step Onboarding Stepper
        stepper_wrap = tk.Frame(app.main, bg=t['bg'])
        stepper_wrap.pack(fill='x', pady=(0, 14))
        step_cards = []
        steps = onboarding_steps(snapshot, core_ready, sources_ready)
        for index, step in enumerate(steps):
            st = step['status']
            border = (
                t['ok_border'] if st == 'done'
                else t['border_glow'] if st == 'active'
                else t['warn_border'] if st == 'warn'
                else t['border']
            )
            badge_tone = {'done': 'ok', 'active': 'info', 'warn': 'warn', 'pending': 'neutral'}[st]
            mark = {'done': '✓ 完成', 'active': '● 进行中', 'warn': '! 需更新', 'pending': '○ 待开始'}[st]
            outer, body = app.card(stepper_wrap, padx=12, pady=10, border=border)
            outer.configure(cursor='hand2')
            body.configure(cursor='hand2')
            top = tk.Frame(body, bg=t['surface'])
            top.pack(fill='x')
            num_lbl = app.label(top, f"0{step['number']}  {step['title']}", size=10, bold=True)
            num_lbl.pack(side='left')
            pill = app.badge(top, mark, tone=badge_tone)
            pill.pack(side='right')
            detail_lbl = app.label(body, step['detail'], size=9, color=t['muted'], wraplength=180, justify='left')
            detail_lbl.pack(anchor='w', pady=(6, 0))
            target = step['target']
            for widget in (outer, body, top, num_lbl, detail_lbl):
                widget.bind('<Button-1>', lambda _, dest=target: app.show(dest))
            step_cards.append(outer)
        app.card_grid(stepper_wrap, step_cards, minimum=185)

        # 2. Spotlight Hero Action Card (Aceternity top gradient beam)
        action, title, hint = next_action(snapshot, core_ready, sources_ready)
        hero_tone = (
            'warn' if action == 'verify-library'
            else 'ok' if title == '导入客户端使用'
            else 'info'
        )
        hero_badge = (
            '● 建议重新检测' if action == 'verify-library'
            else '✓ 已就绪 · 下一步' if title == '导入客户端使用'
            else '✦ 当前推荐操作'
        )
        hero_outer, hero = app.card(app.main, padx=22, pady=18, beam=True, border=t['border_strong'])
        hero_outer.pack(fill='x', pady=(0, 14))
        hero_top = tk.Frame(hero, bg=t['surface'])
        hero_top.pack(fill='x')
        app.badge(hero_top, hero_badge, tone=hero_tone).pack(side='left')
        if not core_ready and not snapshot['library_count']:
            app.badge(hero_top, '首次使用 · 仅需 1 分钟', tone='neutral').pack(side='right')
        app.label(hero, title, 16, bold=True).pack(anchor='w', pady=(10, 6))
        app.label(hero, hint, color=t['ink_secondary'], wraplength=800, justify='left').pack(anchor='w')
        if not core_ready and not snapshot['library_count']:
            app.label(
                hero,
                '上手提示：如果你已经安装了 Clash-Verge-Rev 或 v2rayN，在设置页直接选择它的主程序 (.exe)，应用会自动定位内置核心。',
                size=9,
                color=t['muted'],
                wraplength=800,
                justify='left',
            ).pack(anchor='w', pady=(6, 0))
        command = (
            (lambda: app.prepare_export('acquire'))
            if action == 'acquire'
            else (lambda: app.run('verify-library'))
            if action == 'verify-library'
            else (lambda: app.show(action))
        )
        cta_row = tk.Frame(hero, bg=t['surface'])
        cta_row.pack(fill='x', pady=(14, 0))
        app.next_action_button = app.button(cta_row, title, command, primary=True, task=True)
        app.next_action_button.pack(side='left')
        if action == 'settings':
            app.button(cta_row, '先浏览公开源', lambda: app.show('sources'), variant='ghost').pack(side='left')
        elif action == 'subscriptions' and snapshot.get('library_count'):
            app.button(cta_row, '查看已存节点', lambda: app.show('nodes'), variant='ghost').pack(side='left')
        app.flow(cta_row)

        # 3. KPI Metric Cards
        row = tk.Frame(app.main, bg=t['bg'])
        row.pack(fill='x', pady=(0, 14))
        export_status = (
            '检测已过期' if snapshot['export_stale']
            else '待更新' if snapshot['export_pending']
            else '已生成' if snapshot['export_dir']
            else '尚未生成'
        )
        export_tone = (
            'warn' if snapshot['export_stale']
            else 'info' if snapshot['export_pending']
            else 'ok' if snapshot['export_dir']
            else 'neutral'
        )
        lib_tone = 'warn' if snapshot['library_stale'] or snapshot['known_failed'] else ('ok' if snapshot['library_count'] else 'neutral')
        values = [
            ('内部节点库', f"{snapshot['library_count']} 个", '已验证的可用免费节点', lib_tone, '已有节点' if snapshot['library_count'] else '待获取'),
            ('最近实测', display_time(report.get('verified_at')), freshness(report), 'warn' if snapshot['library_stale'] else ('ok' if report.get('verified_at') else 'neutral'), '已过期' if snapshot['library_stale'] else ('已记录' if report.get('verified_at') else '未检测')),
            ('客户端文件', export_status, display_time(snapshot['report'].get('exported_at')), export_tone, export_status),
        ]
        stat_cards = []
        for label_text, value, detail, tone, pill_text in values:
            outer, cell = app.card(row, padx=16, pady=14)
            stat_cards.append(outer)
            head = tk.Frame(cell, bg=t['surface'])
            head.pack(fill='x')
            app.label(head, label_text, size=9, color=t['muted'], bold=True).pack(side='left')
            app.badge(head, pill_text, tone=tone).pack(side='right')
            app.label(cell, value, 14, bold=True, wraplength=240, justify='left').pack(anchor='w', pady=(10, 4))
            app.label(cell, detail, size=9, color=t['muted'], wraplength=240, justify='left').pack(anchor='w')
        app.card_grid(row, stat_cards, minimum=220)

        # 4. Shortcuts Toolbar
        shortcuts = tk.Frame(app.main, bg=t['bg'])
        shortcuts.pack(fill='x', pady=(0, 14))
        app.button(shortcuts, '管理公开源', lambda: app.show('sources')).pack(side='left', padx=(0, 8))
        app.button(shortcuts, '查看节点库', lambda: app.show('nodes')).pack(side='left', padx=(0, 8))
        app.button(shortcuts, '完整重新检测', lambda: app.run('verify-library'), task=True).pack(side='left')
        app.flow(shortcuts)

        # 5. Recent Run Summary Card
        last = snapshot.get('last_run', {})
        last_summary = last.get('summary') if isinstance(last, dict) else None
        if last or last_summary:
            outer, card = app.card(app.main, padx=18, pady=12, bg=t['surface_alt'])
            outer.pack(fill='x', pady=(0, 14))
            if last:
                status_map = {
                    'success': ('完成', 'ok'),
                    'failed': ('未完成', 'err'),
                    'cancelled': ('已取消', 'warn'),
                    'running': ('运行中或上次中断', 'info'),
                }
                status_label, status_tone = status_map.get(last.get('status'), ('未知', 'neutral'))
                top = tk.Frame(card, bg=t['surface_alt'])
                top.pack(fill='x')
                app.label(top, '最近任务记录', size=9, color=t['muted'], bold=True).pack(side='left')
                app.badge(top, status_label, tone=status_tone).pack(side='right')
                if last.get('error'):
                    app.label(card, last['error'], size=9, color=t['err_fg'], wraplength=780, justify='left').pack(anchor='w', pady=(6, 0))
            if last_summary:
                app.label(card, summary_text(last_summary), size=9, color=t['ink_secondary'], wraplength=780, justify='left').pack(anchor='w', pady=(6, 0))

        if not core_ready:
            self.show_downloads(app.main)

    def show_downloads(self, parent):
        app = self.app
        t = app.theme
        outer, body = app.card(parent, padx=18, pady=14)
        outer.pack(fill='x', pady=(0, 14))
        app.label(body, '官方客户端与核心下载', 12, bold=True).pack(anchor='w')
        app.label(
            body,
            '还没有安装代理客户端？可从以下官方 GitHub 发布页下载，安装后回到“设置”选择主程序或核心文件。',
            size=9,
            color=t['muted'],
            wraplength=760,
            justify='left',
        ).pack(anchor='w', pady=(4, 10))
        row = tk.Frame(body, bg=t['surface'])
        row.pack(fill='x')
        for client, url in DOWNLOADS.items():
            app.button(row, client, lambda url=url: webbrowser.open(url)).pack(side='left', padx=(0, 8))
        app.flow(row)
