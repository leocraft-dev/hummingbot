"""
模式库管理器

统一的数据访问接口
"""

from pathlib import Path
from typing import Dict, List, Optional
import pandas as pd
import logging
import sys

# 添加父目录到路径以便导入utils
sys.path.insert(0, str(Path(__file__).parent.parent))

from utils.data_io import DataIO


class LibraryManager:
    """模式库管理器 - 统一的数据访问接口"""
    
    def __init__(self, config: dict):
        """
        初始化管理器
        
        Args:
            config: 配置字典
        """
        self.config = config
        self.data_dir = config['system']['data_dir']
        self.trading_pair = config['data_source']['trading_pair']
        self.timeframes = config['data_source']['timeframes']
        self.data_io = DataIO()
        self.logger = logging.getLogger(__name__)
    
    # ========== 原始数据管理 ==========
    
    def save_raw_data(self, data_dict: Dict[str, pd.DataFrame]):
        """
        保存原始K线数据
        
        Args:
            data_dict: {timeframe: DataFrame} 字典
        """
        self.logger.info(f"保存原始数据，共 {len(data_dict)} 个时间尺度")
        
        for timeframe, df in data_dict.items():
            self.data_io.save_raw_data(
                df, timeframe, self.trading_pair, self.data_dir
            )
            self.logger.info(f"  - {timeframe}: {len(df)} 根K线")
    
    def load_raw_data(self, timeframes: Optional[List[str]] = None) -> Dict[str, pd.DataFrame]:
        """
        加载原始K线数据
        
        Args:
            timeframes: 要加载的时间尺度列表，None表示加载所有
            
        Returns:
            {timeframe: DataFrame} 字典
        """
        if timeframes is None:
            timeframes = self.timeframes
        
        self.logger.info(f"加载原始数据，时间尺度: {timeframes}")
        
        data_dict = {}
        for timeframe in timeframes:
            df = self.data_io.load_raw_data(
                timeframe, self.trading_pair, self.data_dir
            )
            if not df.empty:
                data_dict[timeframe] = df
                self.logger.info(f"  - {timeframe}: {len(df)} 根K线")
            else:
                self.logger.warning(f"  - {timeframe}: 无数据")
        
        return data_dict
    
    # ========== 单元数据管理 ==========
    
    def save_units(self, units_dict: Dict[str, pd.DataFrame]):
        """
        保存提取的单元（DataFrame格式）
        
        Args:
            units_dict: {timeframe: DataFrame} 字典
        """
        self.logger.info(f"保存单元数据（DataFrame），共 {len(units_dict)} 个时间尺度")
        
        for timeframe, df in units_dict.items():
            self.data_io.save_units(df, timeframe, self.data_dir)
            self.logger.info(f"  - {timeframe}: {len(df)} 个单元")
    
    def load_units(self, timeframes: Optional[List[str]] = None) -> Dict[str, pd.DataFrame]:
        """
        加载提取的单元（DataFrame格式）
        
        Args:
            timeframes: 要加载的时间尺度列表，None表示加载所有
            
        Returns:
            {timeframe: DataFrame} 字典
        """
        if timeframes is None:
            timeframes = self.timeframes
        
        self.logger.info(f"加载单元数据（DataFrame），时间尺度: {timeframes}")
        
        units_dict = {}
        for timeframe in timeframes:
            df = self.data_io.load_units(timeframe, self.data_dir)
            if not df.empty:
                units_dict[timeframe] = df
                self.logger.info(f"  - {timeframe}: {len(df)} 个单元")
            else:
                self.logger.warning(f"  - {timeframe}: 无数据")
        
        return units_dict
    
    def save_units_objects(self, units_dict: Dict[str, List]):
        """
        保存提取的单元（FractalUnit对象格式）
        
        Args:
            units_dict: {timeframe: List[FractalUnit]} 字典
        """
        import pickle
        
        self.logger.info(f"保存单元对象，共 {len(units_dict)} 个时间尺度")
        
        units_dir = Path(self.data_dir) / 'units'
        units_dir.mkdir(parents=True, exist_ok=True)
        
        for timeframe, units in units_dict.items():
            filepath = units_dir / f"{timeframe}_objects.pkl"
            with open(filepath, 'wb') as f:
                pickle.dump(units, f)
            self.logger.info(f"  - {timeframe}: {len(units)} 个单元对象")
    
    def load_units_objects(self, timeframes: Optional[List[str]] = None) -> Dict[str, List]:
        """
        加载提取的单元（FractalUnit对象格式）
        
        Args:
            timeframes: 要加载的时间尺度列表，None表示加载所有
            
        Returns:
            {timeframe: List[FractalUnit]} 字典
        """
        import pickle
        
        if timeframes is None:
            timeframes = self.timeframes
        
        units_dict = {}
        units_dir = Path(self.data_dir) / 'units'
        
        for timeframe in timeframes:
            filepath = units_dir / f"{timeframe}_objects.pkl"
            if filepath.exists():
                with open(filepath, 'rb') as f:
                    units = pickle.load(f)
                units_dict[timeframe] = units
            else:
                self.logger.warning(f"  - {timeframe}: 对象文件不存在")
        
        return units_dict
    
    # ========== 嵌套索引管理 ==========
    
    def save_nested_index(self, data: dict, parent: str, child: str):
        """
        保存嵌套索引
        
        Args:
            data: 嵌套索引数据
            parent: 父尺度
            child: 子尺度
        """
        self.data_io.save_nested_index(data, parent, child, self.data_dir)
        total_pairs = data.get('statistics', {}).get('total_nested_pairs', 0)
        self.logger.info(f"保存嵌套索引 {parent}-{child}: {total_pairs} 对")
    
    def load_nested_index(self, parent: str, child: str) -> Optional[dict]:
        """
        加载嵌套索引
        
        Args:
            parent: 父尺度
            child: 子尺度
            
        Returns:
            嵌套索引数据，如果不存在返回None
        """
        data = self.data_io.load_nested_index(parent, child, self.data_dir)
        
        if data:
            total_pairs = data.get('statistics', {}).get('total_nested_pairs', 0)
            self.logger.info(f"加载嵌套索引 {parent}-{child}: {total_pairs} 对")
        else:
            self.logger.warning(f"嵌套索引 {parent}-{child} 不存在")
        
        return data
    
    def load_all_nested_indices(self) -> Dict[str, dict]:
        """
        加载所有配置的嵌套索引
        
        Returns:
            {f"{parent}_{child}": data} 字典
        """
        indices = {}
        
        if 'nested_index' in self.config and 'pairs' in self.config['nested_index']:
            for pair in self.config['nested_index']['pairs']:
                parent = pair['parent']
                child = pair['child']
                key = f"{parent}_{child}"
                
                data = self.load_nested_index(parent, child)
                if data:
                    indices[key] = data
        
        return indices
    
    # ========== 验证报告管理 ==========
    
    def save_validation_report(self, report: dict, report_name: str) -> str:
        """
        保存验证报告
        
        Args:
            report: 验证报告数据
            report_name: 报告名称
            
        Returns:
            保存的文件路径
        """
        filepath = self.data_io.save_validation_report(
            report, report_name, self.data_dir
        )
        self.logger.info(f"保存验证报告: {filepath}")
        return filepath
    
    def list_validation_reports(self) -> List[str]:
        """
        列出所有验证报告
        
        Returns:
            报告文件路径列表
        """
        reports = self.data_io.list_validation_reports(self.data_dir)
        self.logger.info(f"找到 {len(reports)} 个验证报告")
        return reports
    
    # ========== 元数据管理 ==========
    
    def get_metadata(self, data_type: str) -> Optional[dict]:
        """
        获取元数据
        
        Args:
            data_type: 数据类型 ('raw', 'units', 'nested', 'reports')
            
        Returns:
            元数据字典
        """
        return self.data_io.get_metadata(data_type, self.data_dir)
    
    def get_summary(self) -> dict:
        """
        获取数据库摘要信息
        
        Returns:
            摘要信息字典
        """
        summary = {
            'raw_data': {},
            'units': {},
            'nested_indices': {},
            'reports_count': 0
        }
        
        # 原始数据摘要
        raw_meta = self.get_metadata('raw')
        if raw_meta:
            for tf in self.timeframes:
                if tf in raw_meta:
                    summary['raw_data'][tf] = raw_meta[tf].get('rows', 0)
        
        # 单元数据摘要
        units_meta = self.get_metadata('units')
        if units_meta:
            for tf in self.timeframes:
                if tf in units_meta:
                    summary['units'][tf] = units_meta[tf].get('rows', 0)
        
        # 嵌套索引摘要
        nested_meta = self.get_metadata('nested')
        if nested_meta:
            summary['nested_indices'] = {
                k: v.get('total_pairs', 0) if isinstance(v, dict) else 0
                for k, v in nested_meta.items()
            }
        
        # 报告数量
        summary['reports_count'] = len(self.list_validation_reports())
        
        return summary
