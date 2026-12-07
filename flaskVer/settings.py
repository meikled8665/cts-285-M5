import json
from pathlib import Path

parent = Path(__file__).resolve().parent

settingsFile = parent/"settings.json"
with open(settingsFile, "r") as f:
    settings = json.load(f)

def defaultSettings():
    theme = {
        "colors": {
            "color-primary": "#3157c8",
            "color-primary-dark": "#2444a5",
            "color-border": "#dce2ee",
            "color-muted": "#63708a",
            "color-surface": "#fff",
            "font": "#172033",
            "bg": "#f4f6fb",
        },
        "bgimg": None,
        "fonts": ["Arial", "Helvetica", "sans-serif"],
    }

    return theme

def addUser(name, id):
    settings[id] = {
        "name": name,
        "theme": defaultSettings(),
    }

def removeUser(id):
    if id in settings:
        del settings[id]

def updtSttngs(user, data):
    for i in data:
        pass