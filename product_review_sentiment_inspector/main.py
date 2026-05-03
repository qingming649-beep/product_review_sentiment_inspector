import argparse
import json
from pathlib import Path
from typing import Optional, Dict, Any

from data_loader import DataLoader, DataPreprocessor, Review
from analyzer import AnalyzerFactory, BaseAnalyzer, AnalysisResult
from statistics import StatisticsAnalyzer, StatisticsReport
from anomaly_detector import AnomalyDetector, AnomalyReport


class ReviewAnalyzerApp:
    def __init__(self, analyzer_type: str = "rule_based"):
        self.analyzer = AnalyzerFactory.create_analyzer(analyzer_type)
        self.statistics_analyzer = StatisticsAnalyzer(self.analyzer)
        self.anomaly_detector = AnomalyDetector()
    
    def analyze_file(
        self, 
        file_path: str,
        output_file: Optional[str] = None,
        show_report: bool = True,
        detect_anomalies: bool = True
    ) -> Dict[str, Any]:
        reviews = DataLoader.load_file(file_path)
        
        if not reviews:
            return {"error": "No reviews loaded from file"}
        
        analysis_results = self.analyzer.batch_analyze([r.to_dict() for r in reviews])
        
        stats_report = self.statistics_analyzer.generate_report(reviews, analysis_results)
        
        anomaly_report = None
        if detect_anomalies:
            anomaly_report = self.anomaly_detector.detect(reviews, analysis_results)
        
        if show_report:
            self.statistics_analyzer.print_report(stats_report)
            if anomaly_report:
                self.anomaly_detector.print_report(anomaly_report)
        
        result = {
            "statistics": self._report_to_dict(stats_report),
            "anomalies": self._anomaly_report_to_dict(anomaly_report) if anomaly_report else None,
            "reviews_count": len(reviews)
        }
        
        if output_file:
            with open(output_file, "w", encoding="utf-8") as f:
                json.dump(result, f, ensure_ascii=False, indent=2, default=str)
            print(f"\n📄 分析结果已保存到: {output_file}")
        
        return result
    
    def analyze_single_review(
        self,
        text: str,
        rating: Optional[int] = None,
        product_name: str = "",
        user_id: str = ""
    ) -> Dict[str, Any]:
        result = self.analyzer.analyze(text, rating)
        
        sentiment_labels = {
            "positive": "正面 😊",
            "neutral": "中性 😐",
            "negative": "负面 😠"
        }
        
        print("\n" + "=" * 50)
        print("📝 单条评论分析结果")
        print("=" * 50)
        print(f"\n评论内容: {text}")
        if rating:
            print(f"评分: {rating}星")
        print(f"\n情绪倾向: {sentiment_labels.get(result.sentiment, result.sentiment)}")
        print(f"置信度: {result.confidence:.1%}")
        
        if result.problem_categories:
            print(f"\n⚠️  问题类别: {', '.join(result.problem_categories)}")
        else:
            print("\n✅ 未识别到明显问题")
        
        if result.key_phrases:
            print(f"\n🔑 关键词: {', '.join(result.key_phrases)}")
        
        print("\n" + "=" * 50)
        
        return {
            "sentiment": result.sentiment,
            "confidence": result.confidence,
            "problem_categories": result.problem_categories,
            "key_phrases": result.key_phrases
        }
    
    def _report_to_dict(self, report: StatisticsReport) -> Dict[str, Any]:
        return {
            "total_reviews": report.total_reviews,
            "rating_distribution": report.rating_distribution,
            "avg_rating": report.avg_rating,
            "sentiment_distribution": report.sentiment_distribution,
            "negative_keywords": report.negative_keywords,
            "problem_categories": report.problem_categories,
            "product_stats": report.product_stats,
            "time_series": report.time_series
        }
    
    def _anomaly_report_to_dict(self, report: AnomalyReport) -> Dict[str, Any]:
        return {
            "total_anomalies": report.total_anomalies,
            "summary": report.summary,
            "anomalies": [
                {
                    "anomaly_type": a.anomaly_type,
                    "severity": a.severity,
                    "description": a.description,
                    "details": a.details,
                    "timestamp": a.timestamp.isoformat()
                }
                for a in report.anomalies
            ]
        }


def main():
    parser = argparse.ArgumentParser(
        description="商品评论情绪和问题分析工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例用法:
  # 分析文件并显示报告
  python main.py --input data/reviews.json
  
  # 分析文件并保存结果
  python main.py --input reviews.csv --output result.json
  
  # 分析单条评论
  python main.py --text "这个产品质量很差，物流也慢" --rating 1
  
  # 只分析不检测异常
  python main.py --input data.json --no-anomaly
        """
    )
    
    parser.add_argument(
        "--input", "-i",
        type=str,
        help="输入评论数据文件路径 (支持 JSON 和 CSV 格式)"
    )
    
    parser.add_argument(
        "--output", "-o",
        type=str,
        help="输出分析结果的 JSON 文件路径"
    )
    
    parser.add_argument(
        "--text", "-t",
        type=str,
        help="单条评论内容 (用于快速测试)"
    )
    
    parser.add_argument(
        "--rating", "-r",
        type=int,
        choices=[1, 2, 3, 4, 5],
        help="评分 (1-5星)，配合 --text 使用"
    )
    
    parser.add_argument(
        "--product", "-p",
        type=str,
        default="",
        help="商品名称，配合 --text 使用"
    )
    
    parser.add_argument(
        "--user", "-u",
        type=str,
        default="",
        help="用户ID，配合 --text 使用"
    )
    
    parser.add_argument(
        "--no-anomaly",
        action="store_true",
        help="跳过异常检测"
    )
    
    parser.add_argument(
        "--analyzer",
        type=str,
        default="rule_based",
        choices=["rule_based"],
        help="分析器类型 (预留扩展 AI 分析器)"
    )
    
    args = parser.parse_args()
    
    app = ReviewAnalyzerApp(analyzer_type=args.analyzer)
    
    if args.text:
        app.analyze_single_review(
            text=args.text,
            rating=args.rating,
            product_name=args.product,
            user_id=args.user
        )
        return
    
    if args.input:
        input_path = Path(args.input)
        if not input_path.exists():
            print(f"❌ 错误: 文件不存在: {args.input}")
            return
        
        print(f"\n📂 正在加载数据: {args.input}")
        app.analyze_file(
            file_path=args.input,
            output_file=args.output,
            show_report=True,
            detect_anomalies=not args.no_anomaly
        )
        return
    
    parser.print_help()


if __name__ == "__main__":
    main()
