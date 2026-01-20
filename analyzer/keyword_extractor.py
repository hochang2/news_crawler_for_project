"""
키워드 추출기 (KeyBERT + Kiwi)
"""
from keybert import KeyBERT
from sklearn.feature_extraction.text import CountVectorizer
from .tokenizer import KoreanTokenizer
from config.settings import Settings


class KeywordExtractor:
    """KeyBERT 기반 키워드 추출"""

    def __init__(self):
        print("🧠 KeyBERT 모델 로딩 중...")
        self.model = KeyBERT(Settings.KEYBERT_MODEL)
        self.tokenizer = KoreanTokenizer()

        # Kiwi 토크나이저를 사용하는 벡터라이저
        self.vectorizer = CountVectorizer(
            tokenizer=self.tokenizer.tokenize,
            token_pattern=None
        )

    def extract_keywords(self, text: str, top_n: int = None) -> tuple:
        """
        텍스트에서 키워드 추출

        Args:
            text: 입력 텍스트
            top_n: 추출할 키워드 개수 (기본값: Settings.KEYWORD_TOP_N)

        Returns:
            tuple: (키워드 리스트, 키워드 문자열)
        """
        if top_n is None:
            top_n = Settings.KEYWORD_TOP_N

        try:
            # 텍스트가 너무 길면 자름 (성능 최적화)
            text = text[:2000] if len(text) > 2000 else text

            kw_tuples = self.model.extract_keywords(
                text,
                vectorizer=self.vectorizer,
                keyphrase_ngram_range=(1, 1),
                top_n=top_n
            )

            keywords_list = [kw[0] for kw in kw_tuples]
            keywords_str = ", ".join(keywords_list)

            return keywords_list, keywords_str

        except Exception:
            return [], ""
