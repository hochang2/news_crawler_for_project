"""
본문 추출기 (Hybrid: Direct + Selenium)
"""
import time
import trafilatura
from multiprocessing import Pool
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager
from db.connection import get_connection
from config.settings import Settings


class ContentExtractor:
    """기사 본문 추출기"""

    @staticmethod
    def init_driver():
        """Selenium 브라우저 초기화"""
        chrome_options = Options()
        chrome_options.page_load_strategy = 'eager'
        prefs = {"profile.managed_default_content_settings.images": 2}
        chrome_options.add_experimental_option("prefs", prefs)
        chrome_options.add_argument("--headless=new")
        chrome_options.add_argument("--no-sandbox")
        chrome_options.add_argument("--disable-dev-shm-usage")
        chrome_options.add_argument("--disable-gpu")
        chrome_options.add_argument("--log-level=3")
        chrome_options.add_argument(f"user-agent={Settings.USER_AGENT}")

        service = Service(ChromeDriverManager().install())
        return webdriver.Chrome(service=service, options=chrome_options)

    @staticmethod
    def process_single_article(article_data):
        """
        개별 기사 처리 (병렬 처리용)

        Args:
            article_data: (art_id, url, source, strategy)

        Returns:
            str: 처리 결과 메시지
        """
        art_id, url, source, strategy = article_data

        conn = get_connection()
        cur = conn.cursor()
        driver = None

        try:
            text = None

            # [A] Selenium 방식
            if strategy == 'selenium':
                driver = ContentExtractor.init_driver()
                driver.set_page_load_timeout(Settings.SELENIUM_PAGE_LOAD_TIMEOUT)
                try:
                    driver.get(url)
                    time.sleep(2)
                    text = trafilatura.extract(
                        driver.page_source,
                        include_comments=False,
                        include_tables=False
                    )
                except Exception:
                    text = None
                finally:
                    if driver:
                        driver.quit()

            # [B] Direct 방식
            else:
                downloaded = trafilatura.fetch_url(url)
                if downloaded:
                    text = trafilatura.extract(
                        downloaded,
                        include_comments=False,
                        include_tables=False
                    )

            # [저장]
            if text and len(text.strip()) > 0:
                cur.execute("""
                    UPDATE news_article
                    SET content = %s, status = 'COMPLETE', updated_at = NOW()
                    WHERE id = %s
                """, (text, art_id))
                conn.commit()
                return f"✅ {source}"
            else:
                cur.execute("""
                    UPDATE news_article
                    SET status = 'FAILED_EMPTY'
                    WHERE id = %s
                """, (art_id,))
                conn.commit()
                return f"⚠️ {source} (빈 내용)"

        except Exception:
            conn.rollback()
            cur.execute("""
                UPDATE news_article
                SET status = 'ERROR'
                WHERE id = %s
            """, (art_id,))
            conn.commit()
            return f"❌ {source} 에러"

        finally:
            if driver:
                try:
                    driver.quit()
                except:
                    pass
            conn.close()

    def extract_parallel(self, num_workers=None):
        """병렬 본문 추출"""
        if num_workers is None:
            num_workers = Settings.PARALLEL_WORKERS

        # 1. 대상 조회
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("""
            SELECT N.id, N.url, N.source, R.strategy
            FROM news_article N
            JOIN raw_rss_item R ON N.raw_rss_id = R.id
            WHERE N.status IN ('PENDING', 'FAILED_EMPTY', 'FAILED_DOWNLOAD', 'ERROR')
        """)
        articles = cur.fetchall()
        conn.close()

        if not articles:
            print("💤 수집할 기사가 없습니다.")
            return

        print(f"🚀 병렬 수집 시작! (대상: {len(articles)}건, 워커: {num_workers}명)")

        # 2. 병렬 처리
        with Pool(processes=num_workers) as pool:
            for i, result in enumerate(pool.imap_unordered(
                self.process_single_article, articles
            )):
                print(f"[{i+1}/{len(articles)}] {result}")

        print("🏁 전체 작업 종료.")
