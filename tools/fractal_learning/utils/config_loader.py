"""
配置加载器

加载和验证YAML配置文件
"""

import yaml
from pathlib import Path
from typing import Dict, Any


class ConfigLoader:
    """配置文件加载器"""
    
    @staticmethod
    def load(config_path: str) -> Dict[str, Any]:
        """
        加载YAML配置文件
        
        Args:
            config_path: 配置文件路径
            
        Returns:
            配置字典
        """
        config_file = Path(config_path)
        
        if not config_file.exists():
            raise FileNotFoundError(f"配置文件不存在: {config_path}")
        
        with open(config_file, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
        
        # 验证必需字段
        ConfigLoader._validate(config)
        
        # 设置默认值
        ConfigLoader._set_defaults(config)
        
        return config
    
    @staticmethod
    def _validate(config: dict):
        """
        验证配置
        
        Args:
            config: 配置字典
        """
        required_sections = ['system', 'data_source', 'extraction']
        
        for section in required_sections:
            if section not in config:
                raise ValueError(f"缺少必需的配置节: {section}")
        
        # 验证数据源配置
        data_source = config['data_source']
        required_fields = ['exchange', 'trading_pair', 'timeframes']
        for field in required_fields:
            if field not in data_source:
                raise ValueError(f"data_source 缺少必需字段: {field}")
        
        # 验证提取配置
        extraction = config['extraction']
        if 'window_mode' not in extraction:
            raise ValueError("extraction 缺少必需字段: window_mode")
    
    @staticmethod
    def _set_defaults(config: dict):
        """
        设置默认值
        
        Args:
            config: 配置字典
        """
        # 系统配置默认值
        config.setdefault('system', {})
        config['system'].setdefault('data_dir', 'data')
        config['system'].setdefault('log_dir', 'logs')
        config['system'].setdefault('log_level', 'INFO')
        config['system'].setdefault('max_workers', 8)
        
        # 数据源配置默认值
        config['data_source'].setdefault('incremental', True)
        config['data_source'].setdefault('cache_enabled', True)
        
        # 提取配置默认值
        config['extraction'].setdefault('min_quality_score', 0.6)
        config['extraction'].setdefault('normalize_method', 'minmax')
        config['extraction'].setdefault('remove_outliers', True)
        config['extraction'].setdefault('label_outcomes', True)
        config['extraction'].setdefault('outcome_horizon', 30)
        
        # 步骤控制默认值
        config.setdefault('steps', {})
        config['steps'].setdefault('fetch_data', True)
        config['steps'].setdefault('extract_units', True)
        config['steps'].setdefault('build_nested', True)
        config['steps'].setdefault('validate', True)
        
        # 数据格式默认值
        config.setdefault('data_format', {})
        config['data_format'].setdefault('raw_data', 'parquet')
        config['data_format'].setdefault('units', 'parquet')
        config['data_format'].setdefault('nested', 'json')
        config['data_format'].setdefault('reports', 'json')
        config['data_format'].setdefault('compression', 'snappy')
    
    @staticmethod
    def save(config: dict, config_path: str):
        """
        保存配置到文件
        
        Args:
            config: 配置字典
            config_path: 配置文件路径
        """
        with open(config_path, 'w', encoding='utf-8') as f:
            yaml.dump(config, f, allow_unicode=True, default_flow_style=False, indent=2)
