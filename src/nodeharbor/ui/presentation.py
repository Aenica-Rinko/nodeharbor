"""Small, deterministic presentation decisions shared by desktop pages."""
from ..source_plan import nonnegative, source_key


def next_action(snapshot, core_ready, sources_ready):
    if (snapshot.get('library_stale') or snapshot.get('known_failed')) and core_ready:
        return 'verify-library', '完整重新检测', '检测结果已过期、时间未知或出现后续失败，建议先重新检测节点库，再更新导出。'
    # Existing verified data remains exportable even without an installed core.
    if snapshot['library_count'] and (snapshot['export_pending'] or not snapshot['export_dir']):
        return 'subscriptions', '生成 / 更新导出文件', '节点库已准备好，下一步生成三个客户端的文件。'
    if snapshot['export_dir'] and not snapshot['export_pending']:
        return 'subscriptions', '导入客户端使用', '文件已生成。打开对应客户端的文件夹导入；v2rayN 可以直接复制节点链接。' + (
            '检测结果已过期或出现后续失败，请配置核心后重新检测。' if snapshot.get('export_stale') or snapshot.get('known_failed') else '')
    if not core_ready:
        return 'settings', '配置检测核心', '选择检测核心后，即可开始获取和检测免费节点。'
    if not sources_ready:
        return 'sources', '选择节点来源', '请至少启用一个包含订阅文件的公开来源。'
    return 'acquire', '获取免费节点', '下载、去重并检测已启用来源中的节点；完成后再生成导出文件。'


def onboarding_steps(snapshot, core_ready, sources_ready):
    """Return 4 visual onboarding steps with status ('done' | 'active' | 'warn' | 'pending')."""
    has_nodes = bool(snapshot.get('library_count'))
    has_export = bool(snapshot.get('export_dir')) and not snapshot.get('export_pending')
    stale = bool(snapshot.get('library_stale') or snapshot.get('known_failed'))

    s1 = 'done' if core_ready else 'active'
    s2 = 'done' if sources_ready else ('active' if core_ready else 'pending')
    if has_nodes and stale:
        s3 = 'warn'
    elif has_nodes:
        s3 = 'done'
    elif core_ready and sources_ready:
        s3 = 'active'
    else:
        s3 = 'pending'
    if has_export and not snapshot.get('export_stale'):
        s4 = 'done'
    elif has_nodes:
        s4 = 'active'
    else:
        s4 = 'pending'

    return [
        {'number': '1', 'title': '配置核心', 'detail': '已定位核心' if core_ready else '选择客户端或核心', 'status': s1, 'target': 'settings'},
        {'number': '2', 'title': '启用来源', 'detail': '已启用公开源' if sources_ready else '勾选至少一个来源', 'status': s2, 'target': 'sources'},
        {'number': '3', 'title': '获取检测', 'detail': f"{snapshot.get('library_count', 0)} 个已存节点" if has_nodes else '下载并实测节点', 'status': s3, 'target': 'nodes' if has_nodes else 'sources'},
        {'number': '4', 'title': '导出导入', 'detail': '文件已就绪' if has_export else '待生成客户端文件', 'status': s4, 'target': 'subscriptions'},
    ]


def needs_attention(state):
    if not isinstance(state, dict):
        return False
    return bool(
        nonnegative(state.get('failures'))
        or state.get('failure_reason')
        or state.get('stale')
        or state.get('download_failed')
    )


def repeatedly_failing_sources(builtin_pools, selected_names, custom_pools, health, threshold=3):
    """Identify enabled built-in and custom sources with repeated download failures."""
    failing_builtin = []
    for name, url in builtin_pools:
        if name not in selected_names:
            continue
        state = health.get(source_key(url), {})
        if isinstance(state, dict) and nonnegative(state.get('failures')) >= threshold:
            failing_builtin.append(name)
    failing_custom = []
    for pool in custom_pools:
        if not pool.get('enabled') or not pool.get('urls'):
            continue
        records = [health.get(source_key(url), {}) for url in pool['urls']]
        if all(isinstance(r, dict) and nonnegative(r.get('failures')) >= threshold for r in records):
            failing_custom.append(pool['name'])
    return failing_builtin, failing_custom


def source_matches(name, enabled, state, query, category, has_files=True):
    if query.strip().casefold() not in name.casefold():
        return False
    return (
        category == '全部'
        or category == '已启用' and enabled
        or category == '未启用' and not enabled
        or category == '需处理' and (not has_files or needs_attention(state))
    )


def quality_label(result):
    if result.get('quality') == 'failed':
        return '最近检测失败'
    if result.get('reused'):
        return '沿用历史结果'
    return {'stable': '多次通过', 'basic': '部分轮次通过'}.get(result.get('quality'), '旧检测结果')


def source_evidence(state):
    """Explain observations without presenting an untested source as recommended."""
    if not isinstance(state, dict):
        state = {}
    eligible = nonnegative(state.get('eligible'))
    verified = state.get('verified')
    if verified is None or not eligible:
        result = '暂无本轮可用性结论：下载成功不代表节点可用。'
    else:
        passed = min(nonnegative(verified), eligible)
        reused = min(nonnegative(state.get('reused')), passed)
        result = f'本轮候选 {eligible:g} 个，保留 {passed:g} 个，其中沿用历史 {reused:g} 个。'
        if not passed:
            result += '可先查看失败原因；此结果不代表该来源全部节点均不可用。'
    unique, exclusive = state.get('unique'), state.get('exclusive')
    if type(unique) is int and unique > 0 and type(exclusive) is int and 0 <= exclusive <= unique:
        result += f'\n与本轮其他来源重复 {unique-exclusive}/{unique} 个，独有 {exclusive} 个；独有节点尚不等于独有可用节点。'
    return result


def node_evidence(quality, history):
    from .common import display_time
    from ..node_history import stability_text, recent_results
    quality = quality if isinstance(quality, dict) else {}
    history = history if isinstance(history, dict) else {}
    mode = (
        '沿用历史检测，本轮未重新探测'
        if quality.get('reused')
        else '最近实测失败'
        if recent_results(history)[-1:] == [False]
        else '最近保存的实测结果'
    )
    rounds = nonnegative(quality.get('rounds'))
    success = min(nonnegative(quality.get('successful_rounds')), rounds)
    detail = f'该次 HTTP / HTTPS 检测：{success:g}/{rounds:g} 轮通过' if rounds else '该次检测轮数未记录'
    return (
        f'{mode}\n最后实测：{display_time(history.get("last_checked"))}\n{detail}\n'
        f'跨次记录：{stability_text(history)}\n检测通过不代表下载速度、UDP/QUIC 或长期稳定性。'
    )
