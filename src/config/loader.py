"""Configuration loader with hot-reload support."""

import json
import yaml
import os
from pathlib import Path
from typing import Optional, Dict, Any
from datetime import datetime

from src.config.models import AppConfig, Environment


# Default paths
CONFIG_DIR = Path(__file__).parent.parent.parent / "config"
DEFAULT_CONFIG_PATH = CONFIG_DIR / "default.yaml"


def load_config(config_path: Optional[Path] = None, env: Optional[str] = None) -> AppConfig:
    """
    Load configuration from file.
    
    Priority:
    1. Explicit config_path if provided
    2. Environment-specific file (config/{env}.yaml)
    3. Default config (config/default.yaml)
    
    Args:
        config_path: Explicit path to config file
        env: Environment name (development/staging/production)
        
    Returns:
        Validated AppConfig instance
    """
    if config_path:
        return _load_from_path(config_path)
    
    if env:
        env_path = CONFIG_DIR / f"{env}.yaml"
        if env_path.exists():
            return _load_from_path(env_path)
    
    if DEFAULT_CONFIG_PATH.exists():
        return _load_from_path(DEFAULT_CONFIG_PATH)
    
    # Return defaults if no config found
    return AppConfig()


def _load_from_path(path: Path) -> AppConfig:
    """Load config from specific path."""
    content = path.read_text()
    
    if path.suffix in ('.yaml', '.yml'):
        data = yaml.safe_load(content)
    elif path.suffix == '.json':
        data = json.loads(content)
    else:
        raise ValueError(f"Unsupported config format: {path.suffix}")
    
    # Apply environment variable overrides
    data = apply_env_overrides(data)
    
    return AppConfig(**data)


def apply_env_overrides(config: Dict[str, Any]) -> Dict[str, Any]:
    """Apply environment variable overrides to config."""
    overrides = {
        'APP_ENV': ('env', str),
        'DATABASE_URL': ('database.url', str),
        'LOG_LEVEL': ('logging.level', str),
        'DRY_RUN': ('trading.dry_run', lambda x: x.lower() == 'true'),
        'MAX_EXPOSURE': ('circuit_breaker.max_exposure', float),
    }
    
    for env_var, (config_path, converter) in overrides.items():
        value = os.getenv(env_var)
        if value is not None:
            # Navigate to nested key
            keys = config_path.split('.')
            target = config
            for key in keys[:-1]:
                if key not in target:
                    target[key] = {}
                target = target[key]
            target[keys[-1]] = converter(value)
    
    return config


def find_config_file(env: Optional[str] = None) -> Path:
    """Find configuration file."""
    if env:
        return CONFIG_DIR / f"{env}.yaml"
    return DEFAULT_CONFIG_PATH if DEFAULT_CONFIG_PATH.exists() else CONFIG_DIR / "default.yaml"


def create_default_config() -> Path:
    """Create default configuration file if it doesn't exist."""
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    
    if not DEFAULT_CONFIG_PATH.exists():
        default = {
            'env': 'development',
            'version': '2.0.0',
            'trading': {
                'poll_interval_ms': 1000,
                'max_concurrent_trades': 5,
                'execution_timeout_s': 30,
                'restart_delay_s': 5,
                'dry_run': True
            },
            'circuit_breaker': {
                'max_drawdown': 0.05,
                'max_latency_ms': 500,
                'max_consecutive_loss': 3,
                'max_exposure': 10000.0,
                'max_daily_loss': 5000.0
            },
            'risk_limits': {
                'max_position_size': 1000.0,
                'max_daily_loss': 100.0,
                'max_trades_per_hour': 10,
                'max_exposure_per_market': 500.0
            },
            'database': {
                'url': 'sqlite:///arbitrage.db',
                'echo': False
            },
            'exchanges': {}
        }
        
        with open(DEFAULT_CONFIG_PATH, 'w') as f:
            yaml.dump(default, f, default_flow_style=False)
    
    return DEFAULT_CONFIG_PATH


# Global config instance
_config_instance: Optional[AppConfig] = None


def get_config(config_path: Optional[Path] = None, reload: bool = False) -> AppConfig:
    """Get global config instance."""
    global _config_instance
    
    if _config_instance is None or reload:
        _config_instance = load_config(config_path)
    
    return _config_instance


class ConfigManager:
    """Configuration manager with optional hot-reload."""
    
    def __init__(self, config_path: Optional[Path] = None, hot_reload: bool = False):
        self.config_path = config_path or find_config_file()
        self.hot_reload = hot_reload
        self._config: Optional[AppConfig] = None
        self._last_modified: Optional[float] = None
        
        # Load initial config
        self.reload()
    
    @property
    def config(self) -> AppConfig:
        """Get current config, reload if hot-reload enabled."""
        if self.hot_reload:
            current_mtime = self.config_path.stat().st_mtime
            if self._last_modified is None or current_mtime > self._last_modified:
                self.reload()
        
        return self._config
    
    def reload(self):
        """Reload configuration from disk."""
        self._config = load_config(self.config_path)
        self._last_modified = self.config_path.stat().st_mtime
    
    def validate(self) -> bool:
        """Validate current configuration."""
        try:
            AppConfig.model_validate(self._config.model_dump())
            return True
        except Exception:
            return False
