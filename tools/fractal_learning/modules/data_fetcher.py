"""
数据拉取模块

从交易所API拉取历史K线数据
使用Hummingbot内置的Candles Feed系统
"""

import asyncio
import pandas as pd
import logging
from datetime import datetime, timedelta
from typing import Dict, Optional
from pathlib import Path
import os
import sys
import aiohttp

# 添加父目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from hummingbot.data_feed.candles_feed.candles_factory import CandlesFactory
from hummingbot.data_feed.candles_feed.data_types import CandlesConfig, HistoricalCandlesConfig
from hummingbot.core.web_assistant.connections.connections_factory import ConnectionsFactory
from hummingbot.core.web_assistant.web_assistants_factory import WebAssistantsFactory
from hummingbot.core.api_throttler.async_throttler import AsyncThrottler


class ProxyConnectionsFactory(ConnectionsFactory):
    """支持代理的连接工厂"""
    
    def __init__(self):
        super().__init__()
        self.proxy = (
            os.environ.get('https_proxy') or 
            os.environ.get('HTTPS_PROXY') or
            os.environ.get('http_proxy') or
            os.environ.get('HTTP_PROXY')
        )
    
    async def _get_shared_client(self) -> aiohttp.ClientSession:
        """创建支持代理的ClientSession"""
        if self._shared_client is None:
            connector = aiohttp.TCPConnector(
                limit=100, 
                limit_per_host=30,
                ttl_dns_cache=300,
                force_close=False,
                enable_cleanup_closed=True
            )
            
            timeout = aiohttp.ClientTimeout(
                total=300,
                connect=60,
                sock_read=60,
                sock_connect=60
            )
            
            self._shared_client = aiohttp.ClientSession(
                connector=connector,
                timeout=timeout,
                trust_env=True
            )
        return self._shared_client


