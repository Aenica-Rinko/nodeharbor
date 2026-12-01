"""Defensive regressions from the Beta 5 audit, using temporary profiles only."""
import importlib.util
from pathlib import Path
import tkinter as tk
from types import SimpleNamespace

import pytest
import requests

from nodeharbor import fetcher
from nodeharbor.client_exports import prepared
from nodeharbor.config import load_settings, resolve_core_path
from nodeharbor.desktop import Desktop
from nodeharbor.export_locations import relocate_exports
from nodeharbor.exporter import publish
from nodeharbor.node_library import save_library
from nodeharbor.progress import TaskProgress
from nodeharbor.storage import AppError, Paths, read_json, write_json, write_yaml
from nodeharbor.tasks import TaskControl
from nodeharbor.ui.theme import get_theme, style_button


def starter(root):
    try:
        window = tk.Tk()
    except tk.TclError as error:
        pytest.skip(str(error))
    window.withdraw()
    try:
        return Desktop(window, Paths(root))
    except BaseException:
        window.destroy()
        raise


def example_node():
    return dict(name='Fixture', server='example.org', port=443, type='ss',
                cipher='aes-256-gcm', password='fixture-only')


def test_restart_keeps_settings_sources_library_and_export_state(tmp_path):
    app = starter(tmp_path)
    nodes = [example_node()]
    try:
        paths = app.paths
        settings = load_settings(paths)
        settings['verification']['core_client'] = 'v2rayN'
        settings['ui']['theme'] = 'daylight'
        write_yaml(paths.config / 'settings.yaml', settings)
        app.show('sources')
        app.add_catalog_repository({'name': 'example/feed'},
                                   ['https://raw.githubusercontent.com/example/feed/main/sub.yaml'])
        app.toggle_public_source()
        snapshot = save_library(paths, nodes, {}, TaskControl())
        generation, _ = publish(paths, nodes, snapshot)
        save_library(paths, nodes, {}, TaskControl())
    finally:
        app.close()
    restarted = starter(tmp_path)
    try:
        state = restarted.refresh_export_pending()
        assert restarted.theme_name == 'daylight'
        assert state['export_dir'] == str(generation)
        assert state['library_count'] == 1 and state['export_pending']
        assert '●' in restarted.nav['subscriptions'].cget('text')
        restarted.show('settings')
        assert restarted.core_client_value.get() == 'v2rayN'
        assert restarted.subscription_client_value.get() == 'v2rayN'
        restarted.show('sources')
        assert restarted.custom_pools[0]['enabled']
    finally:
        restarted.close()


def test_bad_settings_opens_recovery_without_rewriting_configuration(tmp_path):
    settings = tmp_path / 'config/settings.yaml'
    settings.parent.mkdir()
    content = b'verification: ['
    settings.write_bytes(content)
    app = starter(tmp_path)
    try:
        assert app.task_notice and app.task_notice[0] == 'err'
        assert '格式错误' in app.task_notice[1]
        assert settings.read_bytes() == content
        app.show('settings')
        assert app.task_notice_frame.winfo_exists()
    finally:
        app.close()


def test_interrupted_relocation_can_retry_with_old_export_intact(tmp_path, monkeypatch):
    paths = Paths(tmp_path / 'profile')
    generation, _ = publish(paths, [example_node()], {})
    destination = tmp_path / '迁移 目标'
    import nodeharbor.export_locations as locations
    copyfile = locations.shutil.copyfile
    copies = []

    def interrupt(source, target):
        copies.append(target)
        assert '.relocate-' in target.parent.parent.name
        if len(copies) == 2:
            raise OSError('simulated disk error')
        return copyfile(source, target)

    with monkeypatch.context() as patch:
        patch.setattr(locations.shutil, 'copyfile', interrupt)
        with pytest.raises(OSError):
            relocate_exports(paths, str(destination))
    assert paths.current() == generation
    assert not (destination / '.history' / generation.name).exists()
    assert relocate_exports(paths, str(destination))['copied_generations'] == 1
    assert paths.current().name == generation.name


def test_malformed_reports_show_actionable_errors(tmp_path):
    paths = Paths(tmp_path)
    generation, _ = publish(paths, [example_node()], {})
    write_json(generation / 'report.json', [])
    with pytest.raises(AppError, match='导出记录格式无效'):
        prepared(paths, 'v2rayN')
    write_json(generation / 'report.json', {'counts': {'free': 1}, 'v2rayn': {'free': None}})
    with pytest.raises(AppError, match='暂不能转换'):
        prepared(paths, 'v2rayN')
    write_json(paths.exports / 'current.json', [])
    with pytest.raises(AppError, match='当前导出记录格式无效'):
        relocate_exports(paths, str(tmp_path / 'elsewhere'))


