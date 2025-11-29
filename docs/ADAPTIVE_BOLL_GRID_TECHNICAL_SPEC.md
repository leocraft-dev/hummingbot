# 自适应分形布林带网格交易系统 - 技术规范文档

**版本:** v1.0  
**日期:** 2025-11-19  
**状态:** 设计完成，待实施

---

## 1. 系统概览

### 1.1 目标
将固定参数网格交易升级为**预测驱动的自适应多阶段网格系统**，通过Phase Segmentation实现：
- 动态阶段切分（基于拐点检测）
- 每阶段独立网格配置
- 自适应层数、步长、订单大小
- 智能阶段转换与持仓滚动

### 1.2 核心创新
1. **Phase Segmentation**: 将预测轨迹切分为多个连续阶段，每阶段独立优化
2. **拐点驱动**: 基于曲率+TopK轨迹极值检测转折点
3. **多Executor管理**: 每Phase启动独立GridExecutor，平滑转换
4. **持仓滚动**: 盈利持仓跨Phase保留，亏损持仓及时止损

### 1.3 架构对比

**现有架构:**
```
FractalPrediction → (MQTT) → SmartGridStrike
                              └─ 固定网格参数
```

**新架构:**
```
FractalPrediction (生成预测)
    ↓ (直接调用)
AdaptiveBollGridStrike (主控制器)
    ↓
PhaseSegmenter (切分阶段)
    ↓
PhaseAnalyzer (分析每个Phase)
    ↓
GridMapper (生成每个Phase的网格配置)
    ↓
PhaseExecutionManager (管理多Phase执行)
    ↓
GridExecutor × N (每Phase一个实例)
```

---

## 2. 模块设计

### 2.1 模块清单

| 模块 | 文件路径 | 职责 | 状态 |
|------|---------|------|------|
| **PhaseSegmenter** | `controllers/custom/phase_segmenter.py` | 阶段切分、拐点检测 | 新增 |
| **PhaseAnalyzer** | `controllers/custom/phase_analyzer.py` | 阶段参数计算、策略选择 | 新增 |
| **GridMapper** | `controllers/custom/grid_mapper.py` | 网格参数映射、订单计划 | 新增 |
| **PhaseExecutionManager** | `controllers/custom/phase_execution_manager.py` | 多Phase执行管理、转换 | 新增 |
| **AdaptiveBollGridStrike** | `controllers/custom/adaptive_boll_grid_strike.py` | 主控制器、编排 | 新增 |
| FractalSignalProvider | `controllers/directional_trading/fractal_modular/fractal_signal_provider.py` | 预测生成 | 保持 |
| GridExecutor | `hummingbot/strategy_v2/executors/grid_executor/` | 网格执行 | 保持 |
| SmartTradeDeepSeek | `scripts/smart_trade_deepseek.py` | 策略框架 | 保持 |

### 2.2 数据流

```
┌─────────────────────────────────────────────────────────────┐
│ 1. 预测生成 (每10-30分钟)                                   │
└─────────────────────────────────────────────────────────────┘
FractalSignalProvider.generate_prediction_band_with_position()
    ↓ 返回 prediction_result
    
┌─────────────────────────────────────────────────────────────┐
│ 2. 主控制器接收 (直接调用，非MQTT)                          │
└─────────────────────────────────────────────────────────────┘
AdaptiveBollGridStrike.on_prediction_update(prediction_result)
    ↓
    
┌─────────────────────────────────────────────────────────────┐
│ 3. 阶段切分                                                  │
└─────────────────────────────────────────────────────────────┘
PhaseSegmenter.segment_prediction_into_phases(prediction_result)
    ↓ 返回 segmentation_result = {phases: [...], n_phases: N}
    
┌─────────────────────────────────────────────────────────────┐
│ 4. 阶段分析 (对每个Phase)                                   │
└─────────────────────────────────────────────────────────────┘
for phase in phases:
    PhaseAnalyzer.analyze_phase(phase, config)
        ↓ 返回 phase_params = {levels, step, bias, tp_sl, ...}
    
┌─────────────────────────────────────────────────────────────┐
│ 5. 网格映射 (对每个Phase)                                   │
└─────────────────────────────────────────────────────────────┘
    GridMapper.map_phase_to_grid_config(phase, phase_params)
        ↓ 返回 grid_config = {price_levels, order_plan, ...}
    
┌─────────────────────────────────────────────────────────────┐
│ 6. 执行管理                                                  │
└─────────────────────────────────────────────────────────────┘
PhaseExecutionManager.initialize_phases(all_grid_configs)
PhaseExecutionManager.execute_current_phase()
    ↓ 创建 GridExecutor(grid_config)
    ↓ 启动网格交易
    
┌─────────────────────────────────────────────────────────────┐
│ 7. 监控与转换                                                │
└─────────────────────────────────────────────────────────────┘
PhaseExecutionManager.monitor_phase()
    - 拐点临近检测 → reduce_exposure()
    - 硬止损检查 → emergency_close_all()
    - 阶段进度检查 → prepare_phase_transition()
    
PhaseExecutionManager.transition_to_next_phase()
    - 停止当前Executor
    - 评估持仓（盈利保留、亏损平掉）
    - 启动下一Phase Executor
```

---

## 3. Phase Segmentation (阶段切分)

### 3.1 算法流程

```python
def segment_prediction_into_phases(prediction_result, config):
    """
    将预测轨迹切分为多个阶段
    
    输入:
        prediction_result: {
            'boll_band': {
                'upper_trajectory': [U_0, ..., U_{T-1}],
                'middle_trajectory': [M_0, ..., M_{T-1}],
                'lower_trajectory': [L_0, ..., L_{T-1}],
                'confidence_series': [c_0, ..., c_{T-1}]
            },
            'position': {
                'time': {'effective_length_minutes': 100}
            }
        }
    
    输出:
        {
            'phases': [phase_0, phase_1, ..., phase_N],
            'n_phases': N,
            'turn_points': [t0, t1, ..., tN],
            'metadata': {...}
        }
    """
```

