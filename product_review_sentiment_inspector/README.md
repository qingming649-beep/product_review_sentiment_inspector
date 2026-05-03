# 商品评论情绪和问题分析工具

一个基于规则和关键词的商品评论分析工具，支持情绪判断、问题分类、统计分析和异常检测。架构设计支持后续无缝替换为 AI 分类器。

---

## 目录

- [输入数据格式](#输入数据格式)
- [快速开始](#快速开始)
- [核心规则说明](#核心规则说明)
  - [情绪判断规则](#情绪判断规则)
  - [问题分类规则](#问题分类规则)
  - [异常检测规则](#异常检测规则)
- [AI 分类器替换接口](#ai-分类器替换接口)
- [验证说明](#验证说明)

---

## 输入数据格式

### JSON 格式

```json
[
  {
    "商品名": "无线蓝牙耳机 Pro",
    "评分": 5,
    "评论内容": "这个耳机真的太棒了！音质非常好...",
    "评论时间": "2026-04-20 10:30:00",
    "用户ID": "user_001"
  }
]
```

### 字段说明

| 字段名 | 类型 | 必填 | 说明 |
|--------|------|------|------|
| 商品名 | string | 是 | 商品名称，用于按商品分组统计 |
| 评分 | int | 是 | 用户评分，取值 1-5 星 |
| 评论内容 | string | 是 | 用户评论正文 |
| 评论时间 | string | 是 | 评论发布时间，支持格式：<br>- `YYYY-MM-DD HH:MM:SS`<br>- `YYYY-MM-DD`<br>- `YYYY/MM/DD HH:MM:SS` |
| 用户ID | string | 是 | 用户唯一标识，用于异常检测 |

### CSV 格式

表头必须包含以下列（顺序不限）：
```
商品名,评分,评论内容,评论时间,用户ID
无线蓝牙耳机 Pro,5,这个耳机真的太棒了,2026-04-20 10:30:00,user_001
```

---

## 快速开始

### 环境要求

- Python 3.7+

### 安装依赖

无外部依赖，使用 Python 标准库即可运行。

### 运行命令

#### 1. 分析数据文件

```bash
# 分析 JSON 文件并显示报告
python main.py --input sample_data.json

# 分析 CSV 文件
python main.py --input reviews.csv

# 分析并保存结果到 JSON
python main.py --input sample_data.json --output result.json

# 只统计不检测异常
python main.py --input sample_data.json --no-anomaly
```

#### 2. 单条评论快速测试

```bash
# 测试负面评论
python main.py --text "质量太差，物流太慢，客服不理人" --rating 1

# 测试正面评论
python main.py --text "产品很好，物流快，推荐购买" --rating 5

# 指定商品和用户
python main.py --text "测试评论" --rating 3 --product "测试商品" --user "test_user"
```

#### 3. 运行验证测试

```bash
# 运行完整验证套件
python verify.py
```

---

## 核心规则说明

### 情绪判断规则

#### 1. 情绪分值计算

情绪分值范围：**-1.0 ～ +1.0

```
情绪分值 = (正面关键词数 - 负面关键词数) / (正面关键词数 + 负面关键词数)
```

- 无任何关键词时，情绪分值 = 0.0

#### 2. 评分权重融合

当提供评分存在时，最终情绪分值会与评分因子加权融合：

```
最终分值 = 情绪分值 × 0.7 + 评分因子 × 0.3
评分因子 = (评分 - 3) / 2
```

| 评分 | 评分因子 |
|------|----------|
| 5 星 | +1.0 |
| 4 星 | +0.5 |
| 3 星 | 0.0 |
| 2 星 | -0.5 |
| 1 星 | -1.0 |

#### 3. 情绪阈值判定

使用阈值：**±0.3**（可通过 `sentiment_threshold` 参数调整）

| 情绪分值 | 情绪结果 |
|----------|----------|
| > +0.3 | positive（正面） |
| < -0.3 | negative（负面） |
| 其他 | neutral（中性） |

#### 4. 正面关键词表

```
中文：好、不错、棒、喜欢、满意、推荐、好评、开心、高兴、
      质量好、物美价廉、性价比高、物流快、服务好、态度好、正品、好用

英文：nice、good、great、excellent、amazing、love、perfect、recommend
```

#### 5. 负面关键词表

```
中文：差、不好、烂、垃圾、失望、不满意、差评、后悔、生气、讨厌、
      质量差、不好用、没用、假货、次品、劣质、损坏、破、旧、脏

英文：bad、terrible、awful、horrible、disappointed、hate、poor、fake
```

---

### 问题分类规则

支持 4 类问题识别，每类问题有专属关键词表。

#### 判定逻辑

一条评论被归类为某问题，需要满足以下任一条件：

1. **强匹配**：该类别下命中 **2 个或以上** 关键词
2. **弱匹配+负面**：该类别下命中 **1 个** 关键词 + 评论中包含任意负面关键词

#### 1. 物流慢

关键词表：
```
物流、快递、配送、发货、慢、迟、晚、等、龟速、迟迟、拖延
```

示例：
- ✅ "物流太慢了，等了一周才收到" → 命中"物流"+"慢"+"等" → 归类：物流慢
- ✅ "快递慢，差评" → 命中"快递"+"慢"+负面词"差评" → 归类：物流慢

#### 2. 质量差

关键词表：
```
质量、做工、材质、差、劣质、次品、坏、破、旧、损坏、断裂、开胶、掉漆
```

示例：
- ✅ "质量太差，做工粗糙，用了一天就坏了" → 归类：质量差
- ✅ "这个产品是次品，非常不满意" → 归类：质量差

#### 3. 售后差

关键词表：
```
售后、客服、服务、态度、不理、不回复、推脱、不管、投诉、维权
```

示例：
- ✅ "客服不理人，售后太差，联系不上" → 归类：售后差
- ✅ "客服态度差，差评" → 归类：售后差

#### 4. 价格贵

关键词表：
```
价格、贵、不值、性价比、坑、骗、抢钱、太贵、不划算
```

示例：
- ✅ "价格太贵了，不值这个价" → 归类：价格贵
- ✅ "性价比太低，感觉被坑了" → 归类：价格贵

---

### 异常检测规则

#### 1. 相似好评刷单检测

##### 触发条件（同时满足）：

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `time_window_hours` | 24 小时 | 时间窗口 |
| `min_similar_reviews` | 3 条 | 最小相似评论数 |
| `similar_review_threshold` | 0.8 | 相似度阈值 |

##### 判定逻辑：

1. 在 **24 小时窗口**内，同一商品下的评论按时间排序
2. 使用 `difflib.SequenceMatcher` 计算文本相似度
3. 相似度 **≥ 0.8** 视为相似评论
4. 相似评论 **≥ 3 条** 触发异常

##### 严重程度：

| 相似评论数 | 严重程度 |
|------------|----------|
| 3-4 条 | low（低） |
| 5-9 条 | medium（中） |
| ≥ 10 条 | high（高） |

---

#### 2. 差评突增检测

##### 触发条件（满足任一）：

1. **相对突增：
   - 当日差评率 ÷ 历史基线差评率 **≥ 2.0 倍**
   - 且当日差评数 **≥ 3 条**

2. **绝对突增：**
   - 当日差评率 **≥ 50%**
   - 且当日差评数 **≥ 2 条**

##### 基线计算：
- 排除最后一天之前的所有日期的平均差评率

##### 差评定义：
- 评分 **≤ 2 星** 视为差评

##### 严重程度：

| 条件 | 严重程度 |
|------|----------|
| 突增倍数 ≥ 5.0 或 差评率 ≥ 80% | high（高） |
| 突增倍数 ≥ 3.0 或 差评率 ≥ 60% | medium（中） |
| 其他 | low（低） |

---

#### 3. 可疑用户行为检测

##### 触发条件（满足任一）：

1. **短时间高频评论：**
   - 平均评论间隔 **< 5 分钟**
   - 且评论数 **≥ 5 条**

2. **全 5 星好评：**
   - 所有评论都是 **5 星**
   - 且评论数 **≥ 5 条**

3. **高分倾向严重：**
   - 4-5 星评论占比 **≥ 90%**
   - 且评论数 **≥ 10 条**

4. **重复内容：**
   - 存在 **≥ 3 条** 高度相似评论

##### 严重程度：

| 评论数 | 严重程度 |
|--------|----------|
| 5-9 条 | low（低） |
| 10-19 条 | medium（中） |
| ≥ 20 条 | high（高） |

---

#### 4. 差评轰炸检测

##### 触发条件（同时满足）：

| 参数 | 默认值 |
|------|--------|
| 窗口大小 | 10 条评论 |
| 差评率阈值 | ≥ 70% |
| 独特用户比阈值 | ≤ 50% |

##### 判定逻辑：

滑动窗口检测 10 条评论，如果：
- 差评（评分 ≤ 2）占比 ≥ 70%
- 且独特用户数 / 总评论数 ≤ 50%

→ 判定为差评轰炸

##### 严重程度：
- 固定为 **high（高）**

---

## AI 分类器替换接口

### 架构设计

系统采用抽象基类 + 工厂模式设计，可无缝替换分析引擎。

```
┌─────────────────────────────────────────────────────────────┐
│                      BaseAnalyzer (ABC)                     │
│  ┌─────────────────────────────────────────────────────┐  │
│  │  analyze(text: (text: str, rating: int) -> AnalysisResult │  │
│  │  batch_analyze: (reviews: List) -> List[AnalysisResult]   │  │
│  └─────────────────────────────────────────────────────┘  │
│                    ▲                    ▲                      │
│     ┌──────────────┴──────────┐  ┌──┴────────────────┐       │
│     │   RuleBasedAnalyzer     │  │  AIBasedAnalyzer │       │
│     │    (当前规则实现)       │  │   (AI模型实现)    │       │
│     └─────────────────────────┘  └───────────────────┘       │
└─────────────────────────────────────────────────────────────┘
```

### 替换步骤

#### 1. 继承 BaseAnalyzer 抽象基类

```python
from analyzer import BaseAnalyzer, AnalysisResult
from typing import List, Dict, Any, Optional

class AIBasedAnalyzer(BaseAnalyzer):
    def __init__(self, model_path: str = None):
        self.model = self._load_model(model_path)
    
    def _load_model(self, model_path: str):
        # 加载 AI 模型
        pass
    
    def analyze(self, text: str, rating: Optional[int] = None) -> AnalysisResult:
        # 实现 AI 分析逻辑
        # 返回 AnalysisResult 对象
        pass
    
    def batch_analyze(self, reviews: List[Dict[str, Any]]) -> List[AnalysisResult]:
        # 批量分析（可优化性能）
        pass
```

#### 2. 实现核心方法

必须实现的方法：

| 方法 | 输入 | 输出 | 说明 |
|------|------|------|------|
| `analyze()` | text: 评论文本<br>rating: 评分(可选) | AnalysisResult | 单条评论分析 |
| `batch_analyze()` | reviews: 评论列表 | List[AnalysisResult] | 批量分析 |

#### 3. AnalysisResult 数据结构

```python
@dataclass
class AnalysisResult:
    sentiment: str              # "positive", "negative", "neutral"
    problem_categories: List[str]  # ["质量差", "物流慢", "售后差", "价格贵"
    key_phrases: List[str]       # 关键词列表
    confidence: float                 # 置信度 0.0-1.0
```

#### 4. 注册到工厂

修改 `analyzer.py` 中的 `AnalyzerFactory`：

```python
class AnalyzerFactory:
    @staticmethod
    def create_analyzer(analyzer_type: str = "rule_based", **kwargs) -> BaseAnalyzer:
        if analyzer_type == "rule_based":
            return RuleBasedAnalyzer(**kwargs)
        elif analyzer_type == "ai_based":       # 新增
            return AIBasedAnalyzer(**kwargs)       # 新增
        else:
            raise ValueError(f"Unknown analyzer type: {analyzer_type}")
```

#### 5. 使用新的分析器

```python
from analyzer import AnalyzerFactory

# 使用 AI 分析器
ai_analyzer = AnalyzerFactory.create_analyzer("ai_based", model_path="my_model.pt")

# 后续所有统计分析、异常检测模块自动适配
from statistics import StatisticsAnalyzer
stats = StatisticsAnalyzer(ai_analyzer)
```

---

## 验证说明

### 验证套件

提供两个验证脚本：

| 脚本 | 说明 |
|------|------|
| `verify_detailed.py` | **推荐使用**：详细验证，逐项打印规则、预期值、实际值 |
| `verify.py` | 基础验证（旧版本） |

运行详细验证：
```bash
python verify_detailed.py
```

### 验证项清单

`verify_detailed.py` 包含以下验证模块：

#### 1. 评分分布统计
- 总评论数验证
- 1-5 星评分数验证
- 平均评分验证

**数据来源**：直接统计 `sample_data.json`

#### 2. 情绪判断规则
- 典型正面/负面/中性评论测试
- 正负词抵消测试
- 高分带负面描述测试
- 低分带负面描述测试

**失败时输出**：
- 正面关键词数
- 负面关键词数
- 情绪分值计算
- 评分因子
- 最终分值
- 阈值对比

#### 3. 问题分类规则（核心改进）
- 物流慢识别测试
- 质量差识别测试（含"劣质产品"特殊情况）
- 售后差识别测试
- 价格贵识别测试
- 多问题同时识别测试
- 正面描述不触发问题测试

**关键验证点**：
- ✅ "物流太慢" → 只触发物流慢，不触发质量差
- ✅ "售后差" → 只触发售后差，不触发质量差
- ✅ "劣质产品" → 触发质量差（"劣质"既是类别词也是负面词）

#### 4. sample_data.json 统计值核对
- 情绪分布验证（positive: 15, neutral: 4, negative: 8）
- 问题类别统计验证（质量差: 6, 售后差: 6, 价格贵: 5, 物流慢: 2）
- 差评高频关键词验证（差: 12, 客服: 12, 质量: 8, 售后: 8, 不值: 6）

#### 5. 异常检测规则
- 差评突增验证（商品: 智能手表 S1, 日期: 2026-04-25, 严重程度: high）
- 可疑用户验证（用户ID: suspicious_user_999, 评论数: 5）

#### 6. 单条评论多标签分类
- user_010 多问题评论验证（质量差、售后差、价格贵）
- user_021 多问题评论验证（物流慢、质量差、售后差）
- user_014 劣质产品验证（质量差、售后差）

### 预期值来源

验证脚本中的 `EXPECTED_VALUES` 字典定义了所有验证项的预期结果：

```python
EXPECTED_VALUES = {
    "sample_data": {
        "total_reviews": 27,
        "rating_distribution": {1: 4, 2: 4, 3: 4, 4: 3, 5: 12},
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
        ...
    },
    "test_cases": {...},
    "anomalies": {...}
}
```

### 验证输出示例

验证通过时：
```
📈 总计: 42 个验证项
✅ 通过: 42 个
❌ 失败: 0 个
📊 通过率: 100.0%

🎉 所有验证项全部通过！
   系统规则与预期一致，口径清晰可追溯。
```

验证失败时：
```
❌ 失败的验证项详情:
----------------------------------------

  🔴 情绪判断 - 高分带负面描述
     预期: neutral
     实际: positive
     规则: 正面词: 不错(1个), 负面词: 太贵(1个)...

  💡 详细分析:
     正面关键词数: 1
     负面关键词数: 1
     情绪分值: 0.0000
     评分因子: 0.5000
     最终分值: 0.1500
     阈值: ±0.3
```

### 规则与代码对应关系

| 规则文档位置 | 代码位置 |
|--------------|----------|
| 情绪判断规则 | `analyzer.py` 中 `RuleBasedAnalyzer.POSITIVE_KEYWORDS`、`NEGATIVE_KEYWORDS` |
| 问题分类规则 | `analyzer.py` 中 `RuleBasedAnalyzer.PROBLEM_CATEGORY_PATTERNS` |
| 异常检测规则 | `anomaly_detector.py` 中 `AnomalyDetector` 类 |
| 统计分析逻辑 | `statistics.py` 中 `StatisticsAnalyzer` 类 |

---

## 配置参数

### RuleBasedAnalyzer 参数

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `sentiment_threshold` | 0.3 | 情绪判断阈值 |

### AnomalyDetector 参数

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `similar_review_threshold` | 0.8 | 相似评论阈值 |
| `time_window_hours` | 24 | 时间窗口(小时) |
| `min_similar_reviews` | 3 | 最小相似评论数 |
| `negative_spike_threshold` | 2.0 | 差评突增倍数 |

---

## 输出说明

### 统计报告包含：

- 总评论数、平均评分
- 评分分布（1-5 星数量及占比）
- 情绪分布（正面/中性/负面数量）
- 差评高频关键词 Top 20
- 问题类别统计
- 各商品独立统计
- 时间序列统计（按天聚合）

### 异常报告包含：

- 异常总数
- 按类型统计
- 每条异常详情：
  - 类型、严重程度
  - 描述信息
  - 详细数据（涉及评论数、商品、用户等）

---

## 版本历史

| 版本 | 日期 | 说明 |
|------|------|------|
| 1.0 | 2026-05-02 | 初始版本，基于规则和关键词实现 |
