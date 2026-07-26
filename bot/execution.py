import sys
import os
import requests
import pandas as pd
import numpy as np

# Ensure the parent and current directory are in the import path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import config
from exchange_clients import BinanceFuturesClient, HyperliquidClient
from scanner import GoldenStrategyScanner

def send_telegram_notification(chat_id, text):
    """
    Utility to send text messages to Telegram.
    This avoids circular imports between execution.py and telegram_bot.py.
    """
    if not chat_id or not config.TELEGRAM_BOT_TOKEN or config.TELEGRAM_BOT_TOKEN == "tu_token_de_telegram_aqui":
        return
        
    url = f"https://api.telegram.org/bot{config.TELEGRAM_BOT_TOKEN}/sendMessage"
    
    # Split text if it exceeds 4000 characters
    max_len = 4000
    chunks = [text[i:i+max_len] for i in range(0, len(text), max_len)]
    
    for chunk in chunks:
        payload = {
            "chat_id": chat_id,
            "text": chunk,
            "parse_mode": "HTML"
        }
        try:
            requests.post(url, json=payload, timeout=12)
        except Exception as e:
            print(f"Error sending Telegram notification: {e}")

def execute_binance_shorting(chat_id=None):
    """
    Scans Binance Futures (USDT-M), calculates sizing, changes leverage,
    places SELL MARKET (Short) orders for the Top 5 candidates, and reports results.
    """
    msg_start = "⏳ <i>Iniciando ejecución automática en Binance Futures (USDT-M)...</i>"
    print(msg_start)
    send_telegram_notification(chat_id, msg_start)
    
    # 1. Scan market
    scanner = GoldenStrategyScanner()
    df = scanner.scan_binance()
    
    if df.empty:
        err_msg = "❌ Error al escanear Binance Futures. Ejecución abortada."
        print(err_msg)
        send_telegram_notification(chat_id, err_msg)
        return False
        
    # 2. Get top 5 candidates (excluding stablecoins)
    top_5 = []
    for idx, row in df.iterrows():
        coin = row['Coin']
        if coin in ['USDT', 'USDC']:
            continue
        top_5.append({
            'symbol': f"{coin}USDT",
            'coin': coin,
            'z_score': row['Z_Score']
        })
        if len(top_5) >= 5:
            break
            
    if not top_5:
        err_msg = "❌ No se encontraron candidatos válidos para shortear."
        print(err_msg)
        send_telegram_notification(chat_id, err_msg)
        return False
        
    # 3. Initialize Binance Client & Get balance
    client = BinanceFuturesClient(config.BINANCE_API_KEY, config.BINANCE_API_SECRET)
    balance_info = client.get_usdt_balance()
    
    if "error" in balance_info:
        err_msg = f"❌ Error de saldo en Binance: {balance_info['error']}"
        print(err_msg)
        send_telegram_notification(chat_id, err_msg)
        return False
        
    total_equity = balance_info['equity']
    available_margin = balance_info['available']
    
    # Position sizing in USD (5% allocation of total equity per coin)
    usd_per_trade = total_equity * config.POSITION_SIZE_PCT
    
    report = []
    report.append("🔮 <b>[EJECUCIÓN BINANCE]</b>")
    report.append(f"  • Cuenta: <code>Binance Futures</code>")
    report.append(f"  • Equidad: ${total_equity:,.2f} USDT")
    report.append(f"  • Margen Disponible: ${available_margin:,.2f} USDT")
    report.append(f"  • Asignación/Moneda: ${usd_per_trade:,.2f} USDT (5%)")
    report.append(f"  • Apalancamiento: {config.DEFAULT_LEVERAGE}x")
    report.append(f"  • Tipo de Orden: {config.ENTRY_ORDER_TYPE}")
    report.append("\n🛒 <b>Aperturas de Posiciones Cortas (SHORT):</b>\n")
    
    opened_count = 0
    for coin_data in top_5:
        symbol = coin_data['symbol']
        coin = coin_data['coin']
        z_score = coin_data['z_score']
        
        # A. Get current price
        price = client.get_ticker_price(symbol)
        if price == 0.0:
            report.append(f"❌ <b>{coin}:</b> Error al obtener precio.")
            continue
            
        # B. Calculate raw quantity
        qty_raw = usd_per_trade / price
        
        # C. Change leverage
        client.change_leverage(symbol, config.DEFAULT_LEVERAGE)
        
        # D. Format quantity using stepSize
        qty_str = client.format_quantity(symbol, qty_raw)
        if not qty_str:
            report.append(f"❌ <b>{coin}:</b> Cantidad calculated ({qty_raw:.4f}) es menor al lote mínimo.")
            continue
            
        # E. Place SELL market order (Hedge Mode handles internally)
        order_res = client.place_market_order(symbol, "SELL", qty_str)
        if order_res['success']:
            opened_count += 1
            report.append(f"✅ <b>{coin} (Z: {z_score:.2f})</b>")
            report.append(f"  • Cantidad: {qty_str} ({usd_per_trade:,.2f} USDT nominal)")
            report.append(f"  • Entrada: ${price:,.4f}")
        else:
            report.append(f"❌ <b>{coin}:</b> Error: {order_res['error']}")
            
        report.append("") # spacer
        
    report.append(f"📋 <b>Resumen:</b> Abiertas exitosamente {opened_count} de 5 posiciones en Binance.")
    report_text = "\n".join(report)
    print(report_text)
    send_telegram_notification(chat_id, report_text)
    return True