### 3.2 拐点检测

#### 步骤1: 曲率计算
```python
# 二阶差分
M = middle_trajectory
kappa = [0, 0]  # 前两个点无曲率
for t in range(2, T):
    kappa[t] = M[t] - 2*M[t-1] + M[t-2]
```

#### 步骤2: 平滑处理
```python
# 3点移动平均
def smooth_3point(series):
    smoothed = [series[0]]
    for i in range(1, len(series)-1):
        smoothed.append((series[i-1] + series[i] + series[i+1]) / 3)
    smoothed.append(series[-1])
    return smoothed

kappa_smooth = smooth_3point(kappa)
```

#### 步骤3: 拐点标记
```python
CURVATURE_THRESH = config.get('curvature_thresh', 0.0)
is_turn = [False] * T

for t in range(2, T-1):
    # 条件1: 曲率绝对值超阈值
    # 条件2: 曲率符号变化（凸→凹 或 凹→凸）
    if abs(kappa_smooth[t]) > CURVATURE_THRESH:
        if sign(kappa_smooth[t]) != sign(kappa_smooth[t-1]):
            is_turn[t] = True
```

#### 步骤4: TopK轨迹加权（turn_prob计算）
```python
def calculate_turn_probability(prediction_result, config):
    """
    从TopK父单元轨迹计算拐点概率
    
    数据源: prediction_result['pattern_matches']['parent']['top_k_parents']
    每个parent包含: (unit, weight)
    """
    top_k_parents = prediction_result.get('top_k_parents', [])
    T = len(prediction_result['boll_band']['middle_trajectory'])
    
    turn_prob_raw = [0.0] * T
    
    for parent_unit, weight in top_k_parents:
        # 提取该父单元的轨迹
        parent_trajectory = parent_unit.window_data['normalized_prices']
        
        # 检测局部极值
        for t in range(1, len(parent_trajectory)-1):
            # 局部最大值
            if (parent_trajectory[t] > parent_trajectory[t-1] and 
                parent_trajectory[t] > parent_trajectory[t+1]):
                turn_prob_raw[t] += weight
            # 局部最小值
            elif (parent_trajectory[t] < parent_trajectory[t-1] and 
                  parent_trajectory[t] < parent_trajectory[t+1]):
                turn_prob_raw[t] += weight
    
    # 归一化
    total_weight = sum(w for _, w in top_k_parents)
    if total_weight > 0:
        turn_prob_raw = [p / total_weight for p in turn_prob_raw]
    
    return turn_prob_raw
```

#### 步骤5: EWMA平滑
```python
def ewma_smooth(series, alpha=0.3):
    """指数加权移动平均"""
    smoothed = [series[0]]
    for i in range(1, len(series)):
        smoothed.append(alpha * series[i] + (1-alpha) * smoothed[-1])
    return smoothed

turn_prob = ewma_smooth(turn_prob_raw, alpha=0.3)
```

### 3.3 切分点确定

```python
# 1. 收集切分点
split_points = [0]  # 起点
for t in range(T):
    if is_turn[t]:
        split_points.append(t)
split_points.append(T)  # 终点

# 2. 合并过短阶段
min_phase_len = max(3, int(0.05 * T))

def merge_short_phases(split_points, min_len, trajectory):
    merged = [split_points[0]]
    
    for i in range(1, len(split_points) - 1):
        segment_len = split_points[i+1] - merged[-1]
        
        if segment_len >= min_len:
            merged.append(split_points[i])
        else:
            # 合并到中轨更相近的一侧
            # 比较左右段的中轨平均值
            left_mean = mean(trajectory[merged[-1]:split_points[i]])
            right_mean = mean(trajectory[split_points[i]:split_points[i+1]])
            
            # 如果当前点更接近右侧，则跳过（合并到右侧）
            # 否则保留（合并到左侧）
            if abs(trajectory[split_points[i]] - right_mean) < \
               abs(trajectory[split_points[i]] - left_mean):
                continue  # 跳过，合并到右侧
            else:
                merged.append(split_points[i])
    
    merged.append(split_points[-1])
    return merged

merged_points = merge_short_phases(split_points, min_phase_len, M)
```

### 3.4 Phase对象构建

```python
phases = []
for i in range(len(merged_points) - 1):
    a = merged_points[i]
    b = merged_points[i+1]
    
    phase = {
        'index': i,
        'start': a,
        'end': b,
        'length': b - a,  # T_p
        'middle_mean': mean(M[a:b]),  # M̄_p
        'slope': (M[b-1] - M[a]) / max(1, b-a-1),  # slope_p
        'band_width_mean': mean([U[t]-L[t] for t in range(a,b)]),  # W̄_p
        'confidence_mean': mean(conf[a:b]),  # conf_p
        'turn_risk_max': max(turn_prob[a:b]),  # turn_risk_p
        'trajectory_segment': {
            'upper': U[a:b],
            'middle': M[a:b],
            'lower': L[a:b],
            'confidence': conf[a:b]
        }
    }
    phases.append(phase)
```

---

## 4. Phase Analysis (阶段分析)

### 4.1 单阶段参数提取

```python
def analyze_phase(phase, config):
    """
    为单个阶段计算网格参数
    
    输入:
        phase: Phase对象
        config: 配置字典
    
    输出:
        phase_params: {
            'should_trade': bool,
            'strategy': 'directional' / 'symmetric',
            'direction': 'long' / 'short' / 'neutral',
            'levels': int,
            'step': float,
            'center': float,
            'unit_size': float,
            'bias': float,
            'tp_sl': {...},
            'risk_control': {...}
        }
    """
    # 提取阶段参数
    T_p = phase['length']
    M̄_p = phase['middle_mean']
    slope_p = phase['slope']
    W̄_p = phase['band_width_mean']
    conf_p = phase['confidence_mean']
    turn_risk_p = phase['turn_risk_max']
```

