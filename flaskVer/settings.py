import json
import re
from pathlib import Path

parent = Path(__file__).resolve().parent

settingsFile = parent/"settings.json"
with open(settingsFile, "r") as f:
    settings = json.load(f)

presetsFile = parent/"presets.json"
with open(presetsFile, "r") as f:
    THEME_PRESETS = json.load(f)

FONT_OPTIONS = {
    "arial": ["Arial", "Helvetica", "sans-serif"],
    "georgia": ["Georgia", "serif"],
    "times-new-roman": ["Times\\ New\\ Roman", "Times", "serif"],
    "courier-new": ["Courier\\ New", "Courier", "monospace"],
    "verdana": ["Verdana", "Geneva", "sans-serif"],
    "system": ["system-ui", "sans-serif"],
}


def _normalize_color(color):
    color = color.lower()
    if len(color) == 4:
        return "#" + "".join(character * 2 for character in color[1:])
    return color


def _normalize_colors(colors):
    return {
        colorName: _normalize_color(colors[colorName])
        for colorName in THEME_PRESETS["default"]["colors"]
    }


THEME_DEFAULTS = {
    **THEME_PRESETS["default"],
    "colors": _normalize_colors(THEME_PRESETS["default"]["colors"]),
}


def saveSettings():
    with open(settingsFile, "w") as f:
        json.dump(settings, f, indent=2)
        f.write("\n")


def defaultSettings():
    return {
        "preset": "default",
        "colors": dict(THEME_DEFAULTS["colors"]),
        "custom_colors": dict(THEME_DEFAULTS["colors"]),
        "bgimg": THEME_DEFAULTS.get("bgimg"),
        "fonts": list(THEME_DEFAULTS["fonts"]),
    }


def _valid_colors(colors):
    return (
        isinstance(colors, dict)
        and all(
            isinstance(colors.get(colorName), str)
            and re.fullmatch(
                r"#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?", colors[colorName]
            )
            for colorName in THEME_DEFAULTS["colors"]
        )
    )


def getTheme(userID):
    defaultColors = dict(THEME_DEFAULTS["colors"])
    theme = {
        "preset": "default",
        "colors": defaultColors,
        "custom_colors": dict(defaultColors),
        "bgimg": THEME_DEFAULTS.get("bgimg"),
        "fonts": list(THEME_DEFAULTS["fonts"]),
    }
    profile = settings.get(userID)
    if not isinstance(profile, dict):
        return theme

    savedTheme = profile.get("theme")
    if not isinstance(savedTheme, dict):
        return theme

    savedColors = savedTheme.get("colors")
    savedCustomColors = savedTheme.get("custom_colors", savedColors)
    if _valid_colors(savedCustomColors):
        theme["custom_colors"] = {
            colorName: _normalize_color(savedCustomColors[colorName])
            for colorName in THEME_DEFAULTS["colors"]
        }

    preset = savedTheme.get("preset")
    if preset == "custom":
        theme["preset"] = "custom"
        theme["colors"] = dict(theme["custom_colors"])
    elif preset in THEME_PRESETS:
        theme["preset"] = preset
        theme["colors"] = _normalize_colors(THEME_PRESETS[preset]["colors"])
        theme["bgimg"] = THEME_PRESETS[preset].get("bgimg")
    elif _valid_colors(savedColors):
        # Treat profiles saved before presets were added as custom themes.
        theme["preset"] = "custom"
        theme["colors"] = {
            colorName: _normalize_color(savedColors[colorName])
            for colorName in THEME_DEFAULTS["colors"]
        }
        theme["custom_colors"] = dict(theme["colors"])

    savedFonts = savedTheme.get("fonts")
    if isinstance(savedFonts, list) and savedFonts in FONT_OPTIONS.values():
        theme["fonts"] = list(savedFonts)
    savedBackgroundImage = savedTheme.get("bgimg")
    if theme["preset"] == "custom" and (
        savedBackgroundImage is None or isinstance(savedBackgroundImage, str)
    ):
        theme["bgimg"] = savedBackgroundImage
    return theme


def addUser(name, userID):
    settings[userID] = {
        "name": name,
        "theme": defaultSettings(),
    }
    saveSettings()


def removeUser(userID):
    if userID in settings:
        del settings[userID]
        saveSettings()


def setThemePreset(userID, preset):
    if userID not in settings:
        raise KeyError(f"Unknown user ID: {userID}")
    if preset != "custom" and preset not in THEME_PRESETS:
        raise ValueError("Choose a valid theme preset.")

    theme = getTheme(userID)
    theme["preset"] = preset
    if preset == "custom":
        theme["colors"] = dict(theme["custom_colors"])
    else:
        theme["colors"] = _normalize_colors(THEME_PRESETS[preset]["colors"])
        theme["bgimg"] = THEME_PRESETS[preset].get("bgimg")
    settings[userID]["theme"] = theme
    saveSettings()


def updtSttngs(userID, data):
    if userID not in settings:
        raise KeyError(f"Unknown user ID: {userID}")

    theme = getTheme(userID)
    updatedColors = {}
    for colorName in THEME_DEFAULTS["colors"]:
        if colorName not in data:
            continue
        colorValue = data.get(colorName)
        if not isinstance(colorValue, str) or not re.fullmatch(
            r"#[0-9a-fA-F]{6}", colorValue
        ):
            raise ValueError(f"Invalid color value for {colorName}.")
        updatedColors[colorName] = colorValue.lower()

    if not updatedColors:
        raise ValueError("Choose at least one theme color to update.")

    theme["preset"] = "custom"
    theme["custom_colors"].update(updatedColors)
    theme["colors"] = dict(theme["custom_colors"])
    settings[userID]["theme"] = theme
    saveSettings()


def updtFont(userID, font):
    if userID not in settings:
        raise KeyError(f"Unknown user ID: {userID}")
    if font not in FONT_OPTIONS:
        raise ValueError("Choose a valid font.")

    theme = getTheme(userID)
    theme["fonts"] = list(FONT_OPTIONS[font])
    settings[userID]["theme"] = theme
    saveSettings()