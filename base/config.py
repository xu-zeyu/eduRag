"""
应用配置模块

配置来源优先级：环境变量 > config.{env}.yaml > config.yaml
敏感信息（密钥/密码）只放在 .env 中
"""

import os
from pathlib import Path

import yaml
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# 路径常量
BASE_DIR = Path(__file__).resolve().parent.parent
CONFIG_DIR = BASE_DIR / "base"
APP_ENV = os.getenv("APP_ENV", "dev")


def _load_yaml() -> dict:
    """加载并合并 yaml 配置"""
    # 读取基础配置
    with open(CONFIG_DIR / "config.yaml", encoding="utf-8") as f:
        cfg = yaml.safe_load(f) or {}

    # 读取环境配置并合并
    env_file = CONFIG_DIR / f"config.{APP_ENV}.yaml"
    if env_file.exists():
        with open(env_file, encoding="utf-8") as f:
            env_cfg = yaml.safe_load(f) or {}
        _deep_merge(cfg, env_cfg)

    return cfg


def _deep_merge(base: dict, override: dict) -> dict:
    """递归合并字典，override 覆盖 base"""
    for key, value in override.items():
        if key in base and isinstance(base[key], dict) and isinstance(value, dict):
            _deep_merge(base[key], value)
        else:
            base[key] = value
    return base


# 预加载 yaml 配置
_yaml = _load_yaml()


class Config(BaseSettings):
    """
    应用配置

    使用方式：
        from base.setting import config

        config.app.name          # 应用名
        config.llm.api_key       # LLM API Key（从 .env 读取）
        config.database.url      # 数据库连接串（自动拼接）
        config.redis.host        # Redis 主机
    """

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ---- 环境 ----
    app_env: str = Field(default=APP_ENV)

    # ---- 敏感配置（从 .env 读取）----
    llm_api_key: str = Field(default="")
    db_username: str = Field(default="")
    db_password: str = Field(default="")
    redis_password: str = Field(default="")

    @property
    def app(self):
        """应用配置"""
        return _AppConfig(**_yaml.get("app", {}))

    @property
    def llm(self):
        """LLM 配置"""
        cfg = _yaml.get("llm", {})
        cfg["api_key"] = self.llm_api_key
        return _LLMConfig(**cfg)

    @property
    def database(self):
        """数据库配置"""
        cfg = _yaml.get("database", {})
        cfg["username"] = self.db_username
        cfg["password"] = self.db_password
        return _DatabaseConfig(**cfg)

    @property
    def redis(self):
        """Redis 配置"""
        cfg = _yaml.get("redis", {})
        cfg["password"] = self.redis_password
        return _RedisConfig(**cfg)

    @property
    def log(self):
        """日志配置"""
        return _LogConfig(**_yaml.get("log", {}))


# ---- 配置数据类 ----


class _AppConfig:
    def __init__(self, name: str = "EduRAG", port: int = 8080):
        self.name = name
        self.port = port


class _LLMConfig:
    def __init__(
        self,
        url: str = "",
        model: str = "",
        api_key: str = "",
        temperature: float = 0.7,
        max_tokens: int = 4096,
    ):
        self.url = url
        self.model = model
        self.api_key = api_key
        self.temperature = temperature
        self.max_tokens = max_tokens


class _DatabaseConfig:
    def __init__(
        self,
        host: str = "localhost",
        port: int = 3306,
        name: str = "",
        username: str = "",
        password: str = "",
    ):
        self.host = host
        self.port = port
        self.name = name
        self.username = username
        self.password = password

    @property
    def url(self) -> str:
        """SQLAlchemy 连接串"""
        return f"mysql+pymysql://{self.username}:{self.password}@{self.host}:{self.port}/{self.name}?charset=utf8mb4"


class _RedisConfig:
    def __init__(
        self,
        host: str = "localhost",
        port: int = 6379,
        password: str = "",
        db: int = 0,
    ):
        self.host = host
        self.port = port
        self.password = password
        self.db = db


class _LogConfig:
    def __init__(self, level: str = "INFO", file: str = "logs/app.log"):
        self.level = level
        self.file = file


# 全局配置实例
config = Config()
