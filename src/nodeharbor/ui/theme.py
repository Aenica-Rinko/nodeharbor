"""Aceternity & Uiverse inspired theme tokens, ttk styling, and visual primitives."""
from __future__ import annotations

import os
import sys
import tkinter as tk
from tkinter import ttk

THEMES: dict[str, dict[str, str]] = {
    'obsidian': {
        'name': 'obsidian',
        'label': '暗夜黑曜',
        'toggle_label': '☀ 切换浅色',
        'dark': '1',
        # Canvas & surface elevation ladder
        'bg': '#090D16',
        'sidebar': '#0D1321',
        'surface': '#111827',
        'surface_alt': '#162033',
        'surface_hover': '#1C2840',
        'input_bg': '#0B111E',
        'table_head': '#151F32',
        'table_odd': '#111827',
        'table_even': '#141D2F',
        'table_select_bg': '#1E2D52',
        'table_select_fg': '#A5B4FC',
        # Borders & dividers
        'border': '#1E293B',
        'border_strong': '#334155',
        'border_glow': '#6366F1',
        'divider': '#1B2538',
        # Typography
        'ink': '#F1F5F9',
        'ink_secondary': '#CBD5E1',
        'muted': '#8B9BB4',
        'disabled_fg': '#52607A',
        # Brand & luminous accents
        'accent': '#6366F1',
        'accent_hover': '#4F46E5',
        'accent_active': '#4338CA',
        'accent_fg': '#FFFFFF',
        'accent_soft': '#1A2246',
        'accent_text': '#A5B4FC',
        'beam_start': '#38BDF8',
        'beam_mid': '#6366F1',
        'beam_end': '#A855F7',
        # Secondary / Ghost / Danger button tokens
        'btn_bg': '#182235',
        'btn_hover': '#22304A',
        'btn_active': '#2A3B5B',
        'btn_fg': '#E2E8F0',
        'btn_border': '#2A3852',
        'danger_bg': '#3B1120',
        'danger_hover': '#54182D',
        'danger_fg': '#FDA4AF',
        'danger_border': '#881337',
        # Nav active
        'nav_active_bg': '#16213E',
        'nav_hover_bg': '#131C30',
        'nav_active_fg': '#E0E7FF',
        'nav_indicator': '#6366F1',
        # Semantic pills (bg, fg, border)
        'ok_bg': '#063326',
        'ok_fg': '#34D399',
        'ok_border': '#065F46',
        'warn_bg': '#382006',
        'warn_fg': '#FBBF24',
        'warn_border': '#78350F',
        'err_bg': '#3B0F1E',
        'err_fg': '#FB7185',
        'err_border': '#881337',
        'info_bg': '#0C2B47',
        'info_fg': '#38BDF8',
        'info_border': '#075985',
        'neutral_bg': '#182235',
        'neutral_fg': '#94A3B8',
        'neutral_border': '#2B3A54',
        # Scrollbar & progressbar
        'scroll_bg': '#24314A',
        'scroll_trough': '#0C1220',
        'progress_trough': '#182235',
        'progress_fill': '#6366F1',
        # Footer
        'footer_bg': '#0B101C',
        'footer_border': '#1A2438',
    },
    'daylight': {
        'name': 'daylight',
        'label': '晨光晴岚',
        'toggle_label': '☾ 切换深色',
        'dark': '0',
        # Canvas & surface elevation ladder
        'bg': '#F3F6FC',
        'sidebar': '#FFFFFF',
        'surface': '#FFFFFF',
        'surface_alt': '#F8FAFD',
        'surface_hover': '#EEF2FA',
        'input_bg': '#FFFFFF',
        'table_head': '#F1F5FB',
        'table_odd': '#FFFFFF',
        'table_even': '#F8FAFE',
        'table_select_bg': '#E0E7FF',
        'table_select_fg': '#3730A3',
        # Borders & dividers
        'border': '#DCE3F0',
        'border_strong': '#C2CDE0',
        'border_glow': '#4F46E5',
        'divider': '#E5EBF5',
        # Typography
        'ink': '#0F172A',
        'ink_secondary': '#334155',
        'muted': '#5B6B82',
        'disabled_fg': '#94A3B8',
        # Brand & luminous accents
        'accent': '#4F46E5',
        'accent_hover': '#4338CA',
        'accent_active': '#3730A3',
        'accent_fg': '#FFFFFF',
        'accent_soft': '#EEF2FF',
        'accent_text': '#4338CA',
        'beam_start': '#0EA5E9',
        'beam_mid': '#4F46E5',
        'beam_end': '#8B5CF6',
        # Secondary / Ghost / Danger button tokens
        'btn_bg': '#EDF1F9',
        'btn_hover': '#E1E8F5',
        'btn_active': '#D4DFEE',
        'btn_fg': '#1E293B',
        'btn_border': '#CFD9EA',
        'danger_bg': '#FFF1F2',
        'danger_hover': '#FFE4E6',
        'danger_fg': '#BE123C',
        'danger_border': '#FECDD3',
        # Nav active
        'nav_active_bg': '#EEF2FF',
        'nav_hover_bg': '#F4F7FC',
        'nav_active_fg': '#3730A3',
        'nav_indicator': '#4F46E5',
        # Semantic pills (bg, fg, border)
        'ok_bg': '#ECFDF5',
        'ok_fg': '#047857',
        'ok_border': '#A7F3D0',
        'warn_bg': '#FFFBEB',
        'warn_fg': '#B45309',
        'warn_border': '#FDE68A',
        'err_bg': '#FFF1F2',
        'err_fg': '#BE123C',
        'err_border': '#FECDD3',
        'info_bg': '#F0F9FF',
        'info_fg': '#0369A1',
        'info_border': '#BAE6FD',
        'neutral_bg': '#F1F5F9',
        'neutral_fg': '#475569',
        'neutral_border': '#CBD5E1',
        # Scrollbar & progressbar
        'scroll_bg': '#C7D2E4',
        'scroll_trough': '#EEF2F8',
        'progress_trough': '#E2E8F4',
        'progress_fill': '#4F46E5',
        # Footer
        'footer_bg': '#FFFFFF',
        'footer_border': '#DCE3F0',
    },
}

