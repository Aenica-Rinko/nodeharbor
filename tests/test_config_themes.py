from copy import deepcopy

import pytest

from nodeharbor.config import DEFAULTS, UI_THEMES, WINDOW_DEFAULTS, load_settings, validate_settings
from nodeharbor.storage import AppError, Paths, write_yaml
from nodeharbor.ui.theme import get_theme


@pytest.mark.parametrize('theme', UI_THEMES)
def test_canonical_themes(tmp_path, theme):
    assert validate_settings(Paths(tmp_path), {'ui': {'theme': theme}})['ui']['theme'] == theme


@pytest.mark.parametrize(('old', 'name'), [('obsidian', 'graphite'), ('daylight', 'paper')])
def test_legacy_theme_migration_preserves_original_file(tmp_path, old, name):
    paths = Paths(tmp_path)
    path = paths.config / 'settings.yaml'
    write_yaml(path, {'ui': {'theme': old}})
    before = path.read_bytes()
    assert load_settings(paths)['ui']['theme'] == name
    assert path.read_bytes() == before
    assert get_theme(name) is get_theme(old)


def test_unknown_theme_fails_and_default_tracks_system(tmp_path):
    paths = Paths(tmp_path)
    assert load_settings(paths)['ui']['theme'] == 'system'
    with pytest.raises(AppError, match='ui.theme'):
        validate_settings(paths, {'ui': {'theme': []}})


@pytest.mark.parametrize('window', [None, [], 'compact', {'width': True, 'x': False},
                                   {'width': 639, 'height': 4321, 'x': 32768, 'y': 500, 'maximized': 1}])
def test_invalid_geometry_uses_safe_defaults(tmp_path, window):
    settings = validate_settings(Paths(tmp_path), {'ui': {'window': window}})
    assert settings['ui']['window'] == WINDOW_DEFAULTS
    assert DEFAULTS['ui']['window'] == WINDOW_DEFAULTS


@pytest.mark.parametrize('axes', [(640, 480, -32768, -32768), (7680, 4320, 32767, 32767)])
def test_valid_geometry_edges_preserve_window_position(tmp_path, axes):
    window = dict(zip(('width', 'height', 'x', 'y'), axes), maximized=True)
    original = {'ui': {'theme': 'sage', 'window': dict(window, extra='ignored')}}
    copied = deepcopy(original)
    assert validate_settings(Paths(tmp_path), original)['ui']['window'] == window
    assert original == copied
