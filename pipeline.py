"""
뉴스 수집-분석 통합 파이프라인
각 단계별 타이밍 측정 및 결과 리포트 생성

사용법:
    python pipeline.py              # 전체 파이프라인 실행
    python pipeline.py --collect    # RSS 수집만
    python pipeline.py --extract    # 본문 추출만
    python pipeline.py --analyze    # 분석만 (카테고리, 키워드, 임베딩)
    python pipeline.py --report     # 결과 리포트만

주석 처리 안내:
    - 타이밍 측정을 끄려면 ENABLE_TIMING = False로 설정
    - 리포트 생성을 끄려면 ENABLE_REPORT = False로 설정
"""
import sys
import os
import time
import argparse
from datetime import datetime
from dataclasses import dataclass, field
from typing import Dict, List, Optional

# 모듈 경로 확보
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from db.connection import get_connection
from crawler.rss_collector import RssCollector
from crawler.content_extractor import ContentExtractor
from analyzer.keyword_extractor import KeywordExtractor
from analyzer.classifier import CategoryClassifier
from analyzer.embedder import NewsEmbedder

# ============================================================
# 설정 (필요 없으면 False로 변경)
# ============================================================
ENABLE_TIMING = True   # 타이밍 측정 활성화
ENABLE_REPORT = True   # 리포트 생성 활성화


@dataclass
class PipelineResult:
    """파이프라인 실행 결과"""
    stage: str
    start_time: datetime = field(default_factory=datetime.now)
    end_time: Optional[datetime] = None
    duration_seconds: float = 0.0
    items_processed: int = 0
    items_success: int = 0
    items_failed: int = 0
    details: Dict = field(default_factory=dict)

    def finish(self):
        self.end_time = datetime.now()
        self.duration_seconds = (self.end_time - self.start_time).total_seconds()