class DataFetcher:
    """数据拉取器"""
    
    def __init__(self, config: dict):
        """
        初始化数据拉取器
        
        Args:
            config: 配置字典
        """
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        # 从配置读取参数
        self.exchange = config['data_source']['exchange']
        self.trading_pair = config['data_source']['trading_pair']
        self.timeframes = config['data_source']['timeframes']
        
        if self.config['data_source'].get('use_proxy'):
            proxy = (
                os.environ.get('https_proxy') or 
                os.environ.get('HTTPS_PROXY') or
                os.environ.get('http_proxy') or
                os.environ.get('HTTP_PROXY')
            )
    
    def _interval_to_seconds(self, interval: str) -> int:
        """将时间间隔转换为秒数"""
        interval_map = {
            '1s': 1, '1m': 60, '3m': 180, '5m': 300, '15m': 900,
            '30m': 1800, '1h': 3600, '2h': 7200, '4h': 14400,
            '6h': 21600, '8h': 28800, '12h': 43200, '1d': 86400,
            '3d': 259200, '1w': 604800, '1M': 2592000
        }
        return interval_map.get(interval, 60)
    
    async def _fetch_single_timeframe(self, timeframe: str, 
                                      start_time: datetime,
                                      end_time: datetime,
                                      limit: Optional[int] = None) -> pd.DataFrame:
        """
        拉取单个时间尺度的数据
        
        Args:
            timeframe: 时间尺度
            start_time: 开始时间
            end_time: 结束时间
            limit: 最大K线数量
            
        Returns:
            K线数据DataFrame
        """
        try:
            self.logger.info(f"开始从交易所拉取数据...")
            self.logger.info(f"  时间范围: {start_time.strftime('%Y-%m-%d %H:%M')} 至 {end_time.strftime('%Y-%m-%d %H:%M')}")
            
            # 创建连接工厂
            if self.config['data_source'].get('use_proxy'):
                connections_factory = ProxyConnectionsFactory()
            else:
                connections_factory = ConnectionsFactory()
            
            # 创建Candles配置
            candles_config = CandlesConfig(
                connector=self.exchange,
                trading_pair=self.trading_pair,
                interval=timeframe,
                max_records=500
            )
            
            # 获取Candles实例
            candles = CandlesFactory.get_candle(candles_config)
            
            # 替换为支持代理的api_factory
            throttler = AsyncThrottler(rate_limits=candles.rate_limits)
            candles._api_factory = WebAssistantsFactory(
                throttler=throttler,
                connections_factory=connections_factory
            )
            
            # 创建历史数据配置
            historical_config = HistoricalCandlesConfig(
                connector_name=self.exchange,
                trading_pair=self.trading_pair,
                interval=timeframe,
                start_time=int(start_time.timestamp()),
                end_time=int(end_time.timestamp())
            )
            
            # 拉取数据（带重试）
            max_retries = 3
            retry_delay = 5
            
            self.logger.info(f"  正在从 {self.exchange} 下载...")
            
            for attempt in range(max_retries):
                try:
                    df = await candles.get_historical_candles(historical_config)
                    break
                except Exception as e:
                    if attempt < max_retries - 1:
                        self.logger.warning(
                            f"  下载失败（尝试 {attempt + 1}/{max_retries}）: {type(e).__name__}"
                        )
                        await asyncio.sleep(retry_delay)
                        retry_delay *= 2
                    else:
                        raise
            
            if df.empty:
                self.logger.warning(f"  ⚠ 未能拉取到数据")
                return pd.DataFrame()
            
            # 确保索引是datetime类型
            if not isinstance(df.index, pd.DatetimeIndex):
                df['timestamp'] = pd.to_datetime(df['timestamp'], unit='s')
                df.set_index('timestamp', inplace=True)
            
            # 如果指定了limit，截取最新的数据
            if limit is not None and len(df) > limit:
                df = df.tail(limit)
            
            self.logger.info(f"  ✓ 成功下载 {len(df)} 根K线")
            self.logger.info(f"  数据范围: {df.index[0].strftime('%Y-%m-%d %H:%M')} 至 {df.index[-1].strftime('%Y-%m-%d %H:%M')}")
            return df
            
        except Exception as e:
            self.logger.error(f"{timeframe}: 拉取失败 - {e}")
            return pd.DataFrame()
    
    async def fetch_all_timeframes(self, 
                                   days: Optional[int] = None,
                                   limit: Optional[int] = None,
                                   incremental: bool = False,
                                   existing_data: Optional[Dict[str, pd.DataFrame]] = None
                                   ) -> Dict[str, pd.DataFrame]:
        """
        拉取所有配置的时间尺度数据
        
        Args:
            days: 拉取天数（与limit二选一）
            limit: 拉取K线数量（与days二选一，优先使用）
            incremental: 是否增量拉取
            existing_data: 已有数据（用于增量拉取）
            
        Returns:
            {timeframe: DataFrame} 字典
        """
        self.logger.info("="*60)
        self.logger.info("开始拉取历史数据")
        self.logger.info(f"交易所: {self.exchange}")
        self.logger.info(f"交易对: {self.trading_pair}")
        self.logger.info(f"时间尺度: {', '.join(self.timeframes)}")
        
        # 使用配置中的默认值
        if days is None and limit is None:
            days = self.config['data_source'].get('days', 30)
        
        if limit is not None:
            self.logger.info(f"拉取数量: {limit} 根K线")
        else:
            self.logger.info(f"拉取天数: {days} 天")
        
        self.logger.info("="*60)
        
        results = {}
        
        for timeframe in self.timeframes:
            self.logger.info(f"\n--- 拉取 {timeframe} 数据 ---")
            
            # 确定时间范围
            end_time = datetime.now()
            
            if incremental and existing_data and timeframe in existing_data:
                # 增量拉取：从最新数据开始
                existing_df = existing_data[timeframe]
                if not existing_df.empty:
                    start_time = existing_df.index[-1].to_pydatetime()
                    self.logger.info(f"模式: 增量拉取（从 {start_time.strftime('%Y-%m-%d %H:%M')} 开始）")
                else:
                    # 如果已有数据为空，按正常方式拉取
                    if limit is not None:
                        interval_seconds = self._interval_to_seconds(timeframe)
                        estimated_days = (limit * interval_seconds) / 86400
                        start_time = end_time - timedelta(days=estimated_days * 1.5)
                    else:
                        start_time = end_time - timedelta(days=days)
                    self.logger.info(f"模式: 全量拉取（增量模式但无已有数据）")
            else:
                # 正常拉取
                if limit is not None:
                    interval_seconds = self._interval_to_seconds(timeframe)
                    estimated_days = (limit * interval_seconds) / 86400
                    start_time = end_time - timedelta(days=estimated_days * 1.5)
                else:
                    start_time = end_time - timedelta(days=days)
                self.logger.info(f"模式: 全量拉取")
            
            # 拉取数据
            df = await self._fetch_single_timeframe(
                timeframe, start_time, end_time, limit
            )
            
            if not df.empty:
                # 增量模式：合并新旧数据
                if incremental and existing_data and timeframe in existing_data:
                    existing_df = existing_data[timeframe]
                    if not existing_df.empty:
                        old_count = len(existing_df)
                        new_count = len(df)
                        df = pd.concat([existing_df, df])
                        df = df[~df.index.duplicated(keep='last')]
                        df.sort_index(inplace=True)
                        self.logger.info(f"数据合并: 原有{old_count}根 + 新增{new_count}根 = 总计{len(df)}根")
                
                results[timeframe] = df
        
        self.logger.info("\n" + "="*60)
        self.logger.info("拉取完成！")
        self.logger.info(f"成功: {len(results)}/{len(self.timeframes)} 个时间尺度")
        for tf, df in results.items():
            self.logger.info(f"  {tf}: {len(df)} 根K线")
        self.logger.info("="*60)
        
        return results
