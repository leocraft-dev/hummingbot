"""
Historical Data Fetcher

从交易所API拉取历史K线数据的工具。
使用Hummingbot内置的Candles Feed系统。
支持HTTP/HTTPS代理（自动读取环境变量）。
"""

import asyncio
import pandas as pd
from datetime import datetime, timedelta
from typing import List, Dict, Optional
from pathlib import Path
import pickle
import os
import aiohttp

from hummingbot.data_feed.candles_feed.candles_factory import CandlesFactory, UnsupportedConnectorException
from hummingbot.data_feed.candles_feed.data_types import CandlesConfig, HistoricalCandlesConfig
from hummingbot.core.web_assistant.connections.connections_factory import ConnectionsFactory
from hummingbot.core.web_assistant.connections.rest_connection import RESTConnection
from hummingbot.core.web_assistant.web_assistants_factory import WebAssistantsFactory
from hummingbot.core.api_throttler.async_throttler import AsyncThrottler


class ProxyConnectionsFactory(ConnectionsFactory):
    """
    支持代理的连接工厂
    自动从环境变量读取代理设置
    """
    
    def __init__(self):
        super().__init__()
        # 读取环境变量中的代理设置
        self.proxy = (
            os.environ.get('https_proxy') or 
            os.environ.get('HTTPS_PROXY') or
            os.environ.get('http_proxy') or
            os.environ.get('HTTP_PROXY')
        )
        if self.proxy:
            print(f"✓ 检测到代理设置: {self.proxy}")
    
    async def _get_shared_client(self) -> aiohttp.ClientSession:
        """
        创建支持代理的ClientSession
        """
        if self._shared_client is None:
            # 创建支持代理的connector，增加超时设置
            connector = aiohttp.TCPConnector(
                limit=100, 
                limit_per_host=30,
                ttl_dns_cache=300,  # DNS缓存5分钟
                force_close=False,
                enable_cleanup_closed=True
            )
            
            # 设置超时
            timeout = aiohttp.ClientTimeout(
                total=300,  # 总超时5分钟
                connect=60,  # 连接超时60秒
                sock_read=60,  # 读取超时60秒
                sock_connect=60  # socket连接超时60秒
            )
            
            # 创建ClientSession，trust_env=True会自动使用环境变量中的代理
            self._shared_client = aiohttp.ClientSession(
                connector=connector,
                timeout=timeout,
                trust_env=True  # 关键：让aiohttp使用环境变量中的代理
            )
        return self._shared_client


