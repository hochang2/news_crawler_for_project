"""
카테고리 분류기 (본문 + RSS 힌트 기반)
"""
from .tokenizer import KoreanTokenizer


class CategoryClassifier:
    """카테고리 분류 및 서브카테고리 생성"""

# 1. 대분류 키워드 보강 (더 강력한 법률/정치 용어 추가)
    CATEGORY_KEYWORDS = {
        "정치": [
            "대통령", "청와대", "용산", "총리", "장관",
            "국회", "의원", "여당", "야당", "정당", "당대표",
            "총선", "대선", "지방선거", "선거",
            "외교", "외교부", "국방", "안보", "행안부",
            # --- 추가 키워드 ---
            "계엄", "내란", "제명", "윤리위", "특검", "지정", "정치", "국민의힘", "더불어민주당"
        ],
        "경제": [
            "주식", "증시", "코스피", "코스닥", "주가",
            "금리", "환율", "물가", "인플레이션",
            "수출", "수입", "무역",
            "매출", "영업이익", "순이익", "실적", "실적발표",
            "삼성", "LG", "현대", "기아", "SK", "기업", "재계",
            "부동산", "전세", "월세", "청약", "아파트", "분양",
            # --- 추가 키워드 ---
            "이랜드", "제재", "자문위", "금융", "시장", "가격"
        ],
        "사회": [
            "경찰", "검찰", "수사", "재판", "법원", "구속", "기소", "형사",
            "사고", "화재", "참사", "사망", "부상", "사건",
            "노조", "파업", "노동", "근로", "노동자", "노사",
            "학교", "학생", "교사", "교육청", "입시",
            "복지", "연금", "육아", "보육",
            "날씨", "폭우", "호우", "폭염", "태풍", "한파",
            # --- 추가 키워드 ---
            "징역", "구형", "선고", "혐의", "살해", "방화", "가해자", "응급실", "병원", "환자"
        ],
        "국제": [
            "미국", "중국", "일본", "러시아", "우크라이나",
            "유럽", "EU", "유럽연합", "나토", "NATO", "UN", "유엔",
            "백악관", "크렘린", "동맹", "정상회담", "국제",
            # --- 추가 키워드 ---
            "이란", "테헤란", "그린란드", "루브르", "독재자", "외신"
        ],
        "IT/과학": [
            "AI", "인공지능", "챗GPT", "GPT", "알고리즘",
            "반도체", "칩", "공정",
            "스마트폰", "갤럭시", "아이폰", "태블릿",
            "앱", "어플", "소프트웨어", "플랫폼",
            "게임", "e스포츠", "콘솔",
            "클라우드", "데이터센터", "서버",
            "로봇", "우주", "위성", "과학기술", "연구소",
            # --- 추가 키워드 ---
            "딥페이크", "엑스", "가상화폐", "디지털"
        ],
        # 스포츠, 문화/생활은 기존과 동일하거나 취향에 따라 보강
    }

    def __init__(self):
        self.tokenizer = KoreanTokenizer()

    def normalize_rss_category(self, rss_cat: str) -> str:
        """
        RSS 카테고리를 우리 대분류로 매핑

        Args:
            rss_cat: RSS에서 가져온 원본 카테고리

        Returns:
            str: 정규화된 카테고리 (또는 None)
        """
        if not rss_cat:
            return None

        c = rss_cat.strip().lower()

        # 한글 기반 매핑
        if "정치" in c or "외교" in c or "국방" in c or "안보" in c:
            return "정치"
        if "경제" in c or "비즈" in c or "산업" in c:
            return "경제"
        if "사회" in c:
            return "사회"
        if "국제" in c or "세계" in c:
            return "국제"
        if "it" in c or "과학" in c or "테크" in c or "기술" in c or "디지털" in c:
            return "IT/과학"
        if "스포츠" in c:
            return "스포츠"
        if "문화" in c or "연예" in c or "라이프" in c or "생활" in c:
            return "문화/생활"

        # 영어 기반 (Google News 등)
        if "politic" in c:
            return "정치"
        if "econom" in c or "business" in c or "finance" in c:
            return "경제"
        if "society" in c or "nation" in c:
            return "사회"
        if "world" in c or "international" in c or "global" in c:
            return "국제"
        if "tech" in c or "science" in c or "technology" in c or "digital" in c:
            return "IT/과학"
        if "sport" in c:
            return "스포츠"
        if "culture" in c or "life" in c or "entertainment" in c or "lifestyle" in c:
            return "문화/생활"

        return None

    def classify_main_category(self, text: str, rss_cat_raw: str = None) -> tuple:
        """
        메인 카테고리 분류 (본문 + RSS 힌트)

        Args:
            text: 기사 본문
            rss_cat_raw: RSS 원본 카테고리

        Returns:
            tuple: (category, confidence_score)
        """
        # 1. 토큰화
        tokens = self.tokenizer.tokenize(text)
        token_set = set(tokens)

        # 2. 각 카테고리별 점수 계산
        scores = {cat: 0 for cat in self.CATEGORY_KEYWORDS.keys()}

        for cat, kw_list in self.CATEGORY_KEYWORDS.items():
            for kw in kw_list:
                if kw in token_set:
                    scores[cat] += 1

        # 3. RSS 힌트 가중치 부여
        hint_cat = self.normalize_rss_category(rss_cat_raw)
        if hint_cat and hint_cat in scores:
            scores[hint_cat] += 2  # 가중치

        # 4. 최고 점수 선택
        best_cat = None
        best_score = -1
        for cat, sc in scores.items():
            if sc > best_score:
                best_score = sc
                best_cat = cat

        # 5. 신뢰도 계산 (0~1 사이)
        total_score = sum(scores.values())
        confidence = best_score / total_score if total_score > 0 else 0.0

        # 6. 점수가 너무 낮으면 기타
        if best_score <= 0:
            return "기타", 0.0

        return best_cat or "기타", confidence

    def classify_sub_category(self, main_cat: str, keywords_list: list) -> str:
        """
        서브 카테고리 생성

        Args:
            main_cat: 메인 카테고리
            keywords_list: 키워드 리스트

        Returns:
            str: 서브 카테고리
        """
        keywords_str = " ".join(keywords_list or [])

        if main_cat == '정치':
            if any(w in keywords_str for w in ['대통령', '청와대', '용산']):
                return '대통령실'
            if any(w in keywords_str for w in ['의원', '국회', '당대표', '여당', '야당']):
                return '국회/정당'
            if any(w in keywords_str for w in ['북한', '미사일', '통일', '안보']):
                return '북한/안보'
            return '정치일반'

        elif main_cat == '경제':
            if any(w in keywords_str for w in ['주식', '증시', '코스피', '금리', '환율']):
                return '금융/증권'
            if any(w in keywords_str for w in ['아파트', '부동산', '전세', '청약']):
                return '부동산'
            if any(w in keywords_str for w in ['삼성', '현대', 'SK', 'LG', '기업', '실적']):
                return '산업/기업'
            return '경제일반'

        elif main_cat == '사회':
            if any(w in keywords_str for w in ['날씨', '비', '눈', '태풍']):
                return '날씨'
            if any(w in keywords_str for w in ['징역', '선고', '구형', '재판', '법원']):
                return '법원/재판'
            if any(w in keywords_str for w in ['경찰', '검찰', '수사', '구속', '사고']):
                return '사건/사고'
            if any(w in keywords_str for w in ['노조', '파업', '근로']):
                return '노동'
            return '사회일반'

        elif main_cat == 'IT/과학':
            if any(w in keywords_str for w in ['AI', '인공지능', 'GPT', '클라우드']):
                return 'AI/SW'
            if any(w in keywords_str for w in ['갤럭시', '아이폰', '스마트폰']):
                return '모바일'
            if any(w in keywords_str for w in ['게임', '롤', 'e스포츠']):
                return '게임'
            return 'IT일반'

        return main_cat
