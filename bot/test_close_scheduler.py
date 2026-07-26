import sys
import os
import time
import datetime
import threading

# Ensure the parent and current directory are in the import path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import config
import run_scan

def run_test():
    print("=====================================================================")
    print("  INICIANDO VALIDACIÓN EN VIVO DEL SCHEDULER DE CIERRE (T+1 MIN)")
    print("=====================================================================")
    
    # 1. Get current UTC time
    now_utc = datetime.datetime.now(datetime.timezone.utc)
    print(f"• Hora UTC actual del sistema: {now_utc.strftime('%H:%M:%S')}")
    
    # 2. Calculate target close time: T + 1 minute (or T + 2 if seconds are high)
    # If we are very close to the end of the minute (e.g. seconds > 45), use T+2 to avoid missing it
    seconds_left = 60 - now_utc.second
    minutes_to_add = 1 if seconds_left > 15 else 2
    
    target_utc = now_utc + datetime.timedelta(minutes=minutes_to_add)
    target_time_str = target_utc.strftime("%H:%M")
    
    # 3. Override close configuration in memory
    config.CLOSE_TIME_UTC = target_time_str
    # Set scan time to an unreachable value so we don't trigger scanning during this close test
    config.SCAN_TIME_UTC = "99:99"
    
    print(f"• Hora de cierre programada para prueba: {config.CLOSE_TIME_UTC} UTC")
    print("=====================================================================")
    print("Iniciando scheduler daemon en un hilo secundario...")
    print("Monitoreando y esperando a que se cumpla la hora de cierre...")
    print("=====================================================================\n")
    
    # 4. Start scheduler in background thread
    scheduler_thread = threading.Thread(target=run_scan.start_scheduler, daemon=True)
    scheduler_thread.start()
    
    # 5. Wait until the target time passes by 10 seconds
    target_dt = datetime.datetime.combine(
        now_utc.date(),
        datetime.time(target_utc.hour, target_utc.minute),
        datetime.timezone.utc
    )
    wait_until = target_dt + datetime.timedelta(seconds=10)
    
    try:
        while datetime.datetime.now(datetime.timezone.utc) < wait_until:
            now = datetime.datetime.now(datetime.timezone.utc)
            diff = (wait_until - now).total_seconds()
            sys.stdout.write(f"\r⏳ [TEST CL] Hora UTC: {now.strftime('%H:%M:%S')} | Faltan {max(0, int(diff)):02d}s para finalizar...")
            sys.stdout.flush()
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n❌ Test interrumpido por el usuario.")
        
    print("\n\n=====================================================================")
    print("      VALIDACIÓN COMPLETA - CIERRE SCHEDULER FINALIZADO")
    print("=====================================================================")

if __name__ == "__main__":
    run_test()
