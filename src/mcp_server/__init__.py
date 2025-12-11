"""
MCP Analytics Server Package
============================
Model Context Protocol server for data analytics workflows.

This package provides:
- 7 MCP Tools for analytics automation
- Multi-source data coordination
- Schema drift detection
- Sequential thinking for complex queries
- Memory-based analysis recall

Architecture:
    core/       - Core infrastructure (context, config)
    tools/      - MCP tool handlers
    services/   - Business logic services
    sequential_thinking/  - Query decomposition & execution
    memory/     - Analysis history & similarity search

Usage:
    python -m src.mcp_server.server

Version: 2.0.0
"""

__version__ = '2.0.0'
__author__ = 'N.B.Duy'

# Expose main components for easy import
from .core.context_manager import ContextManager
from .core.config import ServerConfig

__all__ = [
    'ContextManager',
    'ServerConfig',
    '__version__'
]
