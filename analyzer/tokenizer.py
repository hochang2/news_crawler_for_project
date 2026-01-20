"""
한국어 형태소 분석기
"""
from kiwipiepy import Kiwi
from config.settings import Settings


class KoreanTokenizer:
    """한국어 명사 추출 토크나이저"""

    def __init__(self):
        self.kiwi = Kiwi()

    def tokenize(self, text: str) -> list:
        """
        텍스트에서 명사만 추출

        Args:
            text: 입력 텍스트

        Returns:
            list: 명사 리스트
        """
        if not text:
            return []

        tokens = self.kiwi.tokenize(text)
        nouns = []

        for t in tokens:
            # NNG: 일반명사, NNP: 고유명사, SL: 외국어
            if t.tag in ['NNG', 'NNP', 'SL']:
                # 최소 길이 체크
                if len(t.form) >= Settings.MIN_NOUN_LENGTH or t.tag == 'SL':
                    nouns.append(t.form)

        return nouns
