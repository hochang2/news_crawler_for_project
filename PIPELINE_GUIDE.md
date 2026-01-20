# 뉴스 수집-분석 파이프라인 가이드

## 목차
1. [개요](#1-개요)
2. [시스템 구성](#2-시스템-구성)
3. [데이터 흐름](#3-데이터-흐름)
4. [전처리 방식](#4-전처리-방식)
5. [임베딩 방식](#5-임베딩-방식)
6. [DB 스키마](#6-db-스키마)
7. [원격 서버 GPU 연결 가이드](#7-원격-서버-gpu-연결-가이드)
8. [사용법](#8-사용법)
9. [벤치마크](#9-벤치마크)

---

## 1. 개요

이 파이프라인은 RSS 피드에서 뉴스를 수집하고, 본문을 추출하고, 카테고리/키워드/임베딩 분석을 수행합니다.

### 주요 기능
- RSS 피드 자동 수집 (멀티 언론사)
- Selenium/Direct 하이브리드 본문 추출
- 카테고리 자동 분류 (정치/경제/사회/국제/IT/문화/기타)
- KeyBERT 키워드 추출
- BGE-M3 1024차원 임베딩 생성 (GPU/CPU 자동 선택)
- **각 단계별 타이밍 측정 및 리포트 생성**

---

## 2. 시스템 구성

### 디렉토리 구조
```
news/
├── config/
│   ├── database.py      # DB 연결 설정
│   └── settings.py      # RSS 피드 목록, 크롤링 설정
├── db/
│   ├── connection.py    # DB 커넥션 매니저
│   ├── schema.py        # 테이블 생성/마이그레이션
│   └── models.py        # 데이터 모델 (5개 테이블)
├── crawler/
│   ├── rss_collector.py     # RSS 수집기
│   └── content_extractor.py # 본문 추출기
├── analyzer/
│   ├── tokenizer.py         # 한국어 형태소 분석 (Kiwi)
│   ├── classifier.py        # 카테고리 분류기
│   ├── keyword_extractor.py # 키워드 추출기 (KeyBERT)
│   └── embedder.py          # BGE-M3 임베딩 생성기
├── pipeline.py          # 통합 파이프라인 (타이밍 측정 포함)
├── main_collect.py      # RSS 수집 단독 실행
├── main_extract.py      # 본문 추출 단독 실행
├── main_analyze.py      # 분석 단독 실행
└── old_version/         # 실험용/구버전 코드
```

### 필수 패키지
```
psycopg2-binary   # PostgreSQL 연결
feedparser        # RSS 파싱
trafilatura       # 본문 추출
selenium          # 동적 페이지 크롤링
kiwipiepy         # 한국어 형태소 분석
keybert           # 키워드 추출
torch             # 딥러닝 프레임워크
FlagEmbedding     # BGE-M3 모델
```

---

## 3. 데이터 흐름

```
[1] RSS 수집                    ───────────────────────────────►
    │                           소요시간: ~10-30초 (언론사당 1-2초)
    ▼
raw_rss_item (RSS 원본 저장)

[2] 기사 스켈레톤 생성           ───────────────────────────────►
    │                           (RSS 수집과 동시 처리)
    ▼
news_article (status='PENDING')

[3] 본문 크롤링 + 추출           ───────────────────────────────►
    │                           소요시간: 기사당 2-5초 (병렬 4워커 기준)
    │                           Selenium: ~5초/건, Direct: ~2초/건
    ▼
news_article (content 채우고 status='COMPLETE')

[4] 분석 파이프라인              ───────────────────────────────►
    - 카테고리 분류              소요시간 (기사당):
    - 키워드 추출                - 카테고리: ~10ms
    - BGE-M3 임베딩              - 키워드: ~50ms
    │                           - 임베딩 (GPU): ~100-200ms
    ▼                           - 임베딩 (CPU): ~1-3초

news_article (embedding, category, keywords 채우고 status='ANALYZED')

[5] 클러스터링 / 사건 생성       ───────────────────────────────►
    │                           (별도 배치, 아직 미구현)
    ▼
news_event (사건)
news_event_article (사건-기사 매핑)

[6] 재구성(LLM) 배치             ───────────────────────────────►
    │                           (별도 배치, 아직 미구현)
    ▼
news_reconstructed_article (추천용 기사)
```

---

## 4. 전처리 방식

### 4.1 본문 추출 전략

| 언론사 | 전략 | 설명 |
|--------|------|------|
| 동아일보, 한겨레, 경향신문, 매일경제 | `direct` | HTTP 요청 후 trafilatura로 추출 |
| ZDNet, 중앙일보 등 | `selenium` | Selenium으로 JS 렌더링 후 추출 |

### 4.2 텍스트 정제

1. **trafilatura 추출**: HTML에서 순수 텍스트만 추출
   - 광고, 메뉴, 푸터 등 자동 제거
   - 본문만 남김

2. **형태소 분석 (Kiwi)**:
   - NNG (일반명사), NNP (고유명사), SL (외국어) 추출
   - 최소 길이 2자 이상 필터링

### 4.3 정제된 본문 저장 형태

```sql
-- news_article 테이블
content TEXT        -- 원본 본문 (전체 텍스트)
summary TEXT        -- AI 요약 (3줄, 나중에 LLM으로 생성)
summary_rss TEXT    -- RSS 제공 요약 (백업용)
keywords TEXT       -- 콤마 구분 키워드 (예: "대통령,국회,정치,예산")
```

---

## 5. 임베딩 방식

### 5.1 BGE-M3 모델

- **모델**: `BAAI/bge-m3`
- **차원**: 1024차원 Dense Vector
- **최대 토큰**: 8192 (긴 기사도 처리 가능)
- **특징**: 다국어 지원, 한국어 성능 우수

### 5.2 GPU/CPU 자동 선택

```python
from analyzer.embedder import NewsEmbedder

# 자동 감지 (GPU 있으면 GPU 사용)
embedder = NewsEmbedder()

# CPU 강제 사용
embedder = NewsEmbedder(force_cpu=True)

# 단일 텍스트 임베딩
vector = embedder.generate_embedding("기사 본문...")

# 배치 임베딩 (다수 기사)
vectors, elapsed = embedder.generate_embeddings_batch(texts, batch_size=8)
```

### 5.3 임베딩 저장 형태

```sql
-- PostgreSQL + pgvector 확장
embedding vector(1024)  -- 1024차원 벡터

-- 인덱스 (코사인 유사도 검색용)
CREATE INDEX idx_embedding ON news_article
USING ivfflat (embedding vector_cosine_ops)
WITH (lists = 100);
```

### 5.4 유사도 검색 쿼리 예시

```sql
-- 특정 기사와 유사한 기사 찾기
SELECT id, title, 1 - (embedding <=> target_embedding) as similarity
FROM news_article
WHERE embedding IS NOT NULL
ORDER BY embedding <=> target_embedding
LIMIT 10;
```

---

## 6. DB 스키마

### 6.1 사용 DB

- **DBMS**: PostgreSQL 14+
- **확장**: pgvector (벡터 저장/검색)
- **호스트**: localhost:5432
- **데이터베이스**: news_db

### 6.2 테이블 구조 (5개)

```
┌─────────────────────┐
│   raw_rss_item      │  ← RSS 원본 (하드 삭제 가능)
└─────────────────────┘
          │
          ▼
┌─────────────────────┐
│   news_article      │  ← 기사 단위 (본문+분석결과, soft delete)
└─────────────────────┘
          │
          ▼
┌─────────────────────┐     ┌─────────────────────┐
│    news_event       │◄────│ news_event_article  │  ← 다대다 매핑
│   (사건/이슈)       │     │   (사건-기사 연결)   │
└─────────────────────┘     └─────────────────────┘
          │
          ▼
┌─────────────────────────────┐
│ news_reconstructed_article  │  ← 서비스용 재구성 기사
└─────────────────────────────┘
```

### 6.3 주요 컬럼 설명

**news_article (핵심 테이블)**:
```
id                      BIGSERIAL    기사 고유 ID
embedding               vector(1024) BGE-M3 임베딩
category                VARCHAR(50)  분류 카테고리
status                  VARCHAR(20)  상태 (PENDING/COMPLETE/ANALYZED/ERROR)
importance_score        FLOAT        중요도 점수
is_deleted              BOOLEAN      soft delete 플래그
```

---

## 7. 원격 서버 GPU 연결 가이드

### 7.1 시나리오
- **로컬 PC**: PostgreSQL DB 실행
- **원격 서버**: GPU 있음, 임베딩 처리
- **목표**: 원격 서버에서 로컬 DB에 접속하여 GPU 임베딩 수행

### 7.2 로컬 PC 설정 (DB 서버)

1. **PostgreSQL 외부 접속 허용**:
```bash
# postgresql.conf 수정
listen_addresses = '*'  # 또는 특정 IP

# pg_hba.conf 수정 (원격 서버 IP 허용)
host    news_db    postgres    {원격서버IP}/32    md5
```

2. **방화벽 열기**:
```bash
# Windows 방화벽에서 5432 포트 열기
netsh advfirewall firewall add rule name="PostgreSQL" dir=in action=allow protocol=tcp localport=5432
```

3. **PostgreSQL 재시작**:
```bash
net stop postgresql-x64-14
net start postgresql-x64-14
```

### 7.3 원격 서버 설정 (GPU 서버)

1. **코드 복사**:
```bash
scp -r c:/Users/lhc/Desktop/news user@remote-server:/home/user/
```

2. **config/database.py 수정**:
```python
DB_CONFIG = {
    "dbname": "news_db",
    "user": "postgres",
    "password": "password",
    "host": "로컬PC의_IP주소",  # 예: "192.168.1.100"
    "port": "5432"
}
```

3. **필요 패키지 설치**:
```bash
pip install psycopg2-binary torch FlagEmbedding
```

4. **임베딩 실행**:
```bash
# GPU 확인
python -c "import torch; print(torch.cuda.is_available())"

# 분석 파이프라인 실행 (GPU 자동 사용)
python pipeline.py --analyze
```

### 7.4 SSH 터널 방식 (방화벽 우회)

로컬 PC 방화벽을 열기 어려운 경우:

```bash
# 원격 서버에서 실행
ssh -L 5432:localhost:5432 user@로컬PC_IP

# 이후 DB_CONFIG의 host를 localhost로 유지
```

---

## 8. 사용법

### 8.1 전체 파이프라인 실행

```bash
# 기본 실행 (RSS 수집 → 본문 추출 → 분석)
python pipeline.py

# CPU 강제 사용
python pipeline.py --cpu

# 본문 추출 워커 수 조절
python pipeline.py --workers 8
```

### 8.2 단계별 실행

```bash
# 1단계: RSS 수집만
python pipeline.py --collect
# 또는
python main_collect.py

# 2단계: 본문 추출만
python pipeline.py --extract
# 또는
python main_extract.py

# 3단계: 분석만 (카테고리, 키워드, 임베딩)
python pipeline.py --analyze
# 또는
python main_analyze.py

# 현재 DB 상태 확인
python pipeline.py --report
```

### 8.3 임베딩 벤치마크

```bash
python -c "from analyzer.embedder import benchmark_embedding; benchmark_embedding()"
```

---

## 9. 벤치마크

### 9.1 예상 처리 시간 (100건 기준)

| 단계 | GPU (RTX 3060) | CPU (i7-10700) |
|------|----------------|----------------|
| RSS 수집 | ~30초 | ~30초 |
| 본문 추출 (4워커) | ~3-5분 | ~3-5분 |
| 카테고리 분류 | ~1초 | ~1초 |
| 키워드 추출 | ~5초 | ~5초 |
| **임베딩 생성** | **~20초** | **~3분** |
| **총 소요시간** | **~4-6분** | **~7-10분** |

### 9.2 임베딩 세부 벤치마크

| 항목 | GPU | CPU |
|------|-----|-----|
| 모델 로딩 | ~10초 | ~15초 |
| 기사당 임베딩 | ~100-200ms | ~2-3초 |
| 배치 8건 처리 | ~0.8초 | ~15초 |

### 9.3 리포트 예시

파이프라인 실행 후 자동 생성되는 리포트:

```
======================================================================
📊 파이프라인 실행 결과 리포트
======================================================================
생성 시각: 2025-01-19 15:30:00

📌 [RSS 수집]
   - 소요시간: 28.50초
   - 처리: 45건
   - 성공: 45건 / 실패: 0건

📌 [본문 추출]
   - 소요시간: 180.30초
   - 처리: 45건
   - 성공: 42건 / 실패: 3건

📌 [기사 분석]
   - 소요시간: 52.10초
   - 처리: 42건
   - 성공: 42건 / 실패: 0건
   - 세부 타이밍:
       모델 로딩: 12.50초
       카테고리 분류: 0.80초
       키워드 추출: 4.20초
       임베딩 생성: 32.50초
       DB 저장: 2.10초
   - 디바이스: cuda
       GPU: NVIDIA GeForce RTX 3060

----------------------------------------------------------------------
📈 전체 요약
   - 총 소요시간: 260.90초 (4.3분)
   - 총 처리: 132건
   - 총 성공: 129건
   - 기사당 평균: 1976.5ms
======================================================================
```

---

## 주석 처리 안내

### 타이밍 측정 끄기
`pipeline.py`에서:
```python
ENABLE_TIMING = False  # 타이밍 측정 비활성화
```

### 리포트 생성 끄기
`pipeline.py`에서:
```python
ENABLE_REPORT = False  # 리포트 생성 비활성화
```

### 벤치마크 함수 비활성화
`analyzer/embedder.py`에서 `benchmark_embedding` 함수 전체를 주석 처리

---

## 문의

문제 발생 시 `old_version/` 폴더의 이전 코드 참고 가능
