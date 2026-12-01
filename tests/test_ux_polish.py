"""Desktop interactions exercised with an isolated profile and synthetic nodes."""
from types import SimpleNamespace
import time
import tkinter as tk
from tkinter import ttk

import pytest

from nodeharbor.config import load_settings
from nodeharbor.desktop import Desktop
from nodeharbor.exporter import publish
from nodeharbor.node_library import save_library
from nodeharbor.public_sources import GITHUB_POOLS
from nodeharbor.storage import AppError, Paths, write_yaml
from nodeharbor.tasks import TaskControl


@pytest.fixture
def desktop(tmp_path, monkeypatch):
    try:
        root = tk.Tk()
    except tk.TclError as error:
        pytest.skip(str(error))
    monkeypatch.setattr(root, 'winfo_screenwidth', lambda: 1024)
    monkeypatch.setattr(root, 'winfo_screenheight', lambda: 768)
    app = Desktop(root, Paths(tmp_path))
    try:
        yield app
    finally:
        if app.runner.thread is not None:
            app.runner.thread.join(timeout=3)
        try:
            alive = root.winfo_exists()
        except tk.TclError:
            alive = False
        if alive:
            app.busy = False
            app.close()


def _widgets(parent, widget_type):
    for child in parent.winfo_children():
        if isinstance(child, widget_type):
            yield child
        yield from _widgets(child, widget_type)


def _button(parent, title):
    return next(button for button in _widgets(parent, tk.Button) if button.cget('text') == title)


def _until(app, finished):
    deadline = time.monotonic() + 5
    while not finished() and time.monotonic() < deadline:
        app.root.update()
        time.sleep(.01)
    assert finished()


def _node(name='Echo'):
    return dict(name=name, type='ss', server='example.com', port=443, cipher='aes-256-gcm', password='fixture')


def _seed_library(app):
    nodes = [_node()]
    report = save_library(app.paths, nodes, {}, TaskControl())
    return nodes, report


def test_button_feedback_restores_and_cancels_on_destroy_navigation_and_close(desktop):
    app = desktop
    button = app.button(app.main, '复制路径', lambda: None)
    app.button_feedback(button, '✓ 已复制', duration=10)
    assert button.cget('text') == '✓ 已复制'
    app.button_feedback(button, '✓ 已复制', duration=10)
    _until(app, lambda: button.cget('text') == '复制路径')

    app.button_feedback(button, '✓ 已复制')
    timer = app.button_feedbacks[button][0]
    button.destroy()
    assert button not in app.button_feedbacks
    assert timer not in app.root.tk.call('after', 'info')

    app.button_feedback(app.footer_detail_button, '✓ 已复制')
    app.show('nodes')
    assert not app.button_feedbacks and app.footer_detail_button.cget('text') == '任务详情'
    app.button_feedback(app.footer_detail_button, '✓ 已复制')
    app.close()
    assert not app.button_feedbacks


def test_core_check_save_and_next_step_survive_theme_change(desktop, monkeypatch):
    app = desktop
    core = app.paths.root / 'mihomo.exe'
    core.touch()

    def locate(_, settings):
        if settings['verification']['core_paths']['Mihomo'] == str(core):
            return core
        raise AppError('测试核心尚未配置')

    monkeypatch.setattr('nodeharbor.ui.settings.find_core', locate)
    monkeypatch.setattr('nodeharbor.ui.settings.validate_core', lambda *args: None)
    app.show('settings')
    app.core_client_value.set('Mihomo')
    app.change_core_client()
    app.core_path.set(str(core))
    app.port_value.set('12345')
    assert app.save_settings_button.cget('text') == '保存设置'
    app.check_selected_core()
    _until(app, lambda: not app.busy)
    badge = lambda: app.core_badge.winfo_children()[0].cget('text')
    assert badge() == '✓ 检查通过 · 请保存'

    app.root.update()
    app.canvas.yview_moveto(.30)
    scroll = app.canvas.yview()[0]
    assert scroll > 0
    app.toggle_theme()
    assert abs(app.canvas.yview()[0] - scroll) < .02
    assert app.port_value.get() == '12345' and app.core_path.get() == str(core)
    assert badge() == '✓ 检查通过 · 请保存'
    app.core_path.set('')
    assert badge() != '✓ 检查通过 · 请保存'
    app.core_path.set(str(core))
    app.save_settings_button.invoke()
    assert badge() == '✓ 核心已定位'
    assert app.save_settings_button.cget('text') == '✓ 已保存'
    assert load_settings(app.paths)['subscription']['port'] == 12345
    assert app.core_next_row.winfo_manager() == 'pack'
    app.core_next_button.invoke()
    assert app.page == 'sources'


