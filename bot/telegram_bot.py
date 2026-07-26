import sys
import os
import time
import io
import datetime
import requests

# Ensure the parent and current directory are in the import path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import config
import test_auth
from exchange_clients import BinanceFuturesClient, HyperliquidClient
import execution

def send_message(chat_id, text, reply_markup=None):
    """
    Sends a message to a specific Telegram chat, supporting HTML parsing and splitting if too long.
    """
    url = f"https://api.telegram.org/bot{config.TELEGRAM_BOT_TOKEN}/sendMessage"
    
    # Split text if it exceeds Telegram's limit of 4096 characters
    max_len = 4000
    chunks = [text[i:i+max_len] for i in range(0, len(text), max_len)]
    
    for idx, chunk in enumerate(chunks):
        payload = {
            "chat_id": chat_id,
            "text": chunk,
            "parse_mode": "HTML"
        }
        # Only attach reply_markup to the final chunk
        if reply_markup and idx == len(chunks) - 1:
            payload["reply_markup"] = reply_markup
            
        try:
            res = requests.post(url, json=payload, timeout=12)
            res.raise_for_status()
        except Exception as e:
            print(f"Error sending message to Telegram: {e}")

def send_keyboard(chat_id, text):
    """
    Sends a message containing the persistent menu keyboard buttons.
    """
    keyboard = {
        "keyboard": [
            ["🔍 1. Test exchanges", "📊 2. Run Scan"],
            ["🟡 3. Binance-Scan and enter positions"],
            ["🟣 4. Hyperliquid-Scan and enter positions"],
            ["⏰ 5. Check scheduler status", "💼 6. Show open positions"]
        ],
        "resize_keyboard": True
    }
    send_message(chat_id, text, reply_markup=keyboard)

def handle_test_exchanges(chat_id):
    send_message(chat_id, "⏳ <i>Ejecutando diagnóstico de exchanges... Por favor espera.</i>")
    
    # Redirect stdout to capture output of test_auth
    old_stdout = sys.stdout
    new_stdout = io.StringIO()
    sys.stdout = new_stdout
    
    try:
        test_auth.run_test()
    except Exception as e:
        print(f"Error executing test_auth: {e}")
    finally:
        sys.stdout = old_stdout
        
    output = new_stdout.getvalue()
    
    # Format and send output in a monospace pre-formatted code block
    formatted_output = f"🔍 <b>Resultado de Autenticación:</b>\n<pre>{output}</pre>"
    send_message(chat_id, formatted_output)

def handle_run_scan(chat_id):
    send_message(chat_id, "⏳ <i>Ejecutando escaneo Golden Strategy en caliente en memoria...</i>")
    
    from scanner import GoldenStrategyScanner
    scanner = GoldenStrategyScanner()
    
    status = config.is_configured()
    
    # 1. SCAN HYPERLIQUID
    if status['hyperliquid']:
        send_message(chat_id, "🟣 <b>Escaneando Hyperliquid Perps...</b>")
        df_hl = scanner.scan_hyperliquid()
        if df_hl.empty:
            send_message(chat_id, "❌ Error al escanear Hyperliquid.")
        else:
            hl_lines = ["🏆 <b>TOP 10 SHORT CANDIDATES (HYPERLIQUID):</b>\n"]
            for idx, row in df_hl.head(10).iterrows():
                if row['Coin'] in ['USDT', 'USDC']:
                    continue
                hl_lines.append(f"<b>#{idx+1} {row['Coin']}</b> (Z: {row['Z_Score']:.4f}) | Px: ${df_hl.iloc[idx]['USD_Volume']/row['Today_Metric']:.2f} | Vol: ${row['USD_Volume']:,.2f}")
            send_message(chat_id, "\n".join(hl_lines))
    else:
        send_message(chat_id, "⚠️ Hyperliquid no configurado. Omitiendo escaneo...")
        
    # 2. SCAN BINANCE
    if status['binance']:
        send_message(chat_id, "🟡 <b>Escaneando Binance Futures (USDT-M)...</b>")
        df_bin = scanner.scan_binance()
        if df_bin.empty:
            send_message(chat_id, "❌ Error al escanear Binance Futures.")
        else:
            bin_lines = ["🏆 <b>TOP 10 SHORT CANDIDATES (BINANCE FUTURES):</b>\n"]
            rank = 0
            for idx, row in df_bin.iterrows():
                if row['Coin'] in ['USDT', 'USDC']:
                    continue
                rank += 1
                bin_lines.append(f"<b>#{rank} {row['Coin']}</b> (Z: {row['Z_Score']:.4f}) | Vol: ${row['USD_Volume']:,.2f}")
                if rank >= 10:
                    break
            send_message(chat_id, "\n".join(bin_lines))
    else:
        send_message(chat_id, "⚠️ Binance Futures no configurado. Omitiendo escaneo...")

