#!/usr/bin/env python3
"""
分形模式学习主控脚本

统一的流程管理，支持单步执行和完整流程
"""

import sys
import asyncio
import argparse
from pathlib import Path
from datetime import datetime

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from utils.config_loader import ConfigLoader
from utils.logger import setup_logger
from modules import (
    DataFetcher,
    UnitExtractor,
    NestedIndexBuilder,
    Validator,
    LibraryManager
)


class FractalPipeline:
    """分形学习流水线"""
    
    def __init__(self, config_path: str):
        """
        初始化流水线
        
        Args:
            config_path: 配置文件路径
        """
        # 加载配置
        self.config = ConfigLoader.load(config_path)
        
        # 设置日志
        self.logger = setup_logger('fractal_pipeline', self.config)
        
        # 初始化模块
        self.data_fetcher = DataFetcher(self.config)
        self.unit_extractor = UnitExtractor(self.config)
        self.nested_builder = NestedIndexBuilder(self.config)
        self.validator = Validator(self.config)
        self.library_manager = LibraryManager(self.config)
        
        self.logger.info("="*60)
        self.logger.info("分形模式学习流水线初始化完成")
        self.logger.info("="*60)
    
    async def step_1_fetch_data(self, incremental: bool = False) -> bool:
        """
        步骤1: 拉取历史数据
        
        Args:
            incremental: 是否增量拉取（命令行参数，如果为False则使用config中的设置）
            
        Returns:
            是否成功
        """
        self.logger.info("\n" + "="*60)
        self.logger.info("步骤 1/5: 拉取历史数据")
        self.logger.info("="*60)
        
        try:
            # 确定是否使用增量模式：命令行参数优先，否则使用config
            use_incremental = incremental or self.config['data_source'].get('incremental', False)
            
            self.logger.info(f"增量模式: {'是' if use_incremental else '否'}")
            if use_incremental:
                self.logger.info("  (将尝试加载已有数据并合并新数据)")
            else:
                self.logger.info("  (将全量拉取数据)")
            
            # 加载已有数据（用于增量拉取）
            existing_data = None
            if use_incremental:
                existing_data = self.library_manager.load_raw_data()
                if existing_data:
                    self.logger.info(f"  已加载 {len(existing_data)} 个时间尺度的已有数据")
                else:
                    self.logger.info("  未找到已有数据，将执行全量拉取")
            
            # 拉取数据
            data_dict = await self.data_fetcher.fetch_all_timeframes(
                incremental=use_incremental,
                existing_data=existing_data
            )
            
            if not data_dict:
                self.logger.error("未能拉取到任何数据")
                return False
            
            # 保存数据
            self.library_manager.save_raw_data(data_dict)
            
            self.logger.info("✓ 步骤1完成")
            return True
            
        except Exception as e:
            self.logger.error(f"步骤1失败: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def step_2_extract_units(self) -> bool:
        """
        步骤2: 提取分形单元
        
        Returns:
            是否成功
        """
        self.logger.info("\n" + "="*60)
        self.logger.info("步骤 2/5: 提取分形单元")
        self.logger.info("="*60)
        
        try:
            # 加载原始数据
            data_dict = self.library_manager.load_raw_data()
            
            if not data_dict:
                self.logger.error("没有可用的原始数据")
                return False
            
            # 提取单元
            results = self.unit_extractor.extract_from_multi_timeframe(data_dict)
            
            # 保存完整的FractalUnit对象（用于步骤3和4）
            units_objects = {}
            units_dataframes = {}
            total_units_saved = 0
            
            for timeframe, result in results.items():
                units = result['units']
                if units:
                    # 保存对象列表
                    units_objects[timeframe] = units
                    # 同时保存DataFrame格式（用于分析）
                    df = self.unit_extractor.convert_units_to_dataframe(units)
                    units_dataframes[timeframe] = df
                    total_units_saved += len(units)
                    self.logger.info(f"  {timeframe}: 保存 {len(units)} 个有效单元")
            
            if units_objects:
                # 保存两种格式
                self.library_manager.save_units(units_dataframes)  # DataFrame格式（用于分析）
                self.library_manager.save_units_objects(units_objects)  # 对象格式（用于步骤3和4）
                
                self.logger.info(f"✓ 步骤2完成 - 总共保存 {total_units_saved} 个单元")
                return True
            else:
                self.logger.error("未能提取到任何单元")
                return False
            
        except Exception as e:
            self.logger.error(f"步骤2失败: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def step_3_build_nested_index(self) -> bool:
        """
        步骤3: 构建嵌套索引
        
        Returns:
            是否成功
        """
        self.logger.info("\n" + "="*60)
        self.logger.info("步骤 3/5: 构建嵌套索引")
        self.logger.info("="*60)
        
        try:
            # 从文件加载单元对象（步骤2保存的）
            self.logger.info("加载单元对象（来自步骤2）...")
            units_dict = self.library_manager.load_units_objects()
            
            if not units_dict:
                self.logger.error("没有可用的单元对象，请先运行步骤2")
                return False
            
            self.logger.info(f"已加载 {len(units_dict)} 个时间尺度的单元")
            for tf, units in units_dict.items():
                self.logger.info(f"  {tf}: {len(units)} 个单元")
            
            # 构建嵌套索引
            self.logger.info("\n开始调用 NestedIndexBuilder.build_all_indices()...")
            nested_indices = self.nested_builder.build_all_indices(units_dict)
            self.logger.info(f"build_all_indices() 返回: {len(nested_indices)} 个索引")
            
            if not nested_indices:
                self.logger.warning("未能构建任何嵌套索引")
                return False
            
            # 保存嵌套索引
            for key, index_data in nested_indices.items():
                parent_scale = index_data['parent_scale']
                child_scale = index_data['child_scale']
                
                # 导出为JSON格式
                json_data = self.nested_builder.export_to_json(
                    index_data['relationships'],
                    parent_scale,
                    child_scale
                )
                
                # 保存
                self.library_manager.save_nested_index(
                    json_data, parent_scale, child_scale
                )
            
            self.logger.info("✓ 步骤3完成")
            return True
            
        except Exception as e:
            self.logger.error(f"步骤3失败: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def step_4_validate(self) -> bool:
        """
        步骤4: 验证自相似性
        
        Returns:
            是否成功
        """
        self.logger.info("\n" + "="*60)
        self.logger.info("步骤 4/5: 验证自相似性")
        self.logger.info("="*60)
        
        try:
            # 从文件加载单元对象（步骤2保存的）
            units_dict = self.library_manager.load_units_objects()
            
            if not units_dict:
                self.logger.error("没有可用的单元对象，请先运行步骤2")
                return False
            
            self.logger.info(f"已加载 {len(units_dict)} 个时间尺度的单元")
            for tf, units in units_dict.items():
                self.logger.info(f"  {tf}: {len(units)} 个单元")
            
            # 构建嵌套索引（使用加载的对象）
            nested_indices = self.nested_builder.build_all_indices(units_dict)
            
            if not nested_indices:
                self.logger.error("没有可用的嵌套索引")
                return False
            
            # 执行验证
            validation_results = self.validator.validate_nested_relationships(
                nested_indices, units_dict
            )
            
            if not validation_results:
                self.logger.warning("验证未产生结果")
                return False
            
            # 生成并保存报告
            report = self.validator.generate_report(validation_results)
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            report_name = f"validation_report_{timestamp}"
            self.library_manager.save_validation_report(report, report_name)
            
            self.logger.info("\n✓ 步骤4完成")
            return True
            
        except Exception as e:
            self.logger.error(f"步骤4失败: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def step_5_summary(self):
        """步骤5: 生成摘要"""
        self.logger.info("\n" + "="*60)
        self.logger.info("步骤 5/5: 生成摘要")
        self.logger.info("="*60)
        
        try:
            summary = self.library_manager.get_summary()
            
            self.logger.info("\n数据库摘要:")
            self.logger.info("-" * 60)
            
            # 原始数据
            if summary.get('raw_data') and isinstance(summary['raw_data'], dict):
                self.logger.info("\n原始K线数据:")
                for tf, count in summary['raw_data'].items():
                    self.logger.info(f"  {tf}: {count} 根K线")
            
            # 单元数据
            if summary.get('units') and isinstance(summary['units'], dict):
                self.logger.info("\n提取的单元:")
                for tf, count in summary['units'].items():
                    self.logger.info(f"  {tf}: {count} 个单元")
            
            # 嵌套索引
            if summary.get('nested_indices') and isinstance(summary['nested_indices'], dict):
                self.logger.info("\n嵌套索引:")
                for key, count in summary['nested_indices'].items():
                    self.logger.info(f"  {key}: {count} 对")
            
            # 验证报告
            reports_count = summary.get('reports_count', 0)
            self.logger.info(f"\n验证报告: {reports_count} 个")
            
            self.logger.info("\n" + "="*60)
            self.logger.info("✓ 所有步骤完成！")
            self.logger.info("="*60)
            
        except Exception as e:
            self.logger.error(f"生成摘要失败: {e}")
            import traceback
            traceback.print_exc()
    
    async def run_full_pipeline(self, incremental: bool = False):
        """
        运行完整流程
        
        Args:
            incremental: 是否增量更新
        """
        self.logger.info("\n" + "="*60)
        self.logger.info("开始运行完整流程")
        self.logger.info("="*60)
        
        start_time = datetime.now()
        
        # 步骤1: 拉取数据
        if not await self.step_1_fetch_data(incremental):
            self.logger.error("流程中断：数据拉取失败")
            return
        
        # 步骤2: 提取单元
        if not self.step_2_extract_units():
            self.logger.error("流程中断：单元提取失败")
            return
        
        # 步骤3: 构建嵌套索引
        if not self.step_3_build_nested_index():
            self.logger.error("流程中断：嵌套索引构建失败")
            return
        
        # 步骤4: 验证
        if not self.step_4_validate():
            self.logger.error("流程中断：验证失败")
            return
        
        # 步骤5: 摘要
        self.step_5_summary()
        
        # 完成
        end_time = datetime.now()
        duration = (end_time - start_time).total_seconds()
        
        self.logger.info(f"\n总耗时: {duration:.1f} 秒")


def main():
    """主函数"""
    parser = argparse.ArgumentParser(
        description='分形模式学习流水线',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 运行完整流程
  python fractal_pipeline.py --config config.yml
  
  # 增量更新
  python fractal_pipeline.py --config config.yml --incremental
  
  # 只执行特定步骤
  python fractal_pipeline.py --config config.yml --step fetch
  python fractal_pipeline.py --config config.yml --step extract
  python fractal_pipeline.py --config config.yml --step build
  python fractal_pipeline.py --config config.yml --step validate
        """
    )
    
    parser.add_argument(
        '--config', '-c',
        type=str,
        default='config.yml',
        help='配置文件路径（默认: config.yml）'
    )
    
    parser.add_argument(
        '--step', '-s',
        type=str,
        choices=['fetch', 'extract', 'build', 'validate', 'summary'],
        help='只执行指定步骤'
    )
    
    parser.add_argument(
        '--incremental', '-i',
        action='store_true',
        help='增量更新模式'
    )
    
    parser.add_argument(
        '--clear-library',
        action='store_true',
        help='清空数据库（删除所有数据文件）'
    )
    
    args = parser.parse_args()
    
    # 如果指定了清空数据库，先执行清空操作
    if args.clear_library:
        import shutil
        from pathlib import Path
        
        # 加载配置以获取数据目录
        config = ConfigLoader.load(args.config)
        data_dir = Path(config['system']['data_dir'])
        
        if data_dir.exists():
            print(f"\n{'='*60}")
            print("清空数据库")
            print(f"{'='*60}")
            print(f"数据目录: {data_dir}")
            
            # 确认操作
            response = input("\n确认要删除所有数据吗？(yes/no): ")
            if response.lower() in ['yes', 'y']:
                try:
                    # 删除数据目录下的所有子目录
                    for subdir in ['raw', 'units', 'nested', 'reports']:
                        subdir_path = data_dir / subdir
                        if subdir_path.exists():
                            shutil.rmtree(subdir_path)
                            print(f"✓ 已删除: {subdir}/")
                    
                    # 重新创建空目录
                    for subdir in ['raw', 'units', 'nested', 'reports']:
                        (data_dir / subdir).mkdir(parents=True, exist_ok=True)
                    
                    print(f"\n{'='*60}")
                    print("✓ 数据库已清空")
                    print(f"{'='*60}\n")
                except Exception as e:
                    print(f"\n✗ 清空失败: {e}\n")
                    sys.exit(1)
            else:
                print("\n操作已取消\n")
                sys.exit(0)
        else:
            print(f"\n数据目录不存在: {data_dir}\n")
        
        # 如果只是清空操作，不继续执行其他步骤
        if not args.step and not args.incremental:
            sys.exit(0)
    
    # 创建流水线
    pipeline = FractalPipeline(args.config)
    
    # 执行
    if args.step:
        # 单步执行
        if args.step == 'fetch':
            asyncio.run(pipeline.step_1_fetch_data(args.incremental))
        elif args.step == 'extract':
            pipeline.step_2_extract_units()
        elif args.step == 'build':
            pipeline.step_3_build_nested_index()
        elif args.step == 'validate':
            pipeline.step_4_validate()
        elif args.step == 'summary':
            pipeline.step_5_summary()
    else:
        # 完整流程
        asyncio.run(pipeline.run_full_pipeline(args.incremental))


if __name__ == '__main__':
    main()