@pytest.mark.parametrize('action', ['acquire', 'verify-library'])
def test_pending_indicator_and_success_notice_follow_library_and_export(desktop, action):
    app = desktop
    assert '●' not in app.nav['subscriptions'].cget('text')
    app.show('sources' if action == 'acquire' else 'overview')
    app.start_task(action, lambda _: _seed_library(app))
    _until(app, lambda: not app.busy)
    assert '●' in app.nav['subscriptions'].cget('text')
    assert '已更新 1 个可用节点' in next(_widgets(app.task_notice_frame, tk.Label)).cget('text')
    _button(app.task_notice_frame, '前往订阅导出 →').invoke()
    assert app.page == 'subscriptions'
    _button(app.task_notice_frame, '关闭提示').invoke()
    assert app.task_notice_frame is None
    assert '●' in app.nav['subscriptions'].cget('text')

    def export(_):
        from nodeharbor.node_library import read_library
        nodes, report = read_library(app.paths)
        publish(app.paths, nodes, report)

    app.start_task('export', export)
    _until(app, lambda: not app.busy)
    assert '●' not in app.nav['subscriptions'].cget('text')


def test_new_sources_are_selected_even_when_filters_hide_them(desktop, monkeypatch):
    app = desktop
    app.show('sources')
    seen = []
    original_see = app.sources_tree.see
    monkeypatch.setattr(app.sources_tree, 'see', lambda row: (seen.append(row), original_see(row)))
    app.source_filter.set('已启用')
    app.source_query.set('无匹配条目')
    assert app.source_reset_button.winfo_manager() == 'pack'
    note = app.add_catalog_repository(dict(name='example/search', branch='main'),
                                      ['https://raw.githubusercontent.com/example/search/main/list.yaml'])
    row = app.sources_tree.selection()[0]
    assert row == seen[-1] and app.sources_tree.item(row, 'values')[1] == 'example/search'
    assert '双击' in note and not app.custom_pools[int(row[5:])]['enabled']
    assert app.source_filter.get() == '全部' and not app.source_query.get()

    app.toggle_source_advanced()
    app.extra_public_sources_text.insert('1.0', 'https://raw.githubusercontent.com/example/manual/main/list.yaml')
    app.add_manual_sources()
    row = app.sources_tree.selection()[0]
    assert row == seen[-1] and app.sources_tree.item(row, 'values')[1] == 'example/manual'
    assert '双击' in app.state_text.get()


def test_source_double_click_toggles_once_and_respects_task_and_file_guards(desktop, monkeypatch):
    app = desktop
    app.show('sources')
    tree = app.sources_tree
    app.root.update()
    row = tree.get_children()[0]
    name = GITHUB_POOLS[int(row)][0]

    def double_click(row, column, start):
        tree.see(row)
        app.root.update_idletasks()
        x, y, _, _ = tree.bbox(row, column)
        for event, delay in (('ButtonPress', 0), ('ButtonRelease', 10),
                             ('ButtonPress', 40), ('ButtonRelease', 50)):
            tree.event_generate(f'<{event}-1>', x=x+4, y=y+4, time=start+delay)
            app.root.update()

    assert tree.bind('<Double-1>')
    before = name in app.selected_public_sources
    double_click(row, 'name', 1000)
    assert (name in app.selected_public_sources) != before
    double_click(row, 'enabled', 2000)
    assert (name in app.selected_public_sources) == before
    app.busy = True
    double_click(row, 'name', 3000)
    assert (name in app.selected_public_sources) == before
    app.busy = False
    app.add_catalog_repository(dict(name='example/no-files', branch='main'))
    opened = []
    monkeypatch.setattr(app, 'open_source_search', lambda pool: opened.append(pool['name']))
    double_click(tree.selection()[0], 'name', 4000)
    assert opened == ['example/no-files']

    app.source_hosting.set('待选择文件')
    app.source_query.set('no matching repository')
    app.source_reset_button.invoke()
    assert app.source_query.get() == '' and app.source_hosting.get() == '全部'
    assert tree.get_children() and not app.source_reset_button.winfo_manager()


