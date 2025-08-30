import json
import os
from datetime import datetime
import logging


class Config:
    """Configuration management for the library system"""

    def __init__(self, config_file="library_config.json"):
        self.config_file = config_file
        self.config = self.load_config()
        self.setup_logging()

    def load_config(self):
        """Load configuration from JSON file"""
        default_config = {
            "database": {
                "host": "localhost",
                "database": "library_management",
                "user": "postgres",
                "password": "your_password",
                "port": "5432",
            },
            "library_settings": {
                "library_name": "Community Library Management System",
                "max_borrow_days": {"regular": 14, "premium": 21, "student": 14},
                "fine_rates": {"regular": 0.50, "premium": 0.25, "student": 0.25},
                "max_renewals": 2,
                "grace_period_days": 2,
            },
            "application": {
                "version": "1.0.0",
                "debug_mode": False,
                "log_level": "INFO",
                "auto_backup": True,
                "backup_frequency_days": 7,
            },
        }

        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, "r") as f:
                    loaded_config = json.load(f)
                    # Merge with defaults
                    self.merge_config(default_config, loaded_config)
                    return default_config
            except Exception as e:
                print(f"Error loading config file: {e}")
                return default_config
        else:
            # Create default config file
            self.save_config(default_config)
            return default_config

    def merge_config(self, default, loaded):
        """Recursively merge loaded config with defaults"""
        for key, value in loaded.items():
            if key in default:
                if isinstance(value, dict) and isinstance(default[key], dict):
                    self.merge_config(default[key], value)
                else:
                    default[key] = value

    def save_config(self, config=None):
        """Save configuration to file"""
        config_to_save = config or self.config
        try:
            with open(self.config_file, "w") as f:
                json.dump(config_to_save, f, indent=4)
        except Exception as e:
            print(f"Error saving config: {e}")

    def get(self, path, default=None):
        """Get configuration value using dot notation (e.g., 'database.host')"""
        keys = path.split(".")
        value = self.config

        for key in keys:
            if isinstance(value, dict) and key in value:
                value = value[key]
            else:
                return default

        return value

    def set(self, path, value):
        """Set configuration value using dot notation"""
        keys = path.split(".")
        config = self.config

        for key in keys[:-1]:
            if key not in config:
                config[key] = {}
            config = config[key]

        config[keys[-1]] = value
        self.save_config()

    def setup_logging(self):
        """Setup logging based on configuration"""
        log_level = getattr(logging, self.get("application.log_level", "INFO"))
        debug_mode = self.get("application.debug_mode", False)

        # Create logs directory if it doesn't exist
        os.makedirs("logs", exist_ok=True)

        # Configure logging
        log_format = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"

        if debug_mode:
            logging.basicConfig(
                level=log_level,
                format=log_format,
                handlers=[
                    logging.FileHandler(
                        f'logs/library_{datetime.now().strftime("%Y%m%d")}.log'
                    ),
                    logging.StreamHandler(),
                ],
            )
        else:
            logging.basicConfig(
                level=log_level,
                format=log_format,
                handlers=[
                    logging.FileHandler(
                        f'logs/library_{datetime.now().strftime("%Y%m%d")}.log'
                    )
                ],
            )
