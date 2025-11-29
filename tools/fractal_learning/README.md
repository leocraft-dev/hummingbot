# Fractal Learning - 分形模式学习系统

## 📋 项目概述

Fractal Learning 是一个基于分形理论的加密货币市场模式学习系统。该系统从多时间尺度的K线数据中提取分形单元，构建跨尺度嵌套关系，并验证市场的自相似性特征。

### 核心理念

- **分形理论**: 市场在不同时间尺度上展现相似的模式结构
- **多尺度分析**: 同时分析1分钟、5分钟、30分钟等多个时间尺度
- **自相似性验证**: 通过多种相似度指标验证跨尺度模式的一致性
- **质量评分**: 基于分形属性、技术指标和形态特征的综合评分系统

## ✨ 功能特性

### 1. 数据拉取 (DataFetcher)
- 从Hummingbot的Candles Feed系统拉取历史K线数据
- 支持多时间尺度并行拉取
- 支持增量更新和代理配置
- 自动重试机制和错误处理

### 2. 单元提取 (UnitExtractor)
- 使用滑动窗口技术提取分形单元
- 多维度质量评分系统：
  - **分形属性** (30%权重): Hurst指数
  - **技术有效性** (40%权重): RSI指标
  - **形态清晰度** (30%权重): 波动率和转折点
- 自动标注后续结果（涨跌方向、收益率等）
- 详细的评分统计和分析

### 3. 嵌套索引构建 (NestedIndexBuilder)
- 构建父子时间尺度间的嵌套关系
- 基于时间窗口的包含关系判断
- 计算子单元在父单元中的相对位置
- 支持边界缓冲配置

### 4. 自相似性验证 (Validator)
- 多种相似度指标：
  - 余弦相似度
  - 皮尔逊相关系数
  - 欧氏距离
  - DTW动态时间规整距离
  - 增强形态相似度（考虑转折点位置、幅度和方向）
- 综合相似度评分
- 按位置分组验证（早期/中期/后期）
- 生成详细的验证报告

### 5. 数据管理 (LibraryManager)
- 统一的数据访问接口
- 支持多种数据格式（Parquet、JSON）
- 元数据管理和数据摘要
- 验证报告管理

## 🏗️ 系统架构

```
fractal_learning/
├── fractal_pipeline.py          # 主入口 - 5步流水线 (454行)
├── config.yml                   # 统一配置文件
├── modules/                     # 核心功能模块
│   ├── __init__.py             # 模块导出 (19行)
│   ├── data_fetcher.py         # 数据拉取 (283行)
│   ├── unit_extractor.py       # 单元提取 (567行)
│   ├── nested_builder.py       # 嵌套索引构建 (315行)
│   ├── validator.py            # 自相似性验证 (568行)
│   └── library_manager.py      # 数据管理 (262行)
├── utils/                       # 工具模块
│   ├── __init__.py             # 模块导出 (9行)
│   ├── config_loader.py        # 配置加载 (119行)
│   ├── logger.py               # 日志系统 (72行)
│   └── data_io.py              # 数据IO (266行)
├── data/                        # 数据存储
│   ├── raw/                    # 原始K线数据
│   ├── units/                  # 提取的单元
│   ├── nested/                 # 嵌套索引
│   └── reports/                # 验证报告
└── logs/                        # 日志文件
```

### 代码统计

- **总代码行数**: ~2,934行
- **核心模块**: 2,014行
- **工具模块**: 466行
- **主控脚本**: 454行

### 数据流程

```
1. 数据拉取 → 原始K线数据 (raw/)
2. 单元提取 → 分形单元 (units/)
3. 索引构建 → 嵌套关系 (nested/)
4. 相似性验证 → 验证报告 (reports/)
5. 生成摘要 → 统计信息
```

## 🚀 快速开始

### 前置要求

- Python 3.8+
- Hummingbot环境
- 必要的Python包：pandas, numpy, scipy, tqdm, pyyaml

**基础依赖**:
```bash
pip install pandas numpy scipy tqdm pyyaml pandas-ta
```

**Adaptive模式额外依赖**（可选）:
```bash
# Pan-Matrix Profile支持（推荐）
pip install stumpy

# Change Point Detection支持（可选）
pip install ruptures
```