def test_export_cards_and_copy_feedback(desktop, monkeypatch):
    app = desktop
    nodes, report = _seed_library(app)
    publish(app.paths, nodes, report)
    settings = load_settings(app.paths)
    settings['verification']['core_client'] = 'v2rayN'
    write_yaml(app.paths.config / 'settings.yaml', settings)
    app.show('subscriptions')
    app.root.update()
    assert list(app.client_export_links)[0] == 'v2rayN'
    assert set(app.client_export_links) == {'Mihomo', 'Clash-Verge-Rev', 'v2rayN'}
    card = app.client_export_links['v2rayN'].master.master.master
    assert card.grid_info()['column'] == 0 and card.grid_info()['row'] == 0
    assert card.cget('highlightbackground') == app.theme['accent']
    assert '★ 当前客户端' in [label.cget('text') for label in _widgets(card, tk.Label)]
    assert not list(_widgets(app.main, ttk.Combobox))
    assert [b.cget('text') for b in app.export_action_buttons] == ['获取节点', '生成 / 更新导出文件']
    copied = []
    monkeypatch.setattr(app, 'copy', copied.append)
    for client in ('Mihomo', 'v2rayN'):
        app.client_copy_buttons[client].invoke()
        assert app.client_copy_buttons[client].cget('text') == '✓ 已复制'
    app.root.update_idletasks()
    assert app.client_copy_buttons['Mihomo'].winfo_width() >= app.client_copy_buttons['Mihomo'].winfo_reqwidth()
    assert copied[0].endswith('free.yaml') and copied[1].startswith('ss://')


@pytest.mark.parametrize(('stage', 'expected'), [
    ('core', '前往设置检查核心'),
    ('download', '检查下载代理'),
])
def test_failure_recovery_persists_until_closed_or_task_starts(desktop, monkeypatch, stage, expected):
    app = desktop
    monkeypatch.setattr('nodeharbor.ui.activity.messagebox.showerror', lambda *a, **kw: None)
    retries = []
    monkeypatch.setattr(app, 'retry_failed_sources', lambda: retries.append(True))

    def fail(control):
        control.emit(stage, 0, 1, 'fixture')
        raise AppError('网络连接失败 ' + 'LOCAL-FIXTURE-DETAIL')

    app.start_task('acquire', fail)
    _until(app, lambda: not app.busy)
    assert app.task_notice_frame.winfo_manager() == 'pack'
    warning = next(_widgets(app.task_notice_frame, tk.Label)).cget('text')
    assert '网络连接失败' in warning and 'LOCAL-FIXTURE-DETAIL' not in warning
    app.show('sources')
    if stage == 'download':
        assert _button(app.task_notice_frame, '重试失败来源').cget('bg') == app.theme['accent']
        assert _button(app.task_notice_frame, '检查下载代理').cget('bg') != app.theme['accent']
    _button(app.task_notice_frame, expected).invoke()
    assert app.page == 'settings' and app.task_notice_frame.winfo_exists()
    if stage == 'download':
        _button(app.task_notice_frame, '重试失败来源').invoke()
        assert retries == [True]
    _button(app.task_notice_frame, '关闭提示').invoke()
    app.show('overview')
    assert app.task_notice_frame is None
    app.start_task('acquire', fail)
    _until(app, lambda: not app.busy)
    app.start_task('test-sources', lambda _: '测试完成')
    assert app.task_notice_frame is None
    _until(app, lambda: not app.busy)
    assert app.task_notice_frame is None


