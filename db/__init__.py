"""
Database module for news analysis pipeline
DB 설계 문서 기반 5개 테이블 구조
"""
from .connection import get_connection, close_connection, db_session
from .schema import create_tables, migrate_schema, add_missing_columns
from .models import (
    RawRssItem,
    NewsArticle,
    NewsEvent,
    NewsEventArticle,
    NewsReconstructedArticle
)

__all__ = [
    # Connection
    'get_connection',
    'close_connection',
    'db_session',
    # Schema
    'create_tables',
    'migrate_schema',
    'add_missing_columns',
    # Models
    'RawRssItem',
    'NewsArticle',
    'NewsEvent',
    'NewsEventArticle',
    'NewsReconstructedArticle'
]
