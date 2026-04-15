"""
日志系统 - 医嘱计费时空矛盾检测器
结构化 JSON 格式日志，支持日志级别控制
"""
import os
import json
import time
import logging
from datetime import datetime
from typing import Optional, Dict, Any, List
from logging.handlers import RotatingFileHandler


# 日志级别映射
LOG_LEVELS = {
    "DEBUG": logging.DEBUG,
    "INFO": logging.INFO,
    "WARNING": logging.WARNING,
    "ERROR": logging.ERROR,
    "CRITICAL": logging.CRITICAL
}

# 默认日志级别
DEFAULT_LOG_LEVEL = "INFO"


class StructuredLogFormatter(logging.Formatter):
    """JSON 格式日志格式化器"""

    def __init__(self, include_extra: bool = True):
        super().__init__()
        self.include_extra = include_extra

    def format(self, record: logging.LogRecord) -> str:
        log_data = {
            "timestamp": datetime.fromtimestamp(record.created).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno
        }

        # 添加额外字段
        if self.include_extra and hasattr(record, "extra_data"):
            log_data["extra"] = record.extra_data

        # 添加异常信息
        if record.exc_info:
            log_data["exception"] = self.formatException(record.exc_info)

        return json.dumps(log_data, ensure_ascii=False)


class AuditLogger:
    """审计日志记录器"""

    _instance: Optional["AuditLogger"] = None
    _initialized: bool = False

    def __init__(self):
        self.log_dir = os.path.join(os.path.dirname(__file__), "..", "logs")
        self.log_level = DEFAULT_LOG_LEVEL
        self.logger: Optional[logging.Logger] = None
        self._log_file_path: Optional[str] = None

    @classmethod
    def get_instance(cls) -> "AuditLogger":
        """获取单例实例"""
        if cls._instance is None:
            cls._instance = AuditLogger()
        return cls._instance

    def initialize(
        self,
        log_level: str = DEFAULT_LOG_LEVEL,
        log_dir: str = None,
        log_file_prefix: str = "audit"
    ) -> "AuditLogger":
        """初始化日志记录器

        Args:
            log_level: 日志级别 (DEBUG/INFO/WARNING/ERROR/CRITICAL)
            log_dir: 日志目录（默认使用项目 logs/ 目录）
            log_file_prefix: 日志文件前缀
        """
        if log_dir is not None:
            self.log_dir = log_dir

        self.log_level = log_level.upper()

        # 创建日志目录
        os.makedirs(self.log_dir, exist_ok=True)

        # 生成日志文件路径（按日期）
        log_date = datetime.now().strftime("%Y%m%d")
        self._log_file_path = os.path.join(
            self.log_dir, f"{log_file_prefix}_{log_date}.log"
        )

        # 创建 logger
        self.logger = logging.getLogger("audit")
        self.logger.setLevel(LOG_LEVELS.get(self.log_level, logging.INFO))
        self.logger.handlers.clear()

        # 文件处理器（JSON格式）
        file_handler = RotatingFileHandler(
            self._log_file_path,
            maxBytes=10 * 1024 * 1024,  # 10MB
            backupCount=5,
            encoding="utf-8"
        )
        file_handler.setLevel(LOG_LEVELS.get(self.log_level, logging.INFO))
        file_handler.setFormatter(StructuredLogFormatter())

        # 控制台处理器（普通格式）
        console_handler = logging.StreamHandler()
        console_handler.setLevel(LOG_LEVELS.get(self.log_level, logging.INFO))
        console_formatter = logging.Formatter(
            "%(asctime)s - %(levelname)s - %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S"
        )
        console_handler.setFormatter(console_formatter)

        self.logger.addHandler(file_handler)
        self.logger.addHandler(console_handler)

        self._initialized = True
        return self

    def _log(
        self,
        level: str,
        message: str,
        extra: Dict[str, Any] = None,
        exc_info: Exception = None
    ):
        """内部日志方法"""
        if not self._initialized:
            self.initialize()

        if self.logger is None:
            return

        log_level = LOG_LEVELS.get(level.upper(), logging.INFO)
        if self.logger.level > log_level:
            return

        record = self.logger.makeRecord(
            self.logger.name,
            log_level,
            "",
            0,
            message,
            (),
            exc_info
        )
        if extra:
            record.extra_data = extra
        self.logger.handle(record)

    def debug(self, message: str, extra: Dict[str, Any] = None):
        self._log("DEBUG", message, extra)

    def info(self, message: str, extra: Dict[str, Any] = None):
        self._log("INFO", message, extra)

    def warning(self, message: str, extra: Dict[str, Any] = None):
        self._log("WARNING", message, extra)

    def error(self, message: str, extra: Dict[str, Any] = None, exc_info: Exception = None):
        self._log("ERROR", message, extra, exc_info)

    def critical(self, message: str, extra: Dict[str, Any] = None, exc_info: Exception = None):
        self._log("CRITICAL", message, extra, exc_info)


