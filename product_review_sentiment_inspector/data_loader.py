import json
import csv
from datetime import datetime
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, asdict
from pathlib import Path


@dataclass
class Review:
    商品名: str
    评分: int
    评论内容: str
    评论时间: datetime
    用户ID: str
    
    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        data["评论时间"] = self.评论时间.strftime("%Y-%m-%d %H:%M:%S")
        return data
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Review":
        review_time = data.get("评论时间")
        if isinstance(review_time, str):
            for fmt in ["%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%Y/%m/%d %H:%M:%S", "%Y/%m/%d"]:
                try:
                    review_time = datetime.strptime(review_time, fmt)
                    break
                except ValueError:
                    continue
            else:
                review_time = datetime.now()
        
        return cls(
            商品名=str(data.get("商品名", "")),
            评分=int(data.get("评分", 3)),
            评论内容=str(data.get("评论内容", "")),
            评论时间=review_time,
            用户ID=str(data.get("用户ID", ""))
        )


class DataLoader:
    @staticmethod
    def load_json(file_path: str) -> List[Review]:
        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        
        if isinstance(data, list):
            return [Review.from_dict(item) for item in data]
        elif isinstance(data, dict) and "reviews" in data:
            return [Review.from_dict(item) for item in data["reviews"]]
        else:
            return [Review.from_dict(data)]
    
    @staticmethod
    def load_csv(file_path: str) -> List[Review]:
        reviews = []
        with open(file_path, "r", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            for row in reader:
                reviews.append(Review.from_dict(row))
        return reviews
    
    @staticmethod
    def load_file(file_path: str) -> List[Review]:
        path = Path(file_path)
        suffix = path.suffix.lower()
        
        if suffix == ".json":
            return DataLoader.load_json(file_path)
        elif suffix == ".csv":
            return DataLoader.load_csv(file_path)
        else:
            raise ValueError(f"Unsupported file format: {suffix}")
    
    @staticmethod
    def save_json(reviews: List[Review], file_path: str):
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump([r.to_dict() for r in reviews], f, ensure_ascii=False, indent=2)
    
    @staticmethod
    def save_csv(reviews: List[Review], file_path: str):
        if not reviews:
            return
        
        fieldnames = list(reviews[0].to_dict().keys())
        with open(file_path, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            for review in reviews:
                writer.writerow(review.to_dict())


class DataPreprocessor:
    @staticmethod
    def filter_by_rating(reviews: List[Review], min_rating: int = 1, max_rating: int = 5) -> List[Review]:
        return [r for r in reviews if min_rating <= r.评分 <= max_rating]
    
    @staticmethod
    def filter_by_product(reviews: List[Review], product_name: str) -> List[Review]:
        return [r for r in reviews if product_name in r.商品名]
    
    @staticmethod
    def filter_by_date_range(
        reviews: List[Review], 
        start_date: Optional[datetime] = None, 
        end_date: Optional[datetime] = None
    ) -> List[Review]:
        filtered = reviews
        if start_date:
            filtered = [r for r in filtered if r.评论时间 >= start_date]
        if end_date:
            filtered = [r for r in filtered if r.评论时间 <= end_date]
        return filtered
    
    @staticmethod
    def remove_duplicates(reviews: List[Review]) -> List[Review]:
        seen = set()
        unique = []
        for review in reviews:
            key = (review.用户ID, review.商品名, review.评论内容[:50])
            if key not in seen:
                seen.add(key)
                unique.append(review)
        return unique
    
    @staticmethod
    def get_products(reviews: List[Review]) -> List[str]:
        return list({r.商品名 for r in reviews})
    
    @staticmethod
    def get_user_ids(reviews: List[Review]) -> List[str]:
        return list({r.用户ID for r in reviews})
