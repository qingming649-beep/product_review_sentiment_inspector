from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import List, Dict, Any, Optional
import re
from collections import Counter


@dataclass
class AnalysisResult:
    sentiment: str  # positive, negative, neutral
    problem_categories: List[str]
    key_phrases: List[str]
    confidence: float


class BaseAnalyzer(ABC):
    @abstractmethod
    def analyze(self, text: str, rating: Optional[int] = None) -> AnalysisResult:
        pass
    
    @abstractmethod
    def batch_analyze(self, reviews: List[Dict[str, Any]]) -> List[AnalysisResult]:
        pass


class RuleBasedAnalyzer(BaseAnalyzer):
    POSITIVE_KEYWORDS = {
        "好", "不错", "棒", "喜欢", "满意", "推荐", "好评", "开心", "高兴",
        "质量好", "物美价廉", "性价比高", "物流快", "服务好", "态度好", "正品", "好用",
        "nice", "good", "great", "excellent", "amazing", "love", "perfect", "recommend"
    }
    
    NEGATIVE_KEYWORDS = {
        "差", "不好", "烂", "垃圾", "失望", "不满意", "差评", "后悔", "生气", "讨厌",
        "不好用", "没用", "假货", "次品", "劣质", "损坏", "破", "旧", "脏",
        "bad", "terrible", "awful", "horrible", "disappointed", "hate", "poor", "fake",
        "太慢", "太差", "太贵", "太慢了", "太差了", "太贵了"
    }
    
    PROBLEM_CATEGORY_PATTERNS = {
        "物流慢": {
            "category_words": ["物流", "快递", "配送", "发货"],
            "negative_words": ["慢", "迟", "晚", "迟迟", "龟速", "拖延"],
        },
        "质量差": {
            "category_words": ["质量", "做工", "材质", "品质", "劣质", "次品", "假货"],
            "negative_words": ["差", "不好", "劣质", "次品", "坏", "损坏", "断裂", "粗糙", "假货"],
        },
        "售后差": {
            "category_words": ["售后", "客服", "服务"],
            "negative_words": ["差", "不好", "不理", "不回复", "推脱", "不管"],
        },
        "价格贵": {
            "category_words": ["价格", "价钱", "性价比"],
            "negative_words": ["贵", "不值", "坑", "不划算", "太贵"],
        },
    }
    
    def __init__(self, sentiment_threshold: float = 0.3):
        self.sentiment_threshold = sentiment_threshold
    
    def analyze(self, text: str, rating: Optional[int] = None) -> AnalysisResult:
        text_lower = text.lower()
        
        sentiment_score = self._calculate_sentiment_score(text_lower)
        
        if rating is not None:
            rating_factor = (rating - 3) / 2
            sentiment_score = sentiment_score * 0.7 + rating_factor * 0.3
        
        if sentiment_score > self.sentiment_threshold:
            sentiment = "positive"
        elif sentiment_score < -self.sentiment_threshold:
            sentiment = "negative"
        else:
            sentiment = "neutral"
        
        problem_categories = self._classify_problems(text_lower)
        
        key_phrases = self._extract_key_phrases(text_lower, sentiment)
        
        confidence = self._calculate_confidence(text_lower, rating)
        
        return AnalysisResult(
            sentiment=sentiment,
            problem_categories=problem_categories,
            key_phrases=key_phrases,
            confidence=confidence
        )
    
    def batch_analyze(self, reviews: List[Dict[str, Any]]) -> List[AnalysisResult]:
        results = []
        for review in reviews:
            text = review.get("评论内容", "")
            rating = review.get("评分")
            results.append(self.analyze(text, rating))
        return results
    
    def _calculate_sentiment_score(self, text: str) -> float:
        positive_count = sum(1 for keyword in self.POSITIVE_KEYWORDS if keyword in text)
        negative_count = sum(1 for keyword in self.NEGATIVE_KEYWORDS if keyword in text)
        
        total = positive_count + negative_count
        if total == 0:
            return 0.0
        
        return (positive_count - negative_count) / total
    
    def _classify_problems(self, text: str) -> List[str]:
        categories = []
        
        for category, pattern in self.PROBLEM_CATEGORY_PATTERNS.items():
            category_words = pattern["category_words"]
            negative_words = pattern["negative_words"]
            
            has_category = any(w in text for w in category_words)
            has_negative = any(w in text for w in negative_words)
            
            if has_category and has_negative:
                categories.append(category)
        
        return list(set(categories))
    
    def _extract_key_phrases(self, text: str, sentiment: str) -> List[str]:
        keywords = set()
        
        if sentiment == "positive":
            for keyword in self.POSITIVE_KEYWORDS:
                if keyword in text:
                    keywords.add(keyword)
        elif sentiment == "negative":
            for keyword in self.NEGATIVE_KEYWORDS:
                if keyword in text:
                    keywords.add(keyword)
            for category, pattern in self.PROBLEM_CATEGORY_PATTERNS.items():
                all_words = pattern["category_words"] + pattern["negative_words"]
                for keyword in all_words:
                    if keyword in text:
                        keywords.add(keyword)
        
        return list(keywords)
    
    def _calculate_confidence(self, text: str, rating: Optional[int]) -> float:
        text_length = len(text)
        keyword_density = (
            sum(1 for k in self.POSITIVE_KEYWORDS if k in text) +
            sum(1 for k in self.NEGATIVE_KEYWORDS if k in text)
        )
        
        base_confidence = 0.5
        
        if text_length > 50:
            base_confidence += 0.1
        if text_length > 100:
            base_confidence += 0.1
        
        if keyword_density > 0:
            base_confidence += 0.2
        
        if rating is not None:
            base_confidence += 0.1
        
        return min(base_confidence, 1.0)


class AnalyzerFactory:
    @staticmethod
    def create_analyzer(analyzer_type: str = "rule_based", **kwargs) -> BaseAnalyzer:
        if analyzer_type == "rule_based":
            return RuleBasedAnalyzer(**kwargs)
        else:
            raise ValueError(f"Unknown analyzer type: {analyzer_type}")