def test_running_footer_stays_readable_at_200_percent(desktop):
    from nodeharbor.progress import TaskProgress

    app = desktop
    app.root.tk.call('tk', 'scaling', 2 * 96 / 72)
    app.scale = 2
    app.root.geometry('984x688')
    app.task_progress = TaskProgress('acquire')
    app.task_progress.update(dict(stage='protocol', completed=12, total=30, passed=7))
    app.render_task_progress()
    app.root.update()
    assert '12/30 · 通过 7 · ' in app.state_text.get()
    assert app.footer_detail_button.cget('bg') == app.theme['accent']
    assert app.status_label.winfo_width() >= app.status_label.winfo_reqwidth()
    app.footer_detail_button.invoke()
    app.root.update()
    assert app.page == 'logs'
    assert app.cancel_button.winfo_width() >= app.cancel_button.winfo_reqwidth()
    assert app.cancel_button.winfo_rootx() + app.cancel_button.winfo_width() <= app.root.winfo_rootx() + app.root.winfo_width()
    app.task_progress.finish('success', '完成')
    app.render_task_progress()
    assert app.footer_detail_button.cget('bg') != app.theme['accent']
    app.set_task_notice(app.controller('logs').completion_notice('done', {'library_count': 7, 'export_pending': True}))
    app.root.update()
    for button in _widgets(app.task_notice_frame, tk.Button):
        assert button.winfo_width() >= button.winfo_reqwidth()
        assert button.winfo_rootx() + button.winfo_width() <= app.main.winfo_rootx() + app.main.winfo_width()


def test_node_sort_reset_copy_and_wheel(desktop, monkeypatch):
    app = desktop
    _seed_library(app)
    app.show('nodes')
    command = app.tree.heading('name', 'command')
    app.root.tk.call(command)
    assert app.tree.heading('name', 'text').endswith(' ↓')
    assert not app.tree.heading('quality', 'text').endswith(' ↓')
    assert len(app.tree['displaycolumns']) == 5 and len(app.tree['columns']) == 10
    app.search.set('no match')
    assert app.node_reset_row.winfo_manager() == 'pack'
    app.node_reset_button.invoke()
    assert app.tree.get_children() and not app.node_reset_row.winfo_manager()
    app.tree.selection_set(app.tree.get_children()[0])
    copied = []
    monkeypatch.setattr(app, 'copy', copied.append)
    app.copy_server_button.invoke()
    assert app.copy_server_button.cget('text') == '✓ 已复制'
    assert copied == ['example.com:443']
    assert int(app.node_detail.cget('height')) == 5

    scroll_calls = []
    monkeypatch.setattr(app.canvas, 'yview_scroll', lambda *args: scroll_calls.append(args))
    monkeypatch.setattr(app.canvas, 'yview', lambda: (0., 1.))
    event = SimpleNamespace(widget=app.main, delta=-120)
    app.scroll_content(event)
    assert not scroll_calls
    monkeypatch.setattr(app.canvas, 'yview', lambda: (0., .5))
    app.scroll_content(event)
    assert scroll_calls == [(1, 'units')]


def test_core_picker_names_and_source_detail_layout(desktop, monkeypatch):
    app = desktop
    app.show('settings')
    dialog = {}
    monkeypatch.setattr('nodeharbor.ui.settings.filedialog.askopenfilename',
                        lambda **kwargs: (dialog.update(kwargs), 'mihomo.exe')[1])
    app.pick_core()
    assert all(name in dialog['title'] for name in ('Clash Verge.exe', 'v2rayN.exe', 'mihomo.exe'))
    assert 'initialdir' not in dialog and app.core_path.get() == 'mihomo.exe'
    app.show('sources')
    assert int(app.source_detail_text.cget('height')) == 4
    assert not app.source_advanced.winfo_manager()
    app.toggle_source_advanced()
    assert app.source_advanced.winfo_manager() == 'pack'
