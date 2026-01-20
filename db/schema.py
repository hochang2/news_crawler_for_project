"""
Database schema definitions and migrations
DB 설계 문서 기반 5개 테이블 스키마
"""
from .connection import get_connection


def create_tables():
    """
    테이블 생성 (초기 설정)
    5개 테이블: raw_rss_item, news_article, news_event, news_event_article, news_reconstructed_article
    """
    print("⏳ DB 연결 및 테이블 생성 중...", end="")

    conn = get_connection()
    cur = conn.cursor()

    # ========================================
    # 1. raw_rss_item - RSS 원본 로그 테이블
    # ========================================
    cur.execute("""
        CREATE TABLE IF NOT EXISTS raw_rss_item (
            id BIGSERIAL PRIMARY KEY,
            source VARCHAR(50),
            strategy VARCHAR(20),
            title TEXT,
            link TEXT,
            published_raw TEXT,
            summary_raw TEXT,
            rss_category_raw TEXT,
            dedup_key VARCHAR(100) UNIQUE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)

    cur.execute("""
        CREATE INDEX IF NOT EXISTS idx_raw_rss_item_source ON raw_rss_item(source);
        CREATE INDEX IF NOT EXISTS idx_raw_rss_item_dedup_key ON raw_rss_item(dedup_key);
        CREATE INDEX IF NOT EXISTS idx_raw_rss_item_created_at ON raw_rss_item(created_at);
    """)

    # ========================================
    # 2. news_article - 가공된 기사 기본 단위 테이블
    # ========================================
    cur.execute("""
        CREATE TABLE IF NOT EXISTS news_article (
            id BIGSERIAL PRIMARY KEY,
            raw_rss_id BIGINT REFERENCES raw_rss_item(id),
            source VARCHAR(50),
            url TEXT,
            title TEXT,
            published_at TIMESTAMP,
            status VARCHAR(20) DEFAULT 'PENDING',

            -- 내용 / 요약
            content TEXT,
            summary TEXT,
            summary_rss TEXT,

            -- 분석/검색용 필드 (embedding은 migrate_schema에서 추가)
            category VARCHAR(50),
            sentiment VARCHAR(20),
            keywords TEXT,
            meta_info JSONB,

            -- 점수 / 품질 / 관리용
            importance_score FLOAT DEFAULT 0.0,
            content_quality_score FLOAT DEFAULT 0.0,
            overall_quality_score FLOAT DEFAULT 0.0,
            classification_confidence FLOAT DEFAULT 0.0,
            is_representative BOOLEAN DEFAULT FALSE,
            is_deleted BOOLEAN DEFAULT FALSE,
            deleted_at TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)

    cur.execute("""
        CREATE INDEX IF NOT EXISTS idx_news_article_status ON news_article(status);
        CREATE INDEX IF NOT EXISTS idx_news_article_category ON news_article(category);
        CREATE INDEX IF NOT EXISTS idx_news_article_published ON news_article(published_at);
        CREATE INDEX IF NOT EXISTS idx_news_article_quality ON news_article(overall_quality_score);
        CREATE INDEX IF NOT EXISTS idx_news_article_source ON news_article(source);
        CREATE INDEX IF NOT EXISTS idx_news_article_is_deleted ON news_article(is_deleted);
    """)

    # ========================================
    # 3. news_event - 사건/이슈 단위 테이블
    # ========================================
    cur.execute("""
        CREATE TABLE IF NOT EXISTS news_event (
            id BIGSERIAL PRIMARY KEY,
            main_title TEXT,
            description TEXT,
            main_category VARCHAR(50),
            main_entities TEXT,
            first_published_at TIMESTAMP,
            last_published_at TIMESTAMP,
            importance_score FLOAT DEFAULT 0.0,
            is_active BOOLEAN DEFAULT TRUE,
            is_deleted BOOLEAN DEFAULT FALSE,
            deleted_at TIMESTAMP,
            meta_info JSONB,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)

    cur.execute("""
        CREATE INDEX IF NOT EXISTS idx_news_event_category ON news_event(main_category);
        CREATE INDEX IF NOT EXISTS idx_news_event_active ON news_event(is_active);
        CREATE INDEX IF NOT EXISTS idx_news_event_importance ON news_event(importance_score);
        CREATE INDEX IF NOT EXISTS idx_news_event_last_published ON news_event(last_published_at);
    """)

    # ========================================
    # 4. news_event_article - 사건-기사 매핑 테이블 (다대다)
    # ========================================
    cur.execute("""
        CREATE TABLE IF NOT EXISTS news_event_article (
            event_id BIGINT REFERENCES news_event(id) ON DELETE CASCADE,
            article_id BIGINT REFERENCES news_article(id) ON DELETE CASCADE,
            stance_label VARCHAR(20),
            role VARCHAR(20),
            fact_density FLOAT DEFAULT 0.0,
            is_representative BOOLEAN DEFAULT FALSE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (event_id, article_id)
        );
    """)

    cur.execute("""
        CREATE INDEX IF NOT EXISTS idx_event_article_event ON news_event_article(event_id);
        CREATE INDEX IF NOT EXISTS idx_event_article_article ON news_event_article(article_id);
        CREATE INDEX IF NOT EXISTS idx_event_article_representative ON news_event_article(is_representative);
    """)

    # ========================================
    # 5. news_reconstructed_article - 재구성 기사 테이블
    # ========================================
    cur.execute("""
        CREATE TABLE IF NOT EXISTS news_reconstructed_article (
            id BIGSERIAL PRIMARY KEY,
            event_id BIGINT REFERENCES news_event(id),
            main_article_id BIGINT REFERENCES news_article(id),
            stance_label VARCHAR(20),
            main_category VARCHAR(50),
            title TEXT,
            content TEXT,
            keywords TEXT,
            based_on_article_ids JSONB,
            importance_score FLOAT DEFAULT 0.0,
            quality_score FLOAT DEFAULT 0.0,
            rank_score FLOAT DEFAULT 0.0,
            is_active BOOLEAN DEFAULT TRUE,
            is_deleted BOOLEAN DEFAULT FALSE,
            deleted_at TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)

    cur.execute("""
        CREATE INDEX IF NOT EXISTS idx_reconstructed_event ON news_reconstructed_article(event_id);
        CREATE INDEX IF NOT EXISTS idx_reconstructed_category ON news_reconstructed_article(main_category);
        CREATE INDEX IF NOT EXISTS idx_reconstructed_active ON news_reconstructed_article(is_active);
        CREATE INDEX IF NOT EXISTS idx_reconstructed_rank ON news_reconstructed_article(rank_score);
    """)

    conn.commit()
    conn.close()
    print(" ✅ 완료!")
    print("🎉 테이블 생성 완료! (news_db 준비됨)")


def migrate_schema():
    """스키마 마이그레이션 (임베딩 및 pgvector 추가)"""
    conn = get_connection()
    cur = conn.cursor()
    print("🔧 pgvector 및 임베딩 컬럼 업데이트 중...")

    # 1. pgvector 확장 활성화 (DB 권한 필요)
    try:
        cur.execute("CREATE EXTENSION IF NOT EXISTS vector;")
    except Exception as e:
        print(f"⚠️ pgvector 확장을 설치할 수 없습니다. (권한 확인 필요): {e}")

    # 2. 임베딩 컬럼 추가 (BGE-M3 모델은 1024차원)
    cur.execute("""
        ALTER TABLE news_article
        ADD COLUMN IF NOT EXISTS embedding vector(1024);
    """)

    # 3. 임베딩 인덱스 추가 (코사인 유사도 검색용)
    try:
        cur.execute("""
            CREATE INDEX IF NOT EXISTS idx_news_article_embedding
            ON news_article USING ivfflat (embedding vector_cosine_ops)
            WITH (lists = 100);
        """)
    except Exception as e:
        print(f"⚠️ 임베딩 인덱스 생성 실패 (데이터가 충분하지 않을 수 있음): {e}")

    conn.commit()
    conn.close()
    print("✅ 임베딩 스키마 마이그레이션 완료")


def add_missing_columns():
    """
    기존 테이블에 누락된 컬럼 추가 (기존 DB 호환용)
    이미 컬럼이 있으면 무시됨
    """
    conn = get_connection()
    cur = conn.cursor()
    print("🔧 누락된 컬럼 추가 중...")

    # news_article 테이블 신규 컬럼들
    new_columns = [
        ("news_article", "summary", "TEXT"),
        ("news_article", "sentiment", "VARCHAR(20)"),
        ("news_article", "meta_info", "JSONB"),
        ("news_article", "is_representative", "BOOLEAN DEFAULT FALSE"),
        ("news_article", "is_deleted", "BOOLEAN DEFAULT FALSE"),
        ("news_article", "deleted_at", "TIMESTAMP"),
    ]

    for table, column, dtype in new_columns:
        try:
            cur.execute(f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS {column} {dtype};")
        except Exception as e:
            print(f"⚠️ {table}.{column} 추가 실패: {e}")

    conn.commit()
    conn.close()
    print("✅ 누락된 컬럼 추가 완료")
