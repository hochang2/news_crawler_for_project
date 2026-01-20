import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from db.connection import get_connection
import os

# 한글 폰트 설정 (Windows 기준, Mac은 'AppleGothic')
plt.rc('font', family='Malgun Gothic')
plt.rc('axes', unicode_minus=False)

class NewsEDA:
    def __init__(self):
        self.output_dir = "eda/outputs"
        if not os.path.exists(self.output_dir):
            os.makedirs(self.output_dir)

    def load_data(self, days=None):
        """데이터 로드 (days가 지정되면 최근 N일 데이터만)"""
        conn = get_connection()
        query = "SELECT * FROM news_article"
        if days:
            query += f" WHERE created_at >= NOW() - INTERVAL '{days} days'"
        
        df = pd.read_sql(query, conn)
        conn.close()
        return df

    def plot_category_distribution(self, df, title_suffix=""):
        """카테고리별 분포 시각화"""
        plt.figure(figsize=(10, 6))
        sns.countplot(data=df, x='category', order=df['category'].value_counts().index)
        plt.title(f"카테고리별 기사 분포 {title_suffix}")
        plt.xticks(rotation=45)
        plt.tight_layout()
        plt.savefig(f"{self.output_dir}/category_dist_{title_suffix}.png")
        print(f"📊 카테고리 분포 그래프 저장 완료 ({title_suffix})")

    def plot_quality_by_source(self, df, title_suffix=""):
        """언론사별 평균 품질 점수 비교"""
        if 'overall_quality_score' not in df.columns or df['overall_quality_score'].isnull().all():
            return

        plt.figure(figsize=(12, 6))
        sns.barplot(data=df, x='source', y='overall_quality_score', estimator='mean')
        plt.title(f"언론사별 평균 품질 점수 {title_suffix}")
        plt.xticks(rotation=45)
        plt.tight_layout()
        plt.savefig(f"{self.output_dir}/quality_source_{title_suffix}.png")
        print(f"📊 언론사별 품질 점수 그래프 저장 완료 ({title_suffix})")

    def analyze_confidence_density(self, df):
        """분류 신뢰도 분포 분석 (데이터 품질 진단)"""
        plt.figure(figsize=(8, 5))
        sns.kdeplot(data=df, x='classification_confidence', fill=True)
        plt.title("분류 신뢰도 밀도 함수 (Confidence Density)")
        plt.savefig(f"{self.output_dir}/confidence_density.png")
        print("📊 신뢰도 밀도 그래프 저장 완료")

    def run_all(self):
        # 1. 누적 데이터 분석
        print("🏛️ 누적 데이터 EDA 시작...")
        df_all = self.load_data()
        if not df_all.empty:
            self.plot_category_distribution(df_all, "누적")
            self.plot_quality_by_source(df_all, "누적")
            self.analyze_confidence_density(df_all)

        # 2. 최근 24시간 데이터 분석
        print("\n📅 최근 24시간 EDA 시작...")
        df_today = self.load_data(days=1)
        if not df_today.empty:
            self.plot_category_distribution(df_today, "24시간")
        else:
            print("⚠️ 최근 24시간 내 수집된 데이터가 없습니다.")

if __name__ == "__main__":
    eda = NewsEDA()
    eda.run_all()