DEFAULT_THEME = 'obsidian'


def legacy_theme(name: str | None) -> str:
    if name == 'system' and os.name == 'nt':
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r'Software\Microsoft\Windows\CurrentVersion\Themes\Personalize') as key:
                return 'daylight' if winreg.QueryValueEx(key, 'AppsUseLightTheme')[0] else 'obsidian'
        except OSError:
            pass
    return {'graphite': 'obsidian', 'ocean': 'obsidian', 'paper': 'daylight', 'sage': 'daylight'}.get(
        name, name if name in THEMES else DEFAULT_THEME)


def get_theme(name: str | None) -> dict[str, str]:
    return THEMES[legacy_theme(name)]


def apply_window_chrome(window: tk.Misc, theme: dict[str, str]) -> None:
    """Apply native Windows dark/light titlebar attribute and frozen app icon when available."""
    if os.name != 'nt':
        return
    if getattr(sys, 'frozen', False) and sys.executable.lower().endswith('.exe'):
        try:
            window.iconbitmap(default=sys.executable)
        except Exception:
            pass
    try:
        import ctypes
        window.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(window.winfo_id()) or window.winfo_id()
        dark = ctypes.c_int(1 if theme.get('dark') == '1' else 0)
        for attr in (20, 19):
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                hwnd, attr, ctypes.byref(dark), ctypes.sizeof(dark)
            )
    except Exception:
        pass