### 4.2 启动条件检查

```python
# 1. 置信度门槛
conf_min = config.get('conf_threshold_weak', 0.25)
if conf_p < conf_min:
    return {
        'should_trade': False,
        'reason': f'置信度不足 ({conf_p:.2%} < {conf_min:.2%})'
    }

# 2. 流动性检查（可选）
# 检查交易对的24h成交量是否满足要求
```

### 4.3 方向偏差计算

```python
def calculate_bias(slope, band_width, config):
    """
    计算方向偏差 bias_p ∈ [-1, 1]
    
    正值: 上涨偏差，增加买单权重
    负值: 下跌偏差，增加卖单权重
    """
    # 归一化斜率
    normalized_slope = slope / (band_width + 1e-12)
    
    # tanh压缩到[-1, 1]
    beta = config.get('beta', 2.0)
    bias = np.tanh(beta * normalized_slope)
    
    return float(bias)

bias_p = calculate_bias(slope_p, W̄_p, config)
```

### 4.4 策略选择

```python
bias_strong = config.get('bias_strong_threshold', 0.4)
conf_strong = config.get('conf_threshold_strong', 0.6)

if abs(bias_p) > bias_strong and conf_p >= conf_strong:
    strategy = 'directional'  # 单侧策略
    direction = 'long' if bias_p > 0 else 'short'
else:
    strategy = 'symmetric'  # 双向对称
    direction = 'neutral'
```

### 4.5 自适应层数

```python
def compute_adaptive_levels(base_levels, confidence, turn_risk, config):
    """
    自适应网格层数
    
    逻辑:
    - 置信度低 → 增加层数（分散风险）
    - 转折风险高 → 减少层数（降低暴露）
    """
    # 置信度调整
    conf_factor = 1 + 2 * (1 - confidence)
    levels = int(base_levels * conf_factor)
    
    # 转折风险调整
    turn_thresh = config.get('turn_prob_thresh', 0.3)
    if turn_risk > turn_thresh:
        levels = int(levels * 0.7)
    
    # 限制范围 [5, 21]
    return max(5, min(21, levels))

levels_p = compute_adaptive_levels(
    config.get('base_grid_levels', 9),
    conf_p,
    turn_risk_p,
    config
)
```

### 4.6 自适应步长

```python
step_p = W̄_p / levels_p * config.get('step_scale_base', 1.0)
```

### 4.7 单位订单大小

```python
def compute_adaptive_unit_size(base_unit, confidence, turn_risk, bias, config):
    """
    自适应单位订单大小
    """
    # 基础大小
    unit_size = base_unit
    
    # 置信度调整（高置信度增大）
    unit_size *= (1 + 0.3 * confidence)
    
    # 转折风险调整（高风险减小）
    if turn_risk > config.get('turn_prob_thresh', 0.3):
        unit_size *= 0.5
    
    return unit_size

unit_size_p = compute_adaptive_unit_size(
    config.get('base_unit_size', 0.01),
    conf_p,
    turn_risk_p,
    bias_p,
    config
)
```

### 4.8 TP/SL设定

```python
# 止盈目标：Phase中点位置
tp_target_idx = phase['start'] + int(0.5 * T_p)
tp_price = phase['trajectory_segment']['middle'][tp_target_idx - phase['start']]

# 止损比例
sl_pct = config.get('hard_stop_loss_pct', 0.15)
if turn_risk_p > config.get('turn_prob_thresh', 0.3):
    sl_pct *= config.get('hard_stop_loss_tight_factor', 0.7)

tp_sl = {
    'tp_price': tp_price,
    'sl_pct': sl_pct
}
```

---

## 5. Grid Mapping (网格映射)

### 5.1 价格层级生成

```python
def map_phase_to_grid_config(phase, phase_params, config):
    """
    将阶段参数映射为具体的网格配置
    """
    center = phase_params['center']
    band_width = phase['band_width_mean']
    levels = phase_params['levels']
    step = phase_params['step']
    strategy = phase_params['strategy']
    
    # 计算网格边界
    lower_bound = center - band_width / 2
    upper_bound = center + band_width / 2
    
    # 生成价格层级
    if strategy == 'directional':
        # 单侧策略：偏向一个方向
        if phase_params['direction'] == 'long':
            # 偏多：70%买单区，30%卖单区
            price_levels = generate_skewed_levels(
                lower_bound, upper_bound, levels, skew=0.7
            )
        else:
            # 偏空：30%买单区，70%卖单区
            price_levels = generate_skewed_levels(
                lower_bound, upper_bound, levels, skew=0.3
            )
    else:
        # 对称双向
        price_levels = [lower_bound + i * step for i in range(levels)]
```

#### 偏斜层级生成
```python
def generate_skewed_levels(lower, upper, levels, skew=0.5):
    """
    生成偏斜的价格层级
    
    skew=0.7: 70%层级在下半区（买单区）
    skew=0.3: 30%层级在下半区（卖单区）
    """
    price_levels = []
    mid_point = lower + (upper - lower) * skew
    
    # 下半区层级数
    lower_levels = int(levels * skew)
    # 上半区层级数
    upper_levels = levels - lower_levels
    
    # 生成下半区
    if lower_levels > 0:
        lower_step = (mid_point - lower) / lower_levels
        for i in range(lower_levels):
            price_levels.append(lower + i * lower_step)
    
    # 生成上半区
    if upper_levels > 0:
        upper_step = (upper - mid_point) / upper_levels
        for i in range(upper_levels):
            price_levels.append(mid_point + i * upper_step)
    
    return sorted(price_levels)
```

