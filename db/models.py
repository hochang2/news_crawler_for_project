"""
Database models (simple data classes)
DB 설계 문서 기반 5개 테이블 구조
"""
from dataclasses import dataclass
from datetime import datetime
from typing import Optional, List, Dict, Any


@dataclass
class RawRssItem:
    """
    1. raw_rss_item - RSS 원본 로그 테이블
    역할: RSS 피드 원본 메타 저장, 중복 방지/추적용
    비고: 오래된 데이터는 하드 삭제해도 되는 레벨
    """
    id: Optional[int] = None
    source: str = ""                    # 언론사 이름 (조선일보, YTN 등)
    strategy: str = ""                  # 본문 추출 전략 (selenium, direct 등)
    title: str = ""                     # RSS 기준 기사 제목
    link: str = ""                      # 기사 URL (실제 크롤링 대상)
    published_raw: str = ""             # RSS에서 받아온 원본 날짜 문자열
    summary_raw: str = ""               # RSS에서 제공한 간단 요약(설명)
    rss_category_raw: Optional[str] = None  # RSS에서 얻은 원본 카테고리 문자열
    dedup_key: str = ""                 # 중복 방지용 해시 (sha256(link))
    created_at: Optional[datetime] = None   # 레코드 생성 시각


@dataclass
class NewsArticle:
    """
    2. news_article - 가공된 기사 기본 단위 테이블
    역할: 크롤링한 실제 기사 단위 저장 + 분석 결과 저장
    비고: 나중에 일부는 soft delete / 내용 비우기 대상

    원문 + 요약 + 임베딩 + 카테고리 / 점수까지 붙은,
    클러스터링을 만들기 위한 기본 재료 테이블
    """
    # 1. 기본 메타
    id: Optional[int] = None
    raw_rss_id: Optional[int] = None    # raw_rss_item.id FK (어떤 RSS에서 왔는지)
    source: str = ""                    # 언론사 이름 (조선일보, YTN 등)
    url: str = ""                       # 기사 원문 링크 (사실상 유니크)
    title: str = ""                     # 기사 제목
    published_at: Optional[datetime] = None  # 실제 기사 발행 시각 (수명 관리의 기준)
    status: str = "PENDING"             # 수집/분석 상태 (PENDING, COMPLETE, ANALYZED, ERROR 등)

    # 2. 내용 / 요약
    content: str = ""                   # 기사 본문 전체 텍스트 (용량 제일 큼, 나중에 비울 수도 있음)
    summary: Optional[str] = None       # AI가 생성한 3줄 요약
    summary_rss: str = ""               # RSS 피드에서 제공된 간단 요약 (백업용)

    # 3. 분석/검색용 필드
    embedding: Optional[List[float]] = None  # BGE-M3 dense 임베딩 (검색/클러스터링 핵심)
    category: Optional[str] = None      # AI가 분류한 카테고리 (정치/경제/사회/국제/IT/문화/기타 등)
    sentiment: Optional[str] = None     # 기사 논조 (긍정/부정/중립 등)
    keywords: Optional[str] = None      # KeyBERT 기반 주요 키워드 (콤마 구분)
    meta_info: Optional[Dict[str, Any]] = None  # 기타 메타데이터 (토픽, 모델 버전, 로그 등 유연 저장)

    # 4. 점수 / 품질 / 관리용
    importance_score: float = 0.0       # 기사의 중요도 (언론사/이슈 중심성 등 반영 예정)
    content_quality_score: float = 0.0  # 문장 구조/정보 밀도 등 내용 품질
    overall_quality_score: float = 0.0  # 위 점수들을 합산한 종합 점수
    classification_confidence: float = 0.0  # 카테고리 분류 신뢰도
    is_representative: bool = False     # 이 기사가 사건 내 "대표 기사"로 채택되었는지 여부
    is_deleted: bool = False            # soft delete 플래그 (논리 삭제 여부)
    deleted_at: Optional[datetime] = None   # soft delete된 시각
    created_at: Optional[datetime] = None   # 레코드 생성 시각
    updated_at: Optional[datetime] = None   # 마지막 갱신 시각


