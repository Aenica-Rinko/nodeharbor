"""Authenticated, loopback-only HTTP interface sharing an origin with the UI."""
from __future__ import annotations

import hmac
import json
import mimetypes
import re
import secrets
import threading
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

from ..config import load_settings
from ..storage import AppError

WEB_ROOT = Path(__file__).resolve().parents[1] / 'web'
CSP = ("default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; "
       "object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'")
STATIC = re.compile(r'(?:[a-zA-Z0-9_/-]+)\.(?:js|css|svg)')
READ_API = frozenset(('state', 'activity', 'sources', 'nodes', 'exports', 'settings', 'task/result'))
WRITE_API = frozenset(('task/start', 'task/cancel', 'sources', 'settings', 'theme', 'notice/dismiss',
                      'node/copy', 'export/copy', 'subscription'))
MAX_BODY = 128 * 1024


def json_bytes(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(',', ':')).encode('utf-8')


def token_matches(provided, expected):
    return len(provided) == len(expected) and provided.isascii() and hmac.compare_digest(provided, expected)


class LoopbackServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, state, web_root):
        self.state = state
        self.web_root = web_root.resolve()
        self.token = secrets.token_urlsafe(32)
        self.streams = threading.BoundedSemaphore(4)
        self.stopping = threading.Event()
        super().__init__(('127.0.0.1', 0), Handler)
        self.authority = f'127.0.0.1:{self.server_port}'
        self.origin = f'http://{self.authority}'
        self.cookie = f'nodeharbor_session_{self.server_port}'
        self.thread = threading.Thread(target=self.serve_forever, name='nodeharbor-web-http', daemon=True)

    def start(self):
        self.thread.start()
        return self

    def close(self):
        self.stopping.set()
        try:
            self.state.close()
        finally:
            self.shutdown()
            self.server_close()
            self.thread.join()


