"""
RSS 수집기 (category 추출 기능 포함)
"""
import feedparser
import hashlib
import requests
import urllib3
from datetime import datetime
from dateutil import parser
from bs4 import BeautifulSoup
from db.connection import get_connection
from config.settings import Settings

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


class RssCollector:
    """RSS 피드 수집 및 카테고리 추출"""

    def __init__(self):
        self.session = requests.Session()
        self.headers = {"User-Agent": Settings.USER_AGENT}

    def generate_dedup_key(self, link: str) -> str:
        """중복 방지 키 생성"""
        return hashlib.sha256(link.encode()).hexdigest()

    def extract_category_from_entry(self, entry) -> str:
        """
        RSS entry에서 직접 category 정보 추출
        많은 RSS 피드는 category 태그를 제공합니다.
        """
        # 1. RSS 표준 category 태그
        if hasattr(entry, 'tags') and entry.tags:
            categories = [tag.get('term', '') for tag in entry.tags if tag.get('term')]
            if categories:
                return categories[0]  # 첫 번째 카테고리 반환

        # 2. category 필드 (일부 RSS)
        if hasattr(entry, 'category') and entry.category:
            return entry.category

        # 3. 카테고리 정보가 없으면 None
        return None

    def extract_category_from_html(self, url: str) -> str:
        """
        기사 URL에서 HTML 메타 태그로 카테고리 추출
        (RSS에 없을 경우 fallback)
        """
        try:
            resp = self.session.get(
                url,
                headers=self.headers,
                timeout=10,
                allow_redirects=True,
                verify=False
            )
            if resp.status_code != 200:
                return None

            soup = BeautifulSoup(resp.text, "html.parser")

            # 메타 태그 우선순위대로 탐색
            meta_candidates = [
                {"property": "article:section"},
                {"name": "section"},
                {"name": "category"},
                {"property": "section"},
            ]

            for attrs in meta_candidates:
                tag = soup.find("meta", attrs=attrs)
                if tag and tag.get("content"):
                    cat = tag["content"].strip()
                    if cat:
                        return cat

            return None
        except Exception:
            return None

    def collect_rss(self):
        """RSS 수집 (category 포함)"""
        conn = get_connection()
        cur = conn.cursor()
        print(f"=== ⚔️ 뉴스 수집기 가동 ({datetime.now().strftime('%H:%M:%S')}) ===")

        for source, (strategy, url) in Settings.RSS_FEEDS.items():
            print(f"📡 {source} 검색...", end="")
            try:
                response = self.session.get(
                    url,
                    headers=self.headers,
                    timeout=Settings.REQUEST_TIMEOUT,
                    verify=False
                )
                feed = feedparser.parse(response.content)

                count = 0
                for entry in feed.entries:
                    link = entry.link
                    title = entry.title
                    summary = entry.get('description', '') or entry.get('summary', '')
                    raw_date = entry.get('published', str(datetime.now()))

                    try:
                        parsed_date = parser.parse(raw_date)
                    except:
                        parsed_date = datetime.now()

                    # [핵심] RSS entry에서 category 추출
                    rss_category = self.extract_category_from_entry(entry)

                    # RSS에서 못 가져왔으면 HTML에서 시도 (선택적)
                    # if not rss_category:
                    #     rss_category = self.extract_category_from_html(link)

                    dedup_key = self.generate_dedup_key(link)

                    cur.execute("""
                        INSERT INTO raw_rss_item (
                            source, strategy, title, link, published_raw,
                            summary_raw, dedup_key, rss_category_raw
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (dedup_key) DO NOTHING
                        RETURNING id;
                    """, (source, strategy, title, link, raw_date,
                          summary, dedup_key, rss_category))

                    raw_id = cur.fetchone()
                    if raw_id:
                        cur.execute("""
                            INSERT INTO news_article (
                                raw_rss_id, source, url, title,
                                summary_rss, status, published_at
                            )
                            VALUES (%s, %s, %s, %s, %s, 'PENDING', %s)
                        """, (raw_id[0], source, link, title, summary, parsed_date))
                        count += 1

                conn.commit()
                print(f" ✅ {count}건")
            except Exception as e:
                print(f" ❌ 에러: {e}")
                conn.rollback()

        conn.close()
        print("✨ RSS 수집 완료.\n")
