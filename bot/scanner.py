import os
import time
import requests
import datetime
import numpy as np
import pandas as pd
from concurrent.futures import ThreadPoolExecutor, as_completed
from hyperliquid.info import Info
from hyperliquid.utils import constants

import config

class GoldenStrategyScanner:
    def __init__(self):
        self.excluded_coins = ['BTC', 'ETH', 'SOL']
        self.baseline_days = 14
        self.klines_1h = False # Default set to False as requested by user

    def scan_binance(self):
        """
        Scans Binance Futures (USDT-M) for Golden Strategy candidates.
        """
        print("Starting Binance scan for ALL perpetuals in-memory...")
        
        # 1. Fetch Exchange Info to get trading symbols
        try:
            info_url = "https://fapi.binance.com/fapi/v1/exchangeInfo"
            response = requests.get(info_url, timeout=10)
            response.raise_for_status()
            info_data = response.json()
        except Exception as e:
            print(f"Error fetching Binance exchange info: {e}")
            return pd.DataFrame()
            
        symbols = []
        for s in info_data['symbols']:
            if s['status'] == 'TRADING' and s['symbol'].endswith('USDT'):
                # Exclude stock tokens / TradFi perpetuals (like META, QCOM, etc.)
                if s.get('underlyingType') == 'EQUITY' or s.get('contractType') == 'TRADIFI_PERPETUAL':
                    continue
                base_asset = s['symbol'].replace('USDT', '')
                if base_asset not in self.excluded_coins:
                    symbols.append(s['symbol'])
                    
        print(f"Loaded {len(symbols)} Binance USDT perpetual contracts to scan.")
        
        # 2. Fetch daily klines and calculate Z-Scores concurrently
        base_url = "https://fapi.binance.com/fapi/v1/klines"
        results = []
        
        def process_symbol(symbol):
            params = {
                'symbol': symbol,
                'interval': '1d',
                'limit': 30
            }
            try:
                res = requests.get(base_url, params=params, timeout=10)
                res.raise_for_status()
                klines = res.json()
                
                if len(klines) < 15:
                    return None
                    
                data = []
                for k in klines:
                    data.append({
                        'open': float(k[1]),
                        'high': float(k[2]),
                        'low': float(k[3]),
                        'close': float(k[4]),
                        'volume': float(k[5])
                    })
                    
                df = pd.DataFrame(data)
                
                # Filtro direccional (solo velas verdes o retorno diario neto positivo)
                today_open = df.iloc[-1]['open']
                today_close = df.iloc[-1]['close']
                yesterday_close = df.iloc[-2]['close']
                is_up = (today_close > today_open) or (today_close > yesterday_close)
                if not is_up:
                    return None
                
                # Split historical and today
                df_hist = df.iloc[:-1]
                df_hist_baseline = df_hist.iloc[-self.baseline_days:]
                
                # Golden Strategy Metric: ln(High / Low)
                df_hist_baseline = df_hist_baseline.copy()
                df_hist_baseline['metric'] = np.log(df_hist_baseline['high'] / df_hist_baseline['low'])
                today_metric = np.log(df.iloc[-1]['high'] / df.iloc[-1]['low'])
                
                hist_mean = df_hist_baseline['metric'].mean()
                hist_vol = df_hist_baseline['metric'].std()
                
                z_score = (today_metric - hist_mean) / hist_vol if hist_vol > 0 else 0.0
                
                today_volume = df.iloc[-1]['volume']
                today_close = df.iloc[-1]['close']
                today_usd_volume = today_volume * today_close
                
                return {
                    'Coin': symbol.replace('USDT', ''),
                    'Today_Metric': today_metric,
                    'Hist_Mean': hist_mean,
                    'Hist_Volatility': hist_vol,
                    'Z_Score': z_score,
                    'USD_Volume': today_usd_volume
                }
            except Exception:
                return None

        # Execute concurrently with 15 workers
        with ThreadPoolExecutor(max_workers=15) as executor:
            futures = {executor.submit(process_symbol, s): s for s in symbols}
            completed = 0
            for future in as_completed(futures):
                completed += 1
                res = future.result()
                if res:
                    results.append(res)
                if completed % 100 == 0 or completed == len(symbols):
                    print(f"  Binance progress: {completed}/{len(symbols)} scanned.")
                    
        df_res = pd.DataFrame(results)
        if not df_res.empty:
            df_res = df_res.sort_values(by='Z_Score', ascending=False).reset_index(drop=True)
        return df_res

    def scan_hyperliquid(self):
        """
        Scans Hyperliquid perp universe for Golden Strategy candidates.
        """
        print("Starting Hyperliquid scan for ALL perpetuals in-memory...")
        
        try:
            info = Info(constants.MAINNET_API_URL, skip_ws=True)
            meta = info.meta()
            universe = meta['universe']
        except Exception as e:
            print(f"Error fetching Hyperliquid universe metadata: {e}")
            return pd.DataFrame()
            
        symbols = []
        for asset in universe:
            name = asset['name']
            # Exclude large caps and fractional 'k' contracts
            if name not in self.excluded_coins and not name.startswith('k'):
                symbols.append(name)
                
        print(f"Loaded {len(symbols)} Hyperliquid perpetual contracts to scan.")
        
        # 2. Fetch daily candles concurrently
        now_ms = int(time.time() * 1000)
        start_ms = now_ms - (30 * 24 * 60 * 60 * 1000)
        results = []
        
        def process_symbol(symbol):
            try:
                # Thread-safe local Info client
                thread_info = Info(constants.MAINNET_API_URL, skip_ws=True)
                candles = thread_info.candles_snapshot(symbol, '1d', start_ms, now_ms)
                
                if len(candles) < 15:
                    return None
                    
                data = []
                for c in candles:
                    data.append({
                        'open': float(c['o']),
                        'high': float(c['h']),
                        'low': float(c['l']),
                        'close': float(c['c']),
                        'volume': float(c['v'])
                    })
                    
                df = pd.DataFrame(data)
                
                # Filtro direccional (solo velas verdes o retorno diario neto positivo)
                today_open = df.iloc[-1]['open']
                today_close = df.iloc[-1]['close']
                yesterday_close = df.iloc[-2]['close']
                is_up = (today_close > today_open) or (today_close > yesterday_close)
                if not is_up:
                    return None
                
                # Split historical and today
                df_hist = df.iloc[:-1]
                df_hist_baseline = df_hist.iloc[-self.baseline_days:]
                
                # Golden Strategy Metric: ln(High / Low)
                df_hist_baseline = df_hist_baseline.copy()
                df_hist_baseline['metric'] = np.log(df_hist_baseline['high'] / df_hist_baseline['low'])
                today_metric = np.log(df.iloc[-1]['high'] / df.iloc[-1]['low'])
                
                hist_mean = df_hist_baseline['metric'].mean()
                hist_vol = df_hist_baseline['metric'].std()
                
                z_score = (today_metric - hist_mean) / hist_vol if hist_vol > 0 else 0.0
                
                today_volume = df.iloc[-1]['volume']
                today_close = df.iloc[-1]['close']
                today_usd_volume = today_volume * today_close
                
                return {
                    'Coin': symbol,
                    'Today_Metric': today_metric,
                    'Hist_Mean': hist_mean,
                    'Hist_Volatility': hist_vol,
                    'Z_Score': z_score,
                    'USD_Volume': today_usd_volume
                }
            except Exception:
                return None

        with ThreadPoolExecutor(max_workers=15) as executor:
            futures = {executor.submit(process_symbol, s): s for s in symbols}
            completed = 0
            for future in as_completed(futures):
                completed += 1
                res = future.result()
                if res:
                    results.append(res)
                if completed % 50 == 0 or completed == len(symbols):
                    print(f"  Hyperliquid progress: {completed}/{len(symbols)} scanned.")
                    
        df_res = pd.DataFrame(results)
        if not df_res.empty:
            df_res = df_res.sort_values(by='Z_Score', ascending=False).reset_index(drop=True)
        return df_res
