from http.client import HTTPConnection
import json
import os
import threading
import time

import pytest

from nodeharbor import __version__
from nodeharbor.config import load_settings
from nodeharbor.node_library import save_library
from nodeharbor.storage import AppError, Paths, write_yaml
from nodeharbor.tasks import TaskControl
from nodeharbor.webui.server import CSP, start_server
from nodeharbor.webui.state import WebState


@pytest.fixture
def web(tmp_path):
    server = start_server(WebState(Paths(tmp_path)))
    yield server
    if server.thread.is_alive():
        server.close()


def response(web, path, body=None, authenticated=True, headers=None):
    client = HTTPConnection('127.0.0.1', web.server_port, timeout=5)
    options = {'X-NodeHarbor-Token': web.token} if authenticated else {}
    options.update(headers or {})
    if body is not None:
        options['Content-Type'] = 'application/json'
    client.request('GET' if body is None else 'POST', path,
                   body=json.dumps(body) if body is not None else None, headers=options)
    return client, client.getresponse()


def request(web, path, body=None, authenticated=True, headers=None):
    client, result = response(web, path, body, authenticated, headers)
    try:
        return result.status, dict(result.getheaders()), result.read()
    finally:
        client.close()


def api(web, path, body=None, status=200):
    actual, _, content = request(web, '/api/' + path, body)
    assert actual == status, content
    return json.loads(content)


def wait_task(web, status='success'):
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        activity = api(web, 'activity')
        if not activity['busy']:
            assert activity['progress']['status'] == status
            return activity
        time.sleep(.02)
    pytest.fail('Task did not finish')


def test_secret_host_origin_and_bootstrap_headers(web):
    status, headers, content = request(web, '/', authenticated=False)
    assert web.server_address[0] == '127.0.0.1'
    assert status == 200 and web.token.encode() in content
    assert len(web.token) == 43
    assert headers['Content-Security-Policy'] == CSP
    assert headers['X-Content-Type-Options'] == 'nosniff'
    assert headers['Cache-Control'] == 'no-store'
    assert 'HttpOnly; SameSite=Strict' in headers['Set-Cookie']
    assert request(web, '/', headers={'Host': 'localhost:' + str(web.server_port)})[0] == 403
    assert request(web, '/api/state', authenticated=False)[0] == 403
    assert request(web, '/api/state', headers={'X-NodeHarbor-Token': 'wrong'})[0] == 403
    assert request(web, '/api/theme', {'theme': 'sage'}, headers={'Origin': 'https://example.invalid'})[0] == 403
    assert request(web, '/api/theme', {'theme': 'sage'}, headers={'Origin': web.origin})[0] == 200
    assert b'data-theme="sage"' in request(web, '/')[2]
    assert request(web, '/api/events')[0] == 403
    assert request(web, '/api/state?token=invalid', authenticated=False)[0] == 404
    assert api(web, 'state')['version'] == __version__


@pytest.mark.parametrize('path', ('/../settings.yaml', '/%2e%2e/config/settings.yaml',
                                '/js%5c..%5csecret.js', '/.env', '/js/app.js:stream', '/webui/state.py'))
def test_static_paths_are_confined(web, path):
    assert request(web, path)[0] == 404
    status, headers, content = request(web, '/js/app.js', authenticated=False)
    assert status == 200 and 'javascript' in headers['Content-Type']
    assert web.token.encode() not in content


def test_static_redirect_cannot_escape_root(tmp_path):
    root = tmp_path / 'web'
    root.mkdir()
    target = tmp_path / 'outside'
    target.mkdir()
    secret = target / 'outside.js'
    secret.write_text('fixture', encoding='utf-8')
    if os.name == 'nt':
        import _winapi
        _winapi.CreateJunction(str(target), str(root / 'redirect'))
    else:
        (root / 'redirect').symlink_to(target, target_is_directory=True)
    server = start_server(WebState(Paths(tmp_path / 'profile')), root)
    try:
        assert request(server, '/redirect/outside.js')[0] == 404
    finally:
        server.close()


