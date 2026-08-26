"""
config.py 类型提示文件

让 PyCharm 能够识别配置属性的自动补全
"""

from typing import List, Optional


class AttrDict:
    """支持点号访问的只读递归字典包装"""
    DATA_DIR: str

    def __init__(self, data: dict): ...
    def __setattr__(self, name: str, value) -> None: ...
    def __delattr__(self, name: str) -> None: ...
    def __repr__(self) -> str: ...
    def to_dict(self) -> dict: ...


class AppConfig(AttrDict):
    """应用配置"""
    name: str
    port: int
    valid_sources: List[str]
    customer_service_phone: str


class LLMConfig(AttrDict):
    """LLM 配置"""
    url: str
    model: str
    temperature: float
    max_tokens: int
    api_key: str


class DatabaseConfig(AttrDict):
    """数据库配置"""
    host: str
    port: int
    name: str
    username: str
    password: str
    url: str


class RedisConfig(AttrDict):
    """Redis 配置"""
    host: str
    port: int
    db: int
    password: str


class LogConfig(AttrDict):
    """日志配置"""
    level: str
    file: str


class MilvusConfig(AttrDict):
    """Milvus 配置"""
    host: str
    port: int
    database_name: str
    collection_name: str


class RetrievalConfig(AttrDict):
    """检索配置"""
    parent_chunk_size: int
    child_chunk_size: int
    chunk_overlap: int
    retrieval_k: int
    candidate_m: int


class Config:
    """全局配置类"""
    # 路径常量
    PROJECT_ROOT: str
    LOG_DIR: str
    DATA_DIR: str
    MODELS_DIR: str
    EDU_DOCUMENT_LOADERS_DIR: str

    # yaml 配置
    app: AppConfig
    llm: LLMConfig
    database: DatabaseConfig
    redis: RedisConfig
    log: LogConfig
    milvus: MilvusConfig
    retrieval: RetrievalConfig


# 全局配置实例
attrDict: AttrDict
config: Config