def execute_hyperliquid_shorting(chat_id=None):
    """
    Scans Hyperliquid perp universe, calculates sizing, changes leverage,
    places SELL MARKET (Short) orders for the Top 5 candidates, and reports results.
    """
    status = config.is_configured()
    if not status['hyperliquid']:
        err_msg = "⚠️ Hyperliquid no está configurado. Omitiendo ejecución..."
        print(err_msg)
        send_telegram_notification(chat_id, err_msg)
        return False
        
    msg_start = "⏳ <i>Iniciando ejecución automática en Hyperliquid Perps...</i>"
    print(msg_start)
    send_telegram_notification(chat_id, msg_start)
    
    # 1. Scan market
    scanner = GoldenStrategyScanner()
    df = scanner.scan_hyperliquid()
    
    if df.empty:
        err_msg = "❌ Error al escanear Hyperliquid Perps. Ejecución abortada."
        print(err_msg)
        send_telegram_notification(chat_id, err_msg)
        return False
        
    # 2. Get top 5 candidates (excluding stables)
    top_5 = []
    for idx, row in df.iterrows():
        coin = row['Coin']
        if coin in ['USDT', 'USDC']:
            continue
        top_5.append({
            'coin': coin,
            'z_score': row['Z_Score']
        })
        if len(top_5) >= 5:
            break
            
    if not top_5:
        err_msg = "❌ No se encontraron candidatos válidos en Hyperliquid."
        print(err_msg)
        send_telegram_notification(chat_id, err_msg)
        return False
        
    # 3. Initialize Client & Get balance
    client = HyperliquidClient(config.HYPERLIQUID_WALLET_ADDRESS, config.HYPERLIQUID_SECRET_KEY)
    balance_info = client.get_usdc_balance()
    
    if "error" in balance_info:
        err_msg = f"❌ Error de saldo en Hyperliquid: {balance_info['error']}"
        print(err_msg)
        send_telegram_notification(chat_id, err_msg)
        return False
        
    total_equity = balance_info['equity']
    available_margin = balance_info['available']
    
    # Position sizing
    usd_per_trade = total_equity * config.POSITION_SIZE_PCT
    
    report = []
    report.append("🔮 <b>[EJECUCIÓN HYPERLIQUID]</b>")
    report.append(f"  • Cuenta: <code>Hyperliquid</code>")
    report.append(f"  • Equidad: ${total_equity:,.2f} USDC")
    report.append(f"  • Margen Disponible: ${available_margin:,.2f} USDC")
    report.append(f"  • Asignación/Moneda: ${usd_per_trade:,.2f} USDC (5%)")
    report.append(f"  • Apalancamiento: {config.DEFAULT_LEVERAGE}x")
    report.append(f"  • Tipo de Orden: {config.ENTRY_ORDER_TYPE}")
    report.append("\n🛒 <b>Aperturas de Posiciones Cortas (SHORT - Hyperliquid):</b>\n")
    
    if not client.exchange:
        err_msg = "❌ Error: La llave privada Ethereum no está configurada para Hyperliquid."
        print(err_msg)
        send_telegram_notification(chat_id, err_msg)
        return False
        
    opened_count = 0
    for coin_data in top_5:
        coin = coin_data['coin']
        z_score = coin_data['z_score']
        
        # A. Query mid price
        price = client.get_mid_price(coin)
        if price == 0.0:
            report.append(f"❌ <b>{coin}:</b> Error al obtener precio mid.")
            continue
            
        # B. Calculate raw quantity
        qty_raw = usd_per_trade / price
        
        # C. Change leverage
        client.change_leverage(coin, config.DEFAULT_LEVERAGE)
        
        # D. Place Order (Short: is_buy = False)
        order_res = client.place_market_order(coin, is_buy=False, quantity=qty_raw)
        if order_res['success']:
            opened_count += 1
            report.append(f"✅ <b>{coin} (Z: {z_score:.2f})</b>")
            report.append(f"  • Cantidad: {qty_raw:.4f} ({usd_per_trade:,.2f} USDC nominal)")
            report.append(f"  • Entrada: ${price:,.4f}")
        else:
            report.append(f"❌ <b>{coin}:</b> Error: {order_res['error']}")
            
        report.append("") # spacer
        
    report.append(f"📋 <b>Resumen:</b> Abiertas exitosamente {opened_count} de 5 posiciones en Hyperliquid.")
    report_text = "\n".join(report)
    print(report_text)
    send_telegram_notification(chat_id, report_text)
    return True