def configure_styles(root: tk.Misc, theme: dict[str, str], scale: float = 1.0) -> None:
    """Configure ttk theme styles to match the active palette cleanly."""
    root.configure(bg=theme['bg'])
    root.option_add('*Font', ('Microsoft YaHei UI', 10))
    root.option_add('*TCombobox*Listbox.background', theme['surface'])
    root.option_add('*TCombobox*Listbox.foreground', theme['ink'])
    root.option_add('*TCombobox*Listbox.selectBackground', theme['table_select_bg'])
    root.option_add('*TCombobox*Listbox.selectForeground', theme['table_select_fg'])

    style = ttk.Style(root)
    style.theme_use('clam')
    style.configure(
        'Treeview',
        background=theme['surface'],
        fieldbackground=theme['surface'],
        foreground=theme['ink'],
        bordercolor=theme['surface'],
        lightcolor=theme['surface'],
        darkcolor=theme['surface'],
        rowheight=round(34 * scale),
        borderwidth=0,
        relief='flat',
        font=('Microsoft YaHei UI', 10),
    )
    style.configure(
        'Treeview.Heading',
        background=theme['table_head'],
        foreground=theme['muted'],
        bordercolor=theme['border'],
        lightcolor=theme['table_head'],
        darkcolor=theme['table_head'],
        padding=(10, 8),
        relief='flat',
        font=('Microsoft YaHei UI', 9, 'bold'),
    )
    style.map(
        'Treeview.Heading',
        background=[('active', theme['surface_hover'])],
        foreground=[('active', theme['ink'])],
    )
    style.map(
        'Treeview',
        background=[('selected', theme['table_select_bg'])],
        foreground=[('selected', theme['table_select_fg'])],
    )
    style.configure(
        'TEntry',
        padding=(10, 7),
        fieldbackground=theme['input_bg'],
        foreground=theme['ink'],
        insertcolor=theme['ink'],
        bordercolor=theme['border_strong'],
        lightcolor=theme['border_strong'],
        darkcolor=theme['border_strong'],
    )
    style.map(
        'TEntry',
        bordercolor=[('focus', theme['border_glow']), ('disabled', theme['border'])],
        lightcolor=[('focus', theme['border_glow'])],
        darkcolor=[('focus', theme['border_glow'])],
        fieldbackground=[('disabled', theme['surface_alt'])],
        foreground=[('disabled', theme['disabled_fg'])],
    )
    style.configure(
        'TCombobox',
        padding=(8, 6),
        fieldbackground=theme['input_bg'],
        background=theme['surface_alt'],
        foreground=theme['ink'],
        arrowcolor=theme['muted'],
        bordercolor=theme['border_strong'],
        lightcolor=theme['border_strong'],
        darkcolor=theme['border_strong'],
    )
    style.map(
        'TCombobox',
        fieldbackground=[('readonly', theme['input_bg']), ('disabled', theme['surface_alt'])],
        foreground=[('readonly', theme['ink']), ('disabled', theme['disabled_fg'])],
        selectbackground=[('readonly', theme['input_bg'])],
        selectforeground=[('readonly', theme['ink'])],
        background=[('active', theme['surface_hover'])],
        bordercolor=[('focus', theme['border_glow'])],
        arrowcolor=[('active', theme['ink'])],
    )
    style.configure('TFrame', background=theme['bg'])
    style.configure('TLabel', background=theme['bg'], foreground=theme['ink'])
    style.configure(
        'TPanedwindow',
        background=theme['bg'],
    )
    style.configure(
        'Sash',
        sashthickness=6,
        gripcount=0,
        background=theme['bg'],
    )
    style.configure(
        'TScrollbar',
        arrowsize=11,
        borderwidth=0,
        relief='flat',
        background=theme['scroll_bg'],
        troughcolor=theme['scroll_trough'],
        bordercolor=theme['scroll_trough'],
        lightcolor=theme['scroll_bg'],
        darkcolor=theme['scroll_bg'],
        arrowcolor=theme['muted'],
    )
    style.map(
        'TScrollbar',
        background=[('active', theme['border_strong']), ('pressed', theme['accent'])],
    )
    style.configure(
        'NodeHarbor.Horizontal.TProgressbar',
        background=theme['progress_fill'],
        troughcolor=theme['progress_trough'],
        lightcolor=theme['progress_fill'],
        darkcolor=theme['progress_fill'],
        bordercolor=theme['border'],
        thickness=8,
    )


def _hex_to_rgb(value: str) -> tuple[int, int, int]:
    value = value.lstrip('#')
    return int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)


def _blend(color_a: str, color_b: str, t: float) -> str:
    r1, g1, b1 = _hex_to_rgb(color_a)
    r2, g2, b2 = _hex_to_rgb(color_b)
    r = round(r1 + (r2 - r1) * t)
    g = round(g1 + (g2 - g1) * t)
    b = round(b1 + (b2 - b1) * t)
    return f'#{r:02x}{g:02x}{b:02x}'