class NewsPipeline:
    """뉴스 수집-분석 통합 파이프라인"""

    def __init__(self, verbose: bool = True):
        self.verbose = verbose
        self.results: List[PipelineResult] = []

    def log(self, msg: str):
        if self.verbose:
            print(msg)

    # ========================================
    # 1단계: RSS 수집
    # ========================================
    def collect_rss(self) -> PipelineResult:
        """RSS 피드에서 기사 메타 수집"""
        result = PipelineResult(stage="RSS 수집")
        self.log("\n" + "=" * 60)
        self.log("📡 [1단계] RSS 수집 시작")
        self.log("=" * 60)

        try:
            # 수집 전 기사 수
            conn = get_connection()
            cur = conn.cursor()
            cur.execute("SELECT COUNT(*) FROM news_article")
            before_count = cur.fetchone()[0]
            conn.close()

            # RSS 수집
            collector = RssCollector()
            collector.collect_rss()

            # 수집 후 기사 수
            conn = get_connection()
            cur = conn.cursor()
            cur.execute("SELECT COUNT(*) FROM news_article")
            after_count = cur.fetchone()[0]
            conn.close()

            result.items_processed = after_count - before_count
            result.items_success = result.items_processed
            result.details = {
                'new_articles': result.items_processed,
                'total_articles': after_count
            }

        except Exception as e:
            result.items_failed = 1
            result.details['error'] = str(e)
            self.log(f"❌ RSS 수집 실패: {e}")

        result.finish()
        self.results.append(result)
        self.log(f"✅ RSS 수집 완료: {result.items_processed}건 / {result.duration_seconds:.2f}초")
        return result

    # ========================================
    # 2단계: 본문 추출
    # ========================================
    def extract_content(self, num_workers: int = 4) -> PipelineResult:
        """기사 본문 추출 (병렬 처리)"""
        result = PipelineResult(stage="본문 추출")
        self.log("\n" + "=" * 60)
        self.log("📰 [2단계] 본문 추출 시작")
        self.log("=" * 60)

        try:
            # 추출 대상 조회
            conn = get_connection()
            cur = conn.cursor()
            cur.execute("""
                SELECT COUNT(*) FROM news_article
                WHERE status IN ('PENDING', 'FAILED_EMPTY', 'ERROR')
            """)
            target_count = cur.fetchone()[0]
            conn.close()

            result.items_processed = target_count

            if target_count == 0:
                self.log("💤 추출할 기사가 없습니다.")
            else:
                extractor = ContentExtractor()
                extractor.extract_parallel(num_workers=num_workers)

            # 성공/실패 통계
            conn = get_connection()
            cur = conn.cursor()
            cur.execute("""
                SELECT status, COUNT(*) FROM news_article
                GROUP BY status
            """)
            status_counts = dict(cur.fetchall())
            conn.close()

            result.items_success = status_counts.get('COMPLETE', 0) + status_counts.get('ANALYZED', 0)
            result.items_failed = status_counts.get('ERROR', 0) + status_counts.get('FAILED_EMPTY', 0)
            result.details = {'status_breakdown': status_counts}

        except Exception as e:
            result.items_failed = result.items_processed
            result.details['error'] = str(e)
            self.log(f"❌ 본문 추출 실패: {e}")

        result.finish()
        self.results.append(result)
        self.log(f"✅ 본문 추출 완료: {result.items_processed}건 / {result.duration_seconds:.2f}초")
        return result

    # ========================================
    # 3단계: 분석 (카테고리, 키워드, 임베딩)
    # ========================================
    def analyze_articles(self, batch_size: int = 10, force_cpu: bool = False) -> PipelineResult:
        """기사 분석 (카테고리, 키워드, 임베딩)"""
        result = PipelineResult(stage="기사 분석")
        self.log("\n" + "=" * 60)
        self.log("🔬 [3단계] 기사 분석 시작 (카테고리 + 키워드 + BGE-M3 임베딩)")
        self.log("=" * 60)

        timing_details = {
            'model_load': 0.0,
            'classification': 0.0,
            'keyword_extraction': 0.0,
            'embedding': 0.0,
            'db_update': 0.0
        }

        try:
            # 모델 로딩
            model_start = time.time()
            kw_extractor = KeywordExtractor()
            classifier = CategoryClassifier()
            embedder = NewsEmbedder(force_cpu=force_cpu)
            timing_details['model_load'] = time.time() - model_start

            # 디바이스 정보
            device_info = embedder.get_device_info()
            result.details['device'] = device_info

            conn = get_connection()
            cur = conn.cursor()

            # 분석 대상 조회
            cur.execute("""
                SELECT
                    N.id, N.title, N.content, N.source, R.rss_category_raw
                FROM news_article N
                LEFT JOIN raw_rss_item R ON N.raw_rss_id = R.id
                WHERE (N.embedding IS NULL OR N.category IS NULL)
                  AND N.status = 'COMPLETE'
                ORDER BY N.created_at DESC;
            """)
            rows = cur.fetchall()
            result.items_processed = len(rows)

            self.log(f"🎯 분석 대상: {result.items_processed}건")

            if result.items_processed == 0:
                self.log("💤 분석할 기사가 없습니다.")
                conn.close()
                result.finish()
                self.results.append(result)
                return result

            # 배치 처리 준비
            processed = 0
            batch_texts = []
            batch_ids = []
            batch_data = []

            for art_id, title, content, source, rss_cat_hint in rows:
                full_text = f"{title}\n{content}" if content else title
                if not full_text.strip():
                    continue

                batch_texts.append(full_text)
                batch_ids.append(art_id)
                batch_data.append((art_id, full_text, rss_cat_hint))

                # 배치 처리
                if len(batch_texts) >= batch_size:
                    processed += self._process_batch(
                        cur, conn, batch_data, batch_texts,
                        classifier, kw_extractor, embedder, timing_details
                    )
                    batch_texts = []
                    batch_ids = []
                    batch_data = []

                    if processed % 50 == 0:
                        self.log(f"   📊 진행: {processed}/{result.items_processed}건")

            # 남은 배치 처리
            if batch_texts:
                processed += self._process_batch(
                    cur, conn, batch_data, batch_texts,
                    classifier, kw_extractor, embedder, timing_details
                )

            conn.commit()
            conn.close()

            result.items_success = processed
            result.items_failed = result.items_processed - processed
            result.details['timing'] = timing_details

        except Exception as e:
            result.items_failed = result.items_processed
            result.details['error'] = str(e)
            self.log(f"❌ 분석 실패: {e}")
            import traceback
            traceback.print_exc()

        result.finish()
        self.results.append(result)
        self.log(f"✅ 분석 완료: {result.items_success}건 / {result.duration_seconds:.2f}초")
        return result

    def _process_batch(self, cur, conn, batch_data, batch_texts,
                      classifier, kw_extractor, embedder, timing_details) -> int:
        """배치 단위 처리"""
        processed = 0

        # 1. 임베딩 생성 (배치)
        embed_start = time.time()
        embeddings, _ = embedder.generate_embeddings_batch(batch_texts, batch_size=len(batch_texts))
        timing_details['embedding'] += time.time() - embed_start

        for i, (art_id, full_text, rss_cat_hint) in enumerate(batch_data):
            try:
                # 2. 카테고리 분류
                class_start = time.time()
                main_cat, confidence = classifier.classify_main_category(full_text, rss_cat_hint)
                timing_details['classification'] += time.time() - class_start

                # 3. 키워드 추출
                kw_start = time.time()
                _, keywords_str = kw_extractor.extract_keywords(full_text)
                timing_details['keyword_extraction'] += time.time() - kw_start

                # 4. DB 업데이트
                db_start = time.time()
                vec = embeddings[i] if i < len(embeddings) else None

                if vec:
                    cur.execute("""
                        UPDATE news_article
                        SET
                            embedding = %s,
                            category = %s,
                            keywords = %s,
                            classification_confidence = %s,
                            status = 'ANALYZED',
                            updated_at = NOW()
                        WHERE id = %s
                    """, (vec, main_cat, keywords_str, confidence, art_id))
                    processed += 1

                timing_details['db_update'] += time.time() - db_start

            except Exception as e:
                self.log(f"   ⚠️ ID {art_id} 처리 실패: {e}")

        conn.commit()
        return processed

    # ========================================
    # 결과 리포트 생성
    # ========================================
    def generate_report(self) -> str:
        """파이프라인 실행 결과 리포트 생성"""
        if not ENABLE_REPORT:
            return ""

        report_lines = []
        report_lines.append("\n" + "=" * 70)
        report_lines.append("📊 파이프라인 실행 결과 리포트")
        report_lines.append("=" * 70)
        report_lines.append(f"생성 시각: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        report_lines.append("")

        total_duration = 0.0
        total_processed = 0
        total_success = 0

        for r in self.results:
            report_lines.append(f"📌 [{r.stage}]")
            report_lines.append(f"   - 소요시간: {r.duration_seconds:.2f}초")
            report_lines.append(f"   - 처리: {r.items_processed}건")
            report_lines.append(f"   - 성공: {r.items_success}건 / 실패: {r.items_failed}건")

            if 'timing' in r.details:
                t = r.details['timing']
                report_lines.append(f"   - 세부 타이밍:")
                report_lines.append(f"       모델 로딩: {t.get('model_load', 0):.2f}초")
                report_lines.append(f"       카테고리 분류: {t.get('classification', 0):.2f}초")
                report_lines.append(f"       키워드 추출: {t.get('keyword_extraction', 0):.2f}초")
                report_lines.append(f"       임베딩 생성: {t.get('embedding', 0):.2f}초")
                report_lines.append(f"       DB 저장: {t.get('db_update', 0):.2f}초")

            if 'device' in r.details:
                d = r.details['device']
                report_lines.append(f"   - 디바이스: {d.get('device', 'unknown')}")
                if 'gpu_name' in d:
                    report_lines.append(f"       GPU: {d['gpu_name']}")

            report_lines.append("")
            total_duration += r.duration_seconds
            total_processed += r.items_processed
            total_success += r.items_success

        # 요약
        report_lines.append("-" * 70)
        report_lines.append("📈 전체 요약")
        report_lines.append(f"   - 총 소요시간: {total_duration:.2f}초 ({total_duration/60:.1f}분)")
        report_lines.append(f"   - 총 처리: {total_processed}건")
        report_lines.append(f"   - 총 성공: {total_success}건")
        if total_processed > 0:
            report_lines.append(f"   - 기사당 평균: {total_duration/total_processed*1000:.1f}ms")
        report_lines.append("=" * 70)

        report = "\n".join(report_lines)

        # 리포트 파일 저장
        report_file = f"pipeline_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        with open(report_file, 'w', encoding='utf-8') as f:
            f.write(report)

        self.log(report)
        self.log(f"\n📄 리포트 저장됨: {report_file}")

        return report

    # ========================================
    # 전체 파이프라인 실행
    # ========================================
    def run_full_pipeline(self, num_workers: int = 4, force_cpu: bool = False):
        """전체 파이프라인 실행"""
        self.log("\n" + "🚀" * 20)
        self.log("뉴스 수집-분석 통합 파이프라인 시작")
        self.log("🚀" * 20)

        pipeline_start = time.time()

        # 1. RSS 수집
        self.collect_rss()

        # 2. 본문 추출
        self.extract_content(num_workers=num_workers)

        # 3. 분석
        self.analyze_articles(force_cpu=force_cpu)

        # 결과 리포트
        self.generate_report()

        total_time = time.time() - pipeline_start
        self.log(f"\n🎉 전체 파이프라인 완료! 총 소요시간: {total_time:.2f}초 ({total_time/60:.1f}분)")


def main():
    parser = argparse.ArgumentParser(description="뉴스 수집-분석 파이프라인")
    parser.add_argument('--collect', action='store_true', help='RSS 수집만 실행')
    parser.add_argument('--extract', action='store_true', help='본문 추출만 실행')
    parser.add_argument('--analyze', action='store_true', help='분석만 실행')
    parser.add_argument('--report', action='store_true', help='결과 리포트만 생성')
    parser.add_argument('--workers', type=int, default=4, help='본문 추출 병렬 워커 수')
    parser.add_argument('--cpu', action='store_true', help='임베딩에 CPU 강제 사용')
    args = parser.parse_args()

    pipeline = NewsPipeline()

    # 특정 단계만 실행
    if args.collect:
        pipeline.collect_rss()
        pipeline.generate_report()
    elif args.extract:
        pipeline.extract_content(num_workers=args.workers)
        pipeline.generate_report()
    elif args.analyze:
        pipeline.analyze_articles(force_cpu=args.cpu)
        pipeline.generate_report()
    elif args.report:
        # DB 상태 조회하여 리포트 생성
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("SELECT status, COUNT(*) FROM news_article GROUP BY status")
        print("\n📊 현재 DB 상태:")
        for status, count in cur.fetchall():
            print(f"   {status}: {count}건")
        conn.close()
    else:
        # 전체 파이프라인 실행
        pipeline.run_full_pipeline(num_workers=args.workers, force_cpu=args.cpu)


if __name__ == "__main__":
    main()
