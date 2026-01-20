# 뉴스 분석 파이프라인 v3.0

> 한국어 뉴스 기사 자동 수집 → 분석 → 임베딩 → 품질 평가 시스템

## 주요 특징

### v3.0 업데이트 (2025.01)
- **DB 스키마 전면 개편**: 5개 테이블 구조 (raw_rss_item, news_article, news_event, news_event_article, news_reconstructed_article)
- **BGE-M3 임베딩**: 1024차원 dense vector, GPU/CPU 자동 선택
- **통합 파이프라인**: 타이밍 측정 및 리포트 생성 기능
- **코드 정리**: 실험용 코드 old_version 폴더로 이동

### 핵심 기능
1. **RSS 수집** (카테고리 포함)
2. **본문 추출** (Hybrid: Direct + Selenium, 병렬 처리)
3. **카테고리 자동 분류** (본문 + RSS 힌트 기반)
4. **키워드 추출** (KeyBERT + Kiwi 형태소 분석)
5. **BGE-M3 임베딩** (1024차원, GPU/CPU 자동 선택)
6. **품질 평가** (중요도, 분류 신뢰도, 내용 품질)
7. **각 단계별 타이밍 측정 및 리포트**

---

## 프로젝트 구조

```
news/
├── config/                  # 설정 모듈
│   ├── database.py          # DB 연결 설정
│   └── settings.py          # RSS 피드, 크롤링 설정
├── db/                      # DB 모듈 (5개 테이블)
│   ├── connection.py        # DB 연결 관리
│   ├── schema.py            # 테이블 스키마
│   └── models.py            # 데이터 모델
├── crawler/                 # 크롤러 모듈
│   ├── rss_collector.py     # RSS 수집
│   └── content_extractor.py # 본문 추출
├── analyzer/                # 분석 모듈
│   ├── tokenizer.py         # 형태소 분석 (Kiwi)
│   ├── classifier.py        # 카테고리 분류
│   ├── keyword_extractor.py # 키워드 추출 (KeyBERT)
│   └── embedder.py          # BGE-M3 임베딩 (GPU/CPU)
├── quality/                 # 품질 평가 모듈
├── pipeline.py              # 통합 파이프라인 (타이밍 측정)
├── main_collect.py          # 1단계: RSS 수집
├── main_extract.py          # 2단계: 본문 추출
├── main_analyze.py          # 3단계: 분석
├── PIPELINE_GUIDE.md        # 상세 가이드 문서
└── old_version/             # 실험용/구버전 코드
```

---

## 빠른 시작

### 1. 환경 설정

```bash
# Docker로 PostgreSQL + pgvector 실행
docker-compose up -d

# 패키지 설치
pip install -r requirements.txt
```

### 2. DB 초기화

```bash
python main_init_db.py
```

### 3. 파이프라인 실행

```bash
# 전체 파이프라인 (추천)
python pipeline.py

# 또는 단계별 실행
python main_collect.py   # RSS 수집
python main_extract.py   # 본문 추출
python main_analyze.py   # 분석
```

### 4. 파이프라인 옵션

```bash
# CPU 강제 사용 (GPU 없을 때)
python pipeline.py --cpu

# 본문 추출 워커 수 조절
python pipeline.py --workers 8

# 특정 단계만 실행
python pipeline.py --collect   # RSS만
python pipeline.py --extract   # 본문 추출만
python pipeline.py --analyze   # 분석만
python pipeline.py --report    # DB 상태 확인
```

---

## DB 스키마 (5개 테이블)

| 테이블 | 역할 |
|--------|------|
| `raw_rss_item` | RSS 원본 로그 (하드 삭제 가능) |
| `news_article` | 기사 단위 저장 + 분석 결과 (soft delete) |
| `news_event` | 사건/이슈 단위 (클러스터) |
| `news_event_article` | 사건-기사 다대다 매핑 |
| `news_reconstructed_article` | 서비스용 재구성 기사 |

### news_article 주요 컬럼

| 컬럼 | 타입 | 설명 |
|------|------|------|
| embedding | vector(1024) | BGE-M3 임베딩 |
| category | VARCHAR | 분류 카테고리 |
| keywords | TEXT | 콤마 구분 키워드 |
| importance_score | FLOAT | 중요도 점수 |
| is_deleted | BOOLEAN | soft delete 플래그 |

---

## 임베딩 (BGE-M3)

### GPU/CPU 자동 선택

```python
from analyzer.embedder import NewsEmbedder

# 자동 감지 (GPU 있으면 GPU 사용)
embedder = NewsEmbedder()

# CPU 강제 사용
embedder = NewsEmbedder(force_cpu=True)

# 임베딩 생성
vector = embedder.generate_embedding("기사 본문...")
```

### 벤치마크

```bash
python -c "from analyzer.embedder import benchmark_embedding; benchmark_embedding()"
```

| 항목 | GPU (RTX 3060) | CPU (i7) |
|------|----------------|----------|
| 기사당 임베딩 | ~100-200ms | ~2-3초 |
| 100건 처리 | ~20초 | ~3분 |

---

## 타이밍 측정

파이프라인 실행 후 자동으로 리포트가 생성됩니다:

```
📊 파이프라인 실행 결과 리포트
======================================================================
📌 [RSS 수집]
   - 소요시간: 28.50초
   - 처리: 45건

📌 [기사 분석]
   - 소요시간: 52.10초
   - 세부 타이밍:
       모델 로딩: 12.50초
       임베딩 생성: 32.50초
   - 디바이스: cuda (GPU: RTX 3060)
======================================================================
```

---

## 원격 GPU 서버 연결

로컬 PC의 DB에 원격 서버 GPU로 접속하여 임베딩 처리하기:

자세한 가이드: [PIPELINE_GUIDE.md](PIPELINE_GUIDE.md#7-원격-서버-gpu-연결-가이드)

---

## 주의사항

### 신문사별 크롤링 방식 변경 금지
`config/settings.py`의 `RSS_FEEDS` 설정에서 각 신문사의 `strategy`(direct/selenium)는 **실험을 통해 검증된 최적 방식**이므로 변경하지 마세요.

---

## 문서

- [PIPELINE_GUIDE.md](PIPELINE_GUIDE.md) - 상세 가이드 (전처리, 임베딩, 원격 연결 등)
- [SUMMARY.md](SUMMARY.md) - 프로젝트 요약
- [old_version/](old_version/) - 실험용/구버전 코드

---

## 라이선스

MIT License
