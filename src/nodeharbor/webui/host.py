"""Windows WebView2 host. Kept separate from the headless HTTP and state layers."""
from __future__ import annotations

import ctypes
import json
import os
import re
import tempfile
import threading
import webbrowser
from urllib.parse import urlsplit

from ..config import load_settings, window_settings
from ..storage import AppError
from ..ui.theme import legacy_theme
from .server import start_server, token_matches
from .state import OFFICIAL, WebState

TITLE = 'NodeHarbor · 节点港'
REPOSITORY = re.compile(r'https://github\.com/[A-Za-z0-9][A-Za-z0-9_.-]*/[A-Za-z0-9_.-]+')
UNAVAILABLE = '无法启动 Microsoft Edge WebView2。将打开兼容界面。可安装 WebView2 Runtime 后重试，或用 --legacy-ui 直接打开兼容界面。'


def show_error(title, message):
    if os.name == 'nt':
        ctypes.windll.user32.MessageBoxW(None, message, title, 0x30)
    else:
        import sys
        print(f'{title}：{message}', file=sys.stderr)


class DesktopBridge:
    """Handle only explicit, authenticated WebView2 messages from our own document."""
    def __init__(self, server, webview):
        self.server = server
        self.webview = webview
        self.window = None
        self.browser = None
        self.authorized_exit = False
        self.close_prompt = False
        self.draft_dirty = False
        self.ready = threading.Event()
        self.geometry = None

    def _same_document(self, uri):
        return uri in (self.server.origin + '/', self.server.origin + '/index.html')

    def attach(self, dark):
        form = self.window.native
        self.browser = form.webview
        # The pywebview generic RPC reply uses eval. Direct WebView2 messaging
        # permits a strict script policy and authenticates the message's Source.
        self.browser.WebMessageReceived -= form.browser.on_script_notify
        self.browser.WebMessageReceived += self.receive
        self.browser.NavigationStarting += self.navigation
        self.browser.CoreWebView2InitializationCompleted += self.initialized
        self._titlebar(dark)
        if self.window.initial_x is not None:
            from System.Drawing import Point
            from System.Windows.Forms import Screen
            bounds = form.Bounds
            if not any(screen.WorkingArea.IntersectsWith(bounds) for screen in Screen.AllScreens):
                work = Screen.PrimaryScreen.WorkingArea
                form.Location = Point(work.X + max(0, (work.Width - bounds.Width) // 2),
                                      work.Y + max(0, (work.Height - bounds.Height) // 2))

    def initialized(self, sender, args):
        if args.IsSuccess:
            core = sender.CoreWebView2
            core.NewWindowRequested -= self.window.native.browser.on_new_window_request
            core.NewWindowRequested += self.block_popup

    @staticmethod
    def block_popup(_sender, args):
        args.Handled = True

    def navigation(self, _sender, args):
        if not self._same_document(str(args.Uri)):
            args.Cancel = True

    def receive(self, _sender, args):
        if not self._same_document(str(args.Source)):
            return
        raw = str(args.get_WebMessageAsJson())
        if len(raw) > 24_000_000:
            return
        try:
            message = json.loads(raw)
            if not isinstance(message, dict):
                return
            token, request_id = message.get('token'), message.get('id')
            if not isinstance(token, str) or not token_matches(token, self.server.token) or type(request_id) is not int:
                return
            value = self.dispatch(message.get('operation'), message.get('args'))
            response = {'id': request_id, 'value': value}
        except AppError as error:
            response = {'id': request_id, 'error': str(error)}
        except (ValueError, TypeError, RecursionError):
            return
        except Exception:
            response = {'id': request_id, 'error': '无法完成此桌面操作。'}
        core = self.browser.CoreWebView2
        if core is not None:
            core.PostWebMessageAsJson(json.dumps(response, ensure_ascii=False))

    def dispatch(self, operation, arguments):
        if not isinstance(arguments, list) or len(arguments) != 1:
            raise AppError('桌面操作参数无效。')
        value = arguments[0]
        if operation == 'titlebar' and type(value) is bool:
            self._titlebar(value)
            self.ready.set()
        elif operation == 'dirty' and type(value) is bool:
            self.draft_dirty = value
        elif operation == 'clipboard' and isinstance(value, str) and 0 < len(value) <= 8_000_000:
            from System.Windows.Forms import Clipboard
            Clipboard.SetText(value)
        elif operation == 'choose' and value in ('core', 'directory'):
            # WebMessageReceived is dispatched on the native STA UI thread.
            dialog = self.webview.FileDialog
            result = self.window.create_file_dialog(
                dialog.OPEN if value == 'core' else dialog.FOLDER,
                directory=str(self.server.state.paths.root),
                file_types=('客户端或检测核心 (*.exe)',) if value == 'core' else ())
            return result[0] if result else None
        elif operation == 'open_export' and isinstance(value, str):
            self._open_export(value)
        elif operation == 'open_external' and isinstance(value, str):
            if value not in OFFICIAL.values() and not REPOSITORY.fullmatch(value):
                raise AppError('只能从桌面窗口打开公开 GitHub 仓库和官方下载。')
            if any(part in ('.', '..') for part in urlsplit(value).path.split('/')):
                raise AppError('仓库地址无效。')
            threading.Thread(target=webbrowser.open, args=(value,), daemon=True).start()
        elif operation == 'close_request' and type(value) is bool:
            if not self.close_prompt:
                raise AppError('窗口没有待确认的关闭请求。')
            self.close_prompt = False
            if value:
                self.authorized_exit = True
                from System import Action
                self.window.native.BeginInvoke(Action(self.window.destroy))
        else:
            raise AppError('桌面操作无效。')
        return None

    def _open_export(self, value):
        state = self.server.state
        if value == 'diagnostics':
            folder = state.paths.logs / 'diagnostics'
        elif value == 'root':
            folder = state.paths.export_root
        elif value in OFFICIAL:
            folder = state.export_file(value)[0].parent
        else:
            raise AppError('未知的导出目录。')
        if not folder.is_dir() or folder.resolve() != folder:
            raise AppError('目录尚未生成或已被重定向。')
        os.startfile(folder)

    def _titlebar(self, dark):
        form = self.window.native
        value = ctypes.c_int(int(dark))
        try:
            hwnd = ctypes.c_void_p(form.Handle.ToInt64())
            for attribute in (20, 19):
                if ctypes.windll.dwmapi.DwmSetWindowAttribute(
                        hwnd, attribute, ctypes.byref(value), ctypes.sizeof(value)) == 0:
                    break
        except OSError:
            pass

    def closing(self):
        state = self.server.state
        if not self.authorized_exit and (state.busy or self.draft_dirty):
            if not self.close_prompt:
                self.close_prompt = True
                detail = json.dumps({'busy': state.busy, 'dirty': self.draft_dirty})
                script = 'window.dispatchEvent(new CustomEvent("nodeharbor-close-request",{detail:' + detail + '}))'
                threading.Thread(target=self.window.run_js, args=(script,), daemon=True).start()
            return False
        form = self.window.native
        mode = str(form.WindowState)
        bounds = form.Bounds if mode == 'Normal' else form.RestoreBounds
        scale = max(form.DeviceDpi, 96) / 96
        self.geometry = window_settings(dict(width=round(bounds.Width / scale), height=round(bounds.Height / scale),
                                             x=round(bounds.X / scale), y=round(bounds.Y / scale),
                                             maximized=mode == 'Maximized'))
        return True


def run_desktop(paths, probe=None):
    """Return false if the modern host cannot initialize, enabling a Tk fallback."""
    try:
        import webview
        from webview.platforms import winforms
        if winforms.renderer != 'edgechromium':
            return False
    except Exception:
        return False
    state = WebState(paths)
    server = start_server(state)
    bridge = DesktopBridge(server, webview)
    failed = threading.Event()
    probe_errors = []
    try:
        try:
            ui = load_settings(paths)['ui']
        except (AppError, OSError):
            ui = {'theme': 'system', 'window': window_settings(None)}
        preference = ui['theme']
        dark = legacy_theme(preference) == 'obsidian'
        background = {'ocean': '#111927', 'sage': '#EEF4F0'}.get(preference, '#1C1E22' if dark else '#F3F5F8')
        webview.settings.update(ALLOW_FILE_URLS=False, OPEN_EXTERNAL_LINKS_IN_BROWSER=False)
        bridge.window = window = webview.create_window(
            TITLE, server.origin + '/', background_color=background, min_size=(640, 480),
            text_select=True, **ui['window'])
        window.events.before_show += lambda: bridge.attach(dark)
        window.events.closing += bridge.closing
        closed = threading.Event()
        window.events.closed += closed.set

        def after_start():
            # Guard against an installed but unusable WebView2 runtime.
            for _ in range(120):
                if bridge.ready.wait(0.1):
                    if probe is not None:
                        try:
                            probe(window, server)
                        except Exception as error:
                            probe_errors.append(error)
                        finally:
                            bridge.authorized_exit = True
                            window.destroy()
                    return
                if closed.is_set():
                    return
            failed.set()
            bridge.authorized_exit = True
            window.destroy()

        # InPrivate WebView2 data has its own temporary directory per process.
        with tempfile.TemporaryDirectory(prefix='nodeharbor-webview-') as profile:
            try:
                webview.start(after_start, gui='edgechromium', private_mode=True, storage_path=profile)
            except Exception:
                if bridge.ready.is_set():
                    raise
                failed.set()
    finally:
        server.close()
    if bridge.geometry is not None and probe is None and not failed.is_set():
        try:
            state.save_window(bridge.geometry)
        except (AppError, OSError):
            pass
    if probe_errors:
        raise probe_errors[0]
    return not failed.is_set()
