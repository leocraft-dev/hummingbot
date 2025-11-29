"""
嵌套索引构建模块

构建不同时间尺度之间的嵌套关系索引
"""

import sys
from pathlib import Path
import pandas as pd
import numpy as np
from typing import Dict, List, Optional

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(project_root))

# 添加父目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from utils.logger import get_logger
from controllers.directional_trading.fractal_modular.fractal_unit_extractor import FractalUnit


class NestedIndexBuilder:
    """嵌套索引构建器"""
    
    def __init__(self, config: dict):
        """
        初始化嵌套索引构建器
        
        Args:
            config: 配置字典
        """
        self.config = config
        self.logger = get_logger('nested_builder')
        
        # 嵌套索引配置
        nested_config = config.get('nested_index', {})
        self.pairs = nested_config.get('pairs', [])
        self.buffer_ratio = nested_config.get('boundary_buffer', 0.1)
        
        self.logger.info("嵌套索引构建器初始化完成")
        self.logger.info(f"  配置的嵌套对: {len(self.pairs)}")
        self.logger.info(f"  边界缓冲比例: {self.buffer_ratio}")
    
    def build_single_index(self, 
                          parent_units: List[FractalUnit],
                          child_units: List[FractalUnit],
                          parent_scale: str,
                          child_scale: str) -> Dict:
        """
        构建单个嵌套关系索引
        
        Args:
            parent_units: 父尺度单元列表
            child_units: 子尺度单元列表
            parent_scale: 父尺度名称
            child_scale: 子尺度名称
            
        Returns:
            嵌套关系字典
        """
        self.logger.info(f"构建 {parent_scale} -> {child_scale} 嵌套索引")
        self.logger.info(f"  父单元: {len(parent_units)}")
        self.logger.info(f"  子单元: {len(child_units)}")
        
        # 检查时间实例
        parent_with_time = sum(1 for u in parent_units if u.time_instances)
        child_with_time = sum(1 for u in child_units if u.time_instances)
        
        self.logger.info(f"  有时间实例的父单元: {parent_with_time}/{len(parent_units)}")
        self.logger.info(f"  有时间实例的子单元: {child_with_time}/{len(child_units)}")
        
        if parent_with_time == 0 or child_with_time == 0:
            self.logger.warning("部分单元没有时间实例，无法构建索引")
            return {}
        
        # 添加诊断信息：打印样本时间范围
        try:
            sample_parent = next(u for u in parent_units if u.time_instances)
            sample_child = next(u for u in child_units if u.time_instances)
            
            self.logger.info(f"\n  === 时间范围诊断 ===")
            self.logger.info(f"  样本父窗口:")
            self.logger.info(f"    时间范围: {sample_parent.time_instances[0].start_time} - {sample_parent.time_instances[0].end_time}")
            self.logger.info(f"    时长: {sample_parent.time_instances[0].duration_seconds:.0f}秒 ({sample_parent.time_instances[0].duration_seconds/60:.1f}分钟)")
            self.logger.info(f"  样本子窗口:")
            self.logger.info(f"    时间范围: {sample_child.time_instances[0].start_time} - {sample_child.time_instances[0].end_time}")
            self.logger.info(f"    时长: {sample_child.time_instances[0].duration_seconds:.0f}秒 ({sample_child.time_instances[0].duration_seconds/60:.1f}分钟)")
            self.logger.info(f"  边界缓冲: {self.buffer_ratio*100:.0f}%")
            self.logger.info(f"  父窗口需要的最小缓冲: {sample_parent.time_instances[0].duration_seconds * self.buffer_ratio:.0f}秒 (每边)")
            self.logger.info(f"  ==================\n")
        except Exception as e:
            self.logger.debug(f"无法打印样本时间范围: {e}")
        
        # 构建嵌套关系
        relationships = {}
        total_checks = 0
        successful_contains = 0
        
        for parent in parent_units:
            if not parent.time_instances:
                continue
            
            nested_children = []
            
            # 遍历父单元的每个时间实例
            for parent_time_inst in parent.time_instances:
                
                # 查找所有子单元
                for child in child_units:
                    if not child.time_instances:
                        continue
                    
                    # 检查子单元的每个时间实例
                    for child_time_inst in child.time_instances:
                        total_checks += 1
                        
                        # 判断是否被包含
                        if parent_time_inst.contains(child_time_inst, self.buffer_ratio):
                            successful_contains += 1
                            position = parent_time_inst.relative_position(child_time_inst)
                            
                            nested_children.append({
                                'child_unit_id': child.unit_id,
                                'child_time_instance': child_time_inst,
                                'parent_time_instance': parent_time_inst,
                                'relative_position': position
                            })
            
            if nested_children:
                relationships[parent.unit_id] = nested_children
        
        # 统计信息
        self.logger.info(f"\n  === 嵌套检查统计 ===")
        self.logger.info(f"  总检查次数: {total_checks}")
        self.logger.info(f"  成功包含次数: {successful_contains}")
        if total_checks > 0:
            self.logger.info(f"  包含成功率: {successful_contains/total_checks*100:.2f}%")
        
        if relationships:
            children_counts = [len(children) for children in relationships.values()]
            positions = []
            for children in relationships.values():
                positions.extend([c['relative_position'] for c in children])
            
            self.logger.info(f"  找到 {len(relationships)} 个父单元有嵌套关系")
            self.logger.info(f"  总嵌套对: {sum(children_counts)}")
            self.logger.info(f"  平均每个父单元: {np.mean(children_counts):.1f} 个子单元")
        else:
            self.logger.warning("  未找到任何嵌套关系")
            self.logger.warning("  可能原因:")
            self.logger.warning("    1. 时间窗口不对齐（滑动窗口步长导致）")
            self.logger.warning("    2. 边界缓冲比例过大")
            self.logger.warning("    3. 子窗口时长接近或超过父窗口时长")
        self.logger.info(f"  ==================\n")
        
        return relationships
    
    def build_all_indices(self, 
                         units_dict: Dict[str, List[FractalUnit]]) -> Dict[str, Dict]:
        """
        构建所有配置的嵌套索引
        
        Args:
            units_dict: {timeframe: [units]} 字典
            
        Returns:
            {f"{parent}_{child}": relationships} 字典
        """
        self.logger.info("="*60)
        self.logger.info("构建所有嵌套索引")
        self.logger.info("="*60)
        
        # 添加诊断：打印输入数据信息
        self.logger.info(f"\n输入数据概览:")
        self.logger.info(f"  可用时间尺度: {list(units_dict.keys())}")
        for tf, units in units_dict.items():
            self.logger.info(f"  {tf}: {len(units)} 个单元")
            if units:
                with_time = sum(1 for u in units if hasattr(u, 'time_instances') and u.time_instances)
                self.logger.info(f"    其中有时间实例的: {with_time}")
        self.logger.info(f"  配置的嵌套对数: {len(self.pairs)}")
        for pair in self.pairs:
            self.logger.info(f"    {pair['parent']} -> {pair['child']}")
        self.logger.info("")
        
        all_indices = {}
        
        for pair in self.pairs:
            parent_scale = pair['parent']
            child_scale = pair['child']
            
            self.logger.info(f"\n处理嵌套对: {parent_scale} -> {child_scale}")
            
            # 检查时间尺度是否存在
            if parent_scale not in units_dict:
                self.logger.warning(f"  跳过: 没有{parent_scale}数据")
                continue
            
            if child_scale not in units_dict:
                self.logger.warning(f"  跳过: 没有{child_scale}数据")
                continue
            
            self.logger.info(f"  {parent_scale}单元数: {len(units_dict[parent_scale])}")
            self.logger.info(f"  {child_scale}单元数: {len(units_dict[child_scale])}")
            
            # 构建索引
            relationships = self.build_single_index(
                units_dict[parent_scale],
                units_dict[child_scale],
                parent_scale,
                child_scale
            )
            
            if relationships:
                key = f"{parent_scale}_{child_scale}"
                all_indices[key] = {
                    'parent_scale': parent_scale,
                    'child_scale': child_scale,
                    'relationships': relationships,
                    'statistics': self._calculate_statistics(relationships)
                }
        
        self.logger.info("\n" + "="*60)
        self.logger.info("索引构建完成")
        self.logger.info(f"成功构建 {len(all_indices)}/{len(self.pairs)} 个索引")
        self.logger.info("="*60)
        
        return all_indices
    
    def _calculate_statistics(self, relationships: Dict) -> Dict:
        """
        计算嵌套关系统计信息
        
        Args:
            relationships: 嵌套关系字典
            
        Returns:
            统计信息字典
        """
        if not relationships:
            return {}
        
        children_counts = [len(children) for children in relationships.values()]
        positions = []
        for children in relationships.values():
            positions.extend([c['relative_position'] for c in children])
        
        return {
            'total_parent_units': len(relationships),
            'total_nested_pairs': sum(children_counts),
            'avg_children_per_parent': float(np.mean(children_counts)),
            'max_children_per_parent': int(max(children_counts)),
            'min_children_per_parent': int(min(children_counts)),
            'position_distribution': {
                'early': int(sum(1 for p in positions if p < 0.4)),
                'mid': int(sum(1 for p in positions if 0.4 <= p < 0.6)),
                'late': int(sum(1 for p in positions if p >= 0.6))
            }
        }
    
    def export_to_json(self, relationships: Dict, 
                      parent_scale: str, child_scale: str) -> Dict:
        """
        将嵌套关系导出为JSON格式
        
        Args:
            relationships: 嵌套关系字典
            parent_scale: 父尺度
            child_scale: 子尺度
            
        Returns:
            可序列化的字典
        """
        export_data = {
            'parent_scale': parent_scale,
            'child_scale': child_scale,
            'buffer_ratio': self.buffer_ratio,
            'statistics': self._calculate_statistics(relationships),
            'relationships': {}
        }
        
        for parent_id, children in relationships.items():
            export_data['relationships'][parent_id] = [
                {
                    'child_unit_id': c['child_unit_id'],
                    'relative_position': float(c['relative_position']),
                    'parent_time': {
                        'start': c['parent_time_instance'].start_time.isoformat(),
                        'end': c['parent_time_instance'].end_time.isoformat()
                    },
                    'child_time': {
                        'start': c['child_time_instance'].start_time.isoformat(),
                        'end': c['child_time_instance'].end_time.isoformat()
                    }
                }
                for c in children
            ]
        
        return export_data
    
    def get_nested_children(self, relationships: Dict, 
                           parent_unit_id: str) -> List[Dict]:
        """
        获取指定父单元的所有嵌套子单元
        
        Args:
            relationships: 嵌套关系字典
            parent_unit_id: 父单元ID
            
        Returns:
            子单元信息列表
        """
        return relationships.get(parent_unit_id, [])
