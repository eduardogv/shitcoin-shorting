import sys
import os
import time

# Ensure the parent and current directory are in the import path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import config
from scanner import GoldenStrategyScanner
import execution

def run_scanner():
    print("=====================================================================")
    print("        INICIANDO ESCANEO DE MERCADO EN VIVO (GOLDEN STRATEGY)")
    print("=====================================================================")
    
    status = config.is_configured()
    print(f"Estado de Configuración:")
    print(f"  • Binance Futures: {'✅ Habilitado' if status['binance'] else '❌ Deshabilitado (Sin API Keys)'}")
    print(f"  • Hyperliquid:     {'✅ Habilitado' if status['hyperliquid'] else '❌ Deshabilitado (Sin Wallet/Secret Key)'}")
    print(f"  • Velas Horarias (KLINES_1H): ❌ Desactivado (Para futuros hitos)")
    print("=====================================================================\n")
    
    scanner = GoldenStrategyScanner()
    start_time = time.time()
    
    # ---------------------------------------------------------------------
    # 1. ESCANEO HYPERLIQUID
    # ---------------------------------------------------------------------
    print("--- 1. PROCESANDO ESCANEO DE HYPERLIQUID ---")
    if status['hyperliquid']:
        hl_start = time.time()
        df_hl = scanner.scan_hyperliquid()
        hl_time = time.time() - hl_start
        
        if df_hl.empty:
            print("❌ No se pudieron calcular Z-Scores para Hyperliquid o no hay datos suficientes.")
        else:
            print(f"✅ Escaneo completado en {hl_time:.2f} segundos!")
            print(f"\n🏆 TOP 10 CANDIDATOS A SHORT (HYPERLIQUID):")
            print(f"    {'RANGO':<5} | {'MONEDA':<10} | {'Z-SCORE':<10} | {'MÉTRICA HOY':<12} | {'MEDIA 14D':<12} | {'VOLATILIDAD':<12} | {'VOLUMEN USD':<14}")
            print(f"    {'-'*91}")
            for idx, row in df_hl.head(10).iterrows():
                # Ignore stablecoins in display
                if row['Coin'] in ['USDT', 'USDC']:
                    continue
                rank = idx + 1
                print(f"    #{rank:<4} | {row['Coin']:<10} | {row['Z_Score']:<10.4f} | {row['Today_Metric']:<12.4f} | {row['Hist_Mean']:<12.4f} | {row['Hist_Volatility']:<12.4f} | ${row['USD_Volume']:<13,.2f}")
    else:
        print("⚠️ Hyperliquid no configurado. Omitiendo escaneo de este exchange...")
    print("---------------------------------------------------------------------\n")
    
    # ---------------------------------------------------------------------
    # 2. ESCANEO BINANCE FUTURES
    # ---------------------------------------------------------------------
    print("--- 2. PROCESANDO ESCANEO DE BINANCE FUTURES ---")
    if status['binance']:
        bin_start = time.time()
        df_bin = scanner.scan_binance()
        bin_time = time.time() - bin_start
        
        if df_bin.empty:
            print("❌ No se pudieron calcular Z-Scores para Binance o no hay datos suficientes.")
        else:
            print(f"✅ Escaneo completado en {bin_time:.2f} segundos!")
            print(f"\n🏆 TOP 10 CANDIDATOS A SHORT (BINANCE FUTURES):")
            print(f"    {'RANGO':<5} | {'MONEDA':<10} | {'Z-SCORE':<10} | {'MÉTRICA HOY':<12} | {'MEDIA 14D':<12} | {'VOLATILIDAD':<12} | {'VOLUMEN USD':<14}")
            print(f"    {'-'*91}")
            
            # Use iterator to track index rank correctly ignoring stablecoins
            rank = 0
            for idx, row in df_bin.iterrows():
                if row['Coin'] in ['USDT', 'USDC']:
                    continue
                rank += 1
                print(f"    #{rank:<4} | {row['Coin']:<10} | {row['Z_Score']:<10.4f} | {row['Today_Metric']:<12.4f} | {row['Hist_Mean']:<12.4f} | {row['Hist_Volatility']:<12.4f} | ${row['USD_Volume']:<13,.2f}")
                if rank >= 10:
                    break
    else:
        print("⚠️ Binance Futures no configurado. Omitiendo escaneo de este exchange...")
    
    total_time = time.time() - start_time
    print("=====================================================================")
    print(f"      ESCANEO FINALIZADO - TIEMPO TOTAL: {total_time:.2f} SEGUNDOS")
    print("=====================================================================")

