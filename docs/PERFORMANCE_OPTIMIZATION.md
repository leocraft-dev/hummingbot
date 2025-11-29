# Pan-Matrix Profile 性能优化文档

## 概述

本文档记录了针对 Fractal Learning Pipeline 中 Pan-Matrix Profile 计算的性能优化方案。

## 问题分析

### 原始性能瓶颈

**症状**：
- "Discovering windows using Pan-Matrix Profile..." 步骤耗时过长
- 处理 180 天的 1 分钟数据（约 259,200 根 K 线）需要 30-40 分钟

**根本原因**：
1. **串行计算**：13 个窗口大小依次计算，无法利用多核 CPU
2. **窗口范围过大**：60-240，步长 15，产生 13 个窗口
3. **计算复杂度**：每个窗口的 Matrix Profile 计算为 O(n²m)

## 优化方案

### 方案 1：多进程并行化 ⚡

**实现位置**：`controllers/directional_trading/fractal_modular/matrix_profile_analyzer.py`

**核心改进**：
```python
# 修改前：串行计算
