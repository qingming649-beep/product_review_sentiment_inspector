from collections import defaultdict, Counter
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass
import difflib

from data_loader import Review
from analyzer import AnalysisResult


@dataclass
class Anomaly:
    anomaly_type: str  # similar_positive_reviews, sudden_negative_spike, suspicious_user
    severity: str  # low, medium, high
    description: str
    details: Dict[str, Any]
    timestamp: datetime


@dataclass
class AnomalyReport:
    total_anomalies: int
    anomalies: List[Anomaly]
    summary: Dict[str, int]


class AnomalyDetector:
    def __init__(
        self,
        similar_review_threshold: float = 0.8,
        time_window_hours: int = 24,
        min_similar_reviews: int = 3,
        negative_spike_threshold: float = 2.0
    ):
        self.similar_review_threshold = similar_review_threshold
        self.time_window_hours = time_window_hours
        self.min_similar_reviews = min_similar_reviews
        self.negative_spike_threshold = negative_spike_threshold
    
    def detect(
        self, 
        reviews: List[Review],
        analysis_results: Optional[List[AnalysisResult]] = None
    ) -> AnomalyReport:
        anomalies = []
        
        anomalies.extend(self._detect_similar_positive_reviews(reviews, analysis_results))
        
        anomalies.extend(self._detect_sudden_negative_spike(reviews, analysis_results))
        
        anomalies.extend(self._detect_suspicious_users(reviews))
        
        anomalies.extend(self._detect_review_bombing(reviews, analysis_results))
        
        summary = Counter(a.anomaly_type for a in anomalies)
        
        return AnomalyReport(
            total_anomalies=len(anomalies),
            anomalies=anomalies,
            summary=dict(summary)
        )
    
    def _detect_similar_positive_reviews(
        self, 
        reviews: List[Review],
        analysis_results: Optional[List[AnalysisResult]] = None
    ) -> List[Anomaly]:
        anomalies = []
        
        if not reviews:
            return anomalies
        
        sorted_reviews = sorted(reviews, key=lambda r: r.评论时间)
        
        window_start = 0
        time_window = timedelta(hours=self.time_window_hours)
        
        for i, review in enumerate(sorted_reviews):
            while window_start < i and (review.评论时间 - sorted_reviews[window_start].评论时间) > time_window:
                window_start += 1
            
            window_reviews = sorted_reviews[window_start:i+1]
            
            positive_window_reviews = [
                r for r in window_reviews 
                if r.评分 >= 4
            ]
            
            if len(positive_window_reviews) < self.min_similar_reviews:
                continue
            
            similar_groups = self._find_similar_reviews(positive_window_reviews)
            
            for group in similar_groups:
                if len(group) >= self.min_similar_reviews:
                    review_texts = [r.评论内容[:50] for r in group]
                    user_ids = [r.用户ID for r in group]
                    
                    severity = "low"
                    if len(group) >= 10:
                        severity = "high"
                    elif len(group) >= 5:
                        severity = "medium"
                    
                    anomalies.append(Anomaly(
                        anomaly_type="similar_positive_reviews",
                        severity=severity,
                        description=f"发现 {len(group)} 条高度相似的好评，可能存在刷单行为",
                        details={
                            "review_count": len(group),
                            "reviews": review_texts,
                            "user_ids": user_ids,
                            "time_range": {
                                "start": group[0].评论时间.strftime("%Y-%m-%d %H:%M:%S"),
                                "end": group[-1].评论时间.strftime("%Y-%m-%d %H:%M:%S")
                            }
                        },
                        timestamp=datetime.now()
                    ))
        
        return anomalies
    
    def _find_similar_reviews(self, reviews: List[Review]) -> List[List[Review]]:
        if len(reviews) < 2:
            return []
        
        groups = []
        used = set()
        
        for i, review1 in enumerate(reviews):
            if i in used:
                continue
            
            current_group = [review1]
            used.add(i)
            
            for j, review2 in enumerate(reviews[i+1:], start=i+1):
                if j in used:
                    continue
                
                similarity = self._calculate_similarity(review1.评论内容, review2.评论内容)
                
                if similarity >= self.similar_review_threshold:
                    current_group.append(review2)
                    used.add(j)
            
            if len(current_group) >= 2:
                groups.append(current_group)
        
        return groups
    
    def _calculate_similarity(self, text1: str, text2: str) -> float:
        if not text1 or not text2:
            return 0.0
        
        return difflib.SequenceMatcher(None, text1, text2).ratio()
    
    def _detect_sudden_negative_spike(
        self, 
        reviews: List[Review],
        analysis_results: Optional[List[AnalysisResult]] = None
    ) -> List[Anomaly]:
        anomalies = []
        
        if len(reviews) < 10:
            return anomalies
        
        products = defaultdict(list)
        for review in reviews:
            products[review.商品名].append(review)
        
        for product_name, product_reviews in products.items():
            if len(product_reviews) < 5:
                continue
            
            sorted_reviews = sorted(product_reviews, key=lambda r: r.评论时间)
            
            daily_stats = defaultdict(lambda: {"total": 0, "negative": 0, "ratings": []})
            
            for review in sorted_reviews:
                day_key = review.评论时间.strftime("%Y-%m-%d")
                daily_stats[day_key]["total"] += 1
                daily_stats[day_key]["ratings"].append(review.评分)
                if review.评分 <= 2:
                    daily_stats[day_key]["negative"] += 1
            
            sorted_days = sorted(daily_stats.keys())
            
            if len(sorted_days) < 2:
                continue
            
            baseline_neg_rates = []
            for day in sorted_days[:-1]:
                stats = daily_stats[day]
                if stats["total"] > 0:
                    baseline_neg_rates.append(stats["negative"] / stats["total"])
            
            if not baseline_neg_rates:
                continue
            
            avg_baseline = sum(baseline_neg_rates) / len(baseline_neg_rates)
            
            latest_day = sorted_days[-1]
            latest_stats = daily_stats[latest_day]
            
            if latest_stats["total"] == 0:
                continue
            
            latest_neg_rate = latest_stats["negative"] / latest_stats["total"]
            
            if avg_baseline > 0:
                spike_ratio = latest_neg_rate / avg_baseline
            else:
                spike_ratio = float('inf') if latest_neg_rate > 0 else 0
            
            if (spike_ratio >= self.negative_spike_threshold and latest_stats["negative"] >= 3) or \
               (latest_neg_rate >= 0.5 and latest_stats["negative"] >= 2):
                
                severity = "low"
                if spike_ratio >= 5.0 or latest_neg_rate >= 0.8:
                    severity = "high"
                elif spike_ratio >= 3.0 or latest_neg_rate >= 0.6:
                    severity = "medium"
                
                anomalies.append(Anomaly(
                    anomaly_type="sudden_negative_spike",
                    severity=severity,
                    description=f"商品「{product_name}」在 {latest_day} 差评突然增加",
                    details={
                        "product": product_name,
                        "date": latest_day,
                        "total_reviews": latest_stats["total"],
                        "negative_count": latest_stats["negative"],
                        "negative_rate": latest_neg_rate,
                        "baseline_negative_rate": avg_baseline,
                        "spike_ratio": spike_ratio
                    },
                    timestamp=datetime.now()
                ))
        
        return anomalies
    
    def _detect_suspicious_users(self, reviews: List[Review]) -> List[Anomaly]:
        anomalies = []
        
        user_reviews = defaultdict(list)
        for review in reviews:
            user_reviews[review.用户ID].append(review)
        
        for user_id, user_review_list in user_reviews.items():
            if len(user_review_list) < 3:
                continue
            
            sorted_by_time = sorted(user_review_list, key=lambda r: r.评论时间)
            
            time_diffs = []
            for i in range(1, len(sorted_by_time)):
                diff = sorted_by_time[i].评论时间 - sorted_by_time[i-1].评论时间
                time_diffs.append(diff.total_seconds() / 60)
            
            avg_time_diff = sum(time_diffs) / len(time_diffs) if time_diffs else float('inf')
            
            all_5_star = all(r.评分 == 5 for r in user_review_list)
            high_rating_ratio = sum(1 for r in user_review_list if r.评分 >= 4) / len(user_review_list)
            
            similar_texts = self._find_similar_reviews(user_review_list)
            
            suspicious = False
            reason = ""
            
            if avg_time_diff < 5 and len(user_review_list) >= 5:
                suspicious = True
                reason = f"短时间内({avg_time_diff:.1f}分钟/条)发布大量评论"
            
            if all_5_star and len(user_review_list) >= 5:
                suspicious = True
                reason = f"所有{len(user_review_list)}条评论都是5星好评"
            
            if high_rating_ratio >= 0.9 and len(user_review_list) >= 10:
                suspicious = True
                reason = f"90%以上的评论都是高分(4-5星)"
            
            if any(len(group) >= 3 for group in similar_texts):
                suspicious = True
                reason = "存在高度相似的重复评论"
            
            if suspicious:
                severity = "low"
                if len(user_review_list) >= 20:
                    severity = "high"
                elif len(user_review_list) >= 10:
                    severity = "medium"
                
                anomalies.append(Anomaly(
                    anomaly_type="suspicious_user",
                    severity=severity,
                    description=f"发现可疑用户行为: {reason}",
                    details={
                        "user_id": user_id,
                        "review_count": len(user_review_list),
                        "avg_time_diff_minutes": avg_time_diff,
                        "high_rating_ratio": high_rating_ratio,
                        "reason": reason
                    },
                    timestamp=datetime.now()
                ))
        
        return anomalies
    
    def _detect_review_bombing(
        self, 
        reviews: List[Review],
        analysis_results: Optional[List[AnalysisResult]] = None
    ) -> List[Anomaly]:
        anomalies = []
        
        if len(reviews) < 20:
            return anomalies
        
        products = defaultdict(list)
        for review in reviews:
            products[review.商品名].append(review)
        
        for product_name, product_reviews in products.items():
            if len(product_reviews) < 10:
                continue
            
            sorted_reviews = sorted(product_reviews, key=lambda r: r.评论时间)
            
            window_size = 10
            if len(sorted_reviews) <= window_size:
                continue
            
            for i in range(len(sorted_reviews) - window_size + 1):
                window = sorted_reviews[i:i+window_size]
                
                negative_count = sum(1 for r in window if r.评分 <= 2)
                negative_ratio = negative_count / window_size
                
                users = set(r.用户ID for r in window)
                unique_user_ratio = len(users) / window_size
                
                if negative_ratio >= 0.7 and unique_user_ratio <= 0.5:
                    anomalies.append(Anomaly(
                        anomaly_type="review_bombing",
                        severity="high",
                        description=f"商品「{product_name}」可能遭遇差评轰炸",
                        details={
                            "product": product_name,
                            "window_size": window_size,
                            "negative_count": negative_count,
                            "negative_ratio": negative_ratio,
                            "unique_users": len(users),
                            "unique_user_ratio": unique_user_ratio,
                            "time_range": {
                                "start": window[0].评论时间.strftime("%Y-%m-%d %H:%M:%S"),
                                "end": window[-1].评论时间.strftime("%Y-%m-%d %H:%M:%S")
                            }
                        },
                        timestamp=datetime.now()
                    ))
                    break
        
        return anomalies
    
    def print_report(self, report: AnomalyReport):
        print("=" * 60)
        print("🚨 异常检测报告")
        print("=" * 60)
        
        print(f"\n🔍 共发现 {report.total_anomalies} 个异常")
        
        if report.summary:
            print("\n📋 异常类型统计:")
            for anomaly_type, count in report.summary.items():
                type_labels = {
                    "similar_positive_reviews": "相似好评刷单",
                    "sudden_negative_spike": "差评突增",
                    "suspicious_user": "可疑用户",
                    "review_bombing": "差评轰炸"
                }
                label = type_labels.get(anomaly_type, anomaly_type)
                print(f"  - {label}: {count} 个")
        
        if report.anomalies:
            print("\n📝 异常详情:")
            for i, anomaly in enumerate(report.anomalies, 1):
                severity_emoji = {
                    "high": "🔴",
                    "medium": "🟡",
                    "low": "🟢"
                }.get(anomaly.severity, "⚪")
                
                print(f"\n  {severity_emoji} 异常 #{i}:")
                print(f"     类型: {anomaly.anomaly_type}")
                print(f"     严重程度: {anomaly.severity}")
                print(f"     描述: {anomaly.description}")
                
                if "review_count" in anomaly.details:
                    print(f"     涉及评论数: {anomaly.details['review_count']}")
                if "product" in anomaly.details:
                    print(f"     商品: {anomaly.details['product']}")
                if "user_id" in anomaly.details:
                    print(f"     用户ID: {anomaly.details['user_id']}")
        
        else:
            print("\n✅ 未发现明显异常")
        
        print("\n" + "=" * 60)