def gradient_beam(parent: tk.Misc, theme: dict[str, str], height: int = 3) -> tk.Canvas:
    """Aceternity-style top luminous gradient beam across featured cards."""
    canvas = tk.Canvas(parent, height=height, bg=theme['surface'], highlightthickness=0, bd=0)

    def redraw(event):
        width = max(event.width, 1)
        canvas.delete('all')
        steps = max(12, min(48, width // 14))
        seg = width / steps
        for i in range(steps):
            t = i / max(steps - 1, 1)
            color = (
                _blend(theme['beam_start'], theme['beam_mid'], t * 2)
                if t <= 0.5
                else _blend(theme['beam_mid'], theme['beam_end'], (t - 0.5) * 2)
            )
            canvas.create_rectangle(i * seg, 0, (i + 1) * seg + 1, height, fill=color, outline='')

    canvas.bind('<Configure>', redraw)
    return canvas


def make_card(
    parent: tk.Misc,
    theme: dict[str, str],
    padx: int = 20,
    pady: int = 16,
    beam: bool = False,
    border: str | None = None,
    bg: str | None = None,
) -> tuple[tk.Frame, tk.Frame]:
    """Framed elevated card with crisp 1px border and optional top gradient beam.

    Returns (outer_frame, inner_body_frame).
    """
    surface = bg or theme['surface']
    outer = tk.Frame(
        parent,
        bg=surface,
        highlightthickness=1,
        highlightbackground=border or theme['border'],
        highlightcolor=theme['border_glow'],
    )
    if beam:
        gradient_beam(outer, theme, height=3).pack(fill='x')
    body = tk.Frame(outer, bg=surface, padx=padx, pady=pady)
    body.pack(fill='both', expand=True)
    return outer, body


def make_badge(parent: tk.Misc, text: str, theme: dict[str, str], tone: str = 'neutral') -> tk.Frame:
    """Pill-style semantic status badge."""
    bg = theme.get(f'{tone}_bg', theme['neutral_bg'])
    fg = theme.get(f'{tone}_fg', theme['neutral_fg'])
    border = theme.get(f'{tone}_border', theme['neutral_border'])
    pill = tk.Frame(parent, bg=bg, highlightthickness=1, highlightbackground=border, padx=9, pady=3)
    tk.Label(pill, text=text, bg=bg, fg=fg, font=('Microsoft YaHei UI', 9, 'bold')).pack()
    return pill


def style_button(button: tk.Button, theme: dict[str, str], variant: str = 'secondary') -> tk.Button:
    """Apply Uiverse/Aceternity-inspired hover border and crisp surface feedback to a tk.Button."""
    if variant == 'primary':
        bg, hover, active = theme['accent'], theme['accent_hover'], theme['accent_active']
        fg, border, hover_border = theme['accent_fg'], theme['accent'], theme['beam_start']
    elif variant == 'danger':
        bg, hover, active = theme['danger_bg'], theme['danger_hover'], theme['danger_hover']
        fg, border, hover_border = theme['danger_fg'], theme['danger_border'], theme['err_fg']
    elif variant == 'ghost':
        bg, hover, active = theme['surface_alt'], theme['surface_hover'], theme['btn_active']
        fg, border, hover_border = theme['ink_secondary'], theme['border_strong'], theme['border_glow']
    else:
        bg, hover, active = theme['btn_bg'], theme['btn_hover'], theme['btn_active']
        fg, border, hover_border = theme['btn_fg'], theme['btn_border'], theme['border_glow']

    button.configure(
        relief='flat',
        bd=0,
        cursor='hand2',
        padx=13,
        pady=7,
        takefocus=True,
        highlightthickness=1,
        highlightbackground=border,
        highlightcolor=theme['border_glow'],
        bg=bg,
        fg=fg,
        activebackground=active,
        activeforeground=fg,
        disabledforeground=theme['disabled_fg'],
    )

    def on_enter(_):
        if str(button.cget('state')) != 'disabled':
            button.configure(bg=hover, highlightbackground=hover_border)

    def on_leave(_):
        if str(button.cget('state')) != 'disabled':
            button.configure(bg=bg, highlightbackground=border)

    for sequence, binding in getattr(button, '_theme_bindings', ()):
        button.unbind(sequence, binding)
        if button.tk.call('info', 'commands', binding):
            button.deletecommand(binding)
    button._theme_bindings = (
        ('<Enter>', button.bind('<Enter>', on_enter, add='+')),
        ('<Leave>', button.bind('<Leave>', on_leave, add='+')),
    )
    return button


def style_text(widget: tk.Text, theme: dict[str, str], bg: str | None = None, fg: str | None = None) -> tk.Text:
    """Apply crisp theme colors to tk.Text widgets."""
    surface = bg or theme['surface']
    widget.configure(
        bg=surface,
        fg=fg or theme['ink_secondary'],
        insertbackground=theme['ink'],
        selectbackground=theme['table_select_bg'],
        selectforeground=theme['table_select_fg'],
        highlightthickness=1,
        highlightbackground=theme['border'],
        highlightcolor=theme['border_glow'],
        relief='flat',
        bd=0,
    )
    return widget


def configure_tree_tags(tree: ttk.Treeview, theme: dict[str, str]) -> None:
    """Attach zebra striping and semantic row tags to a Treeview."""
    tree.tag_configure('odd', background=theme['table_odd'])
    tree.tag_configure('even', background=theme['table_even'])
    tree.tag_configure('ok', foreground=theme['ok_fg'])
    tree.tag_configure('warn', foreground=theme['warn_fg'])
    tree.tag_configure('err', foreground=theme['err_fg'])
    tree.tag_configure('info', foreground=theme['info_fg'])
    tree.tag_configure('muted', foreground=theme['muted'])
