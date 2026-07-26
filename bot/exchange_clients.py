import hmac
import hashlib
import time
import requests
from hyperliquid.info import Info
from hyperliquid.utils import constants

class BinanceFuturesClient:
    def __init__(self, api_key, api_secret):
        self.api_key = api_key
        self.api_secret = api_secret
        self.base_url = "https://fapi.binance.com"

    def _signed_request(self, method, endpoint, params=None):
        if params is None:
            params = {}
        
        # Binance requires signature and timestamp
        timestamp = int(time.time() * 1000)
        params['timestamp'] = timestamp
        
        # Create query string
        query_string = "&".join([f"{k}={v}" for k, v in params.items()])
        
        # Sign query string using SHA256 HMAC
        signature = hmac.new(
            self.api_secret.encode('utf-8'),
            query_string.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()
        
        # Append signature
        query_string += f"&signature={signature}"
        
        url = f"{self.base_url}{endpoint}?{query_string}"
        headers = {
            'X-MBX-APIKEY': self.api_key
        }
        
        response = requests.request(method, url, headers=headers, timeout=15)
        if response.status_code != 200:
            raise Exception(f"Binance API Error {response.status_code}: {response.text}")
        return response.json()


    def get_usdt_balance(self):
        """
        Fetches the total equity and available USDT margin balance.
        """
        if not self.api_key or not self.api_secret:
            return {"equity": 0.0, "available": 0.0, "error": "API Keys not configured"}
            
        try:
            balances = self._signed_request("GET", "/fapi/v2/balance")
            for item in balances:
                if item.get('asset') == 'USDT':
                    return {
                        "equity": float(item.get('balance', 0.0)),
                        "available": float(item.get('availableBalance', 0.0)),
                        "raw_data": item
                    }
            return {"equity": 0.0, "available": 0.0, "error": "USDT asset not found in balances"}
        except Exception as e:
            return {"equity": 0.0, "available": 0.0, "error": str(e)}

    def get_open_positions(self):
        """
        Fetches any currently open positions on Binance Futures (USDT-M).
        """
        if not self.api_key or not self.api_secret:
            return []
            
        try:
            positions_risk = self._signed_request("GET", "/fapi/v2/positionRisk")
            active_positions = []
            
            for pos in positions_risk:
                size = float(pos.get('positionAmt', 0.0))
                if size != 0.0:
                    symbol = pos.get('symbol', '')
                    coin = symbol.replace('USDT', '')
                    entry_px = float(pos.get('entryPrice', 0.0))
                    mark_px = float(pos.get('markPrice', 0.0))
                    pnl = float(pos.get('unRealizedProfit', 0.0))
                    side = "LONG" if size > 0 else "SHORT"
                    
                    active_positions.append({
                        'exchange': 'Binance',
                        'symbol': symbol,
                        'coin': coin,
                        'side': side,
                        'size': abs(size),
                        'entry_price': entry_px,
                        'mark_price': mark_px,
                        'pnl': pnl,
                        'leverage': int(pos.get('leverage', 1))
                    })
            return active_positions
        except Exception as e:
            print(f"Error fetching Binance positions: {e}")
            return []

    def get_ticker_price(self, symbol):
        """
        Fetches the current ticker price for a symbol on Binance Futures.
        """
        try:
            url = f"{self.base_url}/fapi/v1/ticker/price?symbol={symbol}"
            response = requests.get(url, timeout=10)
            response.raise_for_status()
            return float(response.json().get('price', 0.0))
        except Exception as e:
            print(f"Error fetching Binance ticker price for {symbol}: {e}")
            return 0.0

    def get_symbol_precisions(self):
        """
        Fetches and caches symbol precisions and rules from exchangeInfo.
        """
        if hasattr(self, '_symbol_precisions') and self._symbol_precisions:
            return self._symbol_precisions
            
        try:
            url = f"{self.base_url}/fapi/v1/exchangeInfo"
            response = requests.get(url, timeout=10)
            response.raise_for_status()
            data = response.json()
            precisions = {}
            for s in data['symbols']:
                lot_size_filter = next((f for f in s['filters'] if f['filterType'] == 'LOT_SIZE'), None)
                step_size = float(lot_size_filter['stepSize']) if lot_size_filter else 0.0
                min_qty = float(lot_size_filter['minQty']) if lot_size_filter else 0.0
                
                precisions[s['symbol']] = {
                    'quantityPrecision': int(s['quantityPrecision']),
                    'pricePrecision': int(s['pricePrecision']),
                    'minQty': min_qty,
                    'stepSize': step_size
                }
            self._symbol_precisions = precisions
            return precisions
        except Exception as e:
            print(f"Error fetching Binance exchangeInfo: {e}")
            return {}

    def format_quantity(self, symbol, quantity):
        """
        Formats a quantity according to symbol LOT_SIZE rules to prevent API errors.
        """
        import math
        precisions = self.get_symbol_precisions()
        info = precisions.get(symbol)
        if not info:
            return f"{quantity:.4f}" # fallback
            
        qty_precision = info['quantityPrecision']
        step_size = info['stepSize']
        min_qty = info['minQty']
        
        if step_size > 0:
            quantity = math.floor(quantity / step_size) * step_size
            
        quantity_str = f"{quantity:.{qty_precision}f}"
        
        if float(quantity_str) < min_qty:
            return None
            
        return quantity_str

    def format_price(self, symbol, price):
        """
        Formats a price according to symbol pricePrecision rules to prevent API errors.
        """
        precisions = self.get_symbol_precisions()
        info = precisions.get(symbol)
        if not info:
            return f"{price:.4f}" # fallback
            
        price_precision = info['pricePrecision']
        return f"{price:.{price_precision}f}"

    def place_limit_order(self, symbol, side, quantity_str, price_str, position_side='SHORT'):
        """
        Places a limit order on Binance Futures, automatically adapting to Hedge or One-Way Mode.
        """
        if not self.api_key or not self.api_secret:
            return {"success": False, "error": "API Keys not configured"}
            
        # Query position mode to check for Hedge Mode
        try:
            mode_res = self._signed_request("GET", "/fapi/v1/positionSide/dual")
            is_hedge = mode_res.get('dualSidePosition', False)
        except Exception as e:
            print(f"Error querying position mode: {e}")
            is_hedge = False
            
        params = {
            'symbol': symbol,
            'side': side.upper(),
            'type': 'LIMIT',
            'quantity': quantity_str,
            'price': price_str,
            'timeInForce': 'GTC'
        }
        
        # If in Hedge Mode, we MUST specify the positionSide (e.g. SHORT)
        # If in One-Way Mode, we set reduceOnly=true
        if is_hedge:
            params['positionSide'] = position_side.upper()
        else:
            params['reduceOnly'] = 'true'
        
        try:
            res = self._signed_request("POST", "/fapi/v1/order", params)
            return {"success": True, "order_id": res.get('orderId'), "raw": res}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def change_leverage(self, symbol, leverage):
        """
        Changes the leverage for a symbol on Binance Futures.
        """
        if not self.api_key or not self.api_secret:
            return {"success": False, "error": "API Keys not configured"}
            
        params = {
            'symbol': symbol,
            'leverage': int(leverage)
        }
        try:
            res = self._signed_request("POST", "/fapi/v1/leverage", params)
            return {"success": True, "raw": res}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def place_market_order(self, symbol, side, quantity_str, position_side='SHORT'):
        """
        Places a market order on Binance Futures, automatically adapting to Hedge or One-Way Mode.
        """
        if not self.api_key or not self.api_secret:
            return {"success": False, "error": "API Keys not configured"}
            
        # Query position mode to check for Hedge Mode
        try:
            mode_res = self._signed_request("GET", "/fapi/v1/positionSide/dual")
            is_hedge = mode_res.get('dualSidePosition', False)
        except Exception as e:
            print(f"Error querying position mode: {e}")
            is_hedge = False
            
        params = {
            'symbol': symbol,
            'side': side.upper(),
            'type': 'MARKET',
            'quantity': quantity_str
        }
        
        # If in Hedge Mode, we MUST specify the positionSide (e.g. SHORT)
        # If in One-Way Mode, we omit it so it defaults to BOTH
        if is_hedge:
            params['positionSide'] = position_side.upper()
        
        try:
            res = self._signed_request("POST", "/fapi/v1/order", params)
            return {"success": True, "order_id": res.get('orderId'), "raw": res}
        except Exception as e:
            return {"success": False, "error": str(e)}



class HyperliquidClient:
    def __init__(self, wallet_address, secret_key=None):
        self.wallet_address = wallet_address
        self.secret_key = secret_key
        self.info = Info(constants.MAINNET_API_URL, skip_ws=True)
        self.exchange = None
        
        if secret_key and wallet_address:
            try:
                import eth_account
                wallet = eth_account.Account.from_key(secret_key)
                from hyperliquid.exchange import Exchange
                self.exchange = Exchange(wallet, constants.MAINNET_API_URL)
            except Exception as e:
                print(f"Error initializing Hyperliquid Exchange: {e}")

    def get_usdc_balance(self):
        """
        Fetches the total account equity and withdrawable USDC balance on Hyperliquid.
        """
        if not self.wallet_address:
            return {"equity": 0.0, "available": 0.0, "error": "Wallet address not configured"}
            
        try:
            state = self.info.user_state(self.wallet_address)
            margin_summary = state.get('marginSummary', {})
            return {
                "equity": float(margin_summary.get('accountValue', 0.0)),
                "available": float(state.get('withdrawable', 0.0)),
                "raw_data": state
            }
        except Exception as e:
            return {"equity": 0.0, "available": 0.0, "error": str(e)}

    def get_open_positions(self):
        """
        Fetches any currently open perp positions on Hyperliquid.
        """
        if not self.wallet_address:
            return []
            
        try:
            state = self.info.user_state(self.wallet_address)
            active_positions = []
            
            for item in state.get('assetPositions', []):
                p = item.get('position', {})
                size = float(p.get('sentry', 0.0))
                if size != 0.0:
                    coin = p.get('coin', '')
                    entry_px = float(p.get('entryPx', 0.0))
                    mark_px = float(p.get('markPx', 0.0))
                    pnl = float(p.get('unrealizedPnl', 0.0))
                    side = "LONG" if size > 0 else "SHORT"
                    
                    active_positions.append({
                        'exchange': 'Hyperliquid',
                        'symbol': coin,
                        'coin': coin,
                        'side': side,
                        'size': abs(size),
                        'entry_price': entry_px,
                        'mark_price': mark_px,
                        'pnl': pnl,
                        'leverage': int(p.get('leverage', {}).get('value', 1))
                    })
            return active_positions
        except Exception as e:
            print(f"Error fetching Hyperliquid positions: {e}")
            return []

    def get_mid_price(self, coin):
        """
        Fetches the current mid price for a coin on Hyperliquid.
        """
        try:
            all_mids = self.info.all_mids()
            return float(all_mids.get(coin, 0.0))
        except Exception as e:
            print(f"Error fetching Hyperliquid mid price for {coin}: {e}")
            return 0.0

    def get_sz_decimals(self, coin):
        """
        Fetches the size decimals (precision) required for a coin on Hyperliquid meta.
        """
        try:
            meta = self.info.meta()
            for asset in meta.get('universe', []):
                if asset['name'] == coin:
                    return int(asset['szDecimals'])
            return 2
        except Exception as e:
            print(f"Error fetching Hyperliquid decimals for {coin}: {e}")
            return 2

    def change_leverage(self, coin, leverage):
        """
        Changes the leverage for a coin on Hyperliquid.
        """
        if not self.exchange:
            return {"success": False, "error": "Exchange client not configured (no secret key)"}
            
        try:
            res = self.exchange.update_leverage(int(leverage), coin)
            return {"success": True, "raw": res}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def place_market_order(self, coin, is_buy, quantity):
        """
        Places a market order on Hyperliquid.
        """
        if not self.exchange:
            return {"success": False, "error": "Exchange client not configured (no secret key)"}
            
        try:
            import math
            sz_decimals = self.get_sz_decimals(coin)
            factor = 10 ** sz_decimals
            sz = math.floor(quantity * factor) / factor
            
            res = self.exchange.market_open(coin, is_buy, sz)
            if res.get('status') == 'ok':
                return {"success": True, "raw": res}
            else:
                # Format error response cleanly
                err = res.get('response', {}).get('data', {}).get('statuses', [{}])[0].get('error', 'Unknown Error')
                return {"success": False, "error": err, "raw": res}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def place_limit_order(self, coin, is_buy, quantity, price, reduce_only=True):
        """
        Places a limit order on Hyperliquid.
        """
        if not self.exchange:
            return {"success": False, "error": "Exchange client not configured (no secret key)"}
            
        try:
            import math
            sz_decimals = self.get_sz_decimals(coin)
            factor = 10 ** sz_decimals
            sz = math.floor(quantity * factor) / factor
            
            # Format price to 5 significant figures for Hyperliquid
            limit_px = float(f"{price:.5g}")
            
            res = self.exchange.order(
                coin,
                is_buy,
                sz,
                limit_px,
                order_type={"limit": {"tif": "Gtc"}},
                reduce_only=reduce_only
            )
            if res.get('status') == 'ok':
                return {"success": True, "raw": res}
            else:
                err = res.get('response', {}).get('data', {}).get('statuses', [{}])[0].get('error', 'Unknown Error')
                return {"success": False, "error": err, "raw": res}
        except Exception as e:
            return {"success": False, "error": str(e)}

