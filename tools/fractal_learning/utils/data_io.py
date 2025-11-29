"""
数据IO模块

统一的数据读写接口，使用pickle和JSON格式（无需额外依赖）
"""

import pandas as pd
import pickle
import json
from pathlib import Path
from typing import Dict, Any, Optional, List
from datetime import datetime


class DataIO:
    """统一的数据读写接口"""
    
    @staticmethod
    def save_raw_data(df: pd.DataFrame, timeframe: str, 
                     trading_pair: str, data_dir: str):
        """
        保存K线原始数据（使用pickle格式）
        
        Args:
            df: K线数据DataFrame
            timeframe: 时间尺度
            trading_pair: 交易对
            data_dir: 数据根目录
        """
        data_dir = Path(data_dir) / 'raw'
        data_dir.mkdir(parents=True, exist_ok=True)
        
        # 保存为pickle格式
        filename = f"{timeframe}_{trading_pair.replace('-', '')}.pkl"
        filepath = data_dir / filename
        
        with open(filepath, 'wb') as f:
            pickle.dump(df, f)
        
        # 更新元数据
        DataIO._update_metadata(data_dir, timeframe, {
            'rows': len(df),
            'start_time': str(df.index[0]) if len(df) > 0 else None,
            'end_time': str(df.index[-1]) if len(df) > 0 else None,
            'last_update': datetime.now().isoformat(),
            'file_size_mb': round(filepath.stat().st_size / 1024 / 1024, 2),
            'trading_pair': trading_pair
        })
    
    @staticmethod
    def load_raw_data(timeframe: str, trading_pair: str, 
                     data_dir: str) -> pd.DataFrame:
        """
        加载K线原始数据
        
        Args:
            timeframe: 时间尺度
            trading_pair: 交易对
            data_dir: 数据根目录
            
        Returns:
            K线数据DataFrame
        """
        filename = f"{timeframe}_{trading_pair.replace('-', '')}.pkl"
        filepath = Path(data_dir) / 'raw' / filename
        
        if not filepath.exists():
            return pd.DataFrame()
        
        with open(filepath, 'rb') as f:
            return pickle.load(f)
    
    @staticmethod
    def save_units(df: pd.DataFrame, timeframe: str, data_dir: str):
        """
        保存提取的单元（使用pickle格式）
        
        Args:
            df: 单元数据DataFrame
            timeframe: 时间尺度
            data_dir: 数据根目录
        """
        data_dir = Path(data_dir) / 'units'
        data_dir.mkdir(parents=True, exist_ok=True)
        
        filename = f"{timeframe}_units.pkl"
        filepath = data_dir / filename
        
        with open(filepath, 'wb') as f:
            pickle.dump(df, f)
        
        DataIO._update_metadata(data_dir, timeframe, {
            'rows': len(df),
            'last_update': datetime.now().isoformat(),
            'file_size_mb': round(filepath.stat().st_size / 1024 / 1024, 2)
        })
    
    @staticmethod
    def load_units(timeframe: str, data_dir: str) -> pd.DataFrame:
        """
        加载提取的单元
        
        Args:
            timeframe: 时间尺度
            data_dir: 数据根目录
            
        Returns:
            单元数据DataFrame
        """
        filename = f"{timeframe}_units.pkl"
        filepath = Path(data_dir) / 'units' / filename
        
        if not filepath.exists():
            return pd.DataFrame()
        
        with open(filepath, 'rb') as f:
            return pickle.load(f)
    
    @staticmethod
    def save_nested_index(data: dict, parent: str, child: str, 
                         data_dir: str):
        """
        保存嵌套索引
        
        Args:
            data: 嵌套索引数据
            parent: 父尺度
            child: 子尺度
            data_dir: 数据根目录
        """
        data_dir = Path(data_dir) / 'nested'
        data_dir.mkdir(parents=True, exist_ok=True)
        
        filename = f"{parent}_{child}_index.json"
        filepath = data_dir / filename
        
        # 添加元数据
        if 'metadata' not in data:
            data['metadata'] = {}
        data['metadata']['created_time'] = datetime.now().isoformat()
        data['metadata']['parent_scale'] = parent
        data['metadata']['child_scale'] = child
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        
        # 更新元数据
        DataIO._update_metadata(data_dir, f"{parent}_{child}", {
            'parent_scale': parent,
            'child_scale': child,
            'total_pairs': data.get('statistics', {}).get('total_nested_pairs', 0),
            'last_update': datetime.now().isoformat(),
            'file_size_mb': round(filepath.stat().st_size / 1024 / 1024, 2)
        })
    
    @staticmethod
    def load_nested_index(parent: str, child: str, 
                         data_dir: str) -> Optional[dict]:
        """
        加载嵌套索引
        
        Args:
            parent: 父尺度
            child: 子尺度
            data_dir: 数据根目录
            
        Returns:
            嵌套索引数据，如果不存在返回None
        """
        filename = f"{parent}_{child}_index.json"
        filepath = Path(data_dir) / 'nested' / filename
        
        if not filepath.exists():
            return None
        
        with open(filepath, 'r', encoding='utf-8') as f:
            return json.load(f)
    
    @staticmethod
    def save_validation_report(report: dict, report_name: str, data_dir: str):
        """
        保存验证报告
        
        Args:
            report: 验证报告数据
            report_name: 报告名称
            data_dir: 数据根目录
        """
        data_dir = Path(data_dir) / 'reports'
        data_dir.mkdir(parents=True, exist_ok=True)
        
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"{report_name}_{timestamp}.json"
        filepath = data_dir / filename
        
        # 添加时间戳
        if 'metadata' not in report:
            report['metadata'] = {}
        report['metadata']['created_time'] = datetime.now().isoformat()
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
        
        return str(filepath)
    
    @staticmethod
    def list_validation_reports(data_dir: str) -> List[str]:
        """
        列出所有验证报告
        
        Args:
            data_dir: 数据根目录
            
        Returns:
            报告文件路径列表
        """
        reports_dir = Path(data_dir) / 'reports'
        
        if not reports_dir.exists():
            return []
        
        return [str(f) for f in reports_dir.glob('*.json')]
    
    @staticmethod
    def _update_metadata(data_dir: Path, key: str, data: dict):
        """
        更新元数据文件
        
        Args:
            data_dir: 数据目录
            key: 元数据键
            data: 元数据内容
        """
        metadata_file = data_dir / 'metadata.json'
        
        if metadata_file.exists():
            with open(metadata_file, 'r', encoding='utf-8') as f:
                metadata = json.load(f)
        else:
            metadata = {}
        
        metadata[key] = data
        metadata['last_modified'] = datetime.now().isoformat()
        
        with open(metadata_file, 'w', encoding='utf-8') as f:
            json.dump(metadata, f, indent=2, ensure_ascii=False)
    
    @staticmethod
    def get_metadata(data_type: str, data_dir: str) -> Optional[dict]:
        """
        获取元数据
        
        Args:
            data_type: 数据类型 ('raw', 'units', 'nested', 'reports')
            data_dir: 数据根目录
            
        Returns:
            元数据字典，如果不存在返回None
        """
        metadata_file = Path(data_dir) / data_type / 'metadata.json'
        
        if not metadata_file.exists():
            return None
        
        with open(metadata_file, 'r', encoding='utf-8') as f:
            return json.load(f)
