import json
import os
from typing import Dict, Any

CONFIG_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config.json")

class ConfigLoader:
    def __init__(self, config_path: str = CONFIG_PATH):
        self.config_path = config_path
        self._config = self._load_config()

    def _load_config(self) -> Dict[str, Any]:
        if not os.path.exists(self.config_path):
            raise FileNotFoundError(f"Config file not found at {self.config_path}")
        
        with open(self.config_path, 'r', encoding='utf-8') as f:
            return json.load(f)

    def get_service_config(self) -> Dict[str, Any]:
        selected = self._config.get("selected_service")
        if not selected:
            raise ValueError("No 'selected_service' specified in config")
        
        services = self._config.get("services", {})
        service_config = services.get(selected)
        
        if not service_config:
            raise ValueError(f"Service '{selected}' not found in 'services'")
        
        return service_config

    def get_all_config(self) -> Dict[str, Any]:
        return self._config

    def get_available_services(self) -> list[str]:
        return list(self._config.get("services", {}).keys())

    def get_active_service_name(self) -> str:
        return self._config.get("selected_service", "")

    def set_active_service(self, service_name: str):
        services = self._config.get("services", {})
        if service_name not in services:
             raise ValueError(f"Service '{service_name}' does not exist.")
        self._config["selected_service"] = service_name
        self._save_config()

    def add_service_config(self, name: str, config: Dict[str, Any]):
        services = self._config.get("services", {})
        if name in services:
            raise ValueError(f"Service '{name}' already exists.")
        
        # Validate exact config structure? For now, trust the input but ensure minimal keys
        if "base_url" not in config or "api_key" not in config or "model" not in config:
             raise ValueError("Config must have base_url, api_key, and model")

        services[name] = config
        self._config["services"] = services
        self._save_config()

    def delete_service_config(self, name: str):
        services = self._config.get("services", {})
        if name not in services:
             raise ValueError(f"Service '{name}' does not exist.")
        
        if len(services) <= 1:
            raise ValueError("Cannot delete the last service.")

        if name == self._config.get("selected_service"):
             # If deleting active service, switch to another one first?
             # Or error? Let's error for safety.
             raise ValueError("Cannot delete the currently active service. Switch to another service first.")

        del services[name]
        self._config["services"] = services
        self._save_config()

    def _save_config(self):
        with open(self.config_path, 'w', encoding='utf-8') as f:
            json.dump(self._config, f, indent=2)

