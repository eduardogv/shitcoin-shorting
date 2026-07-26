import sys
import os

# Ensure the parent and current directory are in the import path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import config
from exchange_clients import BinanceFuturesClient, HyperliquidClient

def run_test():
    print("=====================================================================")
    print("      INICIANDO TEST DE CONEXIÓN Y AUTENTICACIÓN CON EXCHANGES")
    print("=====================================================================")
    
    status = config.is_configured()
    print(f"Estado de Configuración:")
    print(f"  • Binance Futures: {'✅ Configurado' if status['binance'] else '❌ No Configurado'}")
    print(f"  • Hyperliquid:     {'✅ Configurado' if status['hyperliquid'] else '❌ No Configurado'}")
    print("=====================================================================\n")
    
    # ---------------------------------------------------------------------
    # 1. TEST HYPERLIQUID
    # ---------------------------------------------------------------------
    print("--- 1. PROCESANDO HYPERLIQUID (USDC Perpetuals) ---")
    if status['hyperliquid']:
        client_hl = HyperliquidClient(config.HYPERLIQUID_WALLET_ADDRESS)
        balance_hl = client_hl.get_usdc_balance()
        
        if "error" in balance_hl:
            print(f"❌ Error al consultar balance de Hyperliquid: {balance_hl['error']}")
        else:
            print(f"✅ Conexión con Hyperliquid Establecida!")
            print(f"  • Dirección de Wallet: {config.HYPERLIQUID_WALLET_ADDRESS}")
            print(f"  • Equidad Total de la Cuenta: ${balance_hl['equity']:,.2f} USDC")
            print(f"  • Margen Disponible (Withdrawable): ${balance_hl['available']:,.2f} USDC")
            
            # Consultar Posiciones Abiertas
            positions_hl = client_hl.get_open_positions()
            if not positions_hl:
                print("  • Posiciones Abiertas: Ninguna posición activa en Hyperliquid.")
            else:
                print(f"  • Posiciones Abiertas ({len(positions_hl)} activas):")
                print(f"    {'MONEDA':<10} | {'LADO':<6} | {'TAMAÑO':<10} | {'PRECIO ENTRADA':<14} | {'PRECIO MARCA':<14} | {'PALANCA':<8} | {'PNL (USDC)':<12}")
                print(f"    {'-'*88}")
                for p in positions_hl:
                    pnl_str = f"${p['pnl']:+,.2f}"
                    print(f"    {p['coin']:<10} | {p['side']:<6} | {p['size']:<10g} | ${p['entry_price']:<13,.4f} | ${p['mark_price']:<13,.4f} | {p['leverage']:<7}x | {pnl_str:<12}")
    else:
        print("⚠️ Hyperliquid no configurado. Omitiendo test...")
    print("---------------------------------------------------------------------\n")
    
    # ---------------------------------------------------------------------
    # 2. TEST BINANCE
    # ---------------------------------------------------------------------
    print("--- 2. PROCESANDO BINANCE FUTURES (USDT-M) ---")
    if status['binance']:
        client_bin = BinanceFuturesClient(config.BINANCE_API_KEY, config.BINANCE_API_SECRET)
        balance_bin = client_bin.get_usdt_balance()
        
        if "error" in balance_bin:
            print(f"❌ Error al consultar balance de Binance: {balance_bin['error']}")
        else:
            print(f"✅ Conexión con Binance Futures Establecida!")
            print(f"  • Equidad Total de la Cuenta: ${balance_bin['equity']:,.2f} USDT")
            print(f"  • Margen Disponible: ${balance_bin['available']:,.2f} USDT")
            
            # Consultar Posiciones Abiertas
            positions_bin = client_bin.get_open_positions()
            if not positions_bin:
                print("  • Posiciones Abiertas: Ninguna posición activa en Binance Futures.")
            else:
                print(f"  • Posiciones Abiertas ({len(positions_bin)} activas):")
                print(f"    {'MONEDA':<10} | {'LADO':<6} | {'TAMAÑO':<10} | {'PRECIO ENTRADA':<14} | {'PRECIO MARCA':<14} | {'PALANCA':<8} | {'PNL (USDT)':<12}")
                print(f"    {'-'*88}")
                for p in positions_bin:
                    pnl_str = f"${p['pnl']:+,.2f}"
                    print(f"    {p['coin']:<10} | {p['side']:<6} | {p['size']:<10g} | ${p['entry_price']:<13,.4f} | ${p['mark_price']:<13,.4f} | {p['leverage']:<7}x | {pnl_str:<12}")
    else:
        print("⚠️ Binance Futures no configurado. Omitiendo test...")
    print("=====================================================================")
    print("                    FIN DEL TEST DE CONEXIÓN")
    print("=====================================================================")

if __name__ == "__main__":
    run_test()