def test_inline_source_maintenance_and_search(web, monkeypatch):
    repository = 'example/demo'
    url = 'https://raw.githubusercontent.com/example/demo/main/public.yaml'
    rows = api(web, 'sources')['rows']
    assert len(rows) > 0
    api(web, 'sources', {'operation': 'preset', 'name': '快速'})
    assert api(web, 'sources')['candidate_budget'] == 400
    api(web, 'sources', {'operation': 'add', 'name': repository, 'urls': [url]})
    custom = api(web, 'sources')['rows'][-1]
    assert custom['name'] == repository and custom['custom'] and not custom['enabled']
    assert custom['files'][0]['url'] == url
    api(web, 'sources', {'operation': 'toggle', 'name': repository})
    expected = dict(name=repository, branch='main', enabled=True, urls=[url])
    other = 'https://fixture.pages.dev/subscription'
    api(web, 'sources', {'operation': 'replace', 'name': repository, 'urls': [other], 'expected': expected})
    latest = api(web, 'sources')['rows'][-1]
    assert latest['urls'] == [other] and not latest['enabled'] and 'Cloudflare' in latest['hosting'][0]
    api(web, 'sources', {'operation': 'replace', 'name': repository, 'urls': [], 'expected': expected}, 409)
    api(web, 'sources', {'operation': 'remove', 'name': repository})
    assert repository not in {row['name'] for row in api(web, 'sources')['rows']}
    result = {'repositories': [{'name': repository, 'branch': 'main'}]}
    monkeypatch.setattr('nodeharbor.webui.state.discover', lambda *args: result)
    api(web, 'task/start', {'action': 'search-sources', 'mode': 'search', 'value': 'fixture'})
    wait_task(web)
    assert api(web, 'task/result') == result


def test_settings_theme_draft_conflicts_and_core_check(web, monkeypatch):
    core = web.state.paths.root / 'fixture.exe'
    core.write_bytes(b'fixture executable is never run')
    monkeypatch.setattr('nodeharbor.webui.state.validate_core', lambda *args: 'mihomo')
    model = api(web, 'settings')
    draft = dict(model['fields'], core_path=str(core), core_client='v2rayN', v2rayn_core='mihomo')
    api(web, 'task/start', dict(draft, action='check-core'))
    wait_task(web)
    assert api(web, 'task/result')['checked_core'] == ['v2rayN', str(core), 'mihomo']
    changed = api(web, 'theme', {'theme': 'ocean', 'revision': model['revision']})
    assert changed['revision'] and changed['revision'] != model['revision']
    assert api(web, 'settings', dict(draft, revision=changed['revision']))['next_sources']
    assert api(web, 'settings')['core_ready']
    model = api(web, 'settings')
    external = load_settings(web.state.paths)
    external['fetch']['max_candidates'] = 174
    write_yaml(web.state.paths.config / 'settings.yaml', external)
    changed = api(web, 'theme', {'theme': 'paper', 'revision': model['revision']})
    assert changed['revision'] is None
    api(web, 'settings', dict(draft, revision=model['revision']), 409)
    assert api(web, 'settings')['fields']['max_candidates'] == 174
    assert api(web, 'settings')['fields']['theme'] == 'paper'