class HistoricalDataFetcher:
    """
    历史K线数据拉取器
    
    使用Hummingbot内置的Candles Feed系统，支持20+个交易所。
    """
    
    # 支持的交易所列表
    SUPPORTED_EXCHANGES = [
        'binance_perpetual', 'binance', 'okx', 'okx_perpetual',
        'bybit', 'bybit_perpetual', 'gate_io', 'gate_io_perpetual',
        'kucoin', 'kucoin_perpetual', 'bitget', 'bitget_perpetual',
        'mexc', 'mexc_perpetual', 'kraken', 'ascend_ex',
        'hyperliquid', 'hyperliquid_perpetual', 'dexalot',
        'bitmart_perpetual', 'btc_markets'
    ]
    
    def __init__(self, cache_dir: str = "data/historical_cache"):
        """
        初始化数据拉取器
        
        Args:
            cache_dir: 缓存目录路径
        """
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
    
    def _get_cache_path(self, exchange: str, trading_pair: str, 
                       interval: str, start_date: str, end_date: str) -> Path:
        """生成缓存文件路径"""
        filename = f"{exchange}_{trading_pair.replace('-', '_')}_{interval}_{start_date}_{end_date}.pkl"
        return self.cache_dir / filename
    
    def _load_from_cache(self, cache_path: Path) -> Optional[pd.DataFrame]:
        """从缓存加载数据"""
        if cache_path.exists():
            try:
                with open(cache_path, 'rb') as f:
                    return pickle.load(f)
            except Exception as e:
                print(f"缓存加载失败: {e}")
        return None
    
    def _save_to_cache(self, df: pd.DataFrame, cache_path: Path):
        """保存数据到缓存"""
        try:
            with open(cache_path, 'wb') as f:
                pickle.dump(df, f)
        except Exception as e:
            print(f"缓存保存失败: {e}")
    
    def _interval_to_seconds(self, interval: str) -> int:
        """将时间间隔转换为秒数"""
        interval_map = {
            '1s': 1, '1m': 60, '3m': 180, '5m': 300, '15m': 900,
            '30m': 1800, '1h': 3600, '2h': 7200, '4h': 14400,
            '6h': 21600, '8h': 28800, '12h': 43200, '1d': 86400,
            '3d': 259200, '1w': 604800, '1M': 2592000
        }
        return interval_map.get(interval, 60)  # 默认1分钟
    
    async def fetch_historical_data(self, exchange: str, trading_pair: str,
                                   interval: str, days: int = None,
                                   limit: int = None,
                                   use_cache: bool = True,
                                   incremental: bool = False) -> pd.DataFrame:
        """
        拉取历史数据（主接口）
        
        Args:
            exchange: 交易所名称（如 binance_perpetual）
            trading_pair: 交易对（如 ETH-USDT）
            interval: 时间间隔（如 1m, 5m, 1h）
            days: 拉取天数（与limit二选一）
            limit: 拉取K线数量（与days二选一，优先使用）
            use_cache: 是否使用缓存
            incremental: 是否增量拉取（只拉取新数据）
            
        Returns:
            历史K线数据DataFrame
        """
        # 检查交易所是否支持
        if exchange not in self.SUPPORTED_EXCHANGES:
            print(f"✗ 不支持的交易所: {exchange}")
            print(f"支持的交易所: {', '.join(self.SUPPORTED_EXCHANGES)}")
            return pd.DataFrame()
        
        # 确定拉取参数（limit优先于days）
        if limit is not None:
            # 按K线数量拉取
            print(f"开始拉取 {trading_pair} {interval} 数据（{limit}根K线）...")
            # 根据interval估算需要的天数
            interval_seconds = self._interval_to_seconds(interval)
            estimated_days = (limit * interval_seconds) / 86400  # 86400秒=1天
            end_time = datetime.now()
            # 多拉取50%以确保足够（考虑到市场休市、数据缺失等因素）
            start_time = end_time - timedelta(days=estimated_days * 1.5)
        elif days is not None:
            # 按天数拉取
            print(f"开始拉取 {trading_pair} {interval} 数据（{days}天）...")
            end_time = datetime.now()
            start_time = end_time - timedelta(days=days)
        else:
            print(f"✗ 必须指定days或limit参数")
            return pd.DataFrame()
        
        # 增量拉取：检查已有数据
        existing_df = None
        if incremental and use_cache:
            # 尝试加载所有相关缓存
            cache_files = list(self.cache_dir.glob(
                f"{exchange}_{trading_pair.replace('-', '_')}_{interval}_*.pkl"
            ))
            if cache_files:
                # 加载最新的缓存文件
                latest_cache = max(cache_files, key=lambda p: p.stat().st_mtime)
                existing_df = self._load_from_cache(latest_cache)
                if existing_df is not None and not existing_df.empty:
                    # 获取最新时间戳
                    latest_timestamp = existing_df.index[-1]
                    print(f"✓ 检测到已有数据，最新时间: {latest_timestamp}")
                    # 只拉取新数据
                    start_time = latest_timestamp.to_pydatetime()
        
        # 检查缓存（非增量模式）
        if not incremental and use_cache:
            cache_path = self._get_cache_path(
                exchange, trading_pair, interval,
                start_time.strftime('%Y%m%d'),
                end_time.strftime('%Y%m%d')
            )
            cached_df = self._load_from_cache(cache_path)
            if cached_df is not None:
                # 如果指定了limit，截取指定数量
                if limit is not None and len(cached_df) > limit:
                    cached_df = cached_df.tail(limit)
                print(f"✓ 从缓存加载数据: {len(cached_df)} 根K线")
                return cached_df
        
        try:
            # 创建支持代理的连接工厂
            proxy_connections_factory = ProxyConnectionsFactory()
            
            # 创建Candles配置
            candles_config = CandlesConfig(
                connector=exchange,
                trading_pair=trading_pair,
                interval=interval,
                max_records=500  # 临时值，实际不影响历史数据拉取
            )
            
            # 获取Candles实例
            candles = CandlesFactory.get_candle(candles_config)
            
            # 替换candles的api_factory为支持代理的版本
            throttler = AsyncThrottler(rate_limits=candles.rate_limits)
            candles._api_factory = WebAssistantsFactory(
                throttler=throttler,
                connections_factory=proxy_connections_factory
            )
            
            # 创建历史数据配置
            historical_config = HistoricalCandlesConfig(
                connector_name=exchange,
                trading_pair=trading_pair,
                interval=interval,
                start_time=int(start_time.timestamp()),
                end_time=int(end_time.timestamp())
            )
            
            # 拉取历史数据（带重试机制）
            max_retries = 3
            retry_delay = 5  # 秒
            
            for attempt in range(max_retries):
                try:
                    new_df = await candles.get_historical_candles(historical_config)
                    break  # 成功则退出重试循环
                except (asyncio.TimeoutError, aiohttp.ClientError, Exception) as e:
                    if attempt < max_retries - 1:
                        print(f"⚠ 拉取失败（尝试 {attempt + 1}/{max_retries}）: {type(e).__name__}")
                        print(f"  等待 {retry_delay} 秒后重试...")
                        await asyncio.sleep(retry_delay)
                        retry_delay *= 2  # 指数退避
                    else:
                        print(f"✗ 拉取失败，已达最大重试次数")
                        raise
            
            if new_df.empty:
                # 如果没有新数据但有旧数据，返回旧数据
                if existing_df is not None and not existing_df.empty:
                    print(f"✓ 没有新数据，使用已有数据: {len(existing_df)} 根K线")
                    return existing_df
                print(f"✗ 未能拉取到数据")
                return pd.DataFrame()
            
            # 确保索引是datetime类型
            if not isinstance(new_df.index, pd.DatetimeIndex):
                new_df['timestamp'] = pd.to_datetime(new_df['timestamp'], unit='s')
                new_df.set_index('timestamp', inplace=True)
            
            # 增量模式：合并新旧数据
            if incremental and existing_df is not None and not existing_df.empty:
                # 合并数据，去重
                df = pd.concat([existing_df, new_df])
                df = df[~df.index.duplicated(keep='last')]  # 保留最新的数据
                df.sort_index(inplace=True)
                print(f"✓ 增量拉取成功，新增 {len(new_df)} 根K线，总计 {len(df)} 根K线")
            else:
                df = new_df
                print(f"✓ 成功拉取 {len(df)} 根K线")
            
            # 如果指定了limit且数据不足，向更早的时间回溯
            if limit is not None and len(df) < limit:
                print(f"⚠ 数据量不足（{len(df)}/{limit}），向更早时间回溯...")
                
                max_retries = 5  # 最多回溯5次
                retry_count = 0
                
                while len(df) < limit and retry_count < max_retries:
                    retry_count += 1
                    
                    # 计算需要回溯的时间
                    earliest_time = df.index[0].to_pydatetime()
                    backtrack_days = estimated_days * 0.5  # 每次回溯原估算天数的50%
                    new_start_time = earliest_time - timedelta(days=backtrack_days)
                    
                    print(f"  第 {retry_count} 次回溯: 从 {new_start_time.strftime('%Y-%m-%d %H:%M')} "
                          f"到 {earliest_time.strftime('%Y-%m-%d %H:%M')}")
                    
                    # 创建新的历史数据配置
                    backtrack_config = HistoricalCandlesConfig(
                        connector_name=exchange,
                        trading_pair=trading_pair,
                        interval=interval,
                        start_time=int(new_start_time.timestamp()),
                        end_time=int(earliest_time.timestamp())
                    )
                    
                    # 拉取回溯数据（带重试）
                    backtrack_retry = 2
                    for bt_attempt in range(backtrack_retry):
                        try:
                            backtrack_df = await candles.get_historical_candles(backtrack_config)
                            break
                        except Exception as bt_e:
                            if bt_attempt < backtrack_retry - 1:
                                print(f"  ⚠ 回溯失败，重试中...")
                                await asyncio.sleep(3)
                            else:
                                backtrack_df = pd.DataFrame()
                    
                    if backtrack_df.empty:
                        print(f"  ✗ 回溯失败，未能获取更多数据")
                        break
                    
                    # 确保索引是datetime类型
                    if not isinstance(backtrack_df.index, pd.DatetimeIndex):
                        backtrack_df['timestamp'] = pd.to_datetime(backtrack_df['timestamp'], unit='s')
                        backtrack_df.set_index('timestamp', inplace=True)
                    
                    # 合并数据
                    df = pd.concat([backtrack_df, df])
                    df = df[~df.index.duplicated(keep='last')]
                    df.sort_index(inplace=True)
                    
                    print(f"  ✓ 回溯成功，新增 {len(backtrack_df)} 根K线，当前总计 {len(df)} 根K线")
                    
                    # 如果已经足够，退出循环
                    if len(df) >= limit:
                        break
                
                if len(df) >= limit:
                    print(f"✓ 回溯完成，成功获取足够数据")
                else:
                    print(f"⚠ 回溯完成，但数据仍不足（{len(df)}/{limit}）")
            
            # 如果指定了limit，截取最新的limit根K线
            if limit is not None and len(df) > limit:
                df = df.tail(limit)
                print(f"  截取最新 {limit} 根K线")
            
            # 保存到缓存
            if use_cache:
                cache_path = self._get_cache_path(
                    exchange, trading_pair, interval,
                    df.index[0].strftime('%Y%m%d'),
                    df.index[-1].strftime('%Y%m%d')
                )
                self._save_to_cache(df, cache_path)
            
            return df
            
        except UnsupportedConnectorException as e:
            print(f"✗ {e}")
            return pd.DataFrame()
        except Exception as e:
            print(f"✗ 拉取失败: {e}")
            import traceback
            traceback.print_exc()
            return pd.DataFrame()
    
    async def fetch_multi_timeframe(self, exchange: str, trading_pair: str,
                                   intervals: List[str], days: int = 30,
                                   use_cache: bool = True) -> Dict[str, pd.DataFrame]:
        """
        拉取多时间尺度数据
        
        Args:
            exchange: 交易所名称
            trading_pair: 交易对
            intervals: 时间间隔列表（如 ['1m', '5m', '30m']）
            days: 拉取天数
            use_cache: 是否使用缓存
            
        Returns:
            字典，键为时间间隔，值为DataFrame
        """
        print(f"\n{'='*60}")
        print(f"拉取多时间尺度历史数据")
        print(f"交易所: {exchange}")
        print(f"交易对: {trading_pair}")
        print(f"时间尺度: {', '.join(intervals)}")
        print(f"天数: {days}")
        print(f"{'='*60}\n")
        
        results = {}
        
        for interval in intervals:
            print(f"\n--- 拉取 {interval} 数据 ---")
            df = await self.fetch_historical_data(
                exchange=exchange,
                trading_pair=trading_pair,
                interval=interval,
                days=days,
                use_cache=use_cache
            )
            
            if not df.empty:
                results[interval] = df
            else:
                print(f"✗ {interval} 数据拉取失败")
        
        print(f"\n{'='*60}")
        print(f"拉取完成！")
        print(f"成功: {len(results)}/{len(intervals)} 个时间尺度")
        for interval, df in results.items():
            print(f"  {interval}: {len(df)} 根K线")
        print(f"{'='*60}\n")
        
        return results
    
    def clear_cache(self, exchange: Optional[str] = None, 
                   trading_pair: Optional[str] = None):
        """
        清除缓存
        
        Args:
            exchange: 指定交易所（None表示全部）
            trading_pair: 指定交易对（None表示全部）
        """
        pattern = "*"
        if exchange:
            pattern = f"{exchange}_*"
        if trading_pair:
            pair_str = trading_pair.replace('-', '_')
            pattern = f"*_{pair_str}_*"
        
        deleted = 0
        for cache_file in self.cache_dir.glob(pattern + ".pkl"):
            cache_file.unlink()
            deleted += 1
        
        print(f"✓ 已清除 {deleted} 个缓存文件")
    
    @classmethod
    def list_supported_exchanges(cls) -> List[str]:
        """返回支持的交易所列表"""
        return cls.SUPPORTED_EXCHANGES.copy()


# 使用示例
async def example_usage():
    """使用示例"""
    fetcher = HistoricalDataFetcher()
    
    # 列出支持的交易所
    print("支持的交易所:")
    for exchange in fetcher.list_supported_exchanges():
        print(f"  - {exchange}")
    
    # 拉取单个时间尺度
    df = await fetcher.fetch_historical_data(
        exchange='binance_perpetual',
        trading_pair='ETH-USDT',
        interval='5m',
        days=7
    )
    print(f"\n拉取到 {len(df)} 根K线")
    if not df.empty:
        print(df.head())
    
    # 拉取多时间尺度
    data_dict = await fetcher.fetch_multi_timeframe(
        exchange='binance_perpetual',
        trading_pair='ETH-USDT',
        intervals=['1m', '5m', '30m'],
        days=7
    )


if __name__ == "__main__":
    asyncio.run(example_usage())
