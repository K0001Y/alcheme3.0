"""配置管理模块"""
import os
import yaml
from pathlib import Path
from typing import Dict, List, Optional
from pydantic import BaseModel, Field


class OpenAIConfig(BaseModel):
    """OpenAI配置"""
    api_key: str
    model: str = "gpt-4o-mini"
    temperature: float = 0.7
    max_tokens: int = 2000
    base_url: Optional[str] = None


class SpeechToTextConfig(BaseModel):
    """音频转文字API配置 - DashScope"""
    api_key: str
    base_url: str = "https://dashscope-intl.aliyuncs.com/api/v1"
    model: str = "qwen3-asr-flash"
    enable_itn: bool = False
    language: Optional[str] = None


class UploadConfig(BaseModel):
    """文件上传配置"""
    temp_dir: str = "./temp"
    max_file_size: int = 1073741824  # 1GB
    allowed_video_formats: List[str] = Field(default_factory=list)


class DatabaseConfig(BaseModel):
    """数据库配置"""
    host: str = "localhost"
    port: int = 3306
    database: str = "alcheme"
    user: str = "root"
    password: str
    pool_size: int = 5
    pool_recycle: int = 3600


class JWTConfig(BaseModel):
    """JWT配置"""
    secret_key: str
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 10080  # 7天


class ModelScopeImageConfig(BaseModel):
    """ModelScope 文生图配置（限定日记用）"""
    api_key: Optional[str] = None
    base_url: str = "https://api-inference.modelscope.cn/"
    model: str = "Qwen/Qwen-Image"
    size: str = "1024x1536"


class PoemSearchConfig(BaseModel):
    """联网搜索诗句配置（限定日记：今日一句）"""

    enabled: bool = True

    # 由用户提供的搜索 API
    base_url: Optional[str] = None
    api_key: Optional[str] = None

    # 诗句 LLM 兜底（不影响全局 openai.model）
    llm_model: Optional[str] = None

    # 请求方式：GET/POST（二选一，按你提供的 API 来）
    method: str = "GET"
    query_param: str = "q"

    # 鉴权：优先 header，其次 query 参数
    api_key_header: Optional[str] = "Authorization"
    api_key_prefix: str = "Bearer "
    api_key_param: Optional[str] = None

    extra_headers: Dict[str, str] = Field(default_factory=dict)
    timeout_seconds: float = 15.0

    # 响应解析：items_path 若为空则直接在整体里找 text_fields
    items_path: Optional[str] = None  # 支持 dot path，如 "data.items"
    text_fields: List[str] = Field(default_factory=lambda: ["snippet", "content", "text", "title"])


class AppConfig(BaseModel):
    """应用总配置"""
    openai: OpenAIConfig
    modelscope_image: Optional[ModelScopeImageConfig] = Field(default=None)
    poem_search: Optional[PoemSearchConfig] = Field(default=None)
    speech_to_text: SpeechToTextConfig
    upload: UploadConfig
    database: DatabaseConfig
    jwt: JWTConfig


class ConfigLoader:
    """配置加载器（单例模式）"""
    _instance = None
    _config: AppConfig = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def _default_config_data(self) -> dict:
        """无配置文件时使用的默认结构（仅非敏感默认值，敏感项由环境变量填充）。"""
        return {
            "openai": {
                "api_key": "",
                "model": "gpt-4o-mini",
                "temperature": 0.7,
                "max_tokens": 2000,
                "base_url": None,
            },
            "speech_to_text": {
                "api_key": "",
                "base_url": "https://dashscope-intl.aliyuncs.com/api/v1",
                "model": "qwen3-asr-flash",
                "enable_itn": False,
                "language": None,
            },
            "upload": {
                "temp_dir": "./temp",
                "max_file_size": 1073741824,
                "allowed_video_formats": ["mp4", "avi", "mov", "mkv", "flv", "wmv"],
            },
            "database": {
                "host": "localhost",
                "port": 3306,
                "database": "alcheme",
                "user": "root",
                "password": "",
                "pool_size": 5,
                "pool_recycle": 3600,
            },
            "jwt": {
                "secret_key": "",
                "algorithm": "HS256",
                "access_token_expire_minutes": 10080,
            },
        }

    def load_config(self, config_path: str = "config.yml") -> AppConfig:
        """加载配置文件；敏感项可由环境变量覆盖（OPENAI_KEY、SPEECH_TO_TEXT_KEY 等）。无配置文件时使用默认结构+环境变量（魔搭创空间）。"""
        if self._config is None:
            config_file = Path(config_path)
            if config_file.exists():
                with open(config_file, "r", encoding="utf-8") as f:
                    config_data = yaml.safe_load(f) or {}
            else:
                config_data = self._default_config_data()
            
            # 环境变量覆盖（魔搭创空间等：不提交 config.yml，仅配置环境变量）
            if "openai" in config_data:
                config_data["openai"]["api_key"] = (
                    os.environ.get("OPENAI_KEY") or config_data["openai"].get("api_key") or ""
                )
            if "speech_to_text" in config_data:
                config_data["speech_to_text"]["api_key"] = (
                    os.environ.get("SPEECH_TO_TEXT_KEY") or config_data["speech_to_text"].get("api_key") or ""
                )
            if "jwt" in config_data:
                config_data["jwt"]["secret_key"] = (
                    os.environ.get("JWT_SECRET_KEY") or config_data["jwt"].get("secret_key") or ""
                )
            if "database" in config_data:
                config_data["database"]["password"] = (
                    os.environ.get("DATABASE_PASSWORD") or config_data["database"].get("password") or ""
                )
            if config_data.get("modelscope_image"):
                config_data["modelscope_image"]["api_key"] = (
                    os.environ.get("MODELSCOPE_IMAGE_KEY") or config_data["modelscope_image"].get("api_key")
                )
            if config_data.get("poem_search"):
                config_data["poem_search"]["api_key"] = (
                    os.environ.get("POEM_SEARCH_KEY") or config_data["poem_search"].get("api_key")
                )
            
            self._config = AppConfig(**config_data)
        
        return self._config

    @property
    def config(self) -> AppConfig:
        """获取配置"""
        if self._config is None:
            self.load_config()
        return self._config


# 全局配置实例
config_loader = ConfigLoader()


def get_config() -> AppConfig:
    """获取全局配置"""
    return config_loader.config
