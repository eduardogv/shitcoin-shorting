import sys
import os
import time
import datetime
import threading

# Ensure the parent and current directory are in the import path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import config
import run_scan
from exchange_clients import BinanceFuturesClient

def run_test():
    print("=====================================================================")
    print("      INICIANDO VALIDACIÓN EN VIVO DEL AUTO-SCHEDULER (T+2 MIN)")
    print("=====================================================================")
    
    # 1. Obtener la hora UTC actual del sistema
    now_utc = datetime.datetime.now(datetime.timezone.utc)
    print(f"• Hora UTC actual del sistema: {now_utc.strftime('%H:%M:%S')}")
    
    # 2. Calcular la hora de disparo: T + 2 minutos
    target_utc = now_utc + datetime.timedelta(minutes=2)
    target_time_str = target_utc.strftime("%H:%M")
    
    # 3. Sobrescribir flags de ejecución en memoria
    config.SCAN_TIME_UTC = target_time_str
    config.AUTO_ENTRY_BINANCE = True
    config.AUTO_ENTRY_HYPERLIQUID = False # Solo Binance está activo para el test
    
    print(f"• Hora de disparo programada (T+2 Minutos): {config.SCAN_TIME_UTC} UTC")
    print(f"• Apertura Automática Binance: {config.AUTO_ENTRY_BINANCE}")
    print("=====================================================================")
    print("Iniciando scheduler daemon en un hilo secundario...")
    print("Monitoreando y esperando a que se cumpla el disparo y se ejecuten órdenes...")
    print("=====================================================================\n")
    
    # 4. Levantar el scheduler en un hilo daemon
    scheduler_thread = threading.Thread(target=run_scan.start_scheduler, daemon=True)
    scheduler_thread.start()
    
    # 5. Esperar hasta que pase la hora de destino por 15 segundos
    target_dt = datetime.datetime.combine(now_utc.date(), datetime.time(target_utc.hour, target_utc.minute), datetime.timezone.utc)
    wait_until = target_dt + datetime.timedelta(seconds=15)
    
    try:
        while datetime.datetime.now(datetime.timezone.utc) < wait_until:
            now = datetime.datetime.now(datetime.timezone.utc)
            diff = (wait_until - now).total_seconds()
            sys.stdout.write(f"\r⏳ [TEST] Hora UTC: {now.strftime('%H:%M:%S')} | Faltan {max(0, int(diff)):02d}s para iniciar auto-cierre...")
            sys.stdout.flush()
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n❌ Test interrumpido por el usuario.")
        
    print("\n\n=====================================================================")
    print("⚠️ DETECTANDO Y EJECUTANDO AUTO-CIERRE DE SEGURIDAD EN BINANCE...")
    print("=====================================================================")
    
    # 6. Conectar a Binance y cerrar de inmediato cualquier posición abierta de futuros
    client = BinanceFuturesClient(config.BINANCE_API_KEY, config.BINANCE_API_SECRET)
    positions = client.get_open_positions()
    
    if not positions:
        print("ℹ️ Ninguna posición abierta detectada en Binance Futures para cerrar.")
    else:
        print(f"Detectadas {len(positions)} posiciones activas. Colocando órdenes de cierre...")
        for p in positions:
            symbol = p['symbol']
            coin = p['coin']
            size = p['size']
            side = p['side']
            
            # Si entramos en SHORT (SELL), cerramos con BUY
            close_side = "BUY" if side == "SHORT" else "SELL"
            qty_str = client.format_quantity(symbol, size)
            
            print(f"  • Cerrando {coin} ({side} de tamaño {qty_str}) con orden {close_side}...")
            close_res = client.place_market_order(symbol, close_side, qty_str)
            if close_res['success']:
                print(f"    ✅ Posición de {coin} cerrada exitosamente (ID: {close_res['order_id']})")
            else:
                print(f"    ❌ Error al cerrar posición de {coin}: {close_res['error']}")
                
    print("=====================================================================")
    print("      VALIDACIÓN COMPLETA - AUTO-SCHEDULER Y AUTO-CIERRE CULMINADOS")
    print("=====================================================================")

if __name__ == "__main__":
    run_test()
