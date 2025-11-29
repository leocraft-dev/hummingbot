# Adaptive Boll Grid Controller - 文件路径清单

## 📁 核心文件结构

### 配置文件
```
conf/controllers/adaptive_boll_grid_controller_eth.yml
```
- **功能**: 主配置文件，包含所有参数设置
- **说明**: 已优化，包含详细中文注释和工作流程说明

### 主控制器
```
controllers/custom/adaptive_boll_grid_controller.py
```
- **功能**: 主控制器类，整合所有算法模块
- **类名**: `AdaptiveBollGridController`
- **配置类**: `AdaptiveBollGridConfig`
- **职责**: 
  - 初始化算法模块
  - 连接预测控制器
  - 管理执行器生命周期
  - 处理预测更新

### 核心算法模块
```
controllers/custom/adaptive_boll_grid_strike.py
```
- **功能**: 核心算法协调器
- **类名**: `AdaptiveBollGridStrike`
- **职责**:
  - 协调所有子模块
  - 处理预测更新
  - 管理Phase流程
  - 提供状态查询接口

### 子模块

#### 1. 阶段切分器
```
controllers/custom/phase_segmenter.py
```
- **类名**: `PhaseSegmenter`
- **功能**: 将预测轨迹切分为多个交易阶段
- **核心算法**:
  - 曲率计算（二阶差分）
  - 拐点检测（曲率符号变化）
  - TopK轨迹极值加权
  - 短阶段合并

#### 2. 阶段分析器
```
controllers/custom/phase_analyzer.py
```
- **类名**: `PhaseAnalyzer`
- **功能**: 为每个Phase计算最优网格参数
- **核心计算**:
  - 置信度评估
  - 方向偏差计算（bias）
  - 策略选择（单侧/对称）
  - 自适应层数
  - 自适应步长
  - 智能TP/SL

#### 3. 网格映射器
```
controllers/custom/grid_mapper.py
```
- **类名**: `GridMapper`
- **功能**: 生成具体的网格配置
- **核心功能**:
  - 价格层级生成（对称/偏斜）
  - 订单大小计算（偏差加权）
  - 滑点缓冲
  - 风险限制

#### 4. 执行管理器
```
controllers/custom/phase_execution_manager.py
```
- **类名**: `PhaseExecutionManager`
- **功能**: 管理Phase执行和转换
- **核心功能**:
  - 实时监控
  - 风险检查（硬止损、拐点临近）
  - 阶段转换
  - 持仓滚动（盈利保留、亏损平仓）

### 文档

#### 使用文档
```
docs/ADAPTIVE_BOLL_GRID_CONTROLLER_USAGE.md
```
- **内容**: 使用指南、配置说明、示例

#### 技术规范
```
docs/ADAPTIVE_BOLL_GRID_TECHNICAL_SPEC.md
```
- **内容**: 技术细节、算法原理、数学公式

#### 文件清单（本文件）
```
docs/ADAPTIVE_BOLL_GRID_FILES.md
```
- **内容**: 所有相关文件的路径和说明

### 预测相关

#### 预测发布器
```
controllers/custom/fractal_prediction_publisher.py
```
- **功能**: 生成价格轨迹预测
- **输出**: 上轨、中轨、下轨 + 置信度序列

#### 预测配置
```
conf/controllers/fractal_prediction_eth.yml
```
- **功能**: 预测发布器的配置文件

#### 分形学习配置
```
tools/fractal_learning/config.yml
```
- **功能**: 分形学习算法配置

#### 分形模式库
```
tools/fractal_learning/data/fractal_library/
```
- **功能**: 存储历史分形模式

---

## 🔄 数据流向

```
FractalPredictionPublisher
    ↓ (预测轨迹)
AdaptiveBollGridController.update_processed_data()
    ↓
AdaptiveBollGridStrike.on_prediction_update()
    ↓
PhaseSegmenter.segment_prediction_into_phases()
    ↓ (Phase列表)
PhaseAnalyzer.analyze_phase() (for each Phase)
    ↓ (Phase参数)
GridMapper.map_phase_to_grid_config()
    ↓ (网格配置)
PhaseExecutionManager.initialize_phases()
    ↓
AdaptiveBollGridController.determine_executor_actions()
    ↓ (创建GridExecutor)
PhaseExecutionManager.monitor_phase()
    ↓ (监控 & 转换)
PhaseExecutionManager.transition_to_next_phase()
```

---

## 📊 配置参数分类

### Phase切分参数
- `min_phase_len_ratio`: 最小阶段长度占比
- `min_phase_len_absolute`: 最小阶段绝对长度
- `curvature_thresh`: 曲率阈值
- `kappa_smooth_window`: 曲率平滑窗口
- `turn_prob_ewma_alpha`: 转折概率EWMA系数

### Phase分析参数
- `conf_threshold_weak`: 弱置信度阈值
- `conf_threshold_strong`: 强置信度阈值
- `bias_strong_threshold`: 单侧策略偏差阈值
- `beta`: 斜率敏感度
- `base_grid_levels`: 基础网格层数
- `base_unit_size`: 基础订单大小
- `step_scale_base`: 步距基准倍数

### 风险控制参数
- `turn_prob_thresh`: 拐点概率阈值
- `turn_prob_imminent`: 拐点临近阈值
- `hard_stop_loss_pct`: 硬止损比例
- `hard_stop_loss_tight_factor`: 收紧系数
- `slippage_buffer_pct`: 滑点缓冲
- `max_open_orders`: 最大挂单数

### 执行管理参数
- `phase_end_threshold`: 阶段结束阈值
- `exposure_reduction_ratio`: 减仓比例

### 仓位管理参数
- `use_dynamic_position_size`: 启用动态仓位
- `position_size_pct`: 仓位百分比
- `total_amount_quote`: 固定金额

---

## 🎯 快速导航

### 修改配置
→ `conf/controllers/adaptive_boll_grid_controller_eth.yml`

### 调试主逻辑
→ `controllers/custom/adaptive_boll_grid_controller.py`

### 调整Phase切分
→ `controllers/custom/phase_segmenter.py`

### 优化网格参数
→ `controllers/custom/phase_analyzer.py`

### 修改价格层级
→ `controllers/custom/grid_mapper.py`

### 调整监控逻辑
→ `controllers/custom/phase_execution_manager.py`

---

## 📝 版本信息

- **版本**: v2.0.0
- **最后更新**: 2025-11-24
- **维护者**: Hummingbot Team
