"""
Crawler module for news collection
"""
from .rss_collector import RssCollector
from .content_extractor import ContentExtractor

__all__ = ['RssCollector', 'ContentExtractor']