def start_scheduler():
    import datetime
    
    print("=====================================================================")
    print("        INICIANDO DAEMON DE ESCANEO PROGRAMADO (GOLDEN STRATEGY)")
    print("=====================================================================")
    print(f"Hora UTC de disparo (Escaneo): {config.SCAN_TIME_UTC}")
    print(f"Hora UTC de disparo (Cierre):   {config.CLOSE_TIME_UTC}")
    print("El bot se mantendrá en ejecución continua sondeando el reloj en UTC.")
    print("Presiona Ctrl+C para finalizar.")
    print("=====================================================================\n")
    
    last_trigger_date = None
    last_close_trigger_date = None
    
    spinner_chars = ["|", "/", "-", "\\"]
    spinner_idx = 0
    
    while True:
        try:
            now = datetime.datetime.now(datetime.timezone.utc)
            current_time_str = now.strftime("%H:%M")
            current_date = now.date()
            
            # Show a dynamic spinner in-place if running in a TTY terminal
            if sys.stdout.isatty():
                spinner = spinner_chars[spinner_idx % 4]
                spinner_idx += 1
                sys.stdout.write(f"\r🤖 Bot activo {spinner} | Escaneo: {config.SCAN_TIME_UTC} UTC | Cierre: {config.CLOSE_TIME_UTC} UTC")
                sys.stdout.flush()
            
            # 1. Check if it matches scan target time and hasn't triggered today yet
            if current_time_str == config.SCAN_TIME_UTC and current_date != last_trigger_date:
                print(f"\n⏰ ¡Hora de disparo alcanzada! ({current_time_str} UTC). Iniciando procesos de escaneo...")
                
                # Check auto-entry flags
                triggered_any = False
                if config.AUTO_ENTRY_BINANCE:
                    execution.execute_binance_shorting(chat_id=config.TELEGRAM_USER_ID)
                    triggered_any = True
                if config.AUTO_ENTRY_HYPERLIQUID:
                    execution.execute_hyperliquid_shorting(chat_id=config.TELEGRAM_USER_ID)
                    triggered_any = True
                    
                # If auto-entry is disabled for both, just run normal scan print
                if not triggered_any:
                    run_scanner()
                    # If Telegram is configured, also send the daily scan list to user's chat!
                    if config.is_configured().get("telegram"):
                        import io
                        old_stdout = sys.stdout
                        new_stdout = io.StringIO()
                        sys.stdout = new_stdout
                        try:
                            run_scanner()
                        finally:
                            sys.stdout = old_stdout
                        scan_text = new_stdout.getvalue()
                        execution.send_telegram_notification(config.TELEGRAM_USER_ID, f"⏰ <b>Reporte de Escaneo Diario Automático:</b>\n<pre>{scan_text}</pre>")
                        
                last_trigger_date = current_date
                # Sleep 60 seconds to cross into the next minute and avoid duplicate triggers
                time.sleep(60)
                continue
                
            # 2. Check if it matches close target time and hasn't triggered today yet
            if current_time_str == config.CLOSE_TIME_UTC and current_date != last_close_trigger_date:
                print(f"\n⏰ ¡Hora de cierre alcanzada! ({current_time_str} UTC). Iniciando cierre de posiciones...")
                execution.close_all_positions(chat_id=config.TELEGRAM_USER_ID)
                
                last_close_trigger_date = current_date
                # Sleep 60 seconds to cross into the next minute and avoid duplicate triggers
                time.sleep(60)
                continue
                
            # Sleep a short duration to avoid high CPU usage
            time.sleep(1)
        except KeyboardInterrupt:
            print("\n❌ Scheduler detenido manualmente por el usuario. Saliendo...")
            break
        except Exception as e:
            print(f"\n⚠️ Error inesperado en el scheduler: {e}. Reintentando en 10 segundos...")
            time.sleep(10)

if __name__ == "__main__":
    if "--scheduler" in sys.argv or "-s" in sys.argv:
        start_scheduler()
    else:
        # Show help for how to use scheduler if run immediately
        print("💡 Consejo: Corre 'python run_scan.py --scheduler' para activar el programador automático UTC.\n")
        run_scanner()

