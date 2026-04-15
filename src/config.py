"""
配置管理 - 医嘱计费时空矛盾检测器
支持从 config.yaml 读取配置，支持配置矛盾阈值、科室白名单/黑名单、时间窗口参数
"""
import os
from typing import Optional, List, Dict, Any
import yaml


class Config:
    """配置管理类"""

    DEFAULT_CONFIG = {
        "detection": {
            "enabled_types": ["T1", "T2", "T3", "T4", "T5"],
            "time_window_hours": 24,
            "cache_ttl_minutes": 30,
        },
        "departments": {
            "whitelist": [],      # 仅检测这些科室，为空表示全部
            "blacklist": [],      # 排除这些科室
        },
        "severity": {
            "T1": "high",
            "T2": "high",
            "T3": "high",
            "T4": "medium",
            "T5": "medium",
        },
        "thresholds": {
            "T1": 0.10,   # T1 矛盾比例阈值（超过则告警）
            "T2": 0.10,
            "T3": 0.05,
            "T4": 0.08,
            "T5": 0.07,
        },
        "data_quality": {
            "enabled": True,
            "check_null_timestamps": True,
            "check_cross_day_orders": True,
            "check_multiple_visits": True,
            "check_orphan_charges": True,
            "check_time_inconsistency": True,
            "cross_day_threshold_days": 30,
        },
        "logging": {
            "level": "INFO",
            "file": "logs/audit.log",
        },
        "web": {
            "host": "127.0.0.1",
            "port": 5000,
            "debug": False,
        },
    }

    def __init__(self, config_path: Optional[str] = None):
        """初始化配置

        Args:
            config_path: 配置文件路径（默认使用项目根目录的 config.yaml）
        """
        self._config: Dict[str, Any] = self.DEFAULT_CONFIG.copy()
        self._config_path = config_path
        if config_path is None:
            # 查找项目根目录的 config.yaml
            project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            default_path = os.path.join(project_root, "config.yaml")
            if os.path.exists(default_path):
                self._config_path = default_path

        if self._config_path and os.path.exists(self._config_path):
            self.load(self._config_path)

    def load(self, config_path: str) -> "Config":
        """从 YAML 文件加载配置

        Args:
            config_path: 配置文件路径

        Returns:
            self（支持链式调用）
        """
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                loaded = yaml.safe_load(f)
            if loaded:
                self._deep_update(self._config, loaded)
        except Exception as e:
            print(f"Warning: Failed to load config from {config_path}: {e}")
        return self

    def save(self, config_path: Optional[str] = None) -> "Config":
        """保存配置到 YAML 文件

        Args:
            config_path: 配置文件路径（默认使用当前配置路径）

        Returns:
            self（支持链式调用）
        """
        path = config_path or self._config_path
        if path is None:
            raise ValueError("No config path specified")
        with open(path, "w", encoding="utf-8") as f:
            yaml.dump(self._config, f, allow_unicode=True, default_flow_style=False)
        return self

    def get(self, key: str, default: Any = None) -> Any:
        """获取配置值（支持点号分隔的路径，如 'detection.enabled_types'）

        Args:
            key: 配置键（支持嵌套，如 'detection.time_window_hours'）
            default: 默认值

        Returns:
            配置值
        """
        keys = key.split(".")
        value = self._config
        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                return default
        return value

    def set(self, key: str, value: Any) -> "Config":
        """设置配置值（支持点号分隔的路径）

        Args:
            key: 配置键（支持嵌套，如 'detection.time_window_hours'）
            value: 配置值

        Returns:
            self（支持链式调用）
        """
        keys = key.split(".")
        config = self._config
        for k in keys[:-1]:
            if k not in config:
                config[k] = {}
            config = config[k]
        config[keys[-1]] = value
        return self

    @property
    def enabled_types(self) -> List[str]:
        """获取启用的矛盾类型"""
        return self.get("detection.enabled_types", ["T1", "T2", "T3", "T4", "T5"])

    @property
    def time_window_hours(self) -> int:
        """获取时间窗口（小时）"""
        return self.get("detection.time_window_hours", 24)

    @property
    def cache_ttl_minutes(self) -> int:
        """获取缓存 TTL（分钟）"""
        return self.get("detection.cache_ttl_minutes", 30)

    @property
    def dept_whitelist(self) -> List[str]:
        """获取科室白名单"""
        return self.get("departments.whitelist", [])

    @property
    def dept_blacklist(self) -> List[str]:
        """获取科室黑名单"""
        return self.get("departments.blacklist", [])

    def is_dept_allowed(self, dept_code: str) -> bool:
        """检查科室是否允许检测

        Args:
            dept_code: 科室代码

        Returns:
            True if allowed, False otherwise
        """
        whitelist = self.dept_whitelist
        blacklist = self.dept_blacklist

        # 白名单优先：若设置了白名单，只检测白名单内的科室
        if whitelist:
            return dept_code in whitelist
        # 黑名单：排除黑名单内的科室
        return dept_code not in blacklist

    @property
    def severity_map(self) -> Dict[str, str]:
        """获取严重等级映射"""
        return self.get("severity", {
            "T1": "high",
            "T2": "high",
            "T3": "high",
            "T4": "medium",
            "T5": "medium",
        })

    @property
    def thresholds(self) -> Dict[str, float]:
        """获取矛盾比例阈值"""
        return self.get("thresholds", {
            "T1": 0.10,
            "T2": 0.10,
            "T3": 0.05,
            "T4": 0.08,
            "T5": 0.07,
        })

    @property
    def data_quality_enabled(self) -> bool:
        """数据质量检查是否启用"""
        return self.get("data_quality.enabled", True)

    @property
    def data_quality_config(self) -> Dict[str, Any]:
        """获取数据质量检查配置"""
        return self.get("data_quality", {})

    @property
    def log_level(self) -> str:
        """获取日志级别"""
        return self.get("logging.level", "INFO")

    @property
    def log_file(self) -> str:
        """获取日志文件路径"""
        return self.get("logging.file", "logs/audit.log")

    @property
    def web_host(self) -> str:
        """获取 Web 服务地址"""
        return self.get("web.host", "127.0.0.1")

    @property
    def web_port(self) -> int:
        """获取 Web 服务端口"""
        return self.get("web.port", 5000)

    @property
    def web_debug(self) -> bool:
        """获取 Web 调试模式"""
        return self.get("web.debug", False)

    def to_dict(self) -> Dict[str, Any]:
        """返回配置字典"""
        return self._config.copy()

    @staticmethod
    def _deep_update(base: dict, update: dict) -> None:
        """深度更新字典"""
        for key, value in update.items():
            if isinstance(value, dict) and key in base and isinstance(base[key], dict):
                Config._deep_update(base[key], value)
            else:
                base[key] = value


# 全局配置实例
_global_config: Optional[Config] = None


def get_config(config_path: Optional[str] = None) -> Config:
    """获取全局配置实例（单例模式）

    Args:
        config_path: 配置文件路径（仅在首次调用时生效）

    Returns:
        Config 实例
    """
    global _global_config
    if _global_config is None:
        _global_config = Config(config_path)
    return _global_config


def reset_config() -> None:
    """重置全局配置（用于测试）"""
    global _global_config
    _global_config = None