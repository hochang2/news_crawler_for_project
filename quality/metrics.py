"""
기사 품질 평가 메트릭
"""
import re
from datetime import datetime
from typing import Optional


class ImportanceMetrics:
    """기사 중요도 평가 메트릭"""

    # 언론사별 가중치 (주요 종합지 > 경제지 > 기타)
    SOURCE_WEIGHTS = {
        '조선일보': 1.0, '중앙일보': 1.0, '동아일보': 1.0,
        '한겨레': 0.95, '경향신문': 0.95, '한국일보': 0.9,
        '매일경제': 0.9, '한국경제': 0.9,
        'SBS': 0.85, 'YTN': 0.85,
        'ZDNet': 0.8
    }

    # 주요 시간대 (오전 7~9시, 점심 12~1시, 저녁 6~8시는 주요 뉴스 시간)
    PRIME_HOURS = [7, 8, 9, 12, 18, 19, 20]

    @staticmethod
    def calculate_importance(
        content: str,
        source: str,
        published_at: Optional[datetime] = None,
        keywords_list: list = None
    ) -> float:
        """
        기사 중요도 점수 계산 (0.0 ~ 1.0)

        평가 기준:
        - 본문 길이 (너무 짧으면 속보성 단신)
        - 언론사 가중치
        - 발행 시간대
        - 키워드 다양성
        """
        score = 0.0

        # 1. 본문 길이 점수 (40%)
        content_len = len(content) if content else 0
        if content_len < 300:
            length_score = 0.3  # 단신
        elif content_len < 800:
            length_score = 0.6  # 중간
        elif content_len < 1500:
            length_score = 0.8  # 양호
        else:
            length_score = 1.0  # 심층 기사

        score += length_score * 0.4

        # 2. 언론사 가중치 (30%)
        source_weight = ImportanceMetrics.SOURCE_WEIGHTS.get(source, 0.7)
        score += source_weight * 0.3

        # 3. 발행 시간대 점수 (15%)
        if published_at:
            hour = published_at.hour
            if hour in ImportanceMetrics.PRIME_HOURS:
                time_score = 1.0
            elif 6 <= hour <= 23:
                time_score = 0.7
            else:
                time_score = 0.5  # 심야/새벽
            score += time_score * 0.15
        else:
            score += 0.5 * 0.15  # 시간 정보 없으면 중간값

        # 4. 키워드 다양성 점수 (15%)
        if keywords_list and len(keywords_list) > 0:
            keyword_diversity = min(len(keywords_list) / 5.0, 1.0)
            score += keyword_diversity * 0.15
        else:
            score += 0.0

        return min(score, 1.0)


class ContentQualityMetrics:
    """기사 내용 품질 평가 메트릭"""

    @staticmethod
    def count_sentences(text: str) -> int:
        """문장 개수 세기"""
        if not text:
            return 0
        # 한국어 문장 종결 기호: . ! ?
        sentences = re.split(r'[.!?]\s+', text)
        return len([s for s in sentences if len(s.strip()) > 10])

    @staticmethod
    def count_paragraphs(text: str) -> int:
        """문단 개수 세기"""
        if not text:
            return 0
        paragraphs = text.split('\n\n')
        return len([p for p in paragraphs if len(p.strip()) > 20])

    @staticmethod
    def calculate_content_quality(
        content: str,
        title: str = "",
        keywords_list: list = None
    ) -> float:
        """
        기사 내용 품질 점수 계산 (0.0 ~ 1.0)

        평가 기준:
        - 문장 구조 (문장 수, 문단 수)
        - 제목-내용 일치도 (키워드 기반)
        - 정보 밀도 (평균 문장 길이)
        """
        if not content or len(content) < 100:
            return 0.0

        score = 0.0

        # 1. 문장 구조 점수 (40%)
        num_sentences = ContentQualityMetrics.count_sentences(content)
        num_paragraphs = ContentQualityMetrics.count_paragraphs(content)

        if num_sentences >= 10 and num_paragraphs >= 3:
            structure_score = 1.0
        elif num_sentences >= 5 and num_paragraphs >= 2:
            structure_score = 0.7
        elif num_sentences >= 3:
            structure_score = 0.4
        else:
            structure_score = 0.2

        score += structure_score * 0.4

        # 2. 정보 밀도 점수 (30%)
        # 평균 문장 길이가 적절한지 (너무 짧거나 길지 않게)
        if num_sentences > 0:
            avg_sentence_len = len(content) / num_sentences
            if 30 <= avg_sentence_len <= 150:
                density_score = 1.0
            elif 20 <= avg_sentence_len <= 200:
                density_score = 0.7
            else:
                density_score = 0.4
        else:
            density_score = 0.0

        score += density_score * 0.3

        # 3. 제목-내용 일치도 (30%)
        if keywords_list and len(keywords_list) > 0:
            # 키워드가 제목에도 나타나는지 확인
            title_lower = title.lower() if title else ""
            matching_keywords = sum(
                1 for kw in keywords_list if kw.lower() in title_lower
            )
            match_ratio = matching_keywords / len(keywords_list)
            score += match_ratio * 0.3
        else:
            score += 0.0

        return min(score, 1.0)
