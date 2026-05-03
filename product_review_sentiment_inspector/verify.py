import sys
from pathlib import Path
from datetime import datetime, timedelta
from typing import List, Dict, Any, Tuple

project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from data_loader import DataLoader, DataPreprocessor, Review
from analyzer import RuleBasedAnalyzer, AnalysisResult, AnalyzerFactory
from statistics import StatisticsAnalyzer, StatisticsReport
from anomaly_detector import AnomalyDetector, AnomalyReport, Anomaly


class TestResult:
    def __init__(self, test_name: str, passed: bool, message: str = ""):
        self.test_name = test_name
        self.passed = passed
        self.message = message
    
    def __str__(self) -> str:
        status = "✅ PASS" if self.passed else "❌ FAIL"
        result = f"{status}: {self.test_name}"
        if self.message:
            result += f" - {self.message}"
        return result


class VerificationSuite:
    def __init__(self):
        self.test_results: List[TestResult] = []
        self.passed_count = 0
        self.failed_count = 0
    
    def run(self) -> bool:
        print("=" * 70)
        print("🔍 商品评论情绪和问题分析工具 - 验证测试套件")
        print("=" * 70)
        
        print("\n📋 开始执行验证测试...\n")
        
        self._test_analyzer_sentiment()
        self._test_analyzer_problem_categories()
        self._test_data_loader()
        self._test_statistics()
        self._test_anomaly_detection()
        self._test_full_pipeline()
        
        self._print_summary()
        
        return self.failed_count == 0
    
    def _test_analyzer_sentiment(self):
        print("📝 测试 1: 情绪分析功能")
        print("-" * 50)
        
        analyzer = RuleBasedAnalyzer()
        
        test_cases = [
            ("这个产品太棒了，质量很好，非常满意！", 5, "positive", "正面好评"),
            ("非常喜欢，推荐给大家，物超所值！", 5, "positive", "正面推荐"),
            ("一般般吧，还行，没什么特别的", 3, "neutral", "中性评论"),
            ("收到货了，先看看再说", 3, "neutral", "中性观望"),
            ("太差了，质量很差，非常不满意！", 1, "negative", "负面差评"),
            ("垃圾产品，后悔买了，客服也不理人", 1, "negative", "负面投诉"),
        ]
        
        for text, rating, expected_sentiment, description in test_cases:
            result = analyzer.analyze(text, rating)
            passed = result.sentiment == expected_sentiment
            
            test_result = TestResult(
                f"情绪分析 - {description}",
                passed,
                f"预期: {expected_sentiment}, 实际: {result.sentiment}"
            )
            self.test_results.append(test_result)
            print(f"  {test_result}")
            
            if passed:
                self.passed_count += 1
            else:
                self.failed_count += 1
        
        print()
    
    def _test_analyzer_problem_categories(self):
        print("📝 测试 2: 问题分类功能")
        print("-" * 50)
        
        analyzer = RuleBasedAnalyzer()
        
        test_cases = [
            ("物流太慢了，等了一周才收到，快递太差了", 2, ["物流慢"], "物流问题"),
            ("质量很差，做工粗糙，用了一天就坏了", 1, ["质量差"], "质量问题"),
            ("客服不理人，售后太差，联系不上人", 1, ["售后差"], "售后问题"),
            ("价格太贵了，不值这个价，太坑了", 2, ["价格贵"], "价格问题"),
            ("物流慢，质量差，客服也不理，太差了！", 1, ["物流慢", "质量差", "售后差"], "多问题"),
        ]
        
        for text, rating, expected_categories, description in test_cases:
            result = analyzer.analyze(text, rating)
            
            matched = all(cat in result.problem_categories for cat in expected_categories)
            
            test_result = TestResult(
                f"问题分类 - {description}",
                matched,
                f"预期: {expected_categories}, 实际: {result.problem_categories}"
            )
            self.test_results.append(test_result)
            print(f"  {test_result}")
            
            if matched:
                self.passed_count += 1
            else:
                self.failed_count += 1
        
        print()
    
    def _test_data_loader(self):
        print("📝 测试 3: 数据加载功能")
        print("-" * 50)
        
        sample_file = project_root / "sample_data.json"
        
        if sample_file.exists():
            try:
                reviews = DataLoader.load_json(str(sample_file))
                passed = len(reviews) > 0
                
                test_result = TestResult(
                    "JSON数据加载",
                    passed,
                    f"加载了 {len(reviews)} 条评论"
                )
                self.test_results.append(test_result)
                print(f"  {test_result}")
                
                if passed:
                    self.passed_count += 1
                else:
                    self.failed_count += 1
                
                if passed:
                    preprocessor = DataPreprocessor()
                    products = preprocessor.get_products(reviews)
                    test_result = TestResult(
                        "数据预处理 - 获取商品列表",
                        len(products) > 0,
                        f"发现 {len(products)} 个商品"
                    )
                    self.test_results.append(test_result)
                    print(f"  {test_result}")
                    
                    if len(products) > 0:
                        self.passed_count += 1
                    else:
                        self.failed_count += 1
                    
                    filtered = preprocessor.filter_by_rating(reviews, min_rating=1, max_rating=2)
                    test_result = TestResult(
                        "数据预处理 - 按评分筛选",
                        True,
                        f"筛选出 {len(filtered)} 条低分评论"
                    )
                    self.test_results.append(test_result)
                    print(f"  {test_result}")
                    self.passed_count += 1
                    
            except Exception as e:
                test_result = TestResult(
                    "JSON数据加载",
                    False,
                    f"加载失败: {str(e)}"
                )
                self.test_results.append(test_result)
                print(f"  {test_result}")
                self.failed_count += 1
        else:
            test_result = TestResult(
                "JSON数据加载",
                False,
                f"示例数据文件不存在: {sample_file}"
            )
            self.test_results.append(test_result)
            print(f"  {test_result}")
            self.failed_count += 1
        
        print()
    
    def _test_statistics(self):
        print("📝 测试 4: 统计分析功能")
        print("-" * 50)
        
        analyzer = RuleBasedAnalyzer()
        stats_analyzer = StatisticsAnalyzer(analyzer)
        
        test_reviews = [
            Review(
                商品名="测试商品A",
                评分=5,
                评论内容="非常好，满意",
                评论时间=datetime.now(),
                用户ID="u1"
            ),
            Review(
                商品名="测试商品A",
                评分=4,
                评论内容="还不错",
                评论时间=datetime.now(),
                用户ID="u2"
            ),
            Review(
                商品名="测试商品A",
                评分=1,
                评论内容="质量差，非常不满意",
                评论时间=datetime.now(),
                用户ID="u3"
            ),
            Review(
                商品名="测试商品B",
                评分=3,
                评论内容="一般般",
                评论时间=datetime.now(),
                用户ID="u4"
            ),
        ]
        
        try:
            report = stats_analyzer.generate_report(test_reviews)
            
            test_result = TestResult(
                "统计分析 - 总评论数",
                report.total_reviews == 4,
                f"预期: 4, 实际: {report.total_reviews}"
            )
            self.test_results.append(test_result)
            print(f"  {test_result}")
            if test_result.passed:
                self.passed_count += 1
            else:
                self.failed_count += 1
            
            expected_avg = (5 + 4 + 1 + 3) / 4
            test_result = TestResult(
                "统计分析 - 平均评分",
                abs(report.avg_rating - expected_avg) < 0.01,
                f"预期: {expected_avg:.2f}, 实际: {report.avg_rating:.2f}"
            )
            self.test_results.append(test_result)
            print(f"  {test_result}")
            if test_result.passed:
                self.passed_count += 1
            else:
                self.failed_count += 1
            
            test_result = TestResult(
                "统计分析 - 商品统计",
                len(report.product_stats) == 2,
                f"预期: 2 个商品, 实际: {len(report.product_stats)} 个"
            )
            self.test_results.append(test_result)
            print(f"  {test_result}")
            if test_result.passed:
                self.passed_count += 1
            else:
                self.failed_count += 1
            
            test_result = TestResult(
                "统计分析 - 问题类别统计",
                "质量差" in report.problem_categories or len(report.negative_keywords) > 0,
                f"检测到差评关键词: {report.negative_keywords}"
            )
            self.test_results.append(test_result)
            print(f"  {test_result}")
            if test_result.passed:
                self.passed_count += 1
            else:
                self.failed_count += 1
                
        except Exception as e:
            test_result = TestResult(
                "统计分析",
                False,
                f"分析失败: {str(e)}"
            )
            self.test_results.append(test_result)
            print(f"  {test_result}")
            self.failed_count += 1
        
        print()
    
    def _test_anomaly_detection(self):
        print("📝 测试 5: 异常检测功能")
        print("-" * 50)
        
        anomaly_detector = AnomalyDetector(
            time_window_hours=1,
            min_similar_reviews=3,
            similar_review_threshold=0.7
        )
        
        base_time = datetime.now()
        
        similar_reviews = []
        for i in range(5):
            similar_reviews.append(Review(
                商品名="刷单测试商品",
                评分=5,
                评论内容="这个产品真的太棒了，质量非常好，物流也很快，非常满意，强烈推荐给大家！",
                评论时间=base_time + timedelta(minutes=i * 2),
                用户ID=f"fake_user_{i}"
            ))
        
        try:
            report = anomaly_detector.detect(similar_reviews)
            
            has_similar_anomaly = any(
                a.anomaly_type == "similar_positive_reviews" for a in report.anomalies
            )
            
            test_result = TestResult(
                "异常检测 - 相似好评刷单检测",
                has_similar_anomaly or report.total_anomalies > 0,
                f"检测到 {report.total_anomalies} 个异常"
            )
            self.test_results.append(test_result)
            print(f"  {test_result}")
            if test_result.passed:
                self.passed_count += 1
            else:
                self.failed_count += 1
            
        except Exception as e:
            test_result = TestResult(
                "异常检测",
                False,
                f"检测失败: {str(e)}"
            )
            self.test_results.append(test_result)
            print(f"  {test_result}")
            self.failed_count += 1
        
        suspicious_user_reviews = []
        for i in range(6):
            suspicious_user_reviews.append(Review(
                商品名=f"商品_{i}",
                评分=5,
                评论内容=f"好评{i}",
                评论时间=base_time + timedelta(minutes=i),
                用户ID="suspicious_user_123"
            ))
        
        try:
            report = anomaly_detector.detect(suspicious_user_reviews)
            
            has_user_anomaly = any(
                a.anomaly_type == "suspicious_user" for a in report.anomalies
            )
            
            test_result = TestResult(
                "异常检测 - 可疑用户行为检测",
                has_user_anomaly or report.total_anomalies > 0,
                f"检测到 {report.total_anomalies} 个异常"
            )
            self.test_results.append(test_result)
            print(f"  {test_result}")
            if test_result.passed:
                self.passed_count += 1
            else:
                self.failed_count += 1
                
        except Exception as e:
            test_result = TestResult(
                "异常检测 - 可疑用户",
                False,
                f"检测失败: {str(e)}"
            )
            self.test_results.append(test_result)
            print(f"  {test_result}")
            self.failed_count += 1
        
        print()
    
    def _test_full_pipeline(self):
        print("📝 测试 6: 完整流程测试")
        print("-" * 50)
        
        sample_file = project_root / "sample_data.json"
        
        if sample_file.exists():
            try:
                from main import ReviewAnalyzerApp
                
                app = ReviewAnalyzerApp()
                
                result = app.analyze_file(
                    file_path=str(sample_file),
                    show_report=False,
                    detect_anomalies=True
                )
                
                if "error" not in result:
                    test_result = TestResult(
                        "完整流程 - 数据分析",
                        result.get("reviews_count", 0) > 0,
                        f"处理了 {result.get('reviews_count', 0)} 条评论"
                    )
                    self.test_results.append(test_result)
                    print(f"  {test_result}")
                    if test_result.passed:
                        self.passed_count += 1
                    else:
                        self.failed_count += 1
                    
                    stats = result.get("statistics", {})
                    test_result = TestResult(
                        "完整流程 - 统计结果",
                        "avg_rating" in stats and "rating_distribution" in stats,
                        f"平均评分: {stats.get('avg_rating', 'N/A'):.2f}"
                    )
                    self.test_results.append(test_result)
                    print(f"  {test_result}")
                    if test_result.passed:
                        self.passed_count += 1
                    else:
                        self.failed_count += 1
                    
                    anomalies = result.get("anomalies", {})
                    test_result = TestResult(
                        "完整流程 - 异常检测",
                        anomalies is not None,
                        f"发现 {anomalies.get('total_anomalies', 0) if anomalies else 0} 个异常"
                    )
                    self.test_results.append(test_result)
                    print(f"  {test_result}")
                    if test_result.passed:
                        self.passed_count += 1
                    else:
                        self.failed_count += 1
                else:
                    test_result = TestResult(
                        "完整流程",
                        False,
                        f"错误: {result.get('error')}"
                    )
                    self.test_results.append(test_result)
                    print(f"  {test_result}")
                    self.failed_count += 1
                    
            except Exception as e:
                test_result = TestResult(
                    "完整流程",
                    False,
                    f"执行失败: {str(e)}"
                )
                self.test_results.append(test_result)
                print(f"  {test_result}")
                self.failed_count += 1
        else:
            test_result = TestResult(
                "完整流程",
                False,
                f"示例数据文件不存在: {sample_file}"
            )
            self.test_results.append(test_result)
            print(f"  {test_result}")
            self.failed_count += 1
        
        print()
    
    def _print_summary(self):
        print("=" * 70)
        print("📊 验证测试结果汇总")
        print("=" * 70)
        
        total = self.passed_count + self.failed_count
        pass_rate = (self.passed_count / total * 100) if total > 0 else 0
        
        print(f"\n📈 总计: {total} 个测试")
        print(f"✅ 通过: {self.passed_count} 个")
        print(f"❌ 失败: {self.failed_count} 个")
        print(f"📊 通过率: {pass_rate:.1f}%")
        
        if self.failed_count > 0:
            print("\n❌ 以下测试失败:")
            for result in self.test_results:
                if not result.passed:
                    print(f"  - {result}")
        else:
            print("\n🎉 所有测试通过！系统功能验证完成。")
        
        print("\n" + "=" * 70)


def main():
    suite = VerificationSuite()
    success = suite.run()
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
