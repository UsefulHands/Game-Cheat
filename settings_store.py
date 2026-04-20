import json
import os


def build_default_config(data_dir):
    return {
        "strike_area": {"rect": None, "path": os.path.join(data_dir, "strike_area.png"), "isSelected": False},
        "pull_area": {"rect": None, "path": os.path.join(data_dir, "pull_area.png"), "isSelected": False},
        "take_fish_area": {"rect": None, "path": os.path.join(data_dir, "take_fish_area.png"), "isSelected": False},
        "take_item_area": {"rect": None, "path": os.path.join(data_dir, "take_item_area.png"), "isSelected": False},
        "minigame_fish_area": {"rect": None, "isSelected": False},
        "minigame_braces_area": {"rect": None, "isSelected": False},
        "bait_point": {"x": 0, "y": 0, "isSelected": False},
        "take_fish_point": {"x": 0, "y": 0, "isSelected": False},
        "take_item_point": {"x": 0, "y": 0, "isSelected": False},
        "minigame_mode": "clever",
    }


def load_settings(db_path, data_dir):
    default_config = build_default_config(data_dir)
    if os.path.exists(db_path):
        try:
            with open(db_path, "r", encoding="utf-8") as file_handle:
                saved_data = json.load(file_handle)

            updated = False
            for key, value in default_config.items():
                if key not in saved_data:
                    saved_data[key] = value
                    updated = True
                    continue

                if not isinstance(value, dict):
                    continue

                if not isinstance(saved_data.get(key), dict):
                    saved_data[key] = value
                    updated = True
                    continue

                if "path" in value:
                    if saved_data[key].get("path") != value["path"]:
                        saved_data[key]["path"] = value["path"]
                        updated = True

                if "isSelected" not in saved_data[key]:
                    if saved_data[key].get("rect") is not None:
                        saved_data[key]["isSelected"] = True
                    elif saved_data[key].get("x", 0) != 0 or saved_data[key].get("y", 0) != 0:
                        saved_data[key]["isSelected"] = True
                    else:
                        saved_data[key]["isSelected"] = value.get("isSelected", False)
                    updated = True

            if updated:
                with open(db_path, "w", encoding="utf-8") as write_handle:
                    json.dump(saved_data, write_handle, indent=4)
            return saved_data
        except Exception:
            pass
    return default_config


def save_settings(db_path, config):
    with open(db_path, "w", encoding="utf-8") as file_handle:
        json.dump(config, file_handle, indent=4)
