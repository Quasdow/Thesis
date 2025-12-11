"""
Core Module
===========
Core infrastructure for MCP Analytics Server.

Components:
    - ContextManager: Persistent context storage
    - ServerConfig: Server configuration management
"""

from .context_manager import ContextManager
from .config import ServerConfig

__all__ = ['ContextManager', 'ServerConfig']