@dataclass
class NewsEvent:
    """
    3. news_event - 사건 / 이슈 단위 테이블
    역할: 같은 사건/이슈를 다루는 기사들을 묶는 단위 (클러스터/토픽 중심)
    비고: 이 레벨에서 중요도·활성 여부 관리 (is_active 등)

    여러 기사를 묶어서 하나의 사건으로 관리하는 상위 엔터티
    """
    id: Optional[int] = None
    main_title: str = ""                # 사건을 대표하는 제목 (LLM로 만든 요약 타이틀 등)
    description: Optional[str] = None   # 사건 설명(선택) – 필요 없으면 비워도 됨
    main_category: Optional[str] = None # 사건의 대표 카테고리 (정치/경제/사회…)
    main_entities: Optional[str] = None # 핵심 인물/조직 리스트 (예: "한동훈, 장동혁, 국민의힘" 등) - TEXT 또는 JSONB
    first_published_at: Optional[datetime] = None  # 이 사건 관련 최초 기사 발행 시각
    last_published_at: Optional[datetime] = None   # 이 사건 관련 마지막 기사 발행 시각
    importance_score: float = 0.0       # 사건 자체의 중요도 (기사 수, 언론사 다양성 등 종합)
    is_active: bool = True              # 현재 이슈로 볼 수 있는지 여부 (리스트 노출 여부)
    is_deleted: bool = False            # soft delete 플래그 (사건 자체 비활성/삭제)
    deleted_at: Optional[datetime] = None   # soft delete된 시각
    meta_info: Optional[Dict[str, Any]] = None  # 추가 메타 (클러스터링 파라미터, 중심 벡터 등)
    created_at: Optional[datetime] = None   # 레코드 생성 시각
    updated_at: Optional[datetime] = None   # 마지막 갱신 시각


@dataclass
class NewsEventArticle:
    """
    4. news_event_article - 사건-기사 매핑 테이블
    역할: news_event ↔ news_article 관계 정의 + 자세한 역할/스탠스 정보 저장
    비고: 삭제는 보통 soft delete보다 하드 삭제를 써도 무방 (필요하면 플래그 추가)

    한 사건에 여러 기사, 한 기사도 여러 사건과 연결될 수 있는 다대다 관계 매핑
    """
    event_id: int = 0                   # news_event.id FK
    article_id: int = 0                 # news_article.id FK
    stance_label: Optional[str] = None  # 이 기사의 입장 (예: pro, con, neutral, fact_anchor 등)
    role: Optional[str] = None          # 사건 내에서의 역할 (대표기사, 보조기사, 인터뷰, 해설 등)
    fact_density: float = 0.0           # 이 기사의 정보 밀도/팩트 양 (0.0~1.0 스케일 등)
    is_representative: bool = False     # 이 매핑 기준으로 대표 기사인지 여부 (event 내 대표)
    created_at: Optional[datetime] = None   # 매핑 생성 시각


@dataclass
class NewsReconstructedArticle:
    """
    5. news_reconstructed_article - 재구성 기사 테이블
    역할: 재구성된 서비스용 기사 저장 (추천/노출 대상)
    비고: 원본 기사는 news_article, 사건 메타는 news_event에 있고, 이 테이블은 "완성본 기사" 역할

    실제 추천, 목록, 검색 결과에 노출되는 우리 서비스의 기사 저장소
    원본 기사 여러 개 또는 하나를 바탕으로 LLM이 생성 / 갱신한 결과를 넣는다
    """
    id: Optional[int] = None
    event_id: Optional[int] = None      # 이 기사가 다루는 사건 ID (news_event.id). 단일 기사 재구성도 보통 1개 event에 묶이는 걸 가정
    main_article_id: Optional[int] = None  # 대표 원본 기사 ID (news_article.id). 단일 기사 재구성일 때 특히 유용 (선택)
    stance_label: Optional[str] = None  # 이 재구성 기사의 논조/관점. 예: neutral, pro, con, mixed 등
    main_category: Optional[str] = None # 주요 카테고리 (정치/경제/사회/국제/IT/문화/기타 등). 빠른 필터/추천용
    title: str = ""                     # 유저에게 노출되는 재구성 기사 제목 (LLM 생성/수정)
    content: str = ""                   # 유저에게 노출되는 재구성 기사 본문 (LLM 생성/수정)
    keywords: Optional[str] = None      # 재구성 기사 기준 주요 키워드 (콤마 구분, 선택)
    based_on_article_ids: Optional[List[int]] = None  # 어떤 원본 기사들을 재료로 썼는지 ID 리스트. 예: [123, 124, 200]
    importance_score: float = 0.0       # 이 재구성 기사의 중요도 (사건·언론사·팩트 수 등 반영 가능)
    quality_score: float = 0.0          # LLM 품질, 커버리지, 검증 결과 등을 반영한 내부 품질 점수
    rank_score: float = 0.0             # 추천/정렬에 직접 쓰일 최종 점수 (importance + quality + 사용자 피드백 등을 합산)
    is_active: bool = True              # 현재 서비스에서 노출 대상인지 여부 (비활성 시 기본 추천/목록에서 제외)
    is_deleted: bool = False            # soft delete 플래그
    deleted_at: Optional[datetime] = None   # soft delete된 시각
    created_at: Optional[datetime] = None   # 레코드 생성 시각 (최초 LLM 생성 시점)
    updated_at: Optional[datetime] = None   # 마지막 갱신 시각 (LLM이 다시 재구성했거나, 점수/플래그가 수정된 시점)