def handle_binance_entry(chat_id):
    execution.execute_binance_shorting(chat_id)

def handle_hyperliquid_entry(chat_id):
    execution.execute_hyperliquid_shorting(chat_id)

def handle_scheduler_status(chat_id):
    status = config.is_configured()
    
    lines = []
    lines.append("⏰ <b>Estado del Programador Automático (Scheduler):</b>\n")
    lines.append(f"  • Hora Programada: <code>{config.SCAN_TIME_UTC} UTC</code>")
    lines.append(f"  • Riesgo por Moneda: <code>{config.POSITION_SIZE_PCT * 100:.1f}%</code>")
    lines.append(f"  • Tipo de Orden: <code>{config.ENTRY_ORDER_TYPE}</code>")
    lines.append(f"  • Apalancamiento: <code>{config.DEFAULT_LEVERAGE}x</code>")
    lines.append(f"  • Whitelist Chat ID: <code>{config.TELEGRAM_USER_ID}</code>")
    lines.append("\n⚙️ <b>Auto-Apertura de Posiciones:</b>")
    lines.append(f"  • Binance Auto-Entry: <code>{'✅ ACTIVO' if config.AUTO_ENTRY_BINANCE else '❌ INACTIVO'}</code>")
    lines.append(f"  • Hyperliquid Auto-Entry: <code>{'✅ ACTIVO' if config.AUTO_ENTRY_HYPERLIQUID else '❌ INACTIVO'}</code>")
    lines.append("\n🔌 <b>Estado de Integraciones:</b>")
    lines.append(f"  • Binance API Keys: {'✅ Habilitadas' if status['binance'] else '❌ Sin Configurar'}")
    lines.append(f"  • Hyperliquid Trading: {'✅ Habilitado' if status['hyperliquid'] else '❌ Sin Configurar'}")
    
    # Verify if active process is polling
    lines.append("\n💡 <i>Para activar el programador automático UTC en tu VPS, corre:</i>\n<code>python3 run_scan.py --scheduler</code>")
    
    send_message(chat_id, "\n".join(lines))

def handle_show_positions(chat_id):
    send_message(chat_id, "⏳ <i>Recuperando posiciones abiertas en vivo en ambos exchanges...</i>")
    
    status = config.is_configured()
    
    # 1. Binance Positions
    if status['binance']:
        client_bin = BinanceFuturesClient(config.BINANCE_API_KEY, config.BINANCE_API_SECRET)
        pos_bin = client_bin.get_open_positions()
        
        if not pos_bin:
            send_message(chat_id, "🟡 <b>Binance Futures USDT-M:</b> Ninguna posición abierta.")
        else:
            lines = ["🟡 <b>Binance Futures (USDT-M) Posiciones Abiertas:</b>\n"]
            for p in pos_bin:
                pnl_str = f"${p['pnl']:+,.2f}"
                lines.append(f"📌 <b>{p['coin']} ({p['side']})</b> | {p['leverage']}x\n  • Tamaño: {p['size']:g}\n  • Entrada: ${p['entry_price']:,.4f} | Actual: ${p['mark_price']:,.4f}\n  • PNL: <b>{pnl_str}</b>\n")
            send_message(chat_id, "\n".join(lines))
            
    # 2. Hyperliquid Positions
    if status['hyperliquid']:
        client_hl = HyperliquidClient(config.HYPERLIQUID_WALLET_ADDRESS, config.HYPERLIQUID_SECRET_KEY)
        pos_hl = client_hl.get_open_positions()
        
        if not pos_hl:
            send_message(chat_id, "🟣 <b>Hyperliquid Perps:</b> Ninguna posición abierta.")
        else:
            lines = ["🟣 <b>Hyperliquid Perps Posiciones Abiertas:</b>\n"]
            for p in pos_hl:
                pnl_str = f"${p['pnl']:+,.2f}"
                lines.append(f"📌 <b>{p['coin']} ({p['side']})</b> | {p['leverage']}x\n  • Tamaño: {p['size']:g}\n  • Entrada: ${p['entry_price']:,.4f} | Actual: ${p['mark_price']:,.4f}\n  • PNL: <b>{pnl_str}</b>\n")
            send_message(chat_id, "\n".join(lines))