> **注意**: 如果不安装`stumpy`，adaptive模式将自动回退到fixed模式。

### 基本使用

1. **配置系统**

编辑 `config.yml` 文件，设置交易对和时间尺度：

```yaml
data_source:
  exchange: "binance_perpetual"
  trading_pair: "ETH-USDT"
  timeframes: ["1m", "5m", "30m"]
  days: 30
```

2. **运行完整流程**

```bash
cd tools/fractal_learning
python fractal_pipeline.py --config config.yml
```

3. **增量更新**

```bash
python fractal_pipeline.py --config config.yml --incremental
```

4. **单步执行**

```bash
# 只拉取数据
python fractal_pipeline.py --config config.yml --step fetch

# 只提取单元
python fractal_pipeline.py --config config.yml --step extract

# 只构建索引
python fractal_pipeline.py --config config.yml --step build

# 只验证
python fractal_pipeline.py --config config.yml --step validate

# 只生成摘要
python fractal_pipeline.py --config config.yml --step summary
```

5. **清空数据库**

```bash
# 清空所有数据（需要确认）
python fractal_pipeline.py --config config.yml --clear-library

# 清空后重新运行完整流程
python fractal_pipeline.py --config config.yml --clear-library
# 然后按提示确认，之后会自动运行完整流程
```

## ⚙️ 配置参数详解

### 系统配置 (system)

```yaml
system:
  data_dir: "data"              # 数据根目录
  log_dir: "logs"               # 日志目录
  log_level: "INFO"             # 日志级别: DEBUG/INFO/WARNING/ERROR
  max_workers: 8                # 最大并行工作进程
```

### 数据源配置 (data_source)

```yaml
data_source:
  exchange: "binance_perpetual"  # 交易所
  trading_pair: "ETH-USDT"       # 交易对
  timeframes: ["1m", "5m", "30m"] # 时间尺度列表
  
  fetch_mode: "days"             # 拉取模式: days/candles
  days: 30                       # 按天数拉取
  
  incremental: true              # 增量拉取
  cache_enabled: true            # 启用缓存
  use_proxy: true                # 使用代理（从环境变量读取）
```

### 单元提取配置 (extraction)

```yaml
extraction:
  # 窗口模式选择
  window_mode: "fixed"           # adaptive/fixed
  
  # 固定窗口模式配置
  fixed:
    window_size: 20              # 窗口大小（K线数量）
    step_size: 10                # 步长
  
  # 自适应窗口模式配置
  adaptive:
    enabled: true
    min_window: 30               # 最小窗口大小
    max_window: 120              # 最大窗口大小
    step: 5                      # 窗口大小搜索步长
    method: "pan_matrix_profile" # 方法: pan_matrix_profile/changepoint/multiscale
    significance_threshold: 0.7  # 显著性阈值
    normalize: true              # 是否归一化
  
  # 质量过滤
  min_quality_score: 0.6         # 最小质量分数阈值
  
  # 特征提取
  normalize_method: "minmax"     # 归一化方法: minmax/zscore
  remove_outliers: true          # 移除异常值
  
  # 结果标注
  label_outcomes: true           # 是否标注后续结果
  outcome_horizon: 30            # 结果观察窗口（K线数量）
```

#### 窗口模式说明

**Fixed模式（固定窗口）**:
- 使用固定大小的滑动窗口
- 简单高效，适合快速测试
- 窗口大小和步长需要手动调整

**Adaptive模式（自适应窗口）**:
- 使用Pan-Matrix Profile自动发现最优窗口大小
- 根据数据特征动态调整窗口
- 需要额外依赖：`stumpy`库
- 三种方法可选：
  - `pan_matrix_profile`: 多窗口大小分析（推荐）
  - `changepoint`: 基于变化点检测（需要`ruptures`库）
  - `multiscale`: 多尺度层级分析

### 嵌套索引配置 (nested_index)

```yaml
nested_index:
  pairs:                         # 要构建的尺度对
    - parent: "5m"
      child: "1m"
    - parent: "30m"
      child: "5m"
  
  boundary_buffer: 0.1           # 边界缓冲比例（10%）
  min_overlap: 0.8               # 最小重叠率
```

