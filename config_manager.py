import os
import sys
import json
import copy

APP_DIR = os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(APP_DIR, "streamdeck_config.json")

DEFAULT_CONFIG = {
    "buttons": [
        {
            "id": "btn_play_pause",
            "name": "Play / Pause",
            "icon": "⏯️",
            "bg_color": "#8b5cf6",
            "action": {"type": "media", "value": "play_pause"}
        },
        {
            "id": "btn_next_track",
            "name": "Nächster Titel",
            "icon": "⏭️",
            "bg_color": "#ec4899",
            "action": {"type": "media", "value": "next"}
        },
        {
            "id": "btn_spotify",
            "name": "Spotify Playlist",
            "icon": "🎵",
            "bg_color": "#1db954",
            "action": {"type": "spotify", "value": "37i9dQZF1DXcBWIGoYBM5M"}
        },
        {
            "id": "btn_cmd_calc",
            "name": "Rechner",
            "icon": "🧮",
            "bg_color": "#3b82f6",
            "action": {"type": "cmd", "value": "calc"}
        }
    ]
}

def _default_config():
    return copy.deepcopy(DEFAULT_CONFIG)

def load_config():
    if not os.path.exists(CONFIG_FILE):
        config = _default_config()
        save_config(config)
        return config

    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            config = json.load(f)
        if not isinstance(config, dict):
            raise ValueError("Config must be a JSON object")

        # Migration logic: convert single "buttons" list into "pages" dictionary
        if "pages" not in config or not isinstance(config["pages"], dict) or not config["pages"]:
            buttons = config.get("buttons", [])
            config["pages"] = {
                "page_1": {
                    "id": "page_1",
                    "name": "Hauptseite",
                    "buttons": buttons
                }
            }

        if "active_page_id" not in config or config["active_page_id"] not in config["pages"]:
            config["active_page_id"] = list(config["pages"].keys())[0]

        return config
    except Exception as e:
        print(f"Error loading config: {e}")
        return _default_config()


def save_config(config_data):
    try:
        os.makedirs(APP_DIR, exist_ok=True)
        tmp_file = CONFIG_FILE + ".tmp"
        with open(tmp_file, "w", encoding="utf-8") as f:
            json.dump(config_data, f, indent=2, ensure_ascii=False)
        os.replace(tmp_file, CONFIG_FILE)
        return True
    except Exception as e:
        print(f"Error saving config: {e}")
        return False

