"""Configuration management using Pydantic settings."""

from typing import Any, Dict, Optional
from pathlib import Path
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings

from ..models.schemas import InferenceBackend


class ModelConfig(BaseModel):
    """Configuration for a specific model."""
    name: str = Field(..., description="Model name/identifier")
    path: str = Field(..., description="Path to model files")
    backend: InferenceBackend = Field(..., description="Inference backend to use")
    template: str = Field(default="simple", description="Message template to use")
    backend_config: Dict[str, Any] = Field(default_factory=dict, description="Backend-specific configuration")


class TransformersConfig(BaseModel):
    """Configuration for Transformers backend."""
    device: str = Field(default="auto", description="Device to use (auto, cpu, cuda)")
    torch_dtype: str = Field(default="auto", description="Torch dtype (auto, float16, bfloat16)")
    load_in_8bit: bool = Field(default=False, description="Load model in 8-bit precision")
    load_in_4bit: bool = Field(default=False, description="Load model in 4-bit precision")
    trust_remote_code: bool = Field(default=False, description="Trust remote code")
    use_fast_tokenizer: bool = Field(default=True, description="Use fast tokenizer")


class LlamaCppConfig(BaseModel):
    """Configuration for llama.cpp backend."""
    n_ctx: int = Field(default=2048, description="Context size")
    n_gpu_layers: int = Field(default=0, description="Number of GPU layers")
    n_threads: Optional[int] = Field(default=None, description="Number of threads")
    use_mmap: bool = Field(default=True, description="Use memory mapping")
    use_mlock: bool = Field(default=False, description="Use memory locking")
    verbose: bool = Field(default=False, description="Verbose output")


class VLLMConfig(BaseModel):
    """Configuration for vLLM backend."""
    tensor_parallel_size: int = Field(default=1, description="Tensor parallel size")
    dtype: str = Field(default="auto", description="Data type")
    gpu_memory_utilization: float = Field(default=0.9, description="GPU memory utilization")
    max_model_len: Optional[int] = Field(default=None, description="Maximum model length")
    quantization: Optional[str] = Field(default=None, description="Quantization method")


class OllamaConfig(BaseModel):
    """Configuration for Ollama backend."""
    host: str = Field(default="localhost", description="Ollama host")
    port: int = Field(default=11434, description="Ollama port")
    timeout: float = Field(default=60.0, description="Request timeout")


class DatabaseConfig(BaseModel):
    """Database configuration for SQL storage."""
    # Option 1: Full database URL (preferred)
    url: Optional[str] = Field(default="sqlite+aiosqlite:///./data/conversations.db", description="Complete database URL")
    
    # Option 2: Individual components (for backward compatibility)
    host: str = Field(default="localhost", description="Database host")
    port: int = Field(default=5432, description="Database port")
    database: str = Field(default="llm_playground", description="Database name")
    username: str = Field(default="postgres", description="Database username")
    password: str = Field(default="password", description="Database password")
    
    # Connection settings
    echo: bool = Field(default=False, description="Echo SQL queries for debugging")
    pool_size: int = Field(default=5, description="Connection pool size")
    max_overflow: int = Field(default=10, description="Maximum pool overflow")
    pool_timeout: int = Field(default=30, description="Pool timeout in seconds")


class ConversationConfig(BaseModel):
    """Configuration for conversation storage and management."""
    enabled: bool = Field(default=True, description="Enable conversation storage")
    session_ttl_minutes: int = Field(default=60, description="Session TTL in memory (minutes)")
    max_sessions_in_memory: int = Field(default=100, description="Maximum sessions to keep in memory")


class LoggingConfig(BaseModel):
    """Configuration for logging."""
    level: str = Field(default="INFO", description="Logging level")
    enable_console: bool = Field(default=True, description="Enable console logging")
    enable_file: bool = Field(default=False, description="Enable file logging")
    logs_directory: str = Field(default="./logs", description="Directory for log files")
    max_file_size_mb: int = Field(default=10, description="Maximum log file size in MB")
    backup_count: int = Field(default=5, description="Number of backup log files to keep")
    json_format: bool = Field(default=False, description="Use JSON format for structured logging")
    enable_access_logs: bool = Field(default=True, description="Enable HTTP access logs")


class AppSettings(BaseSettings):
    """Main application settings."""
    
    # API Configuration
    host: str = Field(default="127.0.0.1", description="API host")
    port: int = Field(default=8000, description="API port")
    reload: bool = Field(default=False, description="Enable auto-reload")
    
    # Model Configuration
    active_model: str = Field(..., description="Name of the active model")
    models: Dict[str, ModelConfig] = Field(default_factory=dict, description="Available models")
    
    # Backend Configurations
    transformers: TransformersConfig = Field(default_factory=TransformersConfig)
    llama_cpp: LlamaCppConfig = Field(default_factory=LlamaCppConfig)
    vllm: VLLMConfig = Field(default_factory=VLLMConfig)
    ollama: OllamaConfig = Field(default_factory=OllamaConfig)
    
    # Database Configuration
    database: DatabaseConfig = Field(default_factory=DatabaseConfig)
    
    # Conversation Configuration
    conversation: ConversationConfig = Field(default_factory=ConversationConfig)
    
    # Logging Configuration
    logging: LoggingConfig = Field(default_factory=LoggingConfig)
    
    # Legacy logging level (for backward compatibility)
    log_level: str = Field(default="INFO", description="Logging level (deprecated, use logging.level)")
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        env_nested_delimiter = "__"

    def get_active_model_config(self) -> ModelConfig:
        """Get the configuration for the active model."""
        if self.active_model not in self.models:
            raise ValueError(f"Active model '{self.active_model}' not found in configuration")
        return self.models[self.active_model]

    def get_backend_config(self, backend: InferenceBackend) -> BaseModel:
        """Get backend-specific configuration."""
        config_map = {
            InferenceBackend.TRANSFORMERS: self.transformers,
            InferenceBackend.LLAMA_CPP: self.llama_cpp,
            InferenceBackend.VLLM: self.vllm,
            InferenceBackend.OLLAMA: self.ollama,
        }
        return config_map[backend]


def load_config_from_file(config_path: Path) -> AppSettings:
    """Load configuration from YAML file."""
    import yaml
    
    if not config_path.exists():
        raise FileNotFoundError(f"Configuration file not found: {config_path}")
    
    with open(config_path, 'r') as f:
        config_data = yaml.safe_load(f)
    
    return AppSettings(**config_data)
