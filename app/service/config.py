"""Configuration loader for CPU Bridge"""
import os
import re
import yaml
from typing import Dict, Any, Optional
from pathlib import Path


class Config:
    """Configuration manager that loads YAML and environment variables"""
    
    def __init__(self, config_path: Optional[str] = None):
        self.config: Dict[str, Any] = {}
        self._load_config(config_path)
        self._override_with_env()
        self._validate()
    
    def _expand_env_vars(self, text: str) -> str:
        """Expand environment variables in format ${VAR:-default}"""
        def replace_var(match):
            var_expr = match.group(1)
            # Handle ${VAR:-default} format
            if ':-' in var_expr:
                var_name, default = var_expr.split(':-', 1)
                return os.getenv(var_name, default)
            else:
                return os.getenv(var_expr, '')
        
        pattern = r'\$\{([^}]+)\}'
        return re.sub(pattern, replace_var, text)
    
    def _load_config(self, config_path: Optional[str] = None):
        """Load base configuration from YAML file"""
        if config_path is None:
            config_path = os.getenv("CONFIG_FILE_PATH", "configs/config.yaml")
        
        base_config_path = Path(config_path)
        if not base_config_path.exists():
            raise FileNotFoundError(f"Configuration file not found: {config_path}")
        
        with open(base_config_path, 'r') as f:
            content = f.read()
            # Expand environment variables in YAML content
            content = self._expand_env_vars(content)
            self.config = yaml.safe_load(content) or {}
        
        # Load environment-specific overrides
        env = os.getenv("APP_ENVIRONMENT", "production")
        if env == "development":
            dev_config_path = Path("configs/config.dev.yaml")
            if dev_config_path.exists():
                with open(dev_config_path, 'r') as f:
                    content = f.read()
                    content = self._expand_env_vars(content)
                    dev_config = yaml.safe_load(content) or {}
                    self._deep_merge(self.config, dev_config)
        elif env == "production":
            prod_config_path = Path("configs/config.prod.yaml")
            if prod_config_path.exists():
                with open(prod_config_path, 'r') as f:
                    content = f.read()
                    content = self._expand_env_vars(content)
                    prod_config = yaml.safe_load(content) or {}
                    self._deep_merge(self.config, prod_config)
    
    def _deep_merge(self, base: Dict, override: Dict):
        """Deep merge two dictionaries"""
        for key, value in override.items():
            if key in base and isinstance(base[key], dict) and isinstance(value, dict):
                self._deep_merge(base[key], value)
            else:
                base[key] = value
    
    def _override_with_env(self):
        """Override configuration with environment variables"""
        # Auth secrets
        if os.getenv("GATEWAY_TO_BRIDGE_SECRET"):
            self.config.setdefault("auth", {})["gateway_to_bridge_secret"] = os.getenv("GATEWAY_TO_BRIDGE_SECRET")
        if os.getenv("BRIDGE_TO_GPU_SECRET"):
            self.config.setdefault("auth", {})["bridge_to_gpu_secret"] = os.getenv("BRIDGE_TO_GPU_SECRET")
        
        # GPU URLs
        for i in range(1, 10):  # Support up to 9 nodes per provider
            flux_url = os.getenv(f"FLUX_GPU_{i}_URL")
            if flux_url:
                self._update_gpu_node(f"flux-gpu-{i}", flux_url)
            qwen_url = os.getenv(f"QWEN_GPU_{i}_URL")
            if qwen_url:
                self._update_gpu_node(f"qwen-gpu-{i}", qwen_url)
        
        # Kafka
        kafka_brokers = []
        for i in range(1, 10):
            broker = os.getenv(f"KAFKA_BROKER_{i}")
            if broker:
                kafka_brokers.append(broker)
        if kafka_brokers:
            self.config.setdefault("kafka", {})["brokers"] = kafka_brokers
        
        # MinIO
        if os.getenv("MINIO_ENDPOINT"):
            self.config.setdefault("minio", {})["endpoint"] = os.getenv("MINIO_ENDPOINT")
        if os.getenv("MINIO_ACCESS_KEY"):
            self.config.setdefault("minio", {})["access_key"] = os.getenv("MINIO_ACCESS_KEY")
        if os.getenv("MINIO_SECRET_KEY"):
            self.config.setdefault("minio", {})["secret_key"] = os.getenv("MINIO_SECRET_KEY")
        if os.getenv("MINIO_BUCKET"):
            self.config.setdefault("minio", {})["bucket"] = os.getenv("MINIO_BUCKET")
        
        # PostgreSQL - support both DATABASE_URL and POSTGRES_CONNECTION_STRING
        database_url = os.getenv("DATABASE_URL") or os.getenv("POSTGRES_CONNECTION_STRING")
        if database_url:
            self.config.setdefault("postgresql", {})["connection_string"] = database_url
    
    def _update_gpu_node(self, node_id: str, base_url: str):
        """Update or add GPU node configuration"""
        gpu_nodes = self.config.setdefault("gpu_nodes", [])
        for node in gpu_nodes:
            if node.get("node_id") == node_id:
                node["base_url"] = base_url
                return
        # Node not found, add it (provider inferred from node_id)
        provider = "flux" if "flux" in node_id.lower() else "qwen"
        gpu_nodes.append({
            "node_id": node_id,
            "base_url": base_url,
            "provider": provider,
            "timeout_seconds": 30,
            "retry_attempts": 3
        })
    
    def _validate(self):
        """Validate required configuration values"""
        required_paths = [
            "auth.gateway_to_bridge_secret",
            "auth.bridge_to_gpu_secret",
            "kafka.brokers",
            "kafka.topics.completed_raw",
            "kafka.topics.completed_public",
            "minio.endpoint",
            "minio.access_key",
            "minio.secret_key",
            "minio.bucket",
        ]
        
        for path in required_paths:
            keys = path.split(".")
            value = self.config
            for key in keys:
                if not isinstance(value, dict) or key not in value:
                    raise ValueError(f"Missing required configuration: {path}")
                value = value[key]
        
        # Validate PostgreSQL - either connection_string or host+database
        pg_config = self.config.get("postgresql", {})
        connection_string = pg_config.get("connection_string")
        if not connection_string or (isinstance(connection_string, str) and 
                                     (not connection_string.strip() or connection_string.startswith("${") and ":-" not in connection_string)):
            # If no connection string, require host and database
            if not pg_config.get("host") or not pg_config.get("database"):
                raise ValueError("Missing required configuration: postgresql.connection_string or (postgresql.host and postgresql.database)")
        
        # Validate provider configuration
        providers_config = self.config.get("providers", {})
        if not providers_config:
            raise ValueError("At least one provider must be configured")
        
        # Check that at least one provider is enabled
        enabled_providers = [
            provider for provider, config in providers_config.items()
            if config.get("enabled", False)
        ]
        if not enabled_providers:
            raise ValueError("At least one provider must be enabled")
        
        # Validate LB configuration for enabled providers
        for provider, provider_config in providers_config.items():
            if provider_config.get("enabled", False):
                lb_config = provider_config.get("load_balancer", {})
                if not lb_config.get("primary"):
                    raise ValueError(f"Primary Load Balancer URL required for enabled provider: {provider}")
    
    def get(self, path: str, default: Any = None) -> Any:
        """Get configuration value by dot-separated path"""
        keys = path.split(".")
        value = self.config
        for key in keys:
            if not isinstance(value, dict):
                return default
            value = value.get(key, default)
            if value is default:
                return default
        return value
    
    def get_message_broker_config(self) -> Dict[str, Any]:
        """Get message broker configuration for the abstraction layer"""
        kafka_config = self.config.get("kafka", {})
        brokers = kafka_config.get("brokers", [])
        connection_string = ",".join(brokers)
        
        topics = {
            "completed_raw": kafka_config.get("topics", {}).get("completed_raw", "vton.completed.raw"),
            "completed_public": kafka_config.get("topics", {}).get("completed_public", "vton.completed.public")
        }
        
        consumer_config = kafka_config.get("consumer", {})
        
        return {
            "message_broker": {
                "type": "kafka",
                "connection_string": connection_string,
                "topics": topics,
                "group_id": consumer_config.get("group_id", "cpu-bridge-consumer-group"),
                "auto_offset_reset": consumer_config.get("auto_offset_reset", "latest"),
                "enable_auto_commit": consumer_config.get("enable_auto_commit", True)
            }
        }


# Global config instance
_config: Optional[Config] = None


def get_config() -> Config:
    """Get global configuration instance"""
    global _config
    if _config is None:
        _config = Config()
    return _config


def set_config(config: Config):
    """Set global configuration instance (for testing)"""
    global _config
    _config = config

