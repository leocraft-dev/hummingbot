"""
Cross-Scale Fractal Analysis Script (From Library)

直接从模式库加载已有单元数据进行跨尺度分形自相似性分析。
不需要重新拉取K线数据。
"""

import sys
import os
from pathlib import Path
import logging
from datetime import datetime
import json

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from controllers.directional_trading.fractal_modular.fractal_pattern_library import FractalPatternLibrary
from controllers.directional_trading.fractal_modular.cross_scale_pair_analyzer import CrossScalePairAnalyzer


# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class CrossScaleAnalysisFromLibrary:
    """
    从模式库加载数据进行跨尺度分形分析。
    """
    
    def __init__(self, config: dict = None):
        """
        Initialize the analysis.
        
        Args:
            config: Configuration dictionary
        """
        if config is None:
            config = {}
        
        self.config = {
            'library_path': config.get('library_path', 'data/fractal_library'),
            'parent_timeframe': config.get('parent_timeframe', '5m'),
            'child_timeframe': config.get('child_timeframe', '1m'),
            'min_quality_score': config.get('min_quality_score', 0.3),
            'output_dir': config.get('output_dir', 'data/cross_scale_analysis'),
        }
        
        # Create output directory
        os.makedirs(self.config['output_dir'], exist_ok=True)
        
        # Initialize components
        self.library = FractalPatternLibrary(storage_path=self.config['library_path'])
        self.pair_analyzer = CrossScalePairAnalyzer({
            'parent_timeframe': self.config['parent_timeframe'],
            'child_timeframe': self.config['child_timeframe'],
            'expected_child_count': 5,
            'similarity_threshold': 0.6,
            'significance_level': 0.05
        })
    
    def load_units_from_library(self):
        """从模式库加载单元数据。"""
        logger.info("从模式库加载单元数据...")
        
        # 获取库统计信息
        stats = self.library.get_statistics()
        logger.info(f"模式库统计: {json.dumps(stats, indent=2, ensure_ascii=False)}")
        
        # 加载指定时间周期的单元
        parent_units = self.library.get_units(
            timeframe=self.config['parent_timeframe'],
            min_quality=self.config['min_quality_score']
        )
        
        child_units = self.library.get_units(
            timeframe=self.config['child_timeframe'],
            min_quality=self.config['min_quality_score']
        )
        
        logger.info(f"加载 {self.config['parent_timeframe']} 单元: {len(parent_units)} 个")
        logger.info(f"加载 {self.config['child_timeframe']} 单元: {len(child_units)} 个")
        
        if parent_units:
            avg_quality = sum(u.quality_score for u in parent_units) / len(parent_units)
            logger.info(f"{self.config['parent_timeframe']} 平均质量分数: {avg_quality:.3f}")
        
        if child_units:
            avg_quality = sum(u.quality_score for u in child_units) / len(child_units)
            logger.info(f"{self.config['child_timeframe']} 平均质量分数: {avg_quality:.3f}")
        
        units_by_timeframe = {
            self.config['parent_timeframe']: parent_units,
            self.config['child_timeframe']: child_units
        }
        
        return units_by_timeframe
    
    def analyze_cross_scale_similarity(self, units_by_timeframe):
        """分析跨尺度相似性。"""
        logger.info("分析跨尺度相似性...")
        
        # 构建配对
        pairs = self.pair_analyzer.build_pairs_from_units(units_by_timeframe)
        logger.info(f"构建了 {len(pairs)} 个跨尺度配对")
        
        if not pairs:
            logger.warning("未能创建配对，无法进行分析。")
            return None
        
        # 生成统计报告
        report = self.pair_analyzer.generate_statistics_report()
        
        return report
    
    def _convert_to_json_serializable(self, obj):
        """
        递归转换对象为JSON可序列化的格式。
        处理numpy类型、布尔值等。
        """
        import numpy as np
        
        if isinstance(obj, dict):
            return {key: self._convert_to_json_serializable(value) for key, value in obj.items()}
        elif isinstance(obj, list):
            return [self._convert_to_json_serializable(item) for item in obj]
        elif isinstance(obj, (np.integer, np.int64, np.int32)):
            return int(obj)
        elif isinstance(obj, (np.floating, np.float64, np.float32)):
            return float(obj)
        elif isinstance(obj, (np.bool_, bool)):
            return bool(obj)
        elif isinstance(obj, np.ndarray):
            return obj.tolist()
        else:
            return obj
    
    def save_results(self, report, units_by_timeframe):
        """保存分析结果。"""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        # 转换报告中的numpy类型为Python原生类型
        report = self._convert_to_json_serializable(report)
        
        # 保存主报告
        report_path = os.path.join(
            self.config['output_dir'],
            f'cross_scale_report_{timestamp}.json'
        )
        
        with open(report_path, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
        
        logger.info(f"报告已保存至: {report_path}")
        
        # 保存顶级配对
        top_pairs = self.pair_analyzer.get_top_pairs(n=20, metric='overall')
        
        pairs_data = {
            'timestamp': timestamp,
            'config': self.config,
            'top_pairs': [pair.to_dict() for pair in top_pairs]
        }
        
        # 转换为JSON可序列化格式
        pairs_data = self._convert_to_json_serializable(pairs_data)
        
        pairs_path = os.path.join(
            self.config['output_dir'],
            f'top_pairs_{timestamp}.json'
        )
        
        with open(pairs_path, 'w', encoding='utf-8') as f:
            json.dump(pairs_data, f, indent=2, ensure_ascii=False)
        
        logger.info(f"顶级配对已保存至: {pairs_path}")
        
        # 保存单元统计
        unit_stats = {
            'timestamp': timestamp,
            'timeframes': {}
        }
        
        for timeframe, units in units_by_timeframe.items():
            if units:
                unit_stats['timeframes'][timeframe] = {
                    'count': len(units),
                    'avg_quality': sum(u.quality_score for u in units) / len(units),
                    'quality_distribution': {
                        'min': min(u.quality_score for u in units),
                        'max': max(u.quality_score for u in units),
                        'median': sorted([u.quality_score for u in units])[len(units)//2]
                    }
                }
        
        stats_path = os.path.join(
            self.config['output_dir'],
            f'unit_stats_{timestamp}.json'
        )
        
        with open(stats_path, 'w', encoding='utf-8') as f:
            json.dump(unit_stats, f, indent=2, ensure_ascii=False)
        
        logger.info(f"单元统计已保存至: {stats_path}")
        
        return report_path
    
    def print_summary(self, report):
        """打印分析摘要到控制台。"""
        print("\n" + "="*80)
        print("跨尺度分形自相似性分析报告")
        print("="*80)
        
        if 'error' in report:
            print(f"\n错误: {report['error']}")
            return
        
        # 配置信息
        print(f"\n配置信息:")
        print(f"  模式库路径: {self.config['library_path']}")
        print(f"  父时间周期: {self.config['parent_timeframe']}")
        print(f"  子时间周期: {self.config['child_timeframe']}")
        print(f"  最小质量分数: {self.config['min_quality_score']}")
        
        # 配对统计
        pair_stats = report['pair_statistics']
        print(f"\n配对统计:")
        print(f"  总配对数: {pair_stats['total_pairs']}")
        print(f"  显著配对数: {pair_stats['significant_pairs']}")
        print(f"  显著比例: {pair_stats['significance_ratio']:.2%}")
        
        # 相似度统计
        sim_stats = report['similarity_statistics']
        print(f"\n相似度统计:")
        print(f"  形态相似度: {sim_stats['shape']['mean']:.3f} ± {sim_stats['shape']['std']:.3f}")
        print(f"  趋势相似度: {sim_stats['trend']['mean']:.3f} ± {sim_stats['trend']['std']:.3f}")
        print(f"  波动率相似度: {sim_stats['volatility']['mean']:.3f} ± {sim_stats['volatility']['std']:.3f}")
        print(f"  技术指标相似度: {sim_stats['technical']['mean']:.3f} ± {sim_stats['technical']['std']:.3f}")
        print(f"  分形指标相似度: {sim_stats['fractal']['mean']:.3f} ± {sim_stats['fractal']['std']:.3f}")
        print(f"  综合相似度: {sim_stats['overall']['mean']:.3f} ± {sim_stats['overall']['std']:.3f}")
        
        # 随机基准
        baseline = report['random_baseline']
        print(f"\n随机基准:")
        print(f"  平均值: {baseline['mean']:.3f}")
        print(f"  标准差: {baseline['std']:.3f}")
        print(f"  中位数: {baseline['median']:.3f}")
        
        # 显著性检验
        sig_test = report['significance_test']
        print(f"\n显著性检验:")
        print(f"  p值: {sig_test['p_value']:.4f}")
        print(f"  是否显著: {'是' if sig_test['is_significant'] else '否'}")
        print(f"  显著性水平: {sig_test['significance_level']}")
        print(f"  解释: {sig_test['interpretation']}")
        
        # 分形属性评估
        fractal = report['fractal_assessment']
        print(f"\n分形属性评估:")
        print(f"  具有分形属性: {'是' if fractal['has_fractal_properties'] else '否'}")
        print(f"  置信度: {fractal['confidence']:.3f}")
        print(f"  平均综合相似度: {fractal['average_overall_similarity']:.3f}")
        print(f"  平均分形相似度: {fractal['average_fractal_similarity']:.3f}")
        print(f"\n建议:")
        print(f"  {fractal['recommendation']}")
        
        print("\n" + "="*80)
    
    def run(self):
        """运行完整的分析流程。"""
        try:
            # 步骤 1: 从模式库加载单元
            units_by_timeframe = self.load_units_from_library()
            
            if not units_by_timeframe:
                logger.error("未能从模式库加载数据。终止分析。")
                return None
            
            # 检查是否有足够的单元
            parent_tf = self.config['parent_timeframe']
            child_tf = self.config['child_timeframe']
            
            if parent_tf not in units_by_timeframe or child_tf not in units_by_timeframe:
                logger.error("缺少必需的时间周期数据。终止分析。")
                return None
            
            if len(units_by_timeframe[child_tf]) < 5 or len(units_by_timeframe[parent_tf]) < 1:
                logger.error(f"单元数量不足。需要至少1个{parent_tf}单元和5个{child_tf}单元。")
                logger.error(f"当前: {parent_tf}={len(units_by_timeframe[parent_tf])}, {child_tf}={len(units_by_timeframe[child_tf])}")
                return None
            
            # 步骤 2: 分析跨尺度相似性
            report = self.analyze_cross_scale_similarity(units_by_timeframe)
            
            if report is None:
                logger.error("分析失败。未生成报告。")
                return None
            
            # 步骤 3: 保存结果
            report_path = self.save_results(report, units_by_timeframe)
            
            # 步骤 4: 打印摘要
            self.print_summary(report)
            
            logger.info("分析成功完成！")
            return report_path
            
        except Exception as e:
            logger.error(f"分析过程中出错: {str(e)}", exc_info=True)
            return None


def main():
    """主入口点。"""
    # 配置
    config = {
        'library_path': 'data/fractal_library',  # 模式库路径
        'parent_timeframe': '5m',                # 父时间周期
        'child_timeframe': '1m',                 # 子时间周期
        'min_quality_score': 0.3,                # 最小质量分数
        'output_dir': 'data/cross_scale_analysis'  # 输出目录
    }
    
    # 运行分析
    analysis = CrossScaleAnalysisFromLibrary(config)
    report_path = analysis.run()
    
    if report_path:
        print(f"\n✓ 分析完成！报告已保存至: {report_path}")
    else:
        print("\n✗ 分析失败，请查看日志了解详情。")
        print("\n提示: 请确保已经运行过历史数据学习脚本，模式库中有足够的单元数据。")
        print("     可以运行: python tools/fractal_learning/learn_from_history.py")


if __name__ == '__main__':
    main()