def close_all_positions(chat_id=None):
    """
    Retrieves all open positions on both configured exchanges (Binance Futures & Hyperliquid)
    and places LIMIT orders at the current market price to close them completely.
    """
    msg_start = "⏳ <i>Iniciando cierre automático de posiciones mediante órdenes LIMIT...</i>"
    print(msg_start)
    send_telegram_notification(chat_id, msg_start)
    
    status = config.is_configured()
    report = []
    report.append("🔮 <b>[CIERRE DE POSICIONES]</b>")
    
    closed_binance = 0
    closed_hl = 0
    errors = 0
    
    # 1. BINANCE FUTURES CLOSING
    if status['binance']:
        client_bin = BinanceFuturesClient(config.BINANCE_API_KEY, config.BINANCE_API_SECRET)
        positions = client_bin.get_open_positions()
        
        if not positions:
            report.append("🟡 <b>Binance:</b> No se detectaron posiciones abiertas.")
        else:
            report.append("🟡 <b>Cerrando posiciones en Binance Futures:</b>")
            for pos in positions:
                symbol = pos['symbol']
                coin = pos['coin']
                side = pos['side'] # 'LONG' or 'SHORT'
                size = pos['size']
                
                # Fetch exact ticker price at this moment (1:00 UTC)
                price = client_bin.get_ticker_price(symbol)
                if price == 0.0:
                    report.append(f"  ❌ <b>{coin}:</b> Error al obtener precio de ticker.")
                    errors += 1
                    continue
                
                # Determine close order side
                close_side = "BUY" if side == "SHORT" else "SELL"
                
                # Format price and quantity
                qty_str = client_bin.format_quantity(symbol, size)
                price_str = client_bin.format_price(symbol, price)
                
                if not qty_str:
                    report.append(f"  ❌ <b>{coin}:</b> Cantidad formatted es inválida o menor al lote mínimo.")
                    errors += 1
                    continue
                
                # Place limit close order
                order_res = client_bin.place_limit_order(
                    symbol=symbol,
                    side=close_side,
                    quantity_str=qty_str,
                    price_str=price_str,
                    position_side=side # e.g. SHORT / LONG (critical for Hedge Mode)
                )
                
                if order_res['success']:
                    closed_binance += 1
                    report.append(f"  ✅ <b>{coin} LIMIT Close</b> enviado: {close_side} {qty_str} @ ${price_str}")
                else:
                    report.append(f"  ❌ <b>{coin}:</b> Error: {order_res['error']}")
                    errors += 1
                    
    # 2. HYPERLIQUID CLOSING
    if status['hyperliquid']:
        client_hl = HyperliquidClient(config.HYPERLIQUID_WALLET_ADDRESS, config.HYPERLIQUID_SECRET_KEY)
        positions = client_hl.get_open_positions()
        
        if not positions:
            report.append("🟣 <b>Hyperliquid:</b> No se detectaron posiciones abiertas.")
        else:
            report.append("🟣 <b>Cerrando posiciones en Hyperliquid Perps:</b>")
            for pos in positions:
                coin = pos['coin']
                side = pos['side'] # 'LONG' or 'SHORT'
                size = pos['size']
                
                # Fetch exact mid price at this moment
                price = client_hl.get_mid_price(coin)
                if price == 0.0:
                    report.append(f"  ❌ <b>{coin}:</b> Error al obtener precio mid.")
                    errors += 1
                    continue
                
                # Close side: True = BUY (closes SHORT), False = SELL (closes LONG)
                is_buy = True if side == "SHORT" else False
                close_side_str = "BUY" if is_buy else "SELL"
                
                # Place limit close order
                order_res = client_hl.place_limit_order(
                    coin=coin,
                    is_buy=is_buy,
                    quantity=size,
                    price=price,
                    reduce_only=True
                )
                
                if order_res['success']:
                    closed_hl += 1
                    # Format to 5 significant figures for presentation
                    limit_px = float(f"{price:.5g}")
                    report.append(f"  ✅ <b>{coin} LIMIT Close</b> enviado: {close_side_str} {size:g} @ ${limit_px:,.4f}")
                else:
                    report.append(f"  ❌ <b>{coin}:</b> Error: {order_res['error']}")
                    errors += 1
                    
    report.append(f"\n📋 <b>Resumen de Cierre:</b> Enviadas {closed_binance} órdenes en Binance y {closed_hl} en Hyperliquid. Errores: {errors}.")
    report_text = "\n".join(report)
    print(report_text)
    send_telegram_notification(chat_id, report_text)
    return True
