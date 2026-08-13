import os
import sys
import json
import re
from typing import List, Dict, Optional

if getattr(sys, 'frozen', False):
    CONFIG_FILE = os.path.join(os.path.dirname(sys.executable), "config.json")
else:
    CONFIG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")


def validate_key(key: str) -> bool:
    return bool(re.match(r'^[a-zA-Z0-9_]+$', key))


def validate_qt_bin_path(bin_path: str) -> bool:
    if not os.path.isdir(bin_path):
        return False
    windeployqt_path = os.path.join(bin_path, "windeployqt.exe")
    return os.path.isfile(windeployqt_path)


def validate_exe_path(exe_path: str) -> bool:
    return os.path.isfile(exe_path) and exe_path.lower().endswith('.exe')


def validate_dir_path(dir_path: str) -> bool:
    return os.path.isdir(dir_path)


def load_config() -> tuple:
    default_config = {
        "active_key": "",
        "qt_configs": []
    }
    if not os.path.exists(CONFIG_FILE):
        return default_config, False
    try:
        with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
            config = json.load(f)
        if "active_key" not in config or "qt_configs" not in config:
            return default_config, True
        return config, False
    except (json.JSONDecodeError, IOError):
        return default_config, True


def save_config(config: Dict) -> bool:
    try:
        with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
            json.dump(config, f, indent=2, ensure_ascii=False)
        return True
    except IOError:
        return False


class ConfigManager:
    def __init__(self):
        self.config, self.is_corrupted = load_config()

    def get_all_configs(self) -> List[Dict]:
        return self.config.get("qt_configs", [])

    def get_active_key(self) -> str:
        return self.config.get("active_key", "")

    def get_config_by_key(self, key: str) -> Optional[Dict]:
        for cfg in self.config.get("qt_configs", []):
            if cfg.get("key") == key:
                return cfg
        return None

    def add_config(self, key: str, bin_path: str) -> bool:
        if not validate_key(key):
            return False
        if not validate_qt_bin_path(bin_path):
            return False
        for cfg in self.config.get("qt_configs", []):
            if cfg.get("key") == key:
                return False
        self.config["qt_configs"].append({"key": key, "binpath": bin_path})
        self.config["active_key"] = key
        return save_config(self.config)

    def update_config(self, old_key: str, new_key: str, new_bin_path: str) -> bool:
        if not validate_key(new_key):
            return False
        if not validate_qt_bin_path(new_bin_path):
            return False
        for i, cfg in enumerate(self.config.get("qt_configs", [])):
            if cfg.get("key") == new_key and new_key != old_key:
                return False
            if cfg.get("key") == old_key:
                self.config["qt_configs"][i] = {"key": new_key, "binpath": new_bin_path}
                if self.config.get("active_key") == old_key:
                    self.config["active_key"] = new_key
                return save_config(self.config)
        return False

    def delete_config(self, key: str) -> bool:
        configs = self.config.get("qt_configs", [])
        new_configs = [cfg for cfg in configs if cfg.get("key") != key]
        if len(new_configs) == len(configs):
            return False
        self.config["qt_configs"] = new_configs
        if self.config.get("active_key") == key:
            self.config["active_key"] = new_configs[0]["key"] if new_configs else ""
        return save_config(self.config)

    def set_active_key(self, key: str) -> bool:
        for cfg in self.config.get("qt_configs", []):
            if cfg.get("key") == key:
                self.config["active_key"] = key
                return save_config(self.config)
        return False