"""
Server Configuration
====================
Centralized configuration management for MCP Analytics Server.

Handles:
- Path resolution
- Environment variable loading
- Database configuration
- Default parameters
"""

import os
from pathlib import Path
from typing import Optional, Dict, Any
from dataclasses import dataclass, field
from dotenv import dotenv_values
import logging

logger = logging.getLogger(__name__)

HOLOGRAPHIC_AVAILABLE = False
@dataclass
class DatabaseConfig:
    """PostgreSQL database configuration."""
    host: str = 'localhost'
    port: int = 5432
    database: str = 'retail_analytics'
    user: str = 'postgres'
    password: Optional[str] = None
    
    @property
    def connection_string(self) -> str:
        """Get SQLAlchemy connection string."""
        return (
            f"postgresql+psycopg2://{self.user}:{self.password}"
            f"@{self.host}:{self.port}/{self.database}"
        )


@dataclass
class PathConfig:
    """Path configuration for data and artifacts."""
    project_root: Path
    
    # Data paths
    olist_path: Path = field(init=False)
    behavior_path: Path = field(init=False)
    retail_db_path: Path = field(init=False)
    
    # Artifact paths
    manual_artifacts: Path = field(init=False)
    llm_artifacts: Path = field(init=False)
    mcp_artifacts: Path = field(init=False)
    
    # MCP specific paths
    context_store: Path = field(init=False)
    plans_dir: Path = field(init=False)
    memory_db: Path = field(init=False)
    templates_dir: Path = field(init=False)
    logs_dir: Path = field(init=False)
    generated_dir: Path = field(init=False)
    
    def __post_init__(self):
        """Initialize all paths relative to project root."""
        data_dir = self.project_root / "data"
        
        # Data paths
        self.olist_path = data_dir / "Brazilian_E-Commerce_Public_Dataset"
        self.behavior_path = data_dir / "eCommerce_behavior_data_from_multi_category_store"
        self.retail_db_path = data_dir / "Retail_Analytics_DB"
        
        # Artifact paths
        artifacts_dir = data_dir / "artifacts"
        self.manual_artifacts = artifacts_dir / "manual"
        self.llm_artifacts = artifacts_dir / "llm"
        self.mcp_artifacts = artifacts_dir / "mcp"
        
        # MCP specific paths
        self.context_store = self.mcp_artifacts / "context_store.json"
        self.plans_dir = self.mcp_artifacts / "plans"
        self.memory_db = self.mcp_artifacts / "analysis_memory.db"
        self.templates_dir = self.mcp_artifacts / "code_templates"
        self.logs_dir = self.mcp_artifacts / "logs"
        self.generated_dir = self.mcp_artifacts / "generated"
    
    def ensure_directories(self):
        """Create all required directories."""
        directories = [
            self.manual_artifacts,
            self.llm_artifacts,
            self.mcp_artifacts,
            self.plans_dir,
            self.templates_dir,
            self.logs_dir,
            self.generated_dir
        ]
        
        for directory in directories:
            directory.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"Ensured {len(directories)} directories exist")


@dataclass
class AnalysisConfig:
    """Analysis parameters configuration."""
    exchange_rate_brl_usd: float = 5.0
    behavior_sample_rows: int = 2_000_000
    chunked_processing_size: int = 500_000
    fuzzy_match_threshold: int = 75
    pii_masking_enabled: bool = False
    default_top_n: int = 10
    max_plan_steps: int = 10


class ServerConfig:
    """
    Main server configuration class.
    
    Centralizes all configuration for the MCP Analytics Server.
    
    Usage:
        config = ServerConfig()
        config = ServerConfig(project_root="/custom/path")
    """
    
    def __init__(
        self,
        project_root: Optional[str] = None,
        env_file: Optional[str] = None
    ):
        """
        Initialize server configuration.
        
        Args:
            project_root: Project root directory (auto-detected if None)
            env_file: Path to .env file (default: {project_root}/.env)
        """
        # Detect project root
        if project_root is None:
            # Go up from src/mcp_server/core/config.py to project root
            current = Path(__file__).resolve()
            project_root = current.parent.parent.parent.parent
        
        self.project_root = Path(project_root)
        
        # Load environment variables
        self._load_env(env_file)
        
        # Initialize sub-configs
        self.paths = PathConfig(project_root=self.project_root)
        self.database = self._init_database_config()
        self.analysis = AnalysisConfig()
        
        # Ensure directories exist
        self.paths.ensure_directories()
        
        logger.info(f"ServerConfig initialized")
        logger.info(f"  Project root: {self.project_root}")
    
    def _load_env(self, env_file: Optional[str] = None):
        """Load environment variables from .env file."""
        if env_file is None:
            env_file = self.project_root / '.env'
        else:
            env_file = Path(env_file)
        
        if env_file.exists():
            env_dict = dotenv_values(env_file)
            for key, value in env_dict.items():
                if value:
                    os.environ[key] = value
            logger.info(f"Loaded environment from: {env_file}")
        else:
            logger.warning(f"Environment file not found: {env_file}")
    
    def _init_database_config(self) -> DatabaseConfig:
        """Initialize database configuration."""
        return DatabaseConfig(
            host=os.getenv('POSTGRES_HOST', 'localhost'),
            port=int(os.getenv('POSTGRES_PORT', 5432)),
            database=os.getenv('POSTGRES_DATABASE', 'retail_analytics'),
            user=os.getenv('POSTGRES_USER', 'postgres'),
            password=os.getenv('POSTGRES_PASSWORD')
        )
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert configuration to dictionary."""
        return {
            'project_root': str(self.project_root),
            'paths': {
                'olist': str(self.paths.olist_path),
                'retail_db': str(self.paths.retail_db_path),
                'mcp_artifacts': str(self.paths.mcp_artifacts),
                'context_store': str(self.paths.context_store),
                'memory_db': str(self.paths.memory_db)
            },
            'database': {
                'host': self.database.host,
                'port': self.database.port,
                'database': self.database.database,
                'user': self.database.user
            },
            'analysis': {
                'exchange_rate': self.analysis.exchange_rate_brl_usd,
                'default_top_n': self.analysis.default_top_n,
                'max_plan_steps': self.analysis.max_plan_steps
            }
        }


# Global config instance (lazy initialization)
_config: Optional[ServerConfig] = None


def get_config(project_root: Optional[str] = None) -> ServerConfig:
    """
    Get or create global configuration instance.
    
    Args:
        project_root: Project root (only used on first call)
        
    Returns:
        ServerConfig instance
    """
    global _config
    
    if _config is None:
        _config = ServerConfig(project_root=project_root)
    
    return _config
