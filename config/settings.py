"""
Global settings for the news pipeline
"""

class Settings:
    # Crawler settings
    PARALLEL_WORKERS = 4
    REQUEST_TIMEOUT = 15
    SELENIUM_PAGE_LOAD_TIMEOUT = 60

    # Analyzer settings
    KEYBERT_MODEL = 'paraphrase-multilingual-MiniLM-L12-v2'
    KEYWORD_TOP_N = 5
    MIN_NOUN_LENGTH = 2

    # Quality scoring weights
    QUALITY_WEIGHTS = {
        'importance': 0.4,      # 중요도 가중치
        'classification': 0.3,  # 분류 신뢰도 가중치
        'content': 0.3          # 내용 품질 가중치
    }

    # Category definitions
    MAIN_CATEGORIES = [
        '정치', '경제', '사회', '국제',
        'IT/과학', '스포츠', '문화/생활', '기타'
    ]

    # RSS Feeds (신문사별 크롤링 방식은 절대 변경 금지!)
    RSS_FEEDS = {
        '동아일보': ('direct', 'https://rss.donga.com/total.xml'),
        '한겨레':   ('direct', 'https://www.hani.co.kr/rss/'),
        '경향신문': ('direct', 'https://www.khan.co.kr/rss/rssdata/total_news.xml'),
        '매일경제': ('direct', 'https://www.mk.co.kr/rss/30000001/'),
        # 'SBS':      ('direct', 'https://news.sbs.co.kr/news/SectionRssFeed.do?sectionId=01&plink=RSSREADER'),
        # '조선일보': ('selenium', 'https://www.chosun.com/arc/outboundfeeds/rss/category/politics/?outputType=xml'),
        # '한국일보': ('selenium', 'https://news.google.com/rss/search?q=site:hankookilbo.com&hl=ko&gl=KR&ceid=KR:ko'),
        'ZDNet':    ('selenium', 'https://news.google.com/rss/search?q=site:zdnet.co.kr&hl=ko&gl=KR&ceid=KR:ko'),
        '중앙일보': ('selenium', 'https://news.google.com/rss/search?q=site:joongang.co.kr&hl=ko&gl=KR&ceid=KR:ko'),
        # 'YTN':      ('selenium', 'https://news.google.com/rss/search?q=site:ytn.co.kr&hl=ko&gl=KR&ceid=KR:ko'),
        # '한국경제': ('selenium', 'https://news.google.com/rss/search?q=site:hankyung.com&hl=ko&gl=KR&ceid=KR:ko'),
    }

    # User agent
    USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
