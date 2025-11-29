# Adaptive Boll Grid Controller 使用指南

## 概述

本文档说明如何使用完整版的 `adaptive_boll_grid_controller`，它集成了 Phase 分段系统和智能 TP/SL 计算。

## 版本对比

### 简化版 (adaptive_boll_grid.py)
- ❌ 基于布林带的静态网格
- ❌ 固定的 TP/SL 参数
- ❌ 简单的冷却机制（60秒）
- ❌ 容易出现"网格立即过期"问题

### 完整版 (adaptive_boll_grid_controller.py)
- ✅ 基于预测分布的 Phase 分段系统
- ✅ 智能 TP/SL（根据预测轨迹动态计算）
- ✅ 阶段管理和转换
- ✅ 转折风险考虑
- ✅ 无简单冷却机制（由 Phase 系统控制执行时机）

## 配置文件

### 策略配置
**文件**: `conf/scripts/smart_trade_deepseek_config.yml`

```yaml
controllers_config:
  - adaptive_boll_grid_controller_eth.yml   # 完整版控制器
  - fractal_prediction_eth.yml              # 预测控制器
```

### 控制器配置
**文件**: `conf/controllers/adaptive_boll_grid_controller_eth.yml`

关键参数说明：

#### Phase Segmentation（阶段切分）
```yaml
min_phase_len_ratio: 0.05        # 最小阶段长度占比（5%）
min_phase_len_absolute: 3        # 最小阶段长度（3个时间点）
curvature_thresh: 0.0            # 曲率阈值
```

#### Phase Analysis（阶段分析）
```yaml
conf_threshold_weak: 0.25        # 弱置信度阈值（低于此值不交易）
conf_threshold_strong: 0.6       # 强置信度阈值（高于此值可用单侧策略）
bias_strong_threshold: 0.4       # 单侧策略偏差阈值
base_grid_levels: 9              # 基础网格层数
```

#### 智能 TP/SL
```yaml
turn_prob_thresh: 0.3            # 拐点概率阈值
hard_stop_loss_pct: 0.15         # 硬止损比例（15%）
hard_stop_loss_tight_factor: 0.7 # 高转折风险时的收紧系数
```

**计算逻辑**：
- TP 目标：Phase 中点的预测价格
- SL 比例：
  - 低转折风险：15%
  - 高转折风险：15% × 0.7 = 10.5%

#### 阶段管理
```yaml
phase_end_threshold: 0.8         # 阶段结束阈值（80%进度时准备转换）
exposure_reduction_ratio: 0.3    # 减仓比例（30%）
```

## 工作流程

### 1. 预测生成
`FractalPredictionPublisher` 生成预测，包含：
- `mean_path`: 预测均值路径
- `upper_bound`: 上界
- `lower_bound`: 下界
- `confidence`: 置信度
- `turn_probability`: 转折概率

### 2. Phase 切分
`PhaseSegmenter` 将预测轨迹切分成多个阶段：
- 识别拐点
- 合并过短阶段
- 输出 Phase 列表

### 3. Phase 分析
`PhaseAnalyzer` 为每个 Phase 计算：
- 策略类型（单侧/对称）
- 网格层数（根据置信度和转折风险）
- **智能 TP/SL**（基于预测分布）

### 4. 网格映射
`GridMapper` 生成具体的网格价格和订单配置

### 5. 执行管理
`PhaseExecutionManager` 管理：
- 阶段执行
- 进度监控
- 阶段转换
- 减仓策略

## 优势

### 1. 解决"网格立即过期"问题
- TP/SL 根据预测分布动态计算
- 确保 TP/SL 范围 > 网格价格范围

### 2. 无冷却机制浪费
- 不依赖简单的 60 秒冷却
- 由 Phase 系统智能控制执行时机
- 减少无效的 `determine_executor_actions()` 调用

### 3. 智能风险管理
- 转折风险高时自动收紧止损
- 阶段接近尾部时准备转换
- 支持动态减仓

### 4. 基于预测的决策
- TP 目标基于预测的中点价格
- SL 考虑转折概率
- 网格层数根据置信度调整

## 启动策略

```bash
# 启动 Hummingbot
./start

# 在 Hummingbot 中
start --script conf/scripts/smart_trade_deepseek_config.yml
```

## 监控日志

关键日志输出：

```
# Phase 切分
✓ 切分完成: 3 个阶段

# Phase 分析
✓ Phase 0: 策略=directional, 方向=long, 层数=12, TP=3050.5, SL=10.5%

# 执行器创建
✓ 创建 Phase 0 执行器

# 阶段监控
⚠ 接近阶段尾部，准备转换

# 阶段转换
✓ 阶段转换完成: Phase 0 → Phase 1
```

## 故障排查

### 问题1：网格立即过期
**原因**：使用了简化版控制器
**解决**：确认使用 `adaptive_boll_grid_controller_eth.yml`

### 问题2：没有创建执行器
**原因**：置信度低于阈值
**解决**：检查 `conf_threshold_weak` 设置，或等待更高置信度的预测

### 问题3：频繁的阶段转换
**原因**：Phase 切分过细
**解决**：增大 `min_phase_len_absolute` 或 `min_phase_len_ratio`

## 参数调优建议

### 保守型
```yaml
conf_threshold_weak: 0.35        # 提高置信度要求
hard_stop_loss_pct: 0.12         # 收紧止损
base_grid_levels: 7              # 减少网格层数
```

### 激进型
```yaml
conf_threshold_weak: 0.20        # 降低置信度要求
hard_stop_loss_pct: 0.18         # 放宽止损
base_grid_levels: 12             # 增加网格层数
```

### 高波动市场
```yaml
turn_prob_thresh: 0.25           # 降低转折阈值（更敏感）
hard_stop_loss_tight_factor: 0.6 # 更激进的止损收紧
```

### 低波动市场
```yaml
turn_prob_thresh: 0.35           # 提高转折阈值（更宽容）
hard_stop_loss_tight_factor: 0.8 # 较温和的止损收紧
```

## 与简化版的迁移

如果您之前使用 `adaptive_boll_grid_eth.yml`：

1. **备份旧配置**
   ```bash
   cp conf/controllers/adaptive_boll_grid_eth.yml conf/controllers/adaptive_boll_grid_eth.yml.backup
   ```

2. **更新策略配置**
   ```yaml
   # conf/scripts/smart_trade_deepseek_config.yml
   controllers_config:
     - adaptive_boll_grid_controller_eth.yml  # 改为完整版
   ```

3. **重启策略**
   ```
   stop
   start --script conf/scripts/smart_trade_deepseek_config.yml
   ```

## 总结

完整版 `adaptive_boll_grid_controller` 提供了：
- ✅ 智能 TP/SL（基于预测分布）
- ✅ Phase 分段系统
- ✅ 转折风险管理
- ✅ 阶段转换和减仓
- ✅ 无冷却机制浪费

建议所有用户迁移到完整版以获得更好的性能和风险管理。