class Handler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def setup(self):
        super().setup()
        self.connection.settimeout(8)

    def log_message(self, *_):
        pass

    def parse_request(self):
        if not super().parse_request():
            return False
        origins = self.headers.get_all('Origin', [])
        if (self.headers.get_all('Host', []) != [self.server.authority]
                or (self.command != 'GET' and origins and origins != [self.server.origin])):
            self._json(403, {'error': '请求来源无效。'})
            return False
        return True

    def end_headers(self):
        self.send_header('Content-Security-Policy', CSP)
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Referrer-Policy', 'no-referrer')
        super().end_headers()

    def _respond(self, status, content, mime, cookie=None):
        self.close_connection = True
        self.send_response(status)
        self.send_header('Content-Type', mime)
        self.send_header('Content-Length', str(len(content)))
        self.send_header('Connection', 'close')
        if cookie:
            self.send_header('Set-Cookie', cookie)
        self.end_headers()
        if self.command != 'HEAD':
            self.wfile.write(content)

    def _json(self, status, body):
        self._respond(status, json_bytes(body), 'application/json; charset=utf-8')

    def do_GET(self):
        self._dispatch()

    do_HEAD = do_POST = do_PUT = do_PATCH = do_DELETE = do_OPTIONS = do_GET

    def _dispatch(self):
        try:
            self._route()
        except (ConnectionError, TimeoutError):
            self.close_connection = True

    def _route(self):
        server = self.server
        if server.stopping.is_set():
            self._json(503, {'error': '应用正在关闭。'})
            return
        try:
            target = urlsplit(self.path)
            path = unquote(target.path, errors='strict')
            if target.scheme or target.netloc or target.query or target.fragment or any(
                    part in ('.', '..') for part in path.split('/')) or '\\' in path:
                raise ValueError()
        except (ValueError, UnicodeError):
            self._json(404, {'error': '资源不存在。'})
            return
        if path.startswith('/api/'):
            endpoint = path[5:]
            if endpoint == 'events' and self.command == 'GET':
                self._stream()
                return
            headers = self.headers.get_all('X-NodeHarbor-Token', [])
            if len(headers) != 1 or not token_matches(headers[0], server.token):
                self._json(403, {'error': '应用会话无效。'})
                return
            self._api(endpoint)
        elif self.command in ('GET', 'HEAD'):
            self._static(path)
        else:
            self._json(405, {'error': '请求方法无效。'})

    def _api(self, endpoint):
        try:
            if self.command == 'GET' and endpoint in READ_API:
                value = self.server.state.query(endpoint)
            elif self.command == 'POST' and endpoint in WRITE_API:
                length_values = self.headers.get_all('Content-Length', [])
                if (len(length_values) != 1 or not re.fullmatch(r'[0-9]{1,6}', length_values[0])
                        or self.headers.get('Transfer-Encoding')
                        or self.headers.get_content_type() != 'application/json'):
                    self._json(400, {'error': '需要有效的 JSON 请求。'})
                    return
                length = int(length_values[0])
                if length > MAX_BODY:
                    self._json(413, {'error': '请求内容过长。'})
                    return
                body = json.loads(self.rfile.read(length).decode('utf-8'))
                if not isinstance(body, dict):
                    raise ValueError()
                value = self.server.state.command(endpoint, body)
            else:
                self._json(404, {'error': '接口不存在。'})
                return
            self._json(200, value)
        except AppError as error:
            self._json(409, {'error': str(error)})
        except (ValueError, UnicodeError, RecursionError):
            self._json(400, {'error': '请求格式无效。'})
        except OSError:
            self._json(503, {'error': '无法访问本机应用数据。'})

    def _static(self, path):
        bootstrap = path in ('/', '/index.html')
        name = 'index.html' if bootstrap else path.removeprefix('/')
        if not bootstrap and not STATIC.fullmatch(name):
            self._json(404, {'error': '资源不存在。'})
            return
        root = self.server.web_root
        try:
            file = (root / name).resolve()
            if not file.is_relative_to(root) or not file.is_file():
                raise FileNotFoundError()
            content = file.read_bytes()
        except (OSError, ValueError, RuntimeError):
            self._json(404, {'error': '资源不存在。'})
            return
        mime = {'js': 'text/javascript', 'css': 'text/css', 'svg': 'image/svg+xml'}.get(
            file.suffix.removeprefix('.'), mimetypes.guess_type(file.name)[0] or 'application/octet-stream')
        cookie = None
        if bootstrap:
            try:
                theme = load_settings(self.server.state.paths)['ui']['theme']
            except (AppError, OSError):
                theme = 'system'
            scheme = 'light dark' if theme == 'system' else 'dark' if theme in ('graphite', 'ocean') else 'light'
            content = (content.replace(b'NH_BOOTSTRAP_TOKEN', self.server.token.encode('ascii'))
                       .replace(b'data-theme="system"', f'data-theme="{theme}"'.encode('ascii'), 1)
                       .replace(b'name="color-scheme" content="light dark"',
                                f'name="color-scheme" content="{scheme}"'.encode('ascii'), 1))
            cookie = (f'{self.server.cookie}={self.server.token}; Path=/api/events; '
                      'HttpOnly; SameSite=Strict')
            mime = 'text/html'
        self._respond(200, content, f'{mime}; charset=utf-8', cookie)

    def _stream(self):
        server = self.server
        try:
            cookies = SimpleCookie(self.headers.get('Cookie', ''))
            token = cookies[server.cookie].value
        except (KeyError, CookieError):
            token = ''
        if not token_matches(token, server.token):
            self._json(403, {'error': '应用会话无效。'})
            return
        origins = self.headers.get_all('Origin', [])
        if origins and origins != [server.origin]:
            self._json(403, {'error': '请求来源无效。'})
            return
        if not server.streams.acquire(blocking=False):
            self._json(503, {'error': '活动流连接数已达上限。'})
            return
        self.close_connection = True
        try:
            self.send_response(200)
            self.send_header('Content-Type', 'text/event-stream; charset=utf-8')
            self.send_header('Connection', 'close')
            self.end_headers()
            cursor_header = self.headers.get('Last-Event-ID', '')
            cursor = int(cursor_header) if re.fullmatch(r'[0-9]{1,18}', cursor_header) else None
            while not server.stopping.is_set() and not server.state.closed:
                batch = server.state.event_batch(cursor)
                if not batch:
                    self.wfile.write(b': heartbeat\n\n')
                for cursor, kind, data in batch:
                    self.wfile.write(f'id: {cursor}\nevent: {kind}\ndata: '.encode('ascii')
                                     + json_bytes(data) + b'\n\n')
                self.wfile.flush()
        finally:
            server.streams.release()


def start_server(state, web_root=WEB_ROOT):
    return LoopbackServer(state, web_root).start()
