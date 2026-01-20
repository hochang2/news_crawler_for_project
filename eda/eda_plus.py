import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import networkx as nx
from itertools import combinations
from collections import Counter
from db.connection import get_connection
import os
import sys

# 한글 폰트 설정
plt.rc('font', family='Malgun Gothic')
plt.rc('axes', unicode_minus=False)

class NewsEDAPlus:
    def __init__(self):
        self.output_dir = "eda/outputs"
        if not os.path.exists(self.output_dir):
            os.makedirs(self.output_dir)

    def load_data(self):
        conn = get_connection()
        # 분석에 필요한 핵심 컬럼 로드
        query = """
            SELECT source, category, sub_category, title, keywords, 
                   classification_confidence, created_at 
            FROM news_article 
            WHERE status = 'COMPLETE'
        """
        df = pd.read_sql(query, conn)
        conn.close()
        return df

    # [분석 1] 시간 흐름에 따른 이슈 변화
    def analyze_time_trend(self, df):
        print("📈 1. 시간 흐름 분석 중...")
        df['date'] = pd.to_datetime(df['created_at']).dt.date
        trend = df.groupby(['date', 'category']).size().unstack(fill_value=0)
        
        plt.figure(figsize=(12, 6))
        trend.plot(kind='line', marker='o', ax=plt.gca())
        plt.title("날짜별 카테고리 기사량 추이")
        plt.ylabel("기사 수")
        plt.grid(True, alpha=0.3)
        plt.legend(title="카테고리", bbox_to_anchor=(1.05, 1), loc='upper left')
        plt.tight_layout()
        plt.savefig(f"{self.output_dir}/1_issue_trend.png")

    # [분석 2] 언론사별 성향/관심사 분석 (Heatmap)
    def analyze_source_bias(self, df):
        print("📡 2. 언론사별 성향 분석 중...")
        ct = pd.crosstab(df['source'], df['category'], normalize='index') * 100
        
        plt.figure(figsize=(12, 8))
        sns.heatmap(ct, annot=True, fmt=".1f", cmap="YlGnBu")
        plt.title("언론사별 카테고리 집중도 (%)")
        plt.tight_layout()
        plt.savefig(f"{self.output_dir}/2_source_bias.png")

    # [분석 3] 키워드 네트워크 분석
    def analyze_keyword_network(self, df, top_n=50):
        print("🕸️ 3. 키워드 네트워크 분석 중...")
        all_pairs = []
        for kw_str in df['keywords'].dropna():
            kws = [k.strip() for k in kw_str.split(',') if len(k.strip()) > 1]
            all_pairs.extend(list(combinations(sorted(kws), 2)))
        
        pair_counts = Counter(all_pairs).most_common(top_n)
        
        G = nx.Graph()
        for (u, v), weight in pair_counts:
            G.add_edge(u, v, weight=weight)
            
        plt.figure(figsize=(12, 12))
        pos = nx.spring_layout(G, k=0.5)
        weights = [G[u][v]['weight'] * 0.5 for u, v in G.edges()]
        
        nx.draw_networkx_nodes(G, pos, node_size=2000, node_color='lightblue', alpha=0.8)
        nx.draw_networkx_edges(G, pos, width=weights, edge_color='grey', alpha=0.5)
        nx.draw_networkx_labels(G, pos, font_family='Malgun Gothic', font_size=10)
        
        plt.title(f"주요 키워드 공출현(Co-occurrence) 네트워크 (Top {top_n})")
        plt.axis('off')
        plt.savefig(f"{self.output_dir}/3_keyword_network.png")

    # [분석 4] 데이터 품질 진단 (Confidence 점수 분포)
    def analyze_quality_dist(self, df):
        print("🔍 4. 데이터 품질 진단 중...")
        plt.figure(figsize=(10, 6))
        
        # 전체 분포
        sns.histplot(df['classification_confidence'], kde=True, color='blue', label='Total')
        
        # 카테고리별 평균 신뢰도 (Boxplot)
        plt.figure(figsize=(10, 6))
        sns.boxplot(data=df, x='category', y='classification_confidence')
        plt.axhline(df['classification_confidence'].mean(), color='red', linestyle='--', label='평균')
        plt.title("카테고리별 분류 신뢰도 분포")
        plt.xticks(rotation=45)
        plt.savefig(f"{self.output_dir}/4_quality_diagnosis.png")

    def run_analysis(self):
        df = self.load_data()
        if df.empty:
            print("❌ 분석할 COMPLETE 상태의 데이터가 없습니다.")
            return
            
        self.analyze_time_trend(df)
        self.analyze_source_bias(df)
        self.analyze_keyword_network(df)
        self.analyze_quality_dist(df)
        print(f"\n✨ 모든 분석 완료! 결과물은 '{self.output_dir}' 폴더를 확인하세요.")

if __name__ == "__main__":
    analyzer = NewsEDAPlus()
    analyzer.run_analysis()