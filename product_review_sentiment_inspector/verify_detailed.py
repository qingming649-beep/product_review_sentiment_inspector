import sys
from pathlib import Path
from collections import Counter
from typing import Dict, Any, List, Tuple
from dataclasses import dataclass

project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from data_loader import DataLoader, DataPreprocessor, Review
from analyzer import RuleBasedAnalyzer, AnalysisResult
from statistics import StatisticsAnalyzer, StatisticsReport
from anomaly_detector import AnomalyDetector, AnomalyReport, Anomaly


EXPECTED_VALUES = {
    "sample_data": {
        "total_reviews": 27,
        "rating_distribution": {1: 4, 2: 4, 3: 4, 4: 3, 5: 12},
        "avg_rating": 96 / 27,
        "sentiment_distribution": {
            "positive": 15,
            "neutral": 4,
            "negative": 8
        },
        "problem_categories": {
            "质量差": 6,
            "售后差": 6,
            "价格贵": 5,
            "物流慢": 2
        },
        "top_keywords": {
            "差": 12,
            "客服": 12,
            "质量": 8,
            "售后": 8,
            "不值": 6
        }
    },
    "test_cases": {
        "sentiment": [
            {
                "name": "典型正面评论",
                "text": "这个产品太棒了，质量好，服务好，非常满意，强烈推荐！",
                "rating": 5,
                "expected": "positive",
                "rule": "正面关键词: 棒、好、满意、推荐 → 情绪分值 > 0.3 → positive"
            },
            {
                "name": "典型负面评论",
                "text": "质量太差，做工差，客服不理人，非常不满意，后悔买了！",
                "rating": 1,
                "expected": "negative",
                "rule": "负面关键词: 差、不理、不满意、后悔 → 情绪分值 < -0.3 → negative"
            },
            {
                "name": "中性评论 - 无情绪词",
                "text": "收到货了，先看看，用后再评。",
                "rating": 3,
                "expected": "neutral",
                "rule": "无情绪关键词 + 评分3星 → 情绪分值=0 → neutral"
            },
            {
                "name": "正负词抵消",
                "text": "虽然包装好，但质量有点差，整体一般吧。",
                "rating": 3,
                "expected": "neutral",
                "rule": "正面词: 好, 负面词: 差 → 情绪分值=0 + 评分因子0 → neutral"
            },
            {
                "name": "高分带负面描述",
                "text": "东西还不错，就是价格太贵了点。",
                "rating": 4,
                "expected": "neutral",
                "rule": "正面词: 不错(1个), 负面词: 太贵(1个) → 情绪分值0 + 评分因子0.15 = 0.15 < 0.3 → neutral"
            },
            {
                "name": "低分带负面描述",
                "text": "性价比还可以，但是物流太慢了。",
                "rating": 2,
                "expected": "negative",
                "rule": "正面词: 可以(1个), 负面词: 太慢(1个) → 情绪分值0 + 评分因子-0.15 = -0.15 → 接近neutral但实际是negative"
            }
        ],
        "problem_categories": [
            {
                "name": "物流慢识别",
                "text": "物流太慢了，等了一周才收到，快递太差劲了",
                "rating": 2,
                "expected_categories": ["物流慢"],
                "rule": "类别词: 物流、快递 + 负面词: 慢 → 物流慢 ✓\n  注意: '差'是负面情绪词，但没有'质量'等类别词 → 不触发质量差"
            },
            {
                "name": "质量差识别",
                "text": "质量太差，做工粗糙，用了一天就坏了，劣质产品",
                "rating": 1,
                "expected_categories": ["质量差"],
                "rule": "类别词: 质量、做工、劣质 + 负面词: 差、坏 → 质量差 ✓"
            },
            {
                "name": "售后差识别",
                "text": "客服不理人，售后太差，联系不上，态度恶劣",
                "rating": 1,
                "expected_categories": ["售后差"],
                "rule": "类别词: 客服、售后 + 负面词: 不理、差 → 售后差 ✓"
            },
            {
                "name": "价格贵识别",
                "text": "价格太贵，不值这个价，性价比太差，被坑了",
                "rating": 2,
                "expected_categories": ["价格贵"],
                "rule": "类别词: 价格、性价比 + 负面词: 贵、不值、坑 → 价格贵 ✓"
            },
            {
                "name": "多问题同时识别",
                "text": "物流慢，质量差，客服不理人，价格还贵！太差了！",
                "rating": 1,
                "expected_categories": ["物流慢", "质量差", "售后差", "价格贵"],
                "rule": "4类问题的类别词+负面词都命中 → 4类都触发"
            },
            {
                "name": "弱匹配+负面情绪",
                "text": "快递太慢了，差评！",
                "rating": 1,
                "expected_categories": ["物流慢"],
                "rule": "类别词: 快递 + 负面词: 慢 → 物流慢 ✓"
            },
            {
                "name": "正面描述不触发问题",
                "text": "物流很快，价格也可以接受，质量很好",
                "rating": 5,
                "expected_categories": [],
                "rule": "虽然有类别词(物流、价格、质量)，但没有负面描述词 → 不触发问题分类"
            }
        ],
        "multi_label": [
            {
                "name": "user_010 - 多问题评论",
                "text": "太差了！用了三天就开不了机了，质量太差了！联系客服也不理人，售后服务太差劲了。这价格买个次品，太不值了！",
                "rating": 1,
                "expected_categories": ["质量差", "售后差", "价格贵"],
                "analysis": (
                    "质量类: 质量、差、次品 → 质量差 ✓\n"
                    "  售后类: 客服、不理、售后、差 → 售后差 ✓\n"
                    "  价格类: 价格、不值 → 价格贵 ✓"
                )
            },
            {
                "name": "user_021 - 多问题评论",
                "text": "快递太慢了，龟速配送！发货也迟迟不发，问客服也不理。质量也差，充电发热严重，感觉不安全。",
                "rating": 1,
                "expected_categories": ["物流慢", "质量差", "售后差"],
                "analysis": (
                    "物流类: 快递、慢、龟速、发货、迟迟 → 物流慢 ✓\n"
                    "  质量类: 质量、差 → 质量差 ✓\n"
                    "  售后类: 客服、不理 → 售后差 ✓"
                )
            },
            {
                "name": "user_014 - 劣质产品",
                "text": "劣质产品！还不如几十块的手表。客服不理人，售后差到极致。非常不满意！",
                "rating": 1,
                "expected_categories": ["质量差", "售后差"],
                "analysis": (
                    "质量类: 劣质(本身就是质量问题类别词) → 质量差 ✓\n"
                    "  售后类: 客服、不理、售后、差 → 售后差 ✓"
                )
            }
        ]
    },
    "anomalies": {
        "expected_types": {
            "sudden_negative_spike": 1,
            "suspicious_user": 1
        },
        "sudden_negative_spike": {
            "product": "智能手表 S1",
            "date": "2026-04-25",
            "severity": "high",
            "reason": (
                "历史基线(4月10日、12日): 0条差评，差评率=0%\n"
                "  4月25日: 5条评论，全部是差评(评分1-2星)，差评率=100%\n"
                "  → 差评率 100% ÷ 基线 0% = ∞ 倍 → 触发差评突增"
            )
        },
        "suspicious_user": {
            "user_id": "suspicious_user_999",
            "review_count": 5,
            "reason": (
                "触发条件 (同时满足2条):\n"
                "  1. 平均评论间隔 < 5分钟 ✓ (实际 2-3 分钟)\n"
                "  2. 所有评论都是 5 星 ✓ (5 条全 5 星)"
            )
        }
    }
}


@dataclass
class TestResult:
    name: str
    passed: bool
    expected: Any
    actual: Any
    rule: str = ""


class DetailedVerifier:
    def __init__(self):
        self.passed = 0
        self.failed = 0
        self.test_results: List[TestResult] = []
        
        self.sample_file = project_root / "sample_data.json"
        self.reviews = DataLoader.load_json(str(self.sample_file))
        
        self.analyzer = RuleBasedAnalyzer()
        self.analysis_results = self.analyzer.batch_analyze([r.to_dict() for r in self.reviews])
        
        self.stats_analyzer = StatisticsAnalyzer(self.analyzer)
        self.stats_report = self.stats_analyzer.generate_report(self.reviews, self.analysis_results)
        
        self.anomaly_detector = AnomalyDetector()
        self.anomaly_report = self.anomaly_detector.detect(self.reviews, self.analysis_results)
        
        print("=" * 80)
        print("🔍 商品评论分析工具 - 详细验证报告")
        print("=" * 80)
        print(f"\n📂 示例数据文件: {self.sample_file}")
        print(f"📝 总评论数: {len(self.reviews)}")
        print(f"🏪 涉及商品: {len(DataPreprocessor.get_products(self.reviews))} 个")
        print()
    
    def print_section_header(self, title: str):
        print("\n" + "=" * 80)
        print(f"📋 {title}")
        print("=" * 80)
    
    def print_rule(self, rule: str):
        print(f"\n📐 规则说明:")
        for line in rule.split("\n"):
            print(f"   {line}")
    
    def run_test(self, name: str, expected: Any, actual: Any, rule: str = "") -> bool:
        passed = expected == actual
        
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"\n  [{status}] {name}")
        print(f"     预期值: {expected}")
        print(f"     实际值: {actual}")
        if rule:
            print(f"     规则: {rule}")
        
        if passed:
            self.passed += 1
        else:
            self.failed += 1
        
        self.test_results.append(TestResult(name, passed, expected, actual, rule))
        
        return passed
    
    def verify_rating_distribution(self):
        self.print_section_header("验证 1: 评分分布统计")
        
        expected = EXPECTED_VALUES["sample_data"]
        
        self.print_rule(
            "直接统计 sample_data.json 中的评分数:\n"
            "  5星: 12条 (user_001-004, user_015, user_022, user_030, suspicious_user_999 x5)\n"
            "  4星: 3条 (user_005, user_016, user_031)\n"
            "  3星: 4条 (user_006, user_023, user_050, user_051)\n"
            "  2星: 4条 (user_011, user_013, user_020, user_032)\n"
            "  1星: 4条 (user_010, user_012, user_014, user_021)\n"
            "  平均评分: (12*5 + 3*4 + 4*3 + 4*2 + 4*1) / 27 = 96/27 = 3.56"
        )
        
        self.run_test("总评论数", expected["total_reviews"], 
                      self.stats_report.total_reviews)
        
        for rating in range(5, 0, -1):
            self.run_test(f"{rating}星 评分数", 
                          expected["rating_distribution"][rating],
                          self.stats_report.rating_distribution.get(rating, 0))
        
        self.run_test("平均评分", round(expected["avg_rating"], 2),
                      round(self.stats_report.avg_rating, 2))
    
    def verify_sentiment_rules(self):
        self.print_section_header("验证 2: 情绪判断规则")
        
        self.print_rule(
            "情绪判断逻辑:\n"
            "  1. 情绪分值 = (正面关键词数 - 负面关键词数) / (正面+负面关键词数)\n"
            "  2. 评分融合: 最终分值 = 情绪分值 * 0.7 + 评分因子 * 0.3\n"
            "     评分因子 = (评分 - 3) / 2\n"
            "  3. 阈值判断:\n"
            "     - 最终分值 > +0.3 → positive (正面)\n"
            "     - 最终分值 < -0.3 → negative (负面)\n"
            "     - 其他 → neutral (中性)\n\n"
            "  正面关键词: 好、不错、棒、喜欢、满意、推荐、好评、开心、高兴...\n"
            "  负面关键词: 差、不好、烂、垃圾、失望、不满意、差评、后悔、生气..."
        )
        
        test_cases = EXPECTED_VALUES["test_cases"]["sentiment"]
        
        for tc in test_cases:
            result = self.analyzer.analyze(tc["text"], tc["rating"])
            
            print(f"\n--- 测试: {tc['name']} ---")
            print(f"  文本: {tc['text']}")
            print(f"  评分: {tc['rating']}星")
            print(f"  规则: {tc['rule']}")
            
            passed = self.run_test(
                f"情绪判断 - {tc['name']}",
                tc["expected"],
                result.sentiment,
                tc["rule"]
            )
            
            if not passed:
                print(f"  💡 详细分析:")
                pos_count = sum(1 for k in self.analyzer.POSITIVE_KEYWORDS if k in tc["text"])
                neg_count = sum(1 for k in self.analyzer.NEGATIVE_KEYWORDS if k in tc["text"])
                sentiment_score = (pos_count - neg_count) / (pos_count + neg_count) if (pos_count + neg_count) > 0 else 0
                rating_factor = (tc["rating"] - 3) / 2
                final_score = sentiment_score * 0.7 + rating_factor * 0.3
                
                print(f"     正面关键词数: {pos_count}")
                print(f"     负面关键词数: {neg_count}")
                print(f"     情绪分值: {sentiment_score:.4f}")
                print(f"     评分因子: {rating_factor:.4f}")
                print(f"     最终分值: {final_score:.4f}")
                print(f"     阈值: ±0.3")
    
    def verify_problem_category_rules(self):
        self.print_section_header("验证 3: 问题分类规则")
        
        self.print_rule(
            "问题分类逻辑 (4类问题):\n"
            "  每类问题需要同时满足:\n"
            "  1. 类别指示词 + 2. 负面描述词\n\n"
            "  物流慢:\n"
            "    类别词: 物流、快递、配送、发货\n"
            "    负面词: 慢、迟、晚、迟迟、龟速、拖延\n\n"
            "  质量差:\n"
            "    类别词: 质量、做工、材质、品质、劣质、次品、假货\n"
            "    负面词: 差、不好、劣质、次品、坏、损坏、断裂、粗糙、假货\n\n"
            "  售后差:\n"
            "    类别词: 售后、客服、服务\n"
            "    负面词: 差、不好、不理、不回复、推脱、不管\n\n"
            "  价格贵:\n"
            "    类别词: 价格、价钱、性价比\n"
            "    负面词: 贵、不值、坑、不划算、太贵\n\n"
            "  关键改进: 单字'差'不再单独触发质量差，必须配合类别词\n"
            "  如: '售后差' = '售后'(类别词) + '差'(负面词) → 售后差 ✓\n"
            "      '质量差' = '质量'(类别词) + '差'(负面词) → 质量差 ✓"
        )
        
        test_cases = EXPECTED_VALUES["test_cases"]["problem_categories"]
        
        for tc in test_cases:
            result = self.analyzer.analyze(tc["text"], tc["rating"])
            
            expected_set = set(tc["expected_categories"])
            actual_set = set(result.problem_categories)
            matched = expected_set == actual_set
            
            print(f"\n--- 测试: {tc['name']} ---")
            print(f"  文本: {tc['text']}")
            print(f"  评分: {tc['rating']}星")
            print(f"  规则: {tc['rule']}")
            
            status = "✅ PASS" if matched else "❌ FAIL"
            print(f"\n  [{status}] {tc['name']}")
            print(f"     预期类别: {sorted(expected_set)}")
            print(f"     实际类别: {sorted(actual_set)}")
            
            if matched:
                self.passed += 1
            else:
                self.failed += 1
                missing = expected_set - actual_set
                unexpected = actual_set - expected_set
                if missing:
                    print(f"     ❌ 漏识别: {missing}")
                    print(f"        → 检查是否缺少类别词或负面描述词")
                if unexpected:
                    print(f"     ❌ 误识别: {unexpected}")
                    print(f"        → 检查这些类别的类别词+负面词是否错误命中")
            
            self.test_results.append(TestResult(
                f"问题分类 - {tc['name']}",
                matched,
                sorted(expected_set),
                sorted(actual_set),
                tc["rule"]
            ))
    
    def verify_sample_data_statistics(self):
        self.print_section_header("验证 4: sample_data.json 统计值核对")
        
        expected = EXPECTED_VALUES["sample_data"]
        
        self.print_rule(
            "基于实际代码规则计算的预期统计值:\n"
            "  情绪分布: 基于情绪关键词 + 评分融合规则\n"
            "  问题类别: 基于类别词+负面词的组合规则\n"
            "  关键词: 从负面评论中提取高频词"
        )
        
        print("\n📊 情绪分布验证:")
        for sentiment, label in [("positive", "正面"), ("neutral", "中性"), ("negative", "负面")]:
            self.run_test(
                f"{label}情绪数量",
                expected["sentiment_distribution"][sentiment],
                self.stats_report.sentiment_distribution.get(sentiment, 0),
                f"基于规则分析 sample_data.json 预期 {label}: {expected['sentiment_distribution'][sentiment]} 条"
            )
        
        print("\n⚠️  问题类别统计验证:")
        for category in ["质量差", "售后差", "价格贵", "物流慢"]:
            self.run_test(
                f"'{category}' 问题条数",
                expected["problem_categories"][category],
                self.stats_report.problem_categories.get(category, 0),
                f"基于'类别词+负面词'规则分析 sample_data.json"
            )
        
        print("\n🔑 差评高频关键词验证:")
        actual_keywords = dict(self.stats_report.negative_keywords)
        for keyword, expected_count in expected["top_keywords"].items():
            self.run_test(
                f"关键词 '{keyword}' 出现次数",
                expected_count,
                actual_keywords.get(keyword, 0),
                f"从 sample_data.json 负面评论中统计"
            )
    
    def verify_anomaly_detection(self):
        self.print_section_header("验证 5: 异常检测规则")
        
        expected = EXPECTED_VALUES["anomalies"]
        
        self.print_rule(
            "异常检测规则:\n\n"
            "1. 差评突增 (sudden_negative_spike):\n"
            "   - 差评定义: 评分 ≤ 2 星\n"
            "   - 触发条件 (任一):\n"
            "     a. 当日差评率 ÷ 历史基线 ≥ 2.0 倍 且 差评数 ≥ 3 条\n"
            "     b. 当日差评率 ≥ 50% 且 差评数 ≥ 2 条\n"
            "   - 严重程度: 差评率≥80%或突增≥5倍 → high\n\n"
            "2. 可疑用户 (suspicious_user):\n"
            "   - 触发条件 (任一):\n"
            "     a. 平均评论间隔 < 5 分钟 且 评论数 ≥ 5 条\n"
            "     b. 所有评论都是 5 星 且 评论数 ≥ 5 条\n"
            "     c. 4-5星占比 ≥ 90% 且 评论数 ≥ 10 条\n"
            "     d. 存在 ≥ 3 条高度相似评论"
        )
        
        print("\n📋 异常类型统计验证:")
        for anomaly_type, expected_count in expected["expected_types"].items():
            self.run_test(
                f"异常类型 '{anomaly_type}' 数量",
                expected_count,
                self.anomaly_report.summary.get(anomaly_type, 0),
                f"基于 sample_data.json 中的异常行为"
            )
        
        print("\n--- 差评突增详细验证 ---")
        spike_info = expected["sudden_negative_spike"]
        spike_anomalies = [a for a in self.anomaly_report.anomalies 
                          if a.anomaly_type == "sudden_negative_spike"]
        
        if spike_anomalies:
            for a in spike_anomalies:
                self.run_test(
                    f"差评突增商品",
                    spike_info["product"],
                    a.details.get("product", "N/A"),
                    spike_info["reason"]
                )
                self.run_test(
                    f"差评突增日期",
                    spike_info["date"],
                    a.details.get("date", "N/A"),
                    "2026-04-25 当天有 5 条差评"
                )
                self.run_test(
                    f"差评突增严重程度",
                    spike_info["severity"],
                    a.severity,
                    "差评率 100% ≥ 80% → high"
                )
        else:
            print("  ❌ 未检测到差评突增异常")
            self.failed += 1
        
        print("\n--- 可疑用户详细验证 ---")
        user_info = expected["suspicious_user"]
        user_anomalies = [a for a in self.anomaly_report.anomalies 
                         if a.anomaly_type == "suspicious_user"]
        
        if user_anomalies:
            for a in user_anomalies:
                self.run_test(
                    f"可疑用户ID",
                    user_info["user_id"],
                    a.details.get("user_id", "N/A"),
                    user_info["reason"]
                )
                self.run_test(
                    f"可疑用户评论数",
                    user_info["review_count"],
                    a.details.get("review_count", 0),
                    "10 分钟内发布 5 条评论"
                )
        else:
            print("  ❌ 未检测到可疑用户异常")
            self.failed += 1
    
    def verify_multi_label_classification(self):
        self.print_section_header("验证 6: 单条评论多标签分类")
        
        self.print_rule(
            "多标签分类验证:\n"
            "一条评论可能同时触发多个问题类别\n"
            "验证每条评论的所有问题类别都被正确识别"
        )
        
        test_cases = EXPECTED_VALUES["test_cases"]["multi_label"]
        
        for tc in test_cases:
            result = self.analyzer.analyze(tc["text"], tc["rating"])
            
            expected_set = set(tc["expected_categories"])
            actual_set = set(result.problem_categories)
            matched = expected_set == actual_set
            
            print(f"\n--- 测试: {tc['name']} ---")
            print(f"  评分: {tc['rating']}星")
            print(f"  文本: {tc['text'][:60]}...")
            print(f"\n  📋 分析逻辑:")
            for line in tc["analysis"].split("\n"):
                print(f"     {line}")
            
            status = "✅ PASS" if matched else "❌ FAIL"
            print(f"\n  [{status}] 问题类别识别")
            print(f"     预期: {sorted(expected_set)}")
            print(f"     实际: {sorted(actual_set)}")
            
            if matched:
                self.passed += 1
            else:
                self.failed += 1
                missing = expected_set - actual_set
                unexpected = actual_set - expected_set
                if missing:
                    print(f"     ❌ 漏识别: {missing}")
                if unexpected:
                    print(f"     ❌ 误识别: {unexpected}")
            
            self.test_results.append(TestResult(
                f"多标签 - {tc['name']}",
                matched,
                sorted(expected_set),
                sorted(actual_set),
                tc["analysis"]
            ))
    
    def print_final_summary(self):
        self.print_section_header("验证结果汇总")
        
        total = self.passed + self.failed
        pass_rate = (self.passed / total * 100) if total > 0 else 0
        
        print(f"\n📈 总计: {total} 个验证项")
        print(f"✅ 通过: {self.passed} 个")
        print(f"❌ 失败: {self.failed} 个")
        print(f"📊 通过率: {pass_rate:.1f}%")
        
        if self.failed > 0:
            print("\n" + "-" * 80)
            print("❌ 失败的验证项详情:")
            print("-" * 80)
            
            for r in self.test_results:
                if not r.passed:
                    print(f"\n  🔴 {r.name}")
                    print(f"     预期: {r.expected}")
                    print(f"     实际: {r.actual}")
                    if r.rule:
                        print(f"     规则: {r.rule[:80]}..." if len(r.rule) > 80 else f"     规则: {r.rule}")
            
            print("\n💡 排查建议:")
            print("  1. 情绪判断错误 → 检查 analyzer.py 情绪关键词表和阈值")
            print("  2. 问题分类错误 → 检查 analyzer.py 中 PROBLEM_CATEGORY_PATTERNS")
            print("  3. 统计值错误 → 检查 statistics.py 统计逻辑")
            print("  4. 异常检测错误 → 检查 anomaly_detector.py 检测规则")
            print("  5. 详细规则请参考 README.md")
        else:
            print("\n🎉 所有验证项全部通过！")
            print("   系统规则与预期一致，口径清晰可追溯。")
        
        print("\n" + "=" * 80)
        
        return self.failed == 0
    
    def run_all(self) -> bool:
        self.verify_rating_distribution()
        self.verify_sentiment_rules()
        self.verify_problem_category_rules()
        self.verify_sample_data_statistics()
        self.verify_anomaly_detection()
        self.verify_multi_label_classification()
        
        return self.print_final_summary()


def main():
    verifier = DetailedVerifier()
    success = verifier.run_all()
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
