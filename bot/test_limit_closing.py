import sys
import os
import datetime

# Ensure the parent and current directory are in the import path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import config
import execution
from exchange_clients import BinanceFuturesClient, HyperliquidClient

def run_test():
    print("=====================================================================")
    print("          DIAGNÓSTICO Y VERIFICACIÓN DE CIERRE LÍMITE")
    print("=====================================================================")
    print(f"Configuración cargada:")
    print(f"  • SCAN_TIME_UTC:  {config.SCAN_TIME_UTC}")
    print(f"  • CLOSE_TIME_UTC: {config.CLOSE_TIME_UTC}")
    print(f"  • Telegram ID:    {config.TELEGRAM_USER_ID}")
    
    status = config.is_configured()
    print(f"\nEstado de integración:")
    print(f"  • Binance:     {'✅ Configurado' if status['binance'] else '❌ No configurado'}")
    print(f"  • Hyperliquid: {'✅ Configurado' if status['hyperliquid'] else '❌ No configurado'}")
    
    # 1. Test Position Retrieval & Formatting on Binance
    if status['binance']:
        print("\n--- [Prueba Binance] ---")
        client_bin = BinanceFuturesClient(config.BINANCE_API_KEY, config.BINANCE_API_SECRET)
        print("Consultando posiciones abiertas...")
        positions = client_bin.get_open_positions()
        print(f"Se encontraron {len(positions)} posiciones abiertas.")
        
        # Test formatting on a sample symbol
        sample_symbol = "BTCUSDT"
        ticker = client_bin.get_ticker_price(sample_symbol)
        if ticker > 0:
            qty_formatted = client_bin.format_quantity(sample_symbol, 0.0012345)
            price_formatted = client_bin.format_price(sample_symbol, ticker)
            print(f"Prueba de formato para {sample_symbol}:")
            print(f"  • Precio ticker real: {ticker}")
            print(f"  • Precio formateado:  {price_formatted}")
            print(f"  • Cantidad 0.0012345 formateada: {qty_formatted}")
            
    # 2. Test Position Retrieval & Formatting on Hyperliquid
    if status['hyperliquid']:
        print("\n--- [Prueba Hyperliquid] ---")
        client_hl = HyperliquidClient(config.HYPERLIQUID_WALLET_ADDRESS, config.HYPERLIQUID_SECRET_KEY)
        print("Consultando posiciones abiertas...")
        positions = client_hl.get_open_positions()
        print(f"Se encontraron {len(positions)} posiciones abiertas.")
        
        sample_coin = "BTC"
        price = client_hl.get_mid_price(sample_coin)
        if price > 0:
            sz_decimals = client_hl.get_sz_decimals(sample_coin)
            # Test how the limit price formatter runs
            limit_px = float(f"{price:.5g}")
            print(f"Prueba de formato para {sample_coin}:")
            print(f"  • Precio mid real: {price}")
            print(f"  • Precio formateado (5g): {limit_px}")
            print(f"  • Decimales de cantidad: {sz_decimals}")

    print("\n--- [Prueba Ejecución close_all_positions] ---")
    # This runs the complete close routine (in dry mode/actual mode depending on whether positions exist)
    success = execution.close_all_positions(chat_id=config.TELEGRAM_USER_ID)
    print(f"\nResultado de la prueba close_all_positions: {'✅ ÉXITO' if success else '❌ FALLO'}")
    print("=====================================================================")

if __name__ == "__main__":
    run_test()
