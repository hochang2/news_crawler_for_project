"""
Configuration module for news analysis pipeline
"""
from .settings import Settings
from .database import DB_CONFIG

__all__ = ['Settings', 'DB_CONFIG']