def main_polling_loop():
    print("=====================================================================")
    print("        INICIANDO CONTROLADOR INTERACTIVO DEL BOT DE TELEGRAM")
    print("=====================================================================")
    
    # 1. Smoke test config loading
    if not config.TELEGRAM_BOT_TOKEN or config.TELEGRAM_BOT_TOKEN == "tu_token_de_telegram_aqui":
        print("❌ Error Fatal: El Token de API de Telegram no está configurado.")
        print("Por favor especifica TELEGRAM_BOT_TOKEN en tu archivo .env.")
        print("=====================================================================")
        return
        
    if not config.TELEGRAM_USER_ID or config.TELEGRAM_USER_ID == "tu_telegram_user_id_aqui":
        print("⚠️ Advertencia: TELEGRAM_USER_ID no está configurado.")
        print("El Whitelisting de seguridad estará inactivo y no responderá a ningún chat.")
        print("Por favor especifica tu Chat ID numérico en .env.")
        print("=====================================================================")
        return

    print(f"• Token de Bot cargado correctamente.")
    print(f"• ID Whitelisted exclusivo: {config.TELEGRAM_USER_ID}")
    print("=====================================================================")
    print("El bot de Telegram está listo. Monitoreando mensajes en vivo...")
    print("Presiona Ctrl+C para apagar.")
    print("=====================================================================\n")

    offset = 0
    url = f"https://api.telegram.org/bot{config.TELEGRAM_BOT_TOKEN}/getUpdates"
    
    while True:
        try:
            params = {"offset": offset, "timeout": 30}
            res = requests.get(url, params=params, timeout=35)
            res.raise_for_status()
            data = res.json()
            
            for update in data.get("result", []):
                update_id = update["update_id"]
                # Update offset to avoid fetching the same update again
                offset = update_id + 1
                
                message = update.get("message")
                if not message:
                    continue
                    
                chat = message.get("chat", {})
                chat_id = chat.get("id")
                text = message.get("text", "").strip()
                
                if not text:
                    continue
                
                # Check whitelisting security
                if str(chat_id) != config.TELEGRAM_USER_ID:
                    print(f"🔒 [Intruso bloqueado] Chat ID: {chat_id} | Mensaje: '{text}'")
                    # Ignore or send a brief unauthorized note
                    send_message(chat_id, "❌ <b>Acceso Denegado.</b> Tu ID de usuario de Telegram no está en la lista de permitidos.")
                    continue
                
                print(f"💬 [Mensaje recibido] Chat ID: {chat_id} | Comando: '{text}'")
                
                # Command routing
                if text in ["/start", "start", "Start", "menu", "Menu"]:
                    send_keyboard(chat_id, "👋 ¡Hola! Bienvenido al panel interactivo de tu <b>Golden Strategy Trading Bot</b>. Selecciona una opción del teclado inferior para empezar:")
                elif text == "🔍 1. Test exchanges":
                    handle_test_exchanges(chat_id)
                elif text == "📊 2. Run Scan":
                    handle_run_scan(chat_id)
                elif text == "🟡 3. Binance-Scan and enter positions":
                    handle_binance_entry(chat_id)
                elif text == "🟣 4. Hyperliquid-Scan and enter positions":
                    handle_hyperliquid_entry(chat_id)
                elif text == "⏰ 5. Check scheduler status":
                    handle_scheduler_status(chat_id)
                elif text == "💼 6. Show open positions":
                    handle_show_positions(chat_id)
                else:
                    send_keyboard(chat_id, "❓ Comando no reconocido. Por favor selecciona una de las opciones del teclado:")
                    
        except KeyboardInterrupt:
            print("\n❌ Apagando controlador de Telegram...")
            break
        except Exception as e:
            print(f"⚠️ Error en polling loop de Telegram: {e}")
            time.sleep(5)

if __name__ == "__main__":
    main_polling_loop()
