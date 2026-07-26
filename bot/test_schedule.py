import sys
import os
import time
import datetime

# Ensure the parent and current directory are in the import path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import config
import run_scan

def run_smoke_test():
    print("=====================================================================")
    print("      INICIANDO PRUEBA DE HUMO DEL PROGRAMADOR (FIRMADO T+1 MIN)")
    print("=====================================================================")
    
    # 1. Obtener la hora UTC actual
    now_utc = datetime.datetime.now(datetime.timezone.utc)
    current_time_str = now_utc.strftime("%H:%M:%S")
    print(f"• Hora UTC actual del sistema: {current_time_str}")
    
    # 2. Calcular la hora de destino: T + 1 minuto
    target_utc = now_utc + datetime.timedelta(minutes=1)
    target_time_str = target_utc.strftime("%H:%M")
    
    # 3. Sobrescribir en caliente la variable de configuración en memoria
    config.SCAN_TIME_UTC = target_time_str
    print(f"• Hora de disparo configurada (T+1 Minuto): {config.SCAN_TIME_UTC} UTC")
    print("=====================================================================")
    print("El programador está activo y monitoreando el reloj.")
    print("Mostrando cuenta regresiva en vivo. Presiona Ctrl+C para cancelar.")
    print("=====================================================================\n")
    
    # 4. Bucle de monitoreo con cuenta regresiva en vivo
    try:
        triggered = False
        while not triggered:
            now = datetime.datetime.now(datetime.timezone.utc)
            current_hhmm = now.strftime("%H:%M")
            
            # Calcular segundos restantes precisos para el cambio de minuto
            seconds_remaining = 60 - now.second
            
            # Formatear barra de progreso visual premium
            progress_bar = "█" * (now.second // 3) + "░" * (20 - (now.second // 3))
            
            # Imprimir en consola en una sola línea (in-place status update)
            sys.stdout.write(f"\r⏳ [PROGRESO] [{progress_bar}] Reloj UTC: {now.strftime('%H:%M:%S')} | Siguiente minuto en: {seconds_remaining:02d}s | Destino: {config.SCAN_TIME_UTC} UTC")
            sys.stdout.flush()
            
            if current_hhmm == config.SCAN_TIME_UTC:
                triggered = True
                sys.stdout.write("\n\n")
                sys.stdout.flush()
                print("=====================================================================")
                print(f"⏰ ¡DISPARO ALCANZADO CON ÉXITO! ({current_hhmm} UTC)")
                print("Lanzando escáner de mercado Golden Strategy en vivo...")
                print("=====================================================================\n")
                
                # Ejecutar el escáner real
                run_scan.run_scanner()
                break
                
            time.sleep(0.5)
            
        print("\n=====================================================================")
        print("          PRUEBA DE HUMO FINALIZADA - SCHEDULER VALIDADO ✅")
        print("=====================================================================")
        
    except KeyboardInterrupt:
        print("\n\n❌ Prueba de humo cancelada por el usuario.")

if __name__ == "__main__":
    run_smoke_test()