def test_deep_json_maps_to_safe_application_error(tmp_path, monkeypatch):
    file = tmp_path / 'fixture.json'
    file.write_text('[]', encoding='utf-8')

    def overflow(_text):
        raise RecursionError('maximum recursion depth exceeded')

    monkeypatch.setattr('nodeharbor.storage.json.loads', overflow)
    with pytest.raises(AppError, match='JSON 格式错误'):
        read_json(file)


def test_linked_core_and_public_sources_are_rejected_before_use(tmp_path, monkeypatch):
    from importlib.util import module_from_spec

    install = tmp_path / 'install'
    install.mkdir()
    outside = tmp_path / 'outside.exe'
    outside.touch()
    source = tmp_path / 'docs'
    source.mkdir()
    candidate = install / 'mihomo.exe'
    alias = source / 'alias'
    try:
        candidate.symlink_to(outside)
        alias.symlink_to(install, target_is_directory=True)
    except (OSError, NotImplementedError):
        if not candidate.exists():
            candidate.touch()
        if not alias.exists():
            alias.mkdir()
        original = Path.resolve

        def resolve(path, *args, **kwargs):
            redirects = {candidate: outside, alias: install}
            return redirects[path] if path in redirects else original(path, *args, **kwargs)

        monkeypatch.setattr(Path, 'resolve', resolve)
    with pytest.raises(AppError, match='没有找到'):
        resolve_core_path(Paths(tmp_path), str(install))
    spec = importlib.util.spec_from_file_location(
        'nodeharbor_release_audit', Path(__file__).resolve().parents[1] / 'scripts/release.py')
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    with pytest.raises(module.AuditError, match='redirected'):
        module.public_files(tmp_path)


def test_loopback_failure_never_discovers_fallback_proxy(monkeypatch):
    from nodeharbor.download_network import DownloadFailed
    monkeypatch.setattr(fetcher, 'local_proxy_candidates',
                        lambda: pytest.fail('Loopback must not discover proxies'))
    seen = []
    def fail(candidate, options, **kwargs):
        seen.append(kwargs['proxies'])
        raise requests.ConnectionError()
    monkeypatch.setattr(fetcher, 'download_single', fail)
    with pytest.raises(DownloadFailed):
        fetcher.download_with_report('http://127.0.0.1:8199/subscription',
                                     {'_public_source': True, 'timeout_seconds': 1})
    assert seen == [{}]


def test_restylings_replace_tcl_callbacks(tmp_path):
    app = starter(tmp_path)
    try:
        button = app.cancel_button
        initial = len(button._tclCommands or ())
        for index in range(5):
            previous = tuple(binding for _, binding in button._theme_bindings)
            style_button(button, get_theme('daylight' if index % 2 else 'obsidian'), 'ghost')
            current = {binding for _, binding in button._theme_bindings}
            for binding in previous:
                if binding not in current:
                    assert not app.root.tk.call('info', 'commands', binding)
            assert len(button._tclCommands or ()) == initial
    finally:
        app.close()
    assert not app._controllers


def test_log_delivery_keeps_polling_when_log_widget_is_destroyed(tmp_path):
    app = starter(tmp_path)
    try:
        app.show('logs')
        app.log_widget.destroy()
        app.task_progress = TaskProgress('diagnostics')
        app.events.put(('log', 'test event'))
        app.root.after_cancel(app.poll_id)
        app.poll()
        assert app.events.empty() and app.poll_id
    finally:
        app.close()


def test_page_changes_detach_all_variable_traces(tmp_path):
    app = starter(tmp_path)
    try:
        app.show('settings')
        settings_vars = (app.core_client_value, app.core_path, app.v2rayn_core_value)
        assert all(variable.trace_info() for variable in settings_vars)
        app.show('sources')
        source_vars = (app.source_query, app.public_source_description)
        assert all(variable.trace_info() for variable in source_vars)
        assert not any(variable.trace_info() for variable in settings_vars)
        app.show('nodes')
        search = app.search
        assert search.trace_info() and not any(variable.trace_info() for variable in source_vars)
        app.show('logs')
        assert not search.trace_info()
    finally:
        app.close()


def test_copy_subscription_cleans_up_when_thread_cannot_start(tmp_path, monkeypatch):
    app = starter(tmp_path)
    try:
        export = app.controller('subscriptions')
        closed, errors = [], []
        server = SimpleNamespace(serve_forever=lambda: None, server_close=lambda: closed.append(True))
        monkeypatch.setattr('nodeharbor.ui.exports.prepared', lambda *args: None)
        monkeypatch.setattr('nodeharbor.ui.exports.create_server', lambda *args: server)
        def fail_to_start(_):
            raise RuntimeError('test failure')

        monkeypatch.setattr('nodeharbor.ui.exports.threading.Thread.start', fail_to_start)
        monkeypatch.setattr('nodeharbor.ui.exports.messagebox.showerror',
                            lambda *args, **kwargs: errors.append(args[1]))
        export.copy_subscription()
        assert closed == [True] and app.server is None and '线程' in errors[0]
    finally:
        app.close()
