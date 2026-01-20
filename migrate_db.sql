-- DB 스키마 마이그레이션 (품질 평가 컬럼 추가)
-- 실행 방법: psql -U postgres -d news_db -f migrate_db.sql
-- 또는 Docker: docker exec -i team_news_db psql -U postgres -d news_db < migrate_db.sql

-- 1. raw_rss_item에 rss_category_raw 컬럼 추가 (이미 있으면 무시)
ALTER TABLE raw_rss_item
ADD COLUMN IF NOT EXISTS rss_category_raw TEXT;

-- 2. news_article에 품질 평가 컬럼 추가
ALTER TABLE news_article
ADD COLUMN IF NOT EXISTS importance_score FLOAT;

ALTER TABLE news_article
ADD COLUMN IF NOT EXISTS classification_confidence FLOAT;

ALTER TABLE news_article
ADD COLUMN IF NOT EXISTS content_quality_score FLOAT;

ALTER TABLE news_article
ADD COLUMN IF NOT EXISTS overall_quality_score FLOAT;

-- 3. 인덱스 추가 (성능 최적화)
CREATE INDEX IF NOT EXISTS idx_news_article_quality ON news_article(overall_quality_score);
CREATE INDEX IF NOT EXISTS idx_news_article_category ON news_article(category);
CREATE INDEX IF NOT EXISTS idx_news_article_published ON news_article(published_at);

-- 완료 메시지
SELECT '✅ DB 스키마 마이그레이션 완료!' as status;