### 验证配置 (validation)

```yaml
validation:
  # 基础参数
  min_child_count: 2            # 最小子单元数（用于位置组验证）
  similarity_threshold: 0.8     # 相似度阈值（用于识别高相似度子单元）
  
  # 相似度计算指标
  metrics:
    - "cosine_similarity"        # 余弦相似度
    - "correlation"              # 皮尔逊相关系数
    - "shape_similarity"         # 形态相似度
    - "dtw_distance"             # DTW距离
  
  # 相似度权重配置（方案B：渐进式调整）
  # 理论依据：
  # 1. DTW权重提升：跨尺度形态伸缩匹配是分形自相似性验证的核心
  # 2. Shape权重提升：拓扑结构预测是分形模式识别的本质
  # 3. Cosine/Correlation降权：线性假设在非线性分形系统中权重应降低
  # 4. Euclidean降权：逐点偏差在归一化后是次要指标
  similarity_weights:
    dtw: 0.30                   # DTW距离权重（目标40%，当前30%渐进调整）
    shape: 0.22                 # 形态相似度权重（目标25%，当前22%渐进调整）
    cosine: 0.20                # 余弦相似度权重（目标15%，当前20%渐进调整）
    correlation: 0.20           # 相关系数权重（目标15%，当前20%渐进调整）
    euclidean: 0.08             # 欧氏距离权重（目标5%，当前8%渐进调整）
  
  # DTW配置
  dtw_config:
    method: "soft_dtw"          # 方法: soft_dtw/standard_dtw
    gamma: 0.1                  # Soft-DTW平滑参数（越小越接近标准DTW）
    window_size: null           # 窗口约束（null表示使用序列长度的20%）
  
  # 位置分组
  position_groups:
    early: [0.0, 0.25]
    mid: [0.25, 0.75]
    late: [0.75, 1.0]
  
  # 评估标准（改进后，考虑形态相似度）
  assessment:
    strong_threshold:
      composite: 0.75           # 综合得分阈值
      shape: 0.90
    medium_threshold:
      composite: 0.65
      shape: 0.80
```

#### 相似度权重配置说明

**权重调整的分形理论依据**：

1. **DTW权重提升至30%（目标40%）**
   - **理论基础**：跨尺度形态伸缩匹配是分形自相似性验证的核心问题
   - **分形意义**：父单元和子单元在绝对时间轴上长度不同，但在相对时间轴上应展现相同的形态演化
   - **DTW优势**：允许时间轴的非线性弹性变换，可以识别时序压缩/拉伸后的形态一致性
   - **Soft-DTW增强**：可微分版本，对噪声更鲁棒，计算更稳定

2. **Shape权重提升至22%（目标25%）**
   - **理论基础**：拓扑结构预测是分形模式识别的本质
   - **分形意义**：关注拓扑不变量（转折点相对位置、峰谷交替模式、波动幅度比例）
   - **与DTW互补**：DTW关注连续形态的时序匹配，Shape关注离散特征点的结构匹配
   - **综合效果**：两者结合（52%权重）聚焦于形态，这是分形预测的基础

3. **Cosine/Correlation降权至20%（目标15%）**
   - **理论基础**：线性假设在非线性分形系统中权重应降低
   - **分形意义**：市场的分形特性往往是非线性的，方向性可能被形态结构包含
   - **权衡考虑**：保留一定权重以捕捉趋势一致性，但不应主导评分

4. **Euclidean降权至8%（目标5%）**
   - **理论基础**：逐点偏差在归一化后是次要指标
   - **分形意义**：不同尺度的波动幅度天然存在差异（尺度依赖效应）
   - **辅助作用**：5-8%的权重作为异常检测的辅助

**渐进式调整策略**：
- 当前采用方案B（渐进式调整），先小幅调整观察效果
- 根据实际数据表现，可逐步调整到目标权重
- 在`config.yml`中修改`similarity_weights`即可调整权重

**Soft-DTW vs 标准DTW**：
- **Soft-DTW**：使用平滑最小值操作，可微分，适合梯度优化和机器学习
- **标准DTW**：经典算法，计算简单，适合基础分析
- **自动回退**：如果未安装`tslearn`库，系统自动回退到标准DTW
- **安装Soft-DTW**：`pip install tslearn`