### 5.2 订单大小计算

```python
order_plan = []
current_price = get_current_market_price()
unit_size = phase_params['unit_size']
bias = phase_params['bias']

for i, price in enumerate(price_levels):
    # 确定方向
    side = 'buy' if price < current_price else 'sell'
    
    # 偏差因子
    if side == 'buy':
        bias_factor = 1.0 + 0.2 * max(0, bias)  # 看涨时买单增大
    else:
        bias_factor = 1.0 + 0.2 * max(0, -bias)  # 看跌时卖单增大
    
    # 相对位置因子（远离中心的订单增大）
    rel_pos = abs(price - center) / band_width
    
    # 综合大小
    size = unit_size * bias_factor * (1 + 0.5 * rel_pos)
    
    # 风险限制
    min_notional = config.get('min_order_notional', 10)
    max_exposure = config.get('max_position_exposure', 0.10)
    size = max(min_notional, min(max_exposure, size))
    
    # 滑点缓冲
    slippage = config.get('slippage_buffer_pct', 0.001)
    if side == 'sell':
        execution_price = price * (1 + slippage)
    else:
        execution_price = price * (1 - slippage)
    
    order_plan.append({
        'level': i,
        'price': execution_price,
        'size': size,
        'side': side,
        'phase_index': phase['index']
    })
```

### 5.3 输出格式

```python
return {
    'phase_index': phase['index'],
    'price_levels': price_levels,
    'order_plan': order_plan,
    'bounds': {
        'lower': lower_bound,
        'upper': upper_bound
    },
    'tp_sl': phase_params['tp_sl'],
    'metadata': {
        'strategy': strategy,
        'direction': phase_params['direction'],
        'levels': levels,
        'center': center,
        'confidence': phase_params['risk_control']['confidence'],
        'turn_risk': phase_params['risk_control']['turn_risk']
    }
}
```

---

## 6. Execution Management (执行管理)

### 6.1 PhaseExecutionManager类设计

```python
class PhaseExecutionManager:
    """
    管理多阶段网格执行和转换
    """
    
    def __init__(self, config, market_data_provider, logger):
        self.config = config
        self.market_data_provider = market_data_provider
        self.logger = logger
        
        # 阶段配置
        self.phases_configs = []  # List[grid_config]
        self.current_phase_index = 0
        
        # 执行器管理
        self.active_executors = {}  # {phase_index: GridExecutor}
        
        # 持仓管理
        self.rollover_positions = []  # 跨Phase滚动的持仓
        
        # 时间追踪
        self.phase_start_time = None
        self.last_monitor_time = 0
```

### 6.2 初始化阶段

```python
def initialize_phases(self, segmentation_result, phase_params_list, grid_configs_list):
    """
    初始化所有阶段配置
    
    输入:
        segmentation_result: PhaseSegmenter的输出
        phase_params_list: List[PhaseAnalyzer的输出]
        grid_configs_list: List[GridMapper的输出]
    """
    self.phases_configs = []
    
    for i, (phase, params, grid_config) in enumerate(
        zip(segmentation_result['phases'], phase_params_list, grid_configs_list)
    ):
        if params['should_trade']:
            self.phases_configs.append(grid_config)
            self.logger.info(
                f"Phase {i}: {params['strategy']} strategy, "
                f"{params['levels']} levels, "
                f"confidence={params['risk_control']['confidence']:.2%}"
            )
        else:
            self.phases_configs.append(None)
            self.logger.info(f"Phase {i}: 跳过交易 - {params.get('reason', 'N/A')}")
    
    self.logger.info(f"初始化完成: {len(self.phases_configs)} 个阶段")
```

### 6.3 执行当前阶段

```python
def execute_current_phase(self):
    """
    启动当前阶段的网格交易
    """
    phase_config = self.phases_configs[self.current_phase_index]
    
    if phase_config is None:
        self.logger.info(f"Phase {self.current_phase_index}: 不交易，等待下一阶段")
        # 设置定时器，到阶段结束时自动转换
        return
    
    self.logger.info(f"启动 Phase {self.current_phase_index}")
    
    # 创建GridExecutor
    # 注意：这里需要将grid_config转换为GridExecutorConfig格式
    executor_config = self._convert_to_executor_config(phase_config)
    
    executor = GridExecutor(
        config=executor_config,
        market_data_provider=self.market_data_provider
    )
    
    # 启动执行器
    executor.start()
    
    self.active_executors[self.current_phase_index] = executor
    self.phase_start_time = self.market_data_provider.time()
    
    self.logger.info(
        f"Phase {self.current_phase_index} 已启动: "
        f"{len(phase_config['order_plan'])} 个订单"
    )
```

### 6.4 监控阶段进度

```python
def monitor_phase(self):
    """
    监控当前阶段的执行状态和风险
    """
    current_time = self.market_data_provider.time()
    
    # 限制监控频率（每秒最多一次）
    if current_time - self.last_monitor_time < 1:
        return
    
    self.last_monitor_time = current_time
    
    # 1. 检查拐点临近
    if self._detect_imminent_turn():
        self.logger.warning("检测到拐点临近，降低暴露")
        self._reduce_exposure()
    
    # 2. 检查硬止损
    if self._check_hard_stop_loss():
        self.logger.error("触发硬止损，紧急平仓")
        self._emergency_close_all()
        return
    
    # 3. 检查阶段进度
    phase_config = self.phases_configs[self.current_phase_index]
    if phase_config is not None:
        elapsed = current_time - self.phase_start_time
        phase_duration = self._estimate_phase_duration(phase_config)
        
        if elapsed >= phase_duration * self.config.get('phase_end_threshold', 0.8):
            self.logger.info("接近阶段尾部，准备转换")
            self._prepare_phase_transition()
```