# 全局日志记录器实例
_logger: Optional[AuditLogger] = None


def get_logger(log_level: str = None, log_dir: str = None) -> AuditLogger:
    """获取全局日志记录器实例

    Args:
        log_level: 日志级别
        log_dir: 日志目录

    Returns:
        AuditLogger 实例
    """
    global _logger
    if _logger is None:
        _logger = AuditLogger.get_instance()
    if log_level is not None or log_dir is not None:
        _logger.initialize(log_level=log_level or DEFAULT_LOG_LEVEL, log_dir=log_dir)
    return _logger


class DetectionTimer:
    """检测计时器上下文管理器"""

    def __init__(self, logger: AuditLogger, operation: str, extra: Dict[str, Any] = None):
        self.logger = logger
        self.operation = operation
        self.extra = extra or {}
        self.start_time: float = 0
        self.end_time: float = 0
        self.duration: float = 0

    def __enter__(self):
        self.start_time = time.time()
        self.logger.info(
            f"开始 {self.operation}",
            extra={**self.extra, "event": f"{self.operation}_start"}
        )
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.end_time = time.time()
        self.duration = self.end_time - self.start_time

        if exc_type is None:
            self.logger.info(
                f"完成 {self.operation}",
                extra={
                    **self.extra,
                    "event": f"{self.operation}_end",
                    "duration_seconds": round(self.duration, 3)
                }
            )
        else:
            self.logger.error(
                f"{self.operation} 失败: {exc_val}",
                extra={
                    **self.extra,
                    "event": f"{self.operation}_error",
                    "duration_seconds": round(self.duration, 3),
                    "error_type": exc_type.__name__ if exc_type else None
                },
                exc_info=exc_val
            )
        return False


def log_detection_start(
    input_dir: str,
    config: Dict[str, Any] = None,
    enabled_types: List[str] = None
) -> DetectionTimer:
    """记录检测开始

    Args:
        input_dir: 输入数据目录
        config: 配置信息
        enabled_types: 启用的矛盾类型

    Returns:
        DetectionTimer 上下文管理器
    """
    logger = get_logger()
    extra = {
        "input_dir": input_dir,
        "event": "detection_start"
    }
    if enabled_types:
        extra["enabled_types"] = enabled_types
    if config:
        extra["config"] = config

    return DetectionTimer(logger, "矛盾检测", extra)


def log_detection_end(
    summary: Dict[str, Any],
    duration: float,
    input_dir: str = None
):
    """记录检测结束

    Args:
        summary: 检测结果汇总
        duration: 耗时（秒）
        input_dir: 输入数据目录
    """
    logger = get_logger()
    extra = {
        "event": "detection_end",
        "duration_seconds": round(duration, 3),
        "total_conflicts": summary.get("total", 0),
        "summary": summary
    }
    if input_dir:
        extra["input_dir"] = input_dir

    logger.info("矛盾检测完成", extra=extra)


def log_data_loaded(
    orders_count: int,
    charges_count: int,
    nursing_records_count: int,
    input_dir: str = None
):
    """记录数据加载

    Args:
        orders_count: 医嘱数量
        charges_count: 计费记录数量
        nursing_records_count: 护理记录数量
        input_dir: 输入数据目录
    """
    logger = get_logger()
    extra = {
        "event": "data_loaded",
        "orders_count": orders_count,
        "charges_count": charges_count,
        "nursing_records_count": nursing_records_count
    }
    if input_dir:
        extra["input_dir"] = input_dir

    logger.info("数据加载完成", extra=extra)


def log_report_generated(
    output_dir: str,
    report_types: List[str],
    conflicts_count: int,
    duration: float = None
):
    """记录报告生成

    Args:
        output_dir: 输出目录
        report_types: 生成的报告类型
        conflicts_count: 矛盾记录数量
        duration: 耗时（秒）
    """
    logger = get_logger()
    extra = {
        "event": "report_generated",
        "output_dir": output_dir,
        "report_types": report_types,
        "conflicts_count": conflicts_count
    }
    if duration is not None:
        extra["duration_seconds"] = round(duration, 3)

    logger.info("报告生成完成", extra=extra)


def log_error(
    operation: str,
    error: Exception,
    extra: Dict[str, Any] = None
):
    """记录错误

    Args:
        operation: 操作名称
        error: 异常对象
        extra: 额外信息
    """
    logger = get_logger()
    extra_data = {
        "event": "error",
        "operation": operation,
        "error_type": type(error).__name__,
        "error_message": str(error)
    }
    if extra:
        extra_data.update(extra)

    logger.error(f"{operation} 失败: {error}", extra=extra_data, exc_info=error)