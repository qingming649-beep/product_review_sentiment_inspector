from collections import Counter, defaultdict
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass

from data_loader import Review
from analyzer import BaseAnalyzer, AnalysisResult


@dataclass
class StatisticsReport:
    total_reviews: int
    rating_distribution: Dict[int, int]
    avg_rating: float
    sentiment_distribution: Dict[str, int]
    negative_keywords: List[Tuple[str, int]]
    problem_categories: Dict[str, int]
    product_stats: Dict[str, Dict[str, Any]]
    time_series: Dict[str, Dict[str, Any]]


class StatisticsAnalyzer:
    def __init__(self, analyzer: BaseAnalyzer):
        self.analyzer = analyzer
    
    def generate_report(
        self, 
        reviews: List[Review],
        analysis_results: Optional[List[AnalysisResult]] = None
    ) -> StatisticsReport:
        if analysis_results is None:
            analysis_results = self.analyzer.batch_analyze([r.to_dict() for r in reviews])
        
        assert len(reviews) == len(analysis_results), "Reviews and results count mismatch"
        
        total_reviews = len(reviews)
        
        rating_distribution = self._calculate_rating_distribution(reviews)
        avg_rating = self._calculate_avg_rating(reviews)
        
        sentiment_distribution = self._calculate_sentiment_distribution(analysis_results)
        
        negative_keywords = self._extract_negative_keywords(reviews, analysis_results)
        
        problem_categories = self._calculate_problem_categories(analysis_results)
        
        product_stats = self._calculate_product_stats(reviews, analysis_results)
        
        time_series = self._calculate_time_series(reviews, analysis_results)
        
        return StatisticsReport(
            total_reviews=total_reviews,
            rating_distribution=rating_distribution,
            avg_rating=avg_rating,
            sentiment_distribution=sentiment_distribution,
            negative_keywords=negative_keywords,
            problem_categories=problem_categories,
            product_stats=product_stats,
            time_series=time_series
        )
    
    def _calculate_rating_distribution(self, reviews: List[Review]) -> Dict[int, int]:
        counter = Counter(r.评分 for r in reviews)
        return {rating: counter.get(rating, 0) for rating in range(1, 6)}
    
    def _calculate_avg_rating(self, reviews: List[Review]) -> float:
        if not reviews:
            return 0.0
        return sum(r.评分 for r in reviews) / len(reviews)
    
    def _calculate_sentiment_distribution(self, results: List[AnalysisResult]) -> Dict[str, int]:
        counter = Counter(r.sentiment for r in results)
        return {
            "positive": counter.get("positive", 0),
            "neutral": counter.get("neutral", 0),
            "negative": counter.get("negative", 0)
        }
    
    def _extract_negative_keywords(
        self, 
        reviews: List[Review], 
        results: List[AnalysisResult],
        top_n: int = 20
    ) -> List[Tuple[str, int]]:
        all_keywords = []
        
        for review, result in zip(reviews, results):
            if result.sentiment == "negative" or review.评分 <= 2:
                all_keywords.extend(result.key_phrases)
                
                text = review.评论内容.lower()
                for keyword in [
                    "差", "不好", "烂", "垃圾", "失望", "不满意", "差评", "后悔",
                    "物流", "快递", "慢", "质量", "客服", "售后", "贵", "不值"
                ]:
                    if keyword in text:
                        all_keywords.append(keyword)
        
        counter = Counter(all_keywords)
        return counter.most_common(top_n)
    
    def _calculate_problem_categories(self, results: List[AnalysisResult]) -> Dict[str, int]:
        category_counter = Counter()
        for result in results:
            for category in result.problem_categories:
                category_counter[category] += 1
        return dict(category_counter)
    
    def _calculate_product_stats(
        self, 
        reviews: List[Review], 
        results: List[AnalysisResult]
    ) -> Dict[str, Dict[str, Any]]:
        product_map = defaultdict(lambda: {
            "reviews": [],
            "results": [],
            "ratings": [],
            "sentiments": [],
            "problems": []
        })
        
        for review, result in zip(reviews, results):
            product_name = review.商品名
            product_map[product_name]["reviews"].append(review)
            product_map[product_name]["results"].append(result)
            product_map[product_name]["ratings"].append(review.评分)
            product_map[product_name]["sentiments"].append(result.sentiment)
            product_map[product_name]["problems"].extend(result.problem_categories)
        
        product_stats = {}
        for product_name, data in product_map.items():
            ratings = data["ratings"]
            sentiments = data["sentiments"]
            problems = data["problems"]
            
            product_stats[product_name] = {
                "total_reviews": len(ratings),
                "avg_rating": sum(ratings) / len(ratings) if ratings else 0.0,
                "rating_distribution": dict(Counter(ratings)),
                "sentiment_distribution": {
                    "positive": sentiments.count("positive"),
                    "neutral": sentiments.count("neutral"),
                    "negative": sentiments.count("negative")
                },
                "problem_categories": dict(Counter(problems))
            }
        
        return product_stats
    
    def _calculate_time_series(
        self, 
        reviews: List[Review], 
        results: List[AnalysisResult],
        interval: str = "day"
    ) -> Dict[str, Dict[str, Any]]:
        time_map = defaultdict(lambda: {
            "total": 0,
            "ratings": [],
            "sentiments": [],
            "negative_count": 0
        })
        
        for review, result in zip(reviews, results):
            if interval == "day":
                time_key = review.评论时间.strftime("%Y-%m-%d")
            elif interval == "hour":
                time_key = review.评论时间.strftime("%Y-%m-%d %H")
            else:
                time_key = review.评论时间.strftime("%Y-%m-%d")
            
            time_map[time_key]["total"] += 1
            time_map[time_key]["ratings"].append(review.评分)
            time_map[time_key]["sentiments"].append(result.sentiment)
            if result.sentiment == "negative" or review.评分 <= 2:
                time_map[time_key]["negative_count"] += 1
        
        time_series = {}
        for time_key, data in sorted(time_map.items()):
            ratings = data["ratings"]
            sentiments = data["sentiments"]
            
            time_series[time_key] = {
                "total_reviews": data["total"],
                "avg_rating": sum(ratings) / len(ratings) if ratings else 0.0,
                "negative_count": data["negative_count"],
                "negative_rate": data["negative_count"] / data["total"] if data["total"] > 0 else 0.0,
                "sentiment_distribution": {
                    "positive": sentiments.count("positive"),
                    "neutral": sentiments.count("neutral"),
                    "negative": sentiments.count("negative")
                }
            }
        
        return time_series
    
    def print_report(self, report: StatisticsReport):
        print("=" * 60)
        print("📊 评论统计分析报告")
        print("=" * 60)
        
        print(f"\n📝 总评论数: {report.total_reviews}")
        print(f"⭐ 平均评分: {report.avg_rating:.2f}/5.0")
        
        print("\n📈 评分分布:")
        for rating in range(5, 0, -1):
            count = report.rating_distribution.get(rating, 0)
            percentage = count / report.total_reviews * 100 if report.total_reviews > 0 else 0
            bar = "█" * int(percentage / 5)
            print(f"  {rating}星: {count:4d} ({percentage:5.1f}%) {bar}")
        
        print("\n💭 情绪分布:")
        for sentiment, label in [("positive", "正面 😊"), ("neutral", "中性 😐"), ("negative", "负面 😠")]:
            count = report.sentiment_distribution.get(sentiment, 0)
            percentage = count / report.total_reviews * 100 if report.total_reviews > 0 else 0
            print(f"  {label}: {count:4d} ({percentage:5.1f}%)")
        
        print("\n🔑 差评高频关键词:")
        for keyword, count in report.negative_keywords[:10]:
            print(f"  - {keyword}: {count}次")
        
        print("\n⚠️  常见问题类别:")
        if report.problem_categories:
            for category, count in sorted(report.problem_categories.items(), key=lambda x: -x[1]):
                print(f"  - {category}: {count}次")
        else:
            print("  暂无明显问题类别")
        
        print("\n🏪 各商品统计:")
        for product, stats in report.product_stats.items():
            print(f"\n  【{product}】")
            print(f"    评论数: {stats['total_reviews']}")
            print(f"    平均评分: {stats['avg_rating']:.2f}")
            print(f"    负面情绪: {stats['sentiment_distribution']['negative']}")
            if stats['problem_categories']:
                print(f"    主要问题: {', '.join(stats['problem_categories'].keys())}")
        
        print("\n" + "=" * 60)