#### 拐点临近检测
```python
def _detect_imminent_turn(self):
    """
    检测拐点是否临近
    
    方法：实时计算当前turn_prob，与阈值比较
    """
    # 获取最新的预测数据（如果有更新）
    # 或者基于当前价格走势计算实时曲率
    
    current_turn_prob = self._get_realtime_turn_prob()
    
    imminent_thresh = self.config.get('turn_prob_imminent', 0.35)
    
    return current_turn_prob > imminent_thresh
```

#### 降低暴露
```python
def _reduce_exposure(self):
    """
    拐点临近时降低暴露
    """
    executor = self.active_executors.get(self.current_phase_index)
    if not executor:
        return
    
    # 1. 停止新挂单
    executor.pause_new_orders()
    
    # 2. 平掉部分持仓
    reduction_ratio = self.config.get('exposure_reduction_ratio', 0.3)
    positions = executor.get_active_positions()
    
    num_to_close = int(len(positions) * reduction_ratio)
    for pos in positions[:num_to_close]:
        executor.close_position(pos)
    
    # 3. 收紧止损
    tight_factor = self.config.get('hard_stop_loss_tight_factor', 0.7)
    for pos in positions[num_to_close:]:
        pos.update_stop_loss(tight_factor)
    
    self.logger.info(f"已降低暴露: 平仓{num_to_close}个持仓，收紧剩余止损")
```

#### 硬止损检查
```python
def _check_hard_stop_loss(self):
    """
    检查是否触发硬止损
    """
    executor = self.active_executors.get(self.current_phase_index)
    if not executor:
        return False
    
    # 计算总持仓亏损比例
    total_loss_pct = executor.get_total_loss_percentage()
    
    hard_stop_pct = self.config.get('hard_stop_loss_pct', 0.15)
    
    return total_loss_pct > hard_stop_pct
```

#### 紧急平仓
```python
def _emergency_close_all(self):
    """
    紧急平掉所有持仓
    """
    executor = self.active_executors.get(self.current_phase_index)
    if not executor:
        return
    
    positions = executor.get_active_positions()
    
    for pos in positions:
        executor.close_position(pos, order_type='MARKET')  # 市价单快速平仓
    
    # 取消所有未成交订单
    executor.cancel_all_orders()
    
    self.logger.error(f"紧急平仓完成: 平掉{len(positions)}个持仓")
```

### 6.5 阶段转换

```python
def prepare_phase_transition(self):
    """
    准备阶段转换
    """
    executor = self.active_executors.get(self.current_phase_index)
    if not executor:
        return
    
    # 评估持仓
    positions = executor.get_active_positions()
    
    self.rollover_positions = []
    
    for pos in positions:
        if pos.profit > 0:
            # 盈利持仓：保留滚动
            self.rollover_positions.append(pos)
            self.logger.info(f"持仓 {pos.id} 盈利 {pos.profit:.2f}，保留滚动")
        else:
            # 亏损持仓：立即平仓
            executor.close_position(pos)
            self.logger.info(f"持仓 {pos.id} 亏损 {pos.profit:.2f}，平仓")
    
    self.logger.info(
        f"阶段转换准备完成: {len(self.rollover_positions)} 个持仓滚动, "
        f"{len(positions) - len(self.rollover_positions)} 个持仓平仓"
    )

def transition_to_next_phase(self):
    """
    执行阶段转换
    """
    # 1. 停止当前Phase的Executor
    current_executor = self.active_executors.get(self.current_phase_index)
    if current_executor:
        current_executor.stop()
        self.logger.info(f"Phase {self.current_phase_index} 已停止")
    
    # 2. 切换到下一Phase
    self.current_phase_index += 1
    
    if self.current_phase_index >= len(self.phases_configs):
        self.logger.info("所有阶段已完成")
        return
    
    # 3. 启动新Phase
    self.execute_current_phase()
    
    # 4. 为滚动持仓设置新TP/SL
    next_phase_config = self.phases_configs[self.current_phase_index]
    if next_phase_config:
        for pos in self.rollover_positions:
            pos.update_targets(next_phase_config['tp_sl'])
        
        self.logger.info(
            f"已更新 {len(self.rollover_positions)} 个滚动持仓的TP/SL"
        )
    
    self.rollover_positions = []  # 清空滚动列表
    
    self.logger.info(f"阶段转换完成: Phase {self.current_phase_index-1} → Phase {self.current_phase_index}")
```

---

## 7. 主控制器

### 7.1 AdaptiveBollGridStrike类设计