### 数据格式配置 (data_format)

```yaml
data_format:
  raw_data: "parquet"            # K线数据格式
  units: "parquet"               # 单元数据格式
  nested: "json"                 # 嵌套索引格式
  reports: "json"                # 报告格式
  compression: "snappy"          # 压缩算法
```

## 📊 输出结果

### 1. 原始K线数据 (data/raw/)

- 格式: Parquet
- 文件命名: `{timeframe}_{trading_pair}.pkl`
- 内容: timestamp, open, high, low, close, volume

### 2. 分形单元 (data/units/)

- 格式: Parquet
- 文件命名: `{timeframe}_units.pkl`
- 字段:
  - `unit_id`: 单元唯一标识
  - `timeframe`: 时间尺度
  - `timestamp`: 时间戳
  - `quality_score`: 质量分数
  - `price_vector`: 归一化价格向量
  - `raw_prices`: 原始价格
  - `feature_*`: 各种特征值
  - `outcome_*`: 后续结果标注

### 3. 嵌套索引 (data/nested/)

- 格式: JSON
- 文件命名: `{parent}_{child}_index.json`
- 结构:
```json
{
  "parent_scale": "5m",
  "child_scale": "1m",
  "buffer_ratio": 0.1,
  "statistics": {
    "total_parent_units": 100,
    "total_nested_pairs": 450,
    "avg_children_per_parent": 4.5
  },
  "relationships": {
    "parent_unit_id": [
      {
        "child_unit_id": "...",
        "relative_position": 0.25,
        "parent_time": {...},
        "child_time": {...}
      }
    ]
  }
}
```

### 4. 验证报告 (data/reports/)

- 格式: JSON
- 文件命名: `validation_report_{timestamp}.json`
- 内容:
  - 各种相似度指标的统计
  - 自相似性评估结果
  - 最佳匹配列表
  - 位置分组统计

## 🔬 技术细节

### 质量评分系统

分形单元的质量分数由三个维度组成：

1. **分形属性 (30%权重)**
   - Hurst指数: 衡量时间序列的长期记忆性
   - 评分: 偏离0.5越远得分越高

2. **技术有效性 (40%权重)**
   - RSI指标: 相对强弱指标
   - 评分: 超买(>70)或超卖(<30)区域得分更高

3. **形态清晰度 (30%权重)**
   - 波动率: 价格波动幅度
   - 转折点数量: 峰值和谷值的数量
   - 评分: 适中的波动率和转折点数量得分更高

**综合得分公式**:
```
quality_score = 0.3 × fractal_score + 0.4 × tech_score + 0.3 × shape_score
```

### 相似度计算

系统使用多种指标计算父子单元的相似度：

1. **余弦相似度**: 衡量向量方向的相似性（方向性自相似）
2. **皮尔逊相关系数**: 衡量线性相关性（线性自相似）
3. **DTW距离**: 动态时间规整，允许时间轴的弹性匹配（时序形态自相似）
   - 支持**Soft-DTW**：可微分版本，对噪声更鲁棒
   - 自动回退到标准DTW（如果未安装tslearn）
4. **形态相似度**: 考虑转折点位置、类型、幅度和整体趋势（拓扑自相似）
5. **欧氏距离**: 衡量点对点的距离（幅度自相似）

**综合相似度公式（方案B：渐进式调整）**:
```
composite_score = 0.20 × cosine +           # 余弦相似度（目标15%）
                  0.20 × correlation +       # 相关系数（目标15%）
                  0.30 × (1-dtw) +          # DTW距离（目标40%）
                  0.22 × shape +            # 形态相似度（目标25%）
                  0.08 × (1-euclidean)      # 欧氏距离（目标5%）
```

**权重可配置**：在`config.yml`的`validation.similarity_weights`中调整各因子权重。

**分形理论意义**：
- **DTW + Shape (52%)**：聚焦形态结构，这是分形自相似性的核心
- **Cosine + Correlation (40%)**：捕捉趋势方向，但权重降低以适应非线性特性
- **Euclidean (8%)**：辅助检测异常，容忍尺度依赖的幅度差异

