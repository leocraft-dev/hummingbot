"""
验证模块

验证跨尺度自相似性
"""

import sys
from pathlib import Path
import numpy as np
import logging
from typing import Dict, List, Optional
from datetime import datetime

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(project_root))

# 添加父目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from controllers.directional_trading.fractal_modular.fractal_unit_extractor import FractalUnit


class Validator:
    """验证器"""
    
    def __init__(self, config: dict):
        """
        初始化验证器
        
        Args:
            config: 配置字典
        """
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        # 验证配置
        validation_config = config.get('validation', {})
        self.min_child_count = validation_config.get('min_child_count', 2)
        self.similarity_threshold = validation_config.get('similarity_threshold', 0.6)
        
        # 相似度权重配置（方案B：渐进式调整）
        weights_config = validation_config.get('similarity_weights', {})
        self.weights = {
            'dtw': weights_config.get('dtw', 0.30),
            'shape': weights_config.get('shape', 0.22),
            'cosine': weights_config.get('cosine', 0.20),
            'correlation': weights_config.get('correlation', 0.20),
            'euclidean': weights_config.get('euclidean', 0.08)
        }
        
        # DTW配置
        dtw_config = validation_config.get('dtw_config', {})
        self.dtw_method = dtw_config.get('method', 'soft_dtw')
        self.dtw_gamma = dtw_config.get('gamma', 0.1)
        self.dtw_window_size = dtw_config.get('window_size', None)
        
        # 检查tslearn库是否可用（用于Soft-DTW）
        self.soft_dtw_available = False
        if self.dtw_method == 'soft_dtw':
            try:
                from tslearn.metrics import soft_dtw
                self.soft_dtw_available = True
            except ImportError:
                self.dtw_method = 'standard_dtw'
    
    def _calculate_similarity_single(self, parent_unit: FractalUnit,
                                     child_unit: FractalUnit) -> Optional[Dict]:
        """
        计算父单元与单个子单元的相似度
        
        Args:
            parent_unit: 父单元
            child_unit: 子单元
            
        Returns:
            相似度指标字典
        """
        if not child_unit or not parent_unit:
            return None
        
        # 提取价格向量
        parent_prices = parent_unit.price_vector
        child_prices = child_unit.price_vector
        
        if parent_prices is None or child_prices is None:
            return None
        
        # 使用子单元的价格（不连接）
        child_prices_combined = child_prices
        
        # 归一化到相同长度
        if len(child_prices_combined) != len(parent_prices):
            try:
                from scipy import interpolate
                x_child = np.linspace(0, 1, len(child_prices_combined))
                x_parent = np.linspace(0, 1, len(parent_prices))
                f = interpolate.interp1d(x_child, child_prices_combined, kind='linear')
                child_prices_combined = f(x_parent)
            except ImportError:
                # 如果没有scipy，使用简单的线性插值
                child_prices_combined = np.interp(
                    np.linspace(0, len(child_prices_combined)-1, len(parent_prices)),
                    np.arange(len(child_prices_combined)),
                    child_prices_combined
                )
        
        # 归一化价格序列到[0,1]范围
        parent_norm = (parent_prices - parent_prices.min()) / (parent_prices.max() - parent_prices.min() + 1e-10)
        child_norm = (child_prices_combined - child_prices_combined.min()) / (child_prices_combined.max() - child_prices_combined.min() + 1e-10)
        
        # 计算相似度指标
        
        # 1. 余弦相似度（使用原始价格）
        dot_product = np.dot(parent_prices, child_prices_combined)
        norm_parent = np.linalg.norm(parent_prices)
        norm_child = np.linalg.norm(child_prices_combined)
        cosine_sim = dot_product / (norm_parent * norm_child + 1e-10)
        
        # 2. 皮尔逊相关系数
        correlation = np.corrcoef(parent_prices, child_prices_combined)[0, 1]
        if np.isnan(correlation):
            correlation = 0.0
        
        # 3. 欧氏距离（使用归一化价格）
        euclidean_dist = np.linalg.norm(parent_norm - child_norm)
        normalized_euclidean = euclidean_dist / np.sqrt(len(parent_prices))
        
        # 4. DTW距离（使用配置的方法）
        if self.dtw_method == 'soft_dtw' and self.soft_dtw_available:
            dtw_distance = self._calculate_soft_dtw_distance(parent_norm, child_norm)
        else:
            dtw_distance = self._calculate_dtw_distance(parent_norm, child_norm)
        
        # 5. 增强的形态相似度
        shape_similarity = self._calculate_enhanced_shape_similarity(
            parent_norm, child_norm
        )
        
        # 6. 综合相似度得分（使用配置化权重）
        composite_score = (
            self.weights['cosine'] * max(0, cosine_sim) +  # 余弦相似度
            self.weights['correlation'] * max(0, correlation) +  # 相关系数
            self.weights['dtw'] * (1 - min(1, dtw_distance)) +  # DTW距离（转换为相似度）
            self.weights['shape'] * shape_similarity +  # 形态相似度
            self.weights['euclidean'] * (1 - min(1, normalized_euclidean))  # 欧氏距离（转换为相似度）
        )
        
        return {
            'cosine_similarity': float(cosine_sim),
            'correlation': float(correlation),
            'euclidean_distance': float(normalized_euclidean),
            'dtw_distance': float(dtw_distance),
            'shape_similarity': float(shape_similarity),
            'composite_score': float(composite_score)
        }
    
    def _calculate_dtw_distance(self, s1: np.ndarray, s2: np.ndarray, 
                                window: Optional[int] = None) -> float:
        """
        计算动态时间规整(DTW)距离（标准版本）
        
        Args:
            s1: 第一个序列
            s2: 第二个序列
            window: 窗口大小限制（None表示无限制）
            
        Returns:
            归一化的DTW距离 (0-1)
        """
        n, m = len(s1), len(s2)
        
        # 使用配置的窗口大小，如果没有配置则使用序列长度的20%
        if window is None:
            if self.dtw_window_size is not None:
                window = self.dtw_window_size
            else:
                window = max(n, m) // 5
        
        # 初始化DTW矩阵
        dtw_matrix = np.full((n + 1, m + 1), np.inf)
        dtw_matrix[0, 0] = 0
        
        # 计算DTW
        for i in range(1, n + 1):
            # 应用窗口约束
            start_j = max(1, i - window)
            end_j = min(m + 1, i + window + 1)
            
            for j in range(start_j, end_j):
                cost = abs(s1[i-1] - s2[j-1])
                dtw_matrix[i, j] = cost + min(
                    dtw_matrix[i-1, j],      # 插入
                    dtw_matrix[i, j-1],      # 删除
                    dtw_matrix[i-1, j-1]     # 匹配
                )
        
        # 归一化距离
        dtw_distance = dtw_matrix[n, m] / (n + m)
        
        return float(dtw_distance)
    
    def _calculate_soft_dtw_distance(self, s1: np.ndarray, s2: np.ndarray) -> float:
        """
        计算Soft-DTW距离（可微分版本）
        
        Soft-DTW使用平滑最小值操作，使得DTW距离可微分，
        更适合梯度优化和机器学习应用。
        
        Args:
            s1: 第一个序列
            s2: 第二个序列
            
        Returns:
            归一化的Soft-DTW距离 (0-1)
        """
        try:
            from tslearn.metrics import soft_dtw
            
            # 将序列reshape为tslearn期望的格式 (n_samples, n_features)
            s1_reshaped = s1.reshape(-1, 1)
            s2_reshaped = s2.reshape(-1, 1)
            
            # 计算Soft-DTW距离
            # gamma参数控制平滑程度：gamma越小越接近标准DTW
            distance = soft_dtw(s1_reshaped, s2_reshaped, gamma=self.dtw_gamma)
            
            # 归一化距离
            n, m = len(s1), len(s2)
            normalized_distance = distance / (n + m)
            
            return float(normalized_distance)
            
        except Exception as e:
            # 如果Soft-DTW计算失败，回退到标准DTW
            self.logger.warning(f"Soft-DTW计算失败，回退到标准DTW: {str(e)}")
            return self._calculate_dtw_distance(s1, s2)
    
    def _calculate_enhanced_shape_similarity(self, s1: np.ndarray, s2: np.ndarray) -> float:
        """
        计算增强的形态相似度（考虑转折点位置、幅度和方向）
        
        Args:
            s1: 第一个序列
            s2: 第二个序列
            
        Returns:
            形态相似度 (0-1)
        """
        def find_turning_points_with_info(series):
            """找到转折点及其信息"""
            points = []
            for i in range(1, len(series) - 1):
                if series[i] > series[i-1] and series[i] > series[i+1]:
                    # 峰值
                    amplitude = series[i] - min(series[i-1], series[i+1])
                    points.append({
                        'position': i,
                        'type': 'peak',
                        'value': series[i],
                        'amplitude': amplitude
                    })
                elif series[i] < series[i-1] and series[i] < series[i+1]:
                    # 谷值
                    amplitude = max(series[i-1], series[i+1]) - series[i]
                    points.append({
                        'position': i,
                        'type': 'trough',
                        'value': series[i],
                        'amplitude': amplitude
                    })
            return points
        
        tp1 = find_turning_points_with_info(s1)
        tp2 = find_turning_points_with_info(s2)
        
        if not tp1 or not tp2:
            return 0.0
        
        # 1. 位置相似度
        tp1_positions = np.array([p['position'] for p in tp1]) / len(s1)
        tp2_positions = np.array([p['position'] for p in tp2]) / len(s2)
        
        min_len = min(len(tp1_positions), len(tp2_positions))
        if min_len == 0:
            return 0.0
        
        position_distances = []
        for p1 in tp1_positions[:min_len]:
            min_dist = min(abs(p1 - p2) for p2 in tp2_positions)
            position_distances.append(min_dist)
        
        position_similarity = 1.0 / (1.0 + np.mean(position_distances))
        
        # 2. 类型相似度（峰谷匹配）
        tp1_types = [p['type'] for p in tp1[:min_len]]
        tp2_types = [p['type'] for p in tp2[:min_len]]
        type_matches = sum(1 for t1, t2 in zip(tp1_types, tp2_types) if t1 == t2)
        type_similarity = type_matches / min_len if min_len > 0 else 0.0
        
        # 3. 幅度相似度
        tp1_amplitudes = np.array([p['amplitude'] for p in tp1[:min_len]])
        tp2_amplitudes = np.array([p['amplitude'] for p in tp2[:min_len]])
        
        if len(tp1_amplitudes) > 0 and len(tp2_amplitudes) > 0:
            # 归一化幅度
            tp1_amp_norm = tp1_amplitudes / (np.max(tp1_amplitudes) + 1e-10)
            tp2_amp_norm = tp2_amplitudes / (np.max(tp2_amplitudes) + 1e-10)
            
            amplitude_diff = np.mean(np.abs(tp1_amp_norm - tp2_amp_norm))
            amplitude_similarity = 1.0 / (1.0 + amplitude_diff)
        else:
            amplitude_similarity = 0.0
        
        # 4. 趋势相似度（整体方向）
        trend1 = s1[-1] - s1[0]
        trend2 = s2[-1] - s2[0]
        trend_similarity = 1.0 if (trend1 * trend2 >= 0) else 0.5  # 同向为1，异向为0.5
        
        # 综合相似度（加权平均）
        shape_similarity = (
            0.35 * position_similarity +
            0.25 * type_similarity +
            0.25 * amplitude_similarity +
            0.15 * trend_similarity
        )
        
        return float(shape_similarity)
    
    def _calculate_shape_similarity(self, s1: np.ndarray, s2: np.ndarray) -> float:
        """
        计算形态相似度（基于转折点）- 保留用于向后兼容
        
        Args:
            s1: 第一个序列
            s2: 第二个序列
            
        Returns:
            形态相似度 (0-1)
        """
        return self._calculate_enhanced_shape_similarity(s1, s2)
    
    def validate_nested_relationships(self, 
                                     nested_indices: Dict[str, Dict],
                                     units_dict: Dict[str, List[FractalUnit]]) -> Dict:
        """
        验证所有嵌套关系
        
        Args:
            nested_indices: 嵌套索引字典
            units_dict: 单元字典
            
        Returns:
            验证结果字典
        """
        self.logger.info("="*60)
        self.logger.info(f"验证嵌套关系 - {len(nested_indices)}个尺度对")
        self.logger.info("="*60)
        
        all_results = {}
        
        for key, index_data in nested_indices.items():
            parent_scale = index_data['parent_scale']
            child_scale = index_data['child_scale']
            relationships = index_data['relationships']
            
            self.logger.info(f"\n【{parent_scale} -> {child_scale}】验证")
            self.logger.info(f"  嵌套关系: {len(relationships)}个父单元")
            
            # 创建单元ID到单元的映射
            parent_units_map = {u.unit_id: u for u in units_dict.get(parent_scale, [])}
            child_units_map = {u.unit_id: u for u in units_dict.get(child_scale, [])}
            
            results = []
            
            # 统计位置组信息
            total_position_stats = {
                'early': {'parent_count': 0, 'child_count': 0, 'valid_groups': 0},
                'mid': {'parent_count': 0, 'child_count': 0, 'valid_groups': 0},
                'late': {'parent_count': 0, 'child_count': 0, 'valid_groups': 0}
            }
            
            for parent_id, children_info in relationships.items():
                parent_unit = parent_units_map.get(parent_id)
                if not parent_unit:
                    continue
                
                # 按相对位置分组子单元
                position_groups = {
                    'early': [],
                    'mid': [],
                    'late': []
                }
                
                for child_info in children_info:
                    child_id = child_info['child_unit_id']
                    position = child_info['relative_position']
                    
                    child_unit = child_units_map.get(child_id)
                    if not child_unit:
                        continue
                    
                    if position < 0.4:
                        position_groups['early'].append((child_unit, position))
                    elif position < 0.6:
                        position_groups['mid'].append((child_unit, position))
                    else:
                        position_groups['late'].append((child_unit, position))
                
                # 统计位置组信息
                for group_name, group_units in position_groups.items():
                    if len(group_units) > 0:
                        total_position_stats[group_name]['parent_count'] += 1
                        total_position_stats[group_name]['child_count'] += len(group_units)
                        
                        if len(group_units) >= self.min_child_count:
                            total_position_stats[group_name]['valid_groups'] += 1
                
                # 对每个位置组的每个子单元单独验证
                for group_name, group_units in position_groups.items():
                    if len(group_units) == 0:
                        continue
                    
                    # 对每个子单元单独计算相似度
                    for child_unit, position in group_units:
                        similarity = self._calculate_similarity_single(parent_unit, child_unit)
                        
                        if similarity:
                            result = {
                                'parent_id': parent_id,
                                'parent_quality': parent_unit.quality_score,
                                'child_id': child_unit.unit_id,
                                'child_quality': child_unit.quality_score,
                                'position_group': group_name,
                                'relative_position': position,
                                'similarity_metrics': similarity
                            }
                            results.append(result)
            
            # 输出位置组统计
            self.logger.info(f"  位置分布:")
            position_names = {'early': 'Early', 'mid': 'Mid', 'late': 'Late'}
            for group_name in ['early', 'mid', 'late']:
                stats = total_position_stats[group_name]
                self.logger.info(f"    - {position_names[group_name]:5s}: "
                               f"{stats['valid_groups']:4d}组 "
                               f"({stats['child_count']:5d}个子单元)")
            
            # 分析结果
            if results:
                analysis = self._analyze_results(results, parent_scale, child_scale)
                all_results[key] = analysis
        
        self.logger.info("\n" + "="*60)
        self.logger.info("验证完成")
        self.logger.info("="*60)
        
        return all_results
    
    def _analyze_results(self, results: List[Dict], 
                        parent_scale: str, child_scale: str) -> Dict:
        """
        分析验证结果（增强版）
        
        Args:
            results: 验证结果列表
            parent_scale: 父尺度
            child_scale: 子尺度
            
        Returns:
            分析结果字典
        """
        if not results:
            return {'error': '没有验证结果'}
        
        # 提取各项指标
        cosine_sims = [r['similarity_metrics']['cosine_similarity'] for r in results]
        correlations = [r['similarity_metrics']['correlation'] for r in results]
        shape_sims = [r['similarity_metrics']['shape_similarity'] for r in results]
        dtw_dists = [r['similarity_metrics'].get('dtw_distance', 0) for r in results]
        euclidean_dists = [r['similarity_metrics'].get('euclidean_distance', 0) for r in results]
        composite_scores = [r['similarity_metrics'].get('composite_score', 0) for r in results]
        
        # 详细统计分析函数
        def calc_detailed_stats(data):
            return {
                'mean': float(np.mean(data)),
                'std': float(np.std(data)),
                'min': float(np.min(data)),
                'max': float(np.max(data)),
                'median': float(np.median(data)),
                'q25': float(np.percentile(data, 25)),
                'q75': float(np.percentile(data, 75))
            }
        
        # 基础统计
        analysis = {
            'parent_scale': parent_scale,
            'child_scale': child_scale,
            'total_validations': len(results),
            'cosine_similarity': calc_detailed_stats(cosine_sims),
            'correlation': calc_detailed_stats(correlations),
            'shape_similarity': calc_detailed_stats(shape_sims),
            'dtw_distance': calc_detailed_stats(dtw_dists),
            'euclidean_distance': calc_detailed_stats(euclidean_dists),
            'composite_score': calc_detailed_stats(composite_scores)
        }
        
        # 按位置分组统计
        position_stats = {}
        for pos_group in ['early', 'mid', 'late']:
            group_results = [r for r in results if r['position_group'] == pos_group]
            if group_results:
                group_composite = [r['similarity_metrics'].get('composite_score', 0) 
                                  for r in group_results]
                position_stats[pos_group] = {
                    'count': len(group_results),
                    'avg_composite_score': float(np.mean(group_composite))
                }
        
        analysis['position_statistics'] = position_stats
        
        # 改进的自相似性评估（使用综合得分）
        avg_composite = analysis['composite_score']['mean']
        avg_shape = analysis['shape_similarity']['mean']
        
        if avg_composite > 0.75 and avg_shape > 0.7:
            assessment = "强自相似性"
            confidence = "高"
        elif avg_composite > 0.55 and avg_shape > 0.5:
            assessment = "中等自相似性"
            confidence = "中"
        else:
            assessment = "弱自相似性"
            confidence = "低"
        
        analysis['self_similarity_assessment'] = {
            'level': assessment,
            'confidence': confidence
        }
        
        # 生成最佳匹配列表（Top 10）
        sorted_results = sorted(results, 
                               key=lambda x: x['similarity_metrics'].get('composite_score', 0),
                               reverse=True)
        
        top_matches = []
        for r in sorted_results[:10]:
            top_matches.append({
                'parent_id': r['parent_id'],
                'position_group': r['position_group'],
                'composite_score': r['similarity_metrics'].get('composite_score', 0),
                'cosine_similarity': r['similarity_metrics']['cosine_similarity'],
                'shape_similarity': r['similarity_metrics']['shape_similarity']
            })
        
        analysis['top_matches'] = top_matches
        
        # 使用配置中的阈值
        high_similarity_threshold = self.similarity_threshold
        high_sim_results = [r for r in results if r['similarity_metrics']['composite_score'] >= high_similarity_threshold]
        
        # 按父单元分组统计
        parent_high_sim_count = {}
        for r in high_sim_results:
            parent_id = r['parent_id']
            parent_high_sim_count[parent_id] = parent_high_sim_count.get(parent_id, 0) + 1
        
        # 计算各因子的加权贡献（使用配置化权重）
        cosine_contrib = [self.weights['cosine'] * max(0, r['similarity_metrics']['cosine_similarity']) for r in results]
        corr_contrib = [self.weights['correlation'] * max(0, r['similarity_metrics']['correlation']) for r in results]
        dtw_contrib = [self.weights['dtw'] * (1 - min(1, r['similarity_metrics']['dtw_distance'])) for r in results]
        shape_contrib = [self.weights['shape'] * r['similarity_metrics']['shape_similarity'] for r in results]
        eucl_contrib = [self.weights['euclidean'] * (1 - min(1, r['similarity_metrics']['euclidean_distance'])) for r in results]
        
        # 打印详细摘要
        self.logger.info(f"\n  相似度指标 (基于 {len(results)} 个父-子单元对):")
        self.logger.info(f"    ✓ 综合相似度: {avg_composite:.4f} (±{analysis['composite_score']['std']:.4f})")
        self.logger.info(f"    - 形态相似度: {avg_shape:.4f}")
        self.logger.info(f"    - DTW距离: {analysis['dtw_distance']['mean']:.4f}")
        self.logger.info(f"    - 最佳匹配: {top_matches[0]['composite_score']:.4f}")
        
        # 分数因子统计（带区间分布）
        self.logger.info(f"\n  分数因子贡献统计:")
        
        # 定义区间
        bins = [0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0]
        
        # 余弦相似度
        self.logger.info(f"\n    余弦相似度 ({self.weights['cosine']:.0%}权重):")
        self.logger.info(f"      原始平均: {analysis['cosine_similarity']['mean']:.4f}")
        self.logger.info(f"      加权贡献: {np.mean(cosine_contrib):.4f} ({np.mean(cosine_contrib)/avg_composite*100:.1f}%)")
        hist_cosine, _ = np.histogram(cosine_sims, bins=bins)
        self.logger.info(f"      原始值分布:")
        for i in range(len(bins)-1):
            count = hist_cosine[i]
            if count > 0:
                pct = count/len(results)*100
                bar = '█' * max(1, int(pct / 2))
                self.logger.info(f"        [{bins[i]:.1f}-{bins[i+1]:.1f}): {count:4d} ({pct:4.1f}%) {bar}")
        
        # 相关系数
        self.logger.info(f"\n    相关系数 ({self.weights['correlation']:.0%}权重):")
        self.logger.info(f"      原始平均: {analysis['correlation']['mean']:.4f}")
        self.logger.info(f"      加权贡献: {np.mean(corr_contrib):.4f} ({np.mean(corr_contrib)/avg_composite*100:.1f}%)")
        hist_corr, _ = np.histogram(correlations, bins=bins)
        self.logger.info(f"      原始值分布:")
        for i in range(len(bins)-1):
            count = hist_corr[i]
            if count > 0:
                pct = count/len(results)*100
                bar = '█' * max(1, int(pct / 2))
                self.logger.info(f"        [{bins[i]:.1f}-{bins[i+1]:.1f}): {count:4d} ({pct:4.1f}%) {bar}")
        
        # DTW距离
        self.logger.info(f"\n    DTW距离 ({self.weights['dtw']:.0%}权重):")
        self.logger.info(f"      原始平均: {analysis['dtw_distance']['mean']:.4f}")
        self.logger.info(f"      加权贡献: {np.mean(dtw_contrib):.4f} ({np.mean(dtw_contrib)/avg_composite*100:.1f}%)")
        hist_dtw, _ = np.histogram(dtw_dists, bins=bins)
        self.logger.info(f"      原始值分布:")
        for i in range(len(bins)-1):
            count = hist_dtw[i]
            if count > 0:
                pct = count/len(results)*100
                bar = '█' * max(1, int(pct / 2))
                self.logger.info(f"        [{bins[i]:.1f}-{bins[i+1]:.1f}): {count:4d} ({pct:4.1f}%) {bar}")
        
        # 形态相似度
        self.logger.info(f"\n    形态相似度 ({self.weights['shape']:.0%}权重):")
        self.logger.info(f"      原始平均: {avg_shape:.4f}")
        self.logger.info(f"      加权贡献: {np.mean(shape_contrib):.4f} ({np.mean(shape_contrib)/avg_composite*100:.1f}%)")
        hist_shape, _ = np.histogram(shape_sims, bins=bins)
        self.logger.info(f"      原始值分布:")
        for i in range(len(bins)-1):
            count = hist_shape[i]
            if count > 0:
                pct = count/len(results)*100
                bar = '█' * max(1, int(pct / 2))
                self.logger.info(f"        [{bins[i]:.1f}-{bins[i+1]:.1f}): {count:4d} ({pct:4.1f}%) {bar}")
        
        # 欧氏距离
        self.logger.info(f"\n    欧氏距离 ({self.weights['euclidean']:.0%}权重):")
        self.logger.info(f"      原始平均: {analysis['euclidean_distance']['mean']:.4f}")
        self.logger.info(f"      加权贡献: {np.mean(eucl_contrib):.4f} ({np.mean(eucl_contrib)/avg_composite*100:.1f}%)")
        hist_eucl, _ = np.histogram(euclidean_dists, bins=bins)
        self.logger.info(f"      原始值分布:")
        for i in range(len(bins)-1):
            count = hist_eucl[i]
            if count > 0:
                pct = count/len(results)*100
                bar = '█' * max(1, int(pct / 2))
                self.logger.info(f"        [{bins[i]:.1f}-{bins[i+1]:.1f}): {count:4d} ({pct:4.1f}%) {bar}")
        
        # Composite Score 分布统计
        self.logger.info(f"\n  Composite Score 分布统计:")
        self.logger.info(f"    总对数: {len(results)}")
        self.logger.info(f"\n    基础统计:")
        self.logger.info(f"      平均: {avg_composite:.4f}")
        self.logger.info(f"      中位数: {analysis['composite_score']['median']:.4f}")
        self.logger.info(f"      标准差: {analysis['composite_score']['std']:.4f}")
        self.logger.info(f"      范围: [{analysis['composite_score']['min']:.4f}, {analysis['composite_score']['max']:.4f}]")
        
        # 区间分布 (精度0.1)
        bins = [0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0]
        hist, _ = np.histogram(composite_scores, bins=bins)
        self.logger.info(f"\n    分数区间分布:")
        for i in range(len(bins)-1):
            count = hist[i]
            pct = count/len(results)*100
            bar = '█' * int(pct / 2)  # 每2%一个方块
            self.logger.info(f"      [{bins[i]:.1f}-{bins[i+1]:.1f}): {count:5d} ({pct:5.1f}%) {bar}")
        
        above_threshold = len(high_sim_results)
        self.logger.info(f"\n    高于阈值 (≥{high_similarity_threshold}): {above_threshold} / {len(results)} ({above_threshold/len(results)*100:.1f}%)")
        
        self.logger.info(f"\n  高相似度子单元详情:")
        self.logger.info(f"    涉及父单元: {len(parent_high_sim_count)} 个")
        if parent_high_sim_count:
            avg_high_per_parent = np.mean(list(parent_high_sim_count.values()))
            max_high_per_parent = max(parent_high_sim_count.values())
            self.logger.info(f"    平均每个父单元: {avg_high_per_parent:.1f} 个高相似度子单元")
            self.logger.info(f"    最多: {max_high_per_parent} 个")
        
        self.logger.info(f"\n  评估: {assessment} (置信度: {confidence})")
        
        return analysis
    
    def generate_report(self, validation_results: Dict) -> Dict:
        """
        生成验证报告
        
        Args:
            validation_results: 验证结果字典
            
        Returns:
            报告字典
        """
        timestamp = datetime.now().isoformat()
        
        report = {
            'timestamp': timestamp,
            'validation_results': validation_results,
            'summary': {
                'total_pairs': len(validation_results),
                'strong_similarity_count': sum(
                    1 for r in validation_results.values() 
                    if r.get('self_similarity_assessment', {}).get('level') == '强自相似性'
                ),
                'medium_similarity_count': sum(
                    1 for r in validation_results.values() 
                    if r.get('self_similarity_assessment', {}).get('level') == '中等自相似性'
                ),
                'weak_similarity_count': sum(
                    1 for r in validation_results.values() 
                    if r.get('self_similarity_assessment', {}).get('level') == '弱自相似性'
                )
            }
        }
        
        return report