```python
class AdaptiveBollGridStrikeConfig(ControllerConfigBase):
    """
    自适应布林带网格控制器配置
    """
    controller_type: str = "custom"
    controller_name: str = "adaptive_boll_grid_strike"
    
    # 基础配置
    connector_name: str = "binance_perpetual"
    trading_pair: str = "ETH-USDT"
    leverage: int = 10
    position_mode: PositionMode = PositionMode.HEDGE
    
    # 资金配置
    total_amount_quote: Decimal = Decimal("100")
    
    # 预测配置
    prediction_update_interval: int = 600  # 10分钟
    child_timeframe: str = "1m"
    parent_timeframe: str = "5m"
    fractal_config_path: str = "tools/fractal_learning/config.yml"
    
    # Phase Segmentation参数
    min_phase_len_ratio: float = 0.05
    min_phase_len_absolute: int = 3
    curvature_thresh: float = 0.0
    kappa_smooth_window: int = 3
    turn_prob_ewma_alpha: float = 0.3
    
    # 网格基础参数
    base_grid_levels: int = 9
    base_unit_size: float = 0.01
    min_order_notional: float = 10.0
    max_position_exposure: float = 0.10
    
    # 置信度阈值
    conf_threshold_strong: float = 0.6
    conf_threshold_weak: float = 0.25
    
    # 策略切换
    bias_strong_threshold: float = 0.4
    step_scale_base: float = 1.0
    beta: float = 2.0
    
    # 趋势检测
    turn_prob_thresh: float = 0.3
    turn_prob_imminent: float = 0.35
    
    # 风险控制
    hard_stop_loss_pct: float = 0.15
    hard_stop_loss_tight_factor: float = 0.7
    drawdown_pause: float = 0.10
    slippage_buffer_pct: float = 0.001
    max_open_orders: int = 30
    
    # 阶段管理
    phase_end_threshold: float = 0.8
    exposure_reduction_ratio: float = 0.3


class AdaptiveBollGridStrike(ControllerBase):
    """
    自适应布林带网格交易控制器
    
    核心流程：
    1. 定期从FractalSignalProvider获取预测
    2. 使用PhaseSegmenter切分阶段
    3. 使用PhaseAnalyzer分析每个阶段
    4. 使用GridMapper生成网格配置
    5. 使用PhaseExecutionManager管理执行
    """
    
    def __init__(self, config: AdaptiveBollGridStrikeConfig, *args, **kwargs):
        super().__init__(config, *args, **kwargs)
        self.config = config
        
        # 初始化子模块
        self.phase_segmenter = PhaseSegmenter(config)
        self.phase_analyzer = PhaseAnalyzer(config)
        self.grid_mapper = GridMapper(config)
        self.phase_manager = PhaseExecutionManager(
            config, 
            self.market_data_provider, 
            self.logger()
        )
        
        # 初始化预测提供器
        self.fractal_provider = self._initialize_fractal_provider()
        
        # 状态追踪
        self.latest_prediction = None
        self.last_prediction_update = 0
        self.current_segmentation = None
    
    def _initialize_fractal_provider(self):
        """初始化分形预测提供器"""
        from hummingbot.client.config.config_helpers import read_yml_file
        from controllers.directional_trading.fractal_modular.fractal_signal_provider import FractalSignalProvider
        
        # 加载分形配置
        project_root = Path(__file__).parent.parent.parent
        config_path = project_root / self.config.fractal_config_path
        fractal_config = read_yml_file(config_path)
        
        return FractalSignalProvider(fractal_config, self.logger())
    
    async def update_processed_data(self):
        """
        定期更新预测并触发网格调整
        """
        current_time = self.market_data_provider.time()
        
        # 检查是否需要更新预测
        if current_time - self.last_prediction_update < self.config.prediction_update_interval:
            return
        
        try:
            # 1. 获取市场数据
            df = await self._fetch_market_data()
            if df is None:
                return
            
            current_price = float(df['close'].iloc[-1])
            
            # 2. 生成预测
            self.logger().info("生成新预测...")
            prediction_result = self.fractal_provider.generate_prediction_band_with_position(
                df=df,
                current_price=current_price,
                child_timeframe=self.config.child_timeframe,
                parent_timeframe=self.config.parent_timeframe
            )
            
            if prediction_result is None:
                self.logger().warning("预测生成失败")
                return
            
            # 3. 处理预测
            self.on_prediction_update(prediction_result)
            
            self.last_prediction_update = current_time
            
        except Exception as e:
            self.logger().error(f"更新预测失败: {e}", exc_info=True)
    
    def on_prediction_update(self, prediction_result):
        """
        处理新预测
        """
        self.latest_prediction = prediction_result
        
        self.logger().info("="*60)
        self.logger().info("处理新预测")
        self.logger().info("="*60)
        
        # 1. 阶段切分
        self.logger().info("步骤1: 阶段切分")
        segmentation = self.phase_segmenter.segment_prediction_into_phases(
            prediction_result
        )
        self.current_segmentation = segmentation
        
        self.logger().info(f"切分完成: {segmentation['n_phases']} 个阶段")
        
        # 2. 阶段分析
        self.logger().info("步骤2: 阶段分析")
        phase_params_list = []
        for i, phase in enumerate(segmentation['phases']):
            params = self.phase_analyzer.analyze_phase(phase)
            phase_params_list.append(params)
            
            if params['should_trade']:
                self.logger().info(
                    f"  Phase {i}: {params['strategy']}, "
                    f"levels={params['levels']}, "
                    f"conf={params['risk_control']['confidence']:.2%}"
                )
            else:
                self.logger().info(f"  Phase {i}: 跳过 - {params.get('reason', 'N/A')}")
        
        # 3. 网格映射
        self.logger().info("步骤3: 网格映射")
        grid_configs_list = []
        for i, (phase, params) in enumerate(zip(segmentation['phases'], phase_params_list)):
            if params['should_trade']:
                grid_config = self.grid_mapper.map_phase_to_grid_config(phase, params)
                grid_configs_list.append(grid_config)
                self.logger().info(
                    f"  Phase {i}: {len(grid_config['order_plan'])} 个订单"
                )
            else:
                grid_configs_list.append(None)
        
        # 4. 初始化执行管理器
        self.logger().info("步骤4: 初始化执行管理")
        self.phase_manager.initialize_phases(
            segmentation,
            phase_params_list,
            grid_configs_list
        )
        
        # 5. 启动第一个Phase
        self.logger().info("步骤5: 启动第一个Phase")
        self.phase_manager.execute_current_phase()
        
        self.logger().info("="*60)
    
    def determine_executor_actions(self) -> List[ExecutorAction]:
        """
        监控Phase执行状态
        
        注意：ExecutorActions由PhaseManager内部管理
        """
        # 监控当前Phase
        self.phase_manager.monitor_phase()
        
        return []
    
    def to_format_status(self) -> List[str]:
        """
        格式化状态显示
        """
        lines = []
        
        lines.append("\n" + "="*80)
        lines.append("自适应布林带网格交易控制器")
        lines.append("="*80)
        
        # 预测状态
        if self.latest_prediction:
            pred = self.latest_prediction
            signal = pred.get('hierarchical_signal', {})
            
            lines.append(f"\n【当前预测】")
            lines.append(f"  信号: {signal.get('signal', 'N/A').upper()}")
            lines.append(f"  置信度: {signal.get('confidence', 0):.2%}")
            lines.append(f"  更新时间: {pred.get('meta', {}).get('timestamp', 'N/A')}")
        
        # 阶段信息
        if self.current_segmentation:
            lines.append(f"\n【阶段切分】")
            lines.append(f"  总阶段数: {self.current_segmentation['n_phases']}")
            lines.append(f"  当前阶段: Phase {self.phase_manager.current_phase_index}")
            
            # 当前Phase详情
            if self.phase_manager.current_phase_index < len(self.phase_manager.phases_configs):
                current_config = self.phase_manager.phases_configs[self.phase_manager.current_phase_index]
                if current_config:
                    meta = current_config['metadata']
                    lines.append(f"\n【当前Phase配置】")
                    lines.append(f"  策略: {meta['strategy']}")
                    lines.append(f"  方向: {meta['direction']}")
                    lines.append(f"  层数: {meta['levels']}")
                    lines.append(f"  中心价格: {meta['center']:.2f}")
                    lines.append(f"  置信度: {meta['confidence']:.2%}")
                    lines.append(f"  转折风险: {meta['turn_risk']:.2%}")
        
        # 执行器状态
        lines.append(f"\n【执行器】")
        lines.append(f"  活跃执行器: {len(self.phase_manager.active_executors)}")
        lines.append(f"  滚动持仓: {len(self.phase_manager.rollover_positions)}")
        
        lines.append("="*80)
        
        return lines
```

