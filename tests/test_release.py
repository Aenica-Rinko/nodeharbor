import importlib.util
from pathlib import Path
import subprocess
import sys
import zipfile

import pytest

spec = importlib.util.spec_from_file_location('release', Path(__file__).resolve().parents[1] / 'scripts/release.py')
release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release)


def put(root, name, content):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding='utf-8')
    return path


def test_prepare_excludes_private_data(tmp_path):
    put(tmp_path, 'README.md', 'Public documentation')
    put(tmp_path, 'config/settings.example.yaml', 'fetch: {sources: []}')
    for name in ('config/settings.yaml', 'data/state/test.json', 'backups/old.zip',
                 'runtime/mihomo.exe', '.env', 'logs/app.log', 'src/nodeharbor/__pycache__/old.pyc'):
        put(tmp_path, name, '{}')
    target, count = release.prepare(tmp_path)
    assert count == 2
    assert {p.relative_to(target).as_posix() for p in target.rglob('*') if p.is_file()} == {
        'README.md', 'config/settings.example.yaml'}


def test_known_private_value_blocks_without_echo(tmp_path):
    secret = 'private-fixture-' + 'credential'
    put(tmp_path, 'config/secrets.json', '{"token": "' + secret + '"}')
    put(tmp_path, 'README.md', 'Accidental copy: ' + secret)
    with pytest.raises(release.AuditError) as error:
        release.audit(tmp_path)
    assert secret not in str(error.value)
    assert 'README.md' in str(error.value)


def test_exact_known_public_source_does_not_exempt_secret_fields(tmp_path):
    import json
    url = next(iter(release.PUBLIC_SUBSCRIPTION_BASELINES))
    put(tmp_path, 'config/settings.yaml', json.dumps({'fetch': {'sources': [url]}}))
    put(tmp_path, 'README.md', url)
    assert release.audit(tmp_path)
    put(tmp_path, 'config/settings.yaml', json.dumps({'fetch': {'sources': [url + '?token=private-fixture']}}))
    put(tmp_path, 'README.md', url + '?token=private-fixture')
    with pytest.raises(release.AuditError): release.audit(tmp_path)
    put(tmp_path, 'config/secrets.json', json.dumps({'token': url}))
    put(tmp_path, 'README.md', url)
    with pytest.raises(release.AuditError): release.audit(tmp_path)


def test_common_secret_pattern_blocks(tmp_path):
    put(tmp_path, 'README.md', 'gh' + 'p_' + 'a' * 36)
    with pytest.raises(release.AuditError, match='github-token'):
        release.audit(tmp_path)


def test_private_archive_member_blocks(tmp_path):
    dist = tmp_path / 'dist'; dist.mkdir()
    with zipfile.ZipFile(dist / 'demo.whl', 'w') as archive:
        archive.writestr('nodeharbor/__init__.py', '')
        archive.writestr('config/secrets.json', '{}')
    with pytest.raises(release.AuditError, match='unexpected package member'):
        release.check_artifacts(tmp_path, dist)


def test_staged_secret_cannot_hide_behind_clean_worktree(tmp_path):
    import shutil
    if not shutil.which('git'): pytest.skip('git unavailable')
    subprocess.run(['git', 'init', str(tmp_path)], check=True, capture_output=True)
    path = put(tmp_path, 'README.md', 'gh' + 'p_' + 'b' * 36)
    subprocess.run(['git', '-C', str(tmp_path), 'add', 'README.md'], check=True, capture_output=True)
    path.write_text('Clean working copy', encoding='utf-8')
    with pytest.raises(release.AuditError, match='github-token'):
        release.audit(tmp_path)


@pytest.mark.skipif(sys.version_info < (3, 11), reason='Production build needs Python 3.11+')
def test_build_refuses_runtime_dependency_below_security_floor(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / 'scripts/windows'))
    import build_exe

    put(tmp_path, 'pyproject.toml', """
[build-system]
requires = []
[project]
dependencies = ["certifi>=2026.10.18"]
[project.optional-dependencies]
windows = []
""")
    monkeypatch.setattr(build_exe.metadata, 'version', lambda _: '2026.7.22')
    with pytest.raises(RuntimeError, match='certifi'):
        build_exe.validate_build_dependencies(tmp_path)
    monkeypatch.setattr(build_exe.metadata, 'version', lambda _: '2026.11.20')
    build_exe.validate_build_dependencies(tmp_path)


@pytest.mark.parametrize(('existing', 'locked_step'), [
    (True, 'backup'),
    (True, 'install'),
    (False, 'install'),
])
def test_root_deployment_restores_program_files_after_replace_failure(tmp_path, monkeypatch, existing, locked_step):
    scripts = Path(__file__).resolve().parents[1] / 'scripts'
    monkeypatch.syspath_prepend(str(scripts / 'windows'))
    import build_exe

    root = tmp_path / 'workspace'
    bundle = tmp_path / 'bundle'
    program_files = ('NodeHarbor.exe', 'NodeHarbor.Console.exe', '_internal/runtime.txt')
    for name in program_files:
        put(bundle, name, 'new')
        if existing:
            put(root, name, 'old')
    put(root, 'config/settings.yaml', 'user data')
    prior_archive = put(root, '.release/windows-old/release.zip', 'old release')
    prior_source = put(root, '.release/nodeharbor-old/README.md', 'audited source')

    replace = build_exe.os.replace

    def replace_with_lock(source, destination):
        if locked_step == 'backup' and source == root / 'NodeHarbor.Console.exe':
            raise PermissionError('console is in use')
        if locked_step == 'install' and source.parent.name == 'staged' and destination == root / 'NodeHarbor.exe':
            raise PermissionError('GUI replacement failed')
        return replace(source, destination)

    with monkeypatch.context() as patch:
        patch.setattr(build_exe.os, 'replace', replace_with_lock)
        with pytest.raises(PermissionError):
            build_exe.deploy_to_root(bundle, root)
    for name in program_files:
        if existing:
            assert (root / name).read_text() == 'old'
        else:
            assert not (root / name).exists()
    assert not (root / '.release/root-deployment').exists()

    assert build_exe.deploy_to_root(bundle, root) == root / 'NodeHarbor.exe'
    assert all((root / name).read_text() == 'new' for name in program_files)
    assert (root / 'config/settings.yaml').read_text() == 'user data'
    assert prior_archive.read_text() == 'old release'
    assert prior_source.read_text() == 'audited source'
