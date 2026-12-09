import json

import settings


def _use_temporary_settings(monkeypatch, tmp_path):
    profile_settings = {"user": {"name": "Test", "theme": settings.defaultSettings()}}
    monkeypatch.setattr(settings, "settings", profile_settings)
    monkeypatch.setattr(settings, "settingsFile", tmp_path / "settings.json")
    return profile_settings


def test_custom_theme_is_retained_when_switching_presets(monkeypatch, tmp_path):
    _use_temporary_settings(monkeypatch, tmp_path)
    settings.updtSttngs("user", {"bg": "#123456"})

    settings.setThemePreset("user", "red")
    red_theme = settings.getTheme("user")
    assert red_theme["preset"] == "red"
    assert red_theme["colors"]["bg"] == settings.THEME_PRESETS["red"]["colors"]["bg"]
    assert red_theme["custom_colors"]["bg"] == "#123456"

    settings.setThemePreset("user", "custom")
    custom_theme = settings.getTheme("user")
    assert custom_theme["preset"] == "custom"
    assert custom_theme["colors"]["bg"] == "#123456"


def test_font_selection_is_saved_and_reloaded(monkeypatch, tmp_path):
    _use_temporary_settings(monkeypatch, tmp_path)
    settings.updtFont("user", "georgia")

    assert settings.getTheme("user")["fonts"] == settings.FONT_OPTIONS["georgia"]
    saved_settings = json.loads(settings.settingsFile.read_text())
    assert saved_settings["user"]["theme"]["fonts"] == settings.FONT_OPTIONS["georgia"]


def test_legacy_custom_colors_are_migrated():
    legacy_theme = {"colors": dict(settings.THEME_DEFAULTS["colors"])}
    legacy_theme["colors"]["bg"] = "#123456"
    previous_settings = settings.settings
    try:
        settings.settings = {"legacy-user": {"theme": legacy_theme}}
        theme = settings.getTheme("legacy-user")
    finally:
        settings.settings = previous_settings

    assert theme["preset"] == "custom"
    assert theme["colors"]["bg"] == "#123456"


def test_short_preset_colors_expand_for_color_inputs():
    theme = settings.getTheme(None)

    assert theme["colors"]["color-surface"] == "#ffffff"


def test_settings_page_renders_preset_and_font_controls(monkeypatch, tmp_path):
    profile_settings = _use_temporary_settings(monkeypatch, tmp_path)
    profile_settings["user"]["theme"]["preset"] = "custom"

    import app

    client = app.app.test_client()
    with client.session_transaction() as browser_session:
        browser_session["user_id"] = "user"

    response = client.get("/settings")
    page = response.get_data(as_text=True)
    assert response.status_code == 200
    assert 'value="red"' in page
    assert 'value="custom"' in page
    assert 'value="times-new-roman"' in page
    assert 'name="color-primary"' in page