---

## 8. 参数配置完整表

```yaml
# ============================================
# 自适应布林带网格交易系统 - 完整参数配置
# ============================================

# === 控制器基础配置 ===
controller_name: adaptive_boll_grid_strike
controller_type: custom

# === 交易配置 ===
connector_name: binance_perpetual
trading_pair: ETH-USDT
leverage: 10
position_mode: HEDGE

# === 资金配置 ===
total_amount_quote: 100  # 总投入金额（USDT）

# === 预测配置 ===
prediction_update_interval: 600  # 预测更新间隔（秒）
child_timeframe: "1m"  # 子时间框架
parent_timeframe: "5m"  # 父时间框架
fractal_config_path: "tools/fractal_learning/config.yml"

# === Phase Segmentation参数 ===
min_phase_len_ratio: 0.05  # 最小阶段长度占比
min_phase_len_absolute: 3  # 最小阶段长度（绝对值）
curvature_thresh: 0.0  # 曲率阈值
kappa_smooth_window: 3  # 曲率平滑窗口
turn_prob_ewma_alpha: 0.3  # 拐点概率EWMA系数

# === 网格基础参数 ===
base_grid_levels: 9  # 基础层数（建议7-15）
base_unit_size: 0.01  # 基础订单大小（账户比例）
min_order_notional: 10  # 最小订单金额（$）
max_position_exposure: 0.10  # 最大持仓敞口（账户净值10%）

# === 置信度阈值 ===
conf_threshold_strong: 0.6  # 强置信度
conf_threshold_weak: 0.25  # 弱置信度

# === 策略切换 ===
bias_strong_threshold: 0.4  # 单侧策略偏差阈值
step_scale_base: 1.0  # 步距基准倍数
beta: 2.0  # 斜率敏感度

# === 趋势检测 ===
turn_prob_thresh: 0.3  # 拐点概率阈值
turn_prob_imminent: 0.35  # 拐点临近阈值

# === 风险控制 ===
hard_stop_loss_pct: 0.15  # 硬止损（15%）
hard_stop_loss_tight_factor: 0.7  # 转折时收紧系数
drawdown_pause: 0.10  # 回撤暂停阈值（10%）
slippage_buffer_pct: 0.001  # 滑点缓冲（0.1%）
max_open_orders: 30  # 最大挂单数

# === 阶段管理 ===
phase_end_threshold: 0.8  # 阶段结束阈值（80%时长）
exposure_reduction_ratio: 0.3  # 拐点临近减仓比例（30%）

# === 三重屏障配置 ===
triple_barrier_config:
  take_profit: 0.005  # 止盈比例（0.5%）
  stop_loss: 0.02  # 止损比例（2%）
  time_limit: null  # 时间限制（null=不限制）
  trailing_stop:
    activation_price: 0.01  # 激活价格（1%盈利）
    trailing_delta: 0.005  # 追踪增量（0.5%）
  open_order_type: 3  # LIMIT_MAKER
  take_profit_order_type: 3  # LIMIT_MAKER
  stop_loss_order_type: 1  # MARKET
```

---

## 9. 实施计划

### Phase 1: 基础模块开发（第1周）

**任务清单:**
- [ ] `PhaseSegmenter.py`
  - [ ] `segment_prediction_into_phases()`
  - [ ] `calculate_turn_probability()`
  - [ ] `merge_short_phases()`
  - [ ] 单元测试

- [ ] `PhaseAnalyzer.py`
  - [ ] `analyze_phase()`
  - [ ] `calculate_bias()`
  - [ ] `compute_adaptive_levels()`
  - [ ] `compute_adaptive_unit_size()`
  - [ ] 单元测试

- [ ] `GridMapper.py`
  - [ ] `map_phase_to_grid_config()`
  - [ ] `generate_skewed_levels()`
  - [ ] 单元测试

### Phase 2: 执行管理开发（第2周）

**任务清单:**
- [ ] `PhaseExecutionManager.py`
  - [ ] `initialize_phases()`
  - [ ] `execute_current_phase()`
  - [ ] `monitor_phase()`
  - [ ] `transition_to_next_phase()`
  - [ ] 集成测试

- [ ] `AdaptiveBollGridStrike.py`
  - [ ] 主控制器实现
  - [ ] 与FractalSignalProvider集成
  - [ ] 状态显示
  - [ ] 集成测试

### Phase 3: 测试与优化（第3周）

**任务清单:**
- [ ] 回测验证
  - [ ] 使用历史数据测试
  - [ ] 参数敏感性分析
  - [ ] 性能指标评估

- [ ] 压力测试
  - [ ] 极端市场条件
  - [ ] 高频更新场景
  - [ ] 内存泄漏检查

- [ ] 文档完善
  - [ ] API文档
  - [ ] 使用指南
  - [ ] 故障排查手册

---

## 10. 监控指标

### 10.1 实时监控

```yaml
关键指标:
  - phase_transition_count: 阶段转换次数
  - current_phase_index: 当前阶段索引
  - active_executors_count: 活跃执行器数量
  - rollover_positions_count: 滚动持仓数量
  - total_pnl: 总盈亏
  - current_drawdown: 当前回撤
  - turn_prob_current: 当前拐点概率
  - confidence_current: 当前置信度

预警阈值:
  - turn_prob > 0.35: 拐点临近预警
  - drawdown > 0.10: 回撤预警
  - confidence < 0.25: 低置信度预警
  - hard_stop_loss触发: 紧急预警
```

### 10.2 性能指标

```yaml
每日统计:
  - total_phases: 总阶段数
  - avg_phase_duration: 平均阶段时长
  - phase_success_rate: 阶段成功率（盈利阶段/总阶段）
  - avg_orders_per_phase: 平均每阶段订单数
  - order_fill_rate: 订单成交率
  - avg_pnl_per_phase: 平均每阶段盈亏
  - rollover_success_rate: 滚动持仓成功率
  - emergency_stop_count: 紧急止损次数
```

---

## 11. 风险控制机制

### 11.1 多层风险保护

```
第1层: 置信度过滤
  - conf < 0.25 → 不交易

第2层: 拐点临近保护
  - turn_prob > 0.35 → 减仓30%、收紧止损

第3层: 硬止损
  - 持仓亏损 > 15% → 紧急平仓

第4层: 回撤暂停
  - 策略回撤 > 10% → 暂停交易、通知

第5层: 流动性过滤
  - 24h成交量 < 阈值 → 跳过该交易对
```

### 11.2 异常处理

```python
异常场景处理:
  1. 预测失败 → 保持上次网格配置
  2. 订单取消失败 → 重试3次，超时跳过
  3. Executor启动失败 → 记录日志，跳过该Phase
  4. 阶段转换超时 → 强制停止，进入下一Phase
  5. 网络异常 → 暂停新订单，保持现有持仓
```

---

## 12. 注意事项

### 12.1 关键决策总结

✅ **已确认:**
- 拐点检测: 曲率 + TopK轨迹极值加权
- 网格更新: 每Phase独立GridExecutor（方案A）
- 持仓滚动: 盈利保留、亏损平掉
- 预测失败: 保持上次配置不变
- 模块通信: 直接调用（非MQTT）

### 12.2 性能优化建议

```
1. 预计算优化:
   - Phase配置预生成（不要每次实时算）
   - EWMA平滑预计算
   - 曲率缓存

2. 异步处理:
   - 订单取消异步化
   - 预测生成异步化
   - 持仓评估异步化

3. 内存管理:
   - 限制历史数据缓存大小
   - 定期清理已完成Phase的数据
   - 使用弱引用管理Executor
```

### 12.3 调试建议

```
日志级别:
  - INFO: 阶段转换、网格更新、关键决策
  - WARNING: 拐点临近、置信度不足
  - ERROR: 硬止损触发、异常情况

关键日志点:
  - Phase切分结果
  - 每个Phase的参数
  - 订单计划详情
  - 阶段转换过程
  - 持仓滚动决策
```

---

## 13. 附录

### 13.1 数据结构参考

```python
# prediction_result结构
{
    'boll_band': {
        'upper_trajectory': List[float],
        'middle_trajectory': List[float],
        'lower_trajectory': List[float],
        'confidence_series': List[float],
        'avg_band_width_pct': float
    },
    'position': {
        'price': {
            'current_price': float,
            'position_ratio': float,
            'zone': str
        },
        'time': {
            'effective_length_minutes': int
        }
    },
    'hierarchical_signal': {
        'signal': str,
        'confidence': float,
        'direction': str
    },
    'pattern_matches': {
        'parent': {
            'count': int,
            'avg_similarity': float
        }
    },
    'top_k_parents': List[Tuple[Unit, float]],
    'meta': {...}
}

# phase对象结构
{
    'index': int,
    'start': int,
    'end': int,
    'length': int,
    'middle_mean': float,
    'slope': float,
    'band_width_mean': float,
    'confidence_mean': float,
    'turn_risk_max': float,
    'trajectory_segment': {
        'upper': List[float],
        'middle': List[float],
        'lower': List[float],
        'confidence': List[float]
    }
}

# grid_config结构
{
    'phase_index': int,
    'price_levels': List[float],
    'order_plan': List[Dict],
    'bounds': {'lower': float, 'upper': float},
    'tp_sl': {'tp_price': float, 'sl_pct': float},
    'metadata': {...}
}
```

### 13.2 配置文件示例

参见 `conf/controllers/adaptive_boll_grid_eth.yml`

---

**文档版本:** v1.0  
**最后更新:** 2025-11-19  
**状态:** ✅ 设计完成，可用于实施

**下一步:** 切换到ACT MODE，开始模块实现