def test_node_projection_export_diagnostics_and_subscription(web, monkeypatch):
    node = {'name': '<img src=x onerror=fixture>', 'type': 'ss', 'server': 'example.com',
            'port': 443, 'cipher': 'aes-256-gcm', 'password': 'synthetic-fixture'}
    save_library(web.state.paths, [node], {}, TaskControl())
    state = api(web, 'state')
    assert state['library_count'] == 1 and state['export_pending']
    rows = api(web, 'nodes')['rows']
    assert len(rows) == 1 and rows[0]['name'] == node['name'] and rows[0]['server'] == '••••:443'
    assert node['password'] not in json.dumps(rows)
    assert api(web, 'node/copy', {'id': rows[0]['id'], 'kind': 'server'})['text'] == 'example.com:443'
    assert api(web, 'node/copy', {'id': rows[0]['id'], 'kind': 'uri'})['text'].startswith('ss://')
    monkeypatch.setattr('nodeharbor.pipeline.find_mihomo', lambda *args: pytest.fail('unexpected engine call'))
    settings = load_settings(web.state.paths)
    settings['verification']['core_client'] = 'v2rayN'
    write_yaml(web.state.paths.config / 'settings.yaml', settings)
    api(web, 'task/start', {'action': 'export'})
    wait_task(web)
    assert not api(web, 'state')['export_pending']
    cards = api(web, 'exports')['rows']
    assert [row['client'] for row in cards] == ['v2rayN', 'Clash-Verge-Rev', 'Mihomo']
    assert cards[0]['current'] and all(row['count'] == 1 for row in cards)
    assert api(web, 'export/copy', {'client': 'v2rayN', 'kind': 'links'})['text'].startswith('ss://')
    assert api(web, 'export/copy', {'client': 'v2rayN', 'kind': 'path'})['text'].endswith('free.txt')
    from nodeharbor.subscription import create_server
    monkeypatch.setattr('nodeharbor.webui.state.create_server', lambda paths, _: create_server(paths, 0))
    result = api(web, 'subscription', {'operation': 'address', 'client': 'v2rayN'})
    assert result['running'] and result['address'].endswith('/free.v2ray.base64.txt')
    assert api(web, 'subscription', {'operation': 'stop'}) == {'running': False}
    api(web, 'task/start', {'action': 'diagnostics'})
    wait_task(web)
    result = api(web, 'task/result')
    file = web.state.paths.logs / 'diagnostics' / result['diagnostic']
    assert node['password'] not in file.read_text(encoding='utf-8')


def test_sse_log_progress_cancellation_and_close(web, monkeypatch):
    started = threading.Event()

    def work(paths, action, log, control, full_check=False):
        log('检测核心：mihomo，身份检查通过')
        log('private unsolicited synthetic log text')
        control.emit('protocol', 2, 5, 'private unsolicited synthetic progress text', passed=1)
        started.set()
        while not control.event.wait(.025):
            control.check()
        control.check()

    monkeypatch.setattr('nodeharbor.webui.state.pipeline.execute', work)
    _, headers, _ = request(web, '/')
    client, stream = response(web, '/api/events', authenticated=False,
                              headers={'Cookie': headers['Set-Cookie'].split(';')[0]})
    assert stream.status == 200

    def read_event():
        first = stream.readline()
        assert first.startswith(b'id: ')
        event = stream.readline().decode().removeprefix('event: ').strip()
        data = json.loads(stream.readline().removeprefix(b'data: '))
        assert stream.readline() == b'\n'
        return event, data

    try:
        assert read_event()[0] == 'snapshot'
        api(web, 'task/start', {'action': 'acquire'})
        assert started.wait(2)
        kinds = set()
        for _ in range(10):
            channel, payload = read_event()
            assert 'private unsolicited' not in json.dumps(payload)
            if channel == 'log':
                kinds.add('log')
            if channel == 'activity' and payload['progress']['counters']['passed'] == 1:
                kinds.add('progress')
                break
        assert kinds == {'log', 'progress'}
        api(web, 'task/cancel', {})
        wait_task(web, 'cancelled')
        started.clear()
        api(web, 'task/start', {'action': 'acquire'})
        assert started.wait(2)
        web.close()
        assert not web.thread.is_alive() and not web.state.runner.thread.is_alive()
    finally:
        stream.close()
        client.close()


def test_failed_task_uses_fixed_recovery_notice(web, monkeypatch):
    def fail(*args, **kwargs):
        raise AppError('核心提前退出：fixture-only secret')
    monkeypatch.setattr('nodeharbor.webui.state.pipeline.execute', fail)
    api(web, 'task/start', {'action': 'acquire'})
    activity = wait_task(web, 'failed')
    assert activity['notice']['actions'] == ['core']
    assert 'fixture-only secret' not in json.dumps(activity)
    api(web, 'notice/dismiss', {})
    assert api(web, 'activity')['notice'] is None
