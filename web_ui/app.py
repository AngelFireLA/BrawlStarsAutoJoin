import json
import re
from pathlib import Path

from flask import Flask, jsonify, render_template, request


PREFERENCES_PATH = Path(__file__).with_name("preferences.json")
DEFAULT_PREFERENCES = {"theme_color": "#20f3ff"}
COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def load_preferences():
    if not PREFERENCES_PATH.exists():
        return DEFAULT_PREFERENCES.copy()
    try:
        with PREFERENCES_PATH.open("r", encoding="utf-8") as preferences_file:
            preferences = json.load(preferences_file)
    except (OSError, json.JSONDecodeError):
        return DEFAULT_PREFERENCES.copy()
    return {**DEFAULT_PREFERENCES, **preferences}


def save_preferences(preferences):
    PREFERENCES_PATH.write_text(json.dumps(preferences, indent=2), encoding="utf-8")


def create_app(runtime):
    app = Flask(__name__, template_folder="templates", static_folder="static")

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.get("/api/config")
    def get_config():
        return jsonify(runtime.settings.public_dict())

    @app.post("/api/config")
    def update_config():
        try:
            runtime.configure(request.get_json(force=True))
            return jsonify({"ok": True, "config": runtime.settings.public_dict()})
        except Exception as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400

    @app.get("/api/status")
    def status():
        return jsonify(runtime.status())

    @app.get("/api/preferences")
    def get_preferences():
        return jsonify(load_preferences())

    @app.post("/api/preferences")
    def update_preferences():
        data = request.get_json(force=True)
        theme_color = str(data.get("theme_color", "")).strip()
        if not COLOR_RE.fullmatch(theme_color):
            return jsonify({"ok": False, "error": "Theme color must be a hex color."}), 400
        preferences = load_preferences()
        preferences["theme_color"] = theme_color
        save_preferences(preferences)
        return jsonify({"ok": True, "preferences": preferences})

    @app.post("/api/start")
    def start():
        try:
            runtime.start()
            return jsonify({"ok": True, "status": runtime.status()})
        except Exception as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400

    @app.post("/api/stop")
    def stop():
        runtime.stop()
        return jsonify({"ok": True, "status": runtime.status()})

    return app
