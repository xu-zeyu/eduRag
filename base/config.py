"""
应用配置模块

配置来源优先级：环境变量 > config.{env}.yaml > config.yaml
敏感信息（密钥/密码）只放在 .env 中

使用方式：
    from base.config import config

    config.app.name          # 应用名
    config.llm.api_key       # LLM API Key（从 .env 读取）
    config.database.url      # 数据库连接串（自动拼接）
    config.redis.host        # Redis 主机
    config.milvus.host       # Milvus 主机（yaml 中新增，自动可用）

在 yaml 中添加新配置后，无需修改代码，直接通过 config.xxx.yyy 访问。
敏感字段只需在 _ENV_MAPPING 中添加一行映射。
"""

import os
from pathlib import Path

import yaml

# 路径常量
BASE_DIR = Path(__file__).resolve().parent.parent
CONFIG_DIR = BASE_DIR / "base"
ENV_FILE = BASE_DIR / ".env"
APP_ENV = os.getenv("APP_ENV", "dev")
DATA_DIR = os.path.join(BASE_DIR, 'rag_qa/data')

def _load_env_file() -> None:
    """加载 .env 文件到环境变量（不覆盖已有的环境变量）"""
    if not ENV_FILE.exists():
        return
    with open(ENV_FILE, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            os.environ.setdefault(key, value)


_load_env_file()


# .env 环境变量名 -> yaml 配置路径的映射
# 格式：ENV_VAR_NAME: (yaml_section, yaml_key)
# 添加新的敏感配置时，只需在此处添加一行映射即可
_ENV_MAPPING = {
    "LLM_API_KEY": ("llm", "api_key"),
    "DB_USERNAME": ("database", "username"),
    "DB_PASSWORD": ("database", "password"),
    "REDIS_PASSWORD": ("redis", "password"),
}


def _deep_merge(base: dict, override: dict) -> dict:
    """递归合并字典，override 覆盖 base"""
    for key, value in override.items():
        if key in base and isinstance(base[key], dict) and isinstance(value, dict):
            _deep_merge(base[key], value)
        else:
            base[key] = value
    return base


def _load_yaml() -> dict:
    """加载并合并 yaml 配置"""
    with open(CONFIG_DIR / "config.yaml", encoding="utf-8") as f:
        cfg = yaml.safe_load(f) or {}

    env_file = CONFIG_DIR / f"config.{APP_ENV}.yaml"
    if env_file.exists():
        with open(env_file, encoding="utf-8") as f:
            env_cfg = yaml.safe_load(f) or {}
        _deep_merge(cfg, env_cfg)

    return cfg


def _inject_env_vars(cfg: dict) -> dict:
    """将 .env 中的敏感配置注入到 yaml 配置中"""
    for env_var, (section, key) in _ENV_MAPPING.items():
        value = os.getenv(env_var, "")
        if value:
            cfg.setdefault(section, {})[key] = value
    return cfg


def _compute_derived_values(cfg: dict) -> dict:
    """计算派生配置值（如 database.url）"""
    if "database" in cfg:
        db = cfg["database"]
        if "url" not in db and all(k in db for k in ["host", "port", "name"]):
            username = db.get("username", "")
            password = db.get("password", "")
            db["url"] = f"mysql+pymysql://{username}:{password}@{db['host']}:{db['port']}/{db['name']}?charset=utf8mb4"
    return cfg


class AttrDict:
    """支持点号访问的只读递归字典包装

    将嵌套 dict 递归转换为可通过 config.xxx.yyy 方式访问的对象。
    """
    def __init__(self, data: dict):
        for key, value in data.items():
            if isinstance(value, dict):
                value = AttrDict(value)
            object.__setattr__(self, key, value)

    def __setattr__(self, name, value):
        raise AttributeError("配置对象为只读，不支持修改")

    def __delattr__(self, name):
        raise AttributeError("配置对象为只读，不支持删除")

    def __repr__(self):
        items = ", ".join(f"{k}={v!r}" for k, v in self.__dict__.items())
        return f"AttrDict({items})"

    def to_dict(self) -> dict:
        """转回普通字典"""
        result = {}
        for key, value in self.__dict__.items():
            if isinstance(value, AttrDict):
                result[key] = value.to_dict()
            else:
                result[key] = value
        return result


# 加载配置并注入环境变量
_raw = _load_yaml()
_inject_env_vars(_raw)
_compute_derived_values(_raw)

# 全局配置数据
attrDict = AttrDict(_raw)

class Config(AttrDict):
    """配置类，继承 AttrDict 以支持 yaml 配置的点号访问"""
    def __init__(self):
        # 先初始化 AttrDict（包含 yaml 配置）
        super().__init__(_raw)
        
        # 然后设置路径常量
        object.__setattr__(self, 'PROJECT_ROOT', str(BASE_DIR))
        object.__setattr__(self, 'LOG_DIR', str(BASE_DIR / 'logs'))
        object.__setattr__(self, 'DATA_DIR', DATA_DIR)
        object.__setattr__(self, 'MODELS_DIR', str(BASE_DIR / 'rag_qa/models'))
        object.__setattr__(self, 'EDU_DOCUMENT_LOADERS_DIR', str(BASE_DIR / 'rag_qa/edu_document_loaders'))

# 全局配置实例
config = Config()