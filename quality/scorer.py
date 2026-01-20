"""
통합 품질 점수 계산기
"""
from datetime import datetime
from typing import Optional
from .metrics import ImportanceMetrics, ContentQualityMetrics
from config.settings import Settings


class QualityScorer:
    """기사 품질 종합 평가"""

    def __init__(self):
        self.importance_metrics = ImportanceMetrics()
        self.content_metrics = ContentQualityMetrics()

    def calculate_overall_quality(
        self,
        content: str,
        title: str,
        source: str,
        published_at: Optional[datetime],
        keywords_list: list,
        classification_confidence: float
    ) -> dict:
        """
        종합 품질 점수 계산

        Args:
            content: 기사 본문
            title: 기사 제목
            source: 언론사
            published_at: 발행 시각
            keywords_list: 키워드 리스트
            classification_confidence: 분류 신뢰도

        Returns:
            dict: {
                'importance_score': float,
                'classification_confidence': float,
                'content_quality_score': float,
                'overall_quality_score': float
            }
        """
        # 1. 중요도 점수
        importance_score = self.importance_metrics.calculate_importance(
            content=content,
            source=source,
            published_at=published_at,
            keywords_list=keywords_list
        )

        # 2. 분류 신뢰도 (이미 계산됨)
        # classification_confidence는 classifier에서 넘어옴

        # 3. 내용 품질 점수
        content_quality_score = self.content_metrics.calculate_content_quality(
            content=content,
            title=title,
            keywords_list=keywords_list
        )

        # 4. 종합 점수 (가중 평균)
        weights = Settings.QUALITY_WEIGHTS
        overall_quality_score = (
            importance_score * weights['importance'] +
            classification_confidence * weights['classification'] +
            content_quality_score * weights['content']
        )

        return {
            'importance_score': round(importance_score, 3),
            'classification_confidence': round(classification_confidence, 3),
            'content_quality_score': round(content_quality_score, 3),
            'overall_quality_score': round(overall_quality_score, 3)
        }

    def classify_article_type(self, importance_score: float, content_len: int) -> str:
        """
        기사 유형 분류

        Args:
            importance_score: 중요도 점수
            content_len: 본문 길이

        Returns:
            str: 기사 유형 ('주요 기사', '일반 기사', '속보')
        """
        if importance_score >= 0.75 and content_len >= 800:
            return "주요 기사"
        elif content_len < 400:
            return "속보"
        else:
            return "일반 기사"