### 嵌套关系判断

父单元包含子单元的条件：

1. 子单元的时间范围在父单元的时间范围内
2. 考虑边界缓冲（默认10%）
3. 计算子单元在父单元中的相对位置（0-1）

## 📈 使用示例

### 示例1: 完整流程分析

```bash
# 1. 配置系统
vim config.yml  # 设置交易对和参数

# 2. 运行完整流程
python fractal_pipeline.py --config config.yml

# 3. 查看结果
ls -lh data/raw/      # 原始数据
ls -lh data/units/    # 提取的单元
ls -lh data/nested/   # 嵌套索引
ls -lh data/reports/  # 验证报告
```

### 示例2: 增量更新

```bash
# 首次运行
python fractal_pipeline.py --config config.yml

# 后续增量更新（只拉取新数据）
python fractal_pipeline.py --config config.yml --incremental
```

### 示例3: 调试特定步骤

```bash
# 只提取单元，查看评分统计
python fractal_pipeline.py --config config.yml --step extract

# 只验证，查看相似度分析
python fractal_pipeline.py --config config.yml --step validate
```

## 🔧 常见问题

### Q1: 为什么没有提取到单元？

**可能原因**:
- 质量分数阈值设置过高
- 窗口大小不合适
- 数据量不足

**解决方案**:
- 降低 `min_quality_score` (如从0.6降到0.5)
- 调整 `window_size` 和 `step_size`
- 增加拉取的数据天数

### Q2: 为什么没有找到嵌套关系？

**可能原因**:
- 边界缓冲比例过大
- 时间窗口不对齐（滑动窗口步长导致）
- 子窗口时长接近或超过父窗口时长

**解决方案**:
- 减小 `boundary_buffer` (如从0.1降到0.05)
- 调整窗口大小和步长的比例
- 确保父子时间尺度有足够的倍数关系

### Q3: 如何提高验证的相似度？

**建议**:
- 提高单元提取的质量阈值
- 增加数据量以获得更多样本
- 调整嵌套索引的边界缓冲
- 检查市场是否处于趋势明显的时期

### Q4: 如何使用代理？

设置环境变量：
```bash
export https_proxy=http://your-proxy:port
export http_proxy=http://your-proxy:port
```

然后在 `config.yml` 中启用：
```yaml
data_source:
  use_proxy: true
```

### Q5: 日志在哪里？

日志文件位于 `logs/` 目录：
- `fractal_pipeline_YYYYMMDD.log`: 主流程日志
- `unit_extractor_YYYYMMDD.log`: 单元提取日志
- `validator_YYYYMMDD.log`: 验证日志

## 📝 开发说明

### 添加新的时间尺度

在 `config.yml` 中添加：
```yaml
data_source:
  timeframes: ["1m", "5m", "15m", "30m", "1h"]  # 添加15m和1h

nested_index:
  pairs:
    - parent: "15m"
      child: "5m"
    - parent: "1h"
      child: "15m"
```

### 自定义质量评分

修改 `modules/unit_extractor.py` 中的评分权重：
```python
# 当前权重: 30% + 40% + 30%
weighted_score = fractal_score * 0.3 + tech_score * 0.4 + shape_score * 0.3

# 自定义权重示例: 40% + 30% + 30%
weighted_score = fractal_score * 0.4 + tech_score * 0.3 + shape_score * 0.3
```

### 添加新的相似度指标

在 `modules/validator.py` 的 `_calculate_similarity` 方法中添加新指标，并更新综合得分公式。

## 📚 相关资源

- [Hummingbot文档](https://docs.hummingbot.org/)
- [分形理论介绍](https://en.wikipedia.org/wiki/Fractal)
- [Hurst指数](https://en.wikipedia.org/wiki/Hurst_exponent)
- [动态时间规整(DTW)](https://en.wikipedia.org/wiki/Dynamic_time_warping)

## 📄 许可证

本项目遵循 Hummingbot 项目的许可证。

## 🤝 贡献

欢迎提交问题和改进建议！

---

**最后更新**: 2025-01-13
**版本**: 1.0.0
