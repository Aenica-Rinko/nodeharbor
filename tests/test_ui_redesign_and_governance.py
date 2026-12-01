"""Regression tests for loopback proxy bypass, dual themes, onboarding stepper, and source governance."""
from __future__ import annotations

import tkinter as tk
import pytest

from nodeharbor.config import DEFAULTS, load_settings
from nodeharbor.desktop import Desktop
from nodeharbor.download_network import is_loopback_url, primary_proxies
from nodeharbor.exporter import publish
from nodeharbor.initialize import initialize
from nodeharbor.node_library import save_library
from nodeharbor.public_sources import GITHUB_POOLS
from nodeharbor.source_plan import source_key
from nodeharbor.storage import AppError, Paths, write_json, write_yaml
from nodeharbor.tasks import TaskControl
from nodeharbor.ui.overview import OverviewPage
from nodeharbor.ui.presentation import onboarding_steps, repeatedly_failing_sources
from nodeharbor.ui.sources import SourcesPage


def _node(name='Example'):
    return {
        'name': name,
        'type': 'ss',
        'server': 'example.com',
        'port': 443,
        'cipher': 'aes-256-gcm',
        'password': 'fixture-only',
    }


@pytest.mark.parametrize('url', [
    'http://127.0.0.1:8080/sub',
    'http://localhost:8199/free.yaml',
    'http://[::1]:9000/test',
])
def test_primary_proxies_bypasses_loopback_even_with_env_or_explicit_proxy(monkeypatch, url):
    monkeypatch.setenv('HTTP_PROXY', 'http://127.0.0.1:7890')
    monkeypatch.setenv('HTTPS_PROXY', 'http://127.0.0.1:7890')
    assert is_loopback_url(url)
    assert primary_proxies(url, {'proxy': 'http://proxy.example.com:8080'}) == {}
    assert primary_proxies(url, {}) == {}


def test_desktop_uses_composition_not_page_mixin_inheritance():
    assert not issubclass(Desktop, OverviewPage)
    assert not issubclass(Desktop, SourcesPage)


def test_onboarding_steps_reflect_workflow_progress():
    empty = dict(library_count=0, export_pending=False, export_dir=None, library_stale=False, export_stale=False, known_failed=0)
    steps = onboarding_steps(empty, core_ready=False, sources_ready=True)
    assert [s['status'] for s in steps] == ['active', 'done', 'pending', 'pending']

    acquired = dict(empty, library_count=5, export_pending=True)
    steps = onboarding_steps(acquired, core_ready=True, sources_ready=True)
    assert [s['status'] for s in steps] == ['done', 'done', 'done', 'active']

    exported = dict(empty, library_count=5, export_pending=False, export_dir='/tmp/gen')
    steps = onboarding_steps(exported, core_ready=True, sources_ready=True)
    assert [s['status'] for s in steps] == ['done', 'done', 'done', 'done']

    stale = dict(exported, library_stale=True)
    steps = onboarding_steps(stale, core_ready=True, sources_ready=True)
    assert steps[2]['status'] == 'warn'


def test_ui_theme_validation_and_live_switch_preserves_settings_draft(tmp_path, monkeypatch):
    paths = Paths(tmp_path)
    initialize(paths)
    assert load_settings(paths)['ui']['theme'] == 'system'

    write_yaml(paths.config / 'settings.yaml', {'ui': {'theme': 'invalid-theme'}})
    with pytest.raises(AppError, match='ui.theme'):
        load_settings(paths)

    write_yaml(paths.config / 'settings.yaml', {**DEFAULTS, 'ui': {'theme': 'obsidian'}})
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip('Display unavailable')
    root.withdraw()
    app = Desktop(root, paths)
    try:
        assert app.theme_name == 'obsidian'
        app.show('settings')
        app.port_value.set('12345')
        app.core_path.set('unsaved-Mihomo.exe')
        app.core_client_value.set('v2rayN')
        app.change_core_client()
        app.v2rayn_core_value.set('mihomo')
        app.auto_local_proxy_value.set(False)
        app.toggle_theme()
        assert app.theme_name == 'daylight'
        assert load_settings(paths)['ui']['theme'] == 'paper'
        assert app.port_value.get() == '12345'
        assert app.core_client_value.get() == 'v2rayN'
        assert app.v2rayn_core_value.get() == 'mihomo'
        assert app.core_profiles['Mihomo'] == 'unsaved-Mihomo.exe'
        assert not app.auto_local_proxy_value.get()
        assert load_settings(paths)['subscription']['port'] == DEFAULTS['subscription']['port']
        app.core_profiles['Mihomo'] = ''
        app.save_settings()
        assert load_settings(paths)['subscription']['port'] == 12345

        app.port_value.set('12346')
        external = load_settings(paths)
        external['subscription']['port'] = 12347
        write_yaml(paths.config / 'settings.yaml', external)
        app.set_theme('obsidian')
        assert app.theme_name == 'obsidian'
        assert load_settings(paths)['ui']['theme'] == 'graphite'
        assert app.port_value.get() == '12346'
        errors = []
        monkeypatch.setattr('nodeharbor.ui.settings.messagebox.showerror', lambda title, message, **_: errors.append(message))
        app.save_settings()
        assert errors and '另一项操作修改' in errors[0]
        assert load_settings(paths)['subscription']['port'] == 12347
    finally:
        app.close()


def test_disable_failing_sources_preserves_healthy_sources_library_and_exports(tmp_path):
    paths = Paths(tmp_path)
    initialize(paths)
    healthy_name, healthy_url = GITHUB_POOLS[0]
    failing_name, failing_url = GITHUB_POOLS[1]
    custom_url = 'https://raw.githubusercontent.com/example/badpool/main/sub.yaml'

    settings = load_settings(paths)
    settings['fetch'].update(
        github_sources=[healthy_name, failing_name],
        node_pools=[{'name': 'example/badpool', 'branch': 'main', 'enabled': True, 'urls': [custom_url]}],
    )
    write_yaml(paths.config / 'settings.yaml', settings)

    report = save_library(paths, [_node()], {}, TaskControl())
    publish(paths, [_node()], report)
    protected = {
        p: p.read_bytes()
        for folder in (paths.data / 'library', paths.exports)
        for p in folder.rglob('*')
        if p.is_file()
    }

    health = {
        source_key(healthy_url): {'failures': 0, 'status': '成功'},
        source_key(failing_url): {'failures': 4, 'failure_reason': '下载失败'},
        source_key(custom_url): {'failures': 3, 'failure_reason': '下载失败'},
    }
    write_json(paths.data / 'source-cache/health.json', health)

    fb, fc = repeatedly_failing_sources(
        GITHUB_POOLS, {healthy_name, failing_name}, settings['fetch']['node_pools'], health
    )
    assert fb == [failing_name] and fc == ['example/badpool']

    app = Desktop.__new__(Desktop)
    app.paths = paths
    app.busy = False
    disabled = app.disable_failing_sources()
    assert disabled == 2

    updated = load_settings(paths)
    assert updated['fetch']['github_sources'] == [healthy_name]
    assert updated['fetch']['node_pools'][0]['enabled'] is False
    assert all(p.read_bytes() == data for p, data in protected.items())
