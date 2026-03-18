import ccxt
import pandas as pd
import time
import os

class DataFetcher:
    def __init__(self, exchange_id='binance', cache_dir='./cache'):
        self.exchange = getattr(ccxt, exchange_id)({
            'enableRateLimit': True,
            'options': {
                'defaultType': 'future',  # 必须使用衍生品数据
            }
        })
        self.cache_dir = cache_dir
        if not os.path.exists(cache_dir):
            os.makedirs(cache_dir)

    def fetch_markets(self):
        """Fetch all available USDT perpetuals"""
        markets = self.exchange.load_markets()
        symbols = [s for s in markets if s.endswith(':USDT')]
        return symbols

    def fetch_ohlcv(self, symbol, timeframe='15m', limit=1500, since=None):
        """
        Fetch OHLCV data.
        Returns a DataFrame with columns: timestamp, open, high, low, close, volume
        """
        filename = f"{self.cache_dir}/{symbol.replace('/', '_').replace(':', '_')}_{timeframe}.csv"
        
        # If cache exists and since is not provided, load from cache to speed up
        # Real backtesting would want continuous loading, here we keep it simple script-level caching
        if os.path.exists(filename):
            df = pd.read_csv(filename, index_col=0, parse_dates=['timestamp'])
            return df
        
        all_ohlcv = []
        try:
            print(f"Fetching {symbol} {timeframe} since {since}...")
            # For backtesting, we might need multiple calls to get enough history, but standard limit is 1500
            ohlcv = self.exchange.fetch_ohlcv(symbol, timeframe, since=since, limit=limit)
            if ohlcv:
                all_ohlcv.extend(ohlcv)
                
            df = pd.DataFrame(all_ohlcv, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
            df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
            
            # Simple caching
            df.to_csv(filename)
            return df
            
        except Exception as e:
            print(f"Error fetching data for {symbol}: {e}")
            return pd.DataFrame()
