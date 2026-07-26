# 🤖 Golden Strategy Trading Bot (Binance & Hyperliquid)

Este directorio contiene el motor de ejecución automatizado y escáner en tiempo real para la **Golden Strategy** (Z-Score de Rango Diario Logarítmico con 14 días de baseline). 

El sistema está diseñado de forma **modular, de alto rendimiento y 100% "in-memory"** (sin lecturas ni escrituras en disco duro), lo que permite escanear cientos de contratos perpetuos en tiempo récord y con un consumo de recursos mínimo.

---

## 📂 Estructura del Proyecto (`bot/`)

El bot está estructurado bajo principios de código limpio y modularidad:

*   **`config.py`**: Gestor de variables de entorno. Carga de forma segura las API keys y direcciones de billeteras del archivo `.env`, incluyendo un sistema inteligente de detección de marcadores de posición (placeholders) para evitar errores fatales en tiempo de ejecución.
*   **`exchange_clients.py`**: El motor criptográfico de conectividad. Maneja la autenticación y consultas complejas de saldos de margen, equidad total y posiciones activas intradiarias (incluyendo apalancamiento y PNL no realizado) para ambos exchanges.
*   **`scanner.py`**: El cerebro del análisis cuantitativo. Implementa de forma idéntica la lógica matemática de la Golden Strategy. Descarga la data de forma masiva y concurrente en memoria RAM mediante hilos en paralelo (`ThreadPoolExecutor`).
*   **`test_auth.py`**: Script de diagnóstico y validación. Realiza una prueba de humo (smoke test) rápida de conectividad, imprimiendo balances y posiciones en una tabla formateada.
*   **`run_scan.py`**: El ejecutor del escaneo. Realiza el escaneo en vivo de todos los perpetuos activos de los exchanges configurados y genera el listado de las **Top 10 Shitcoins a Shortear**.
*   **`.env`**: Archivo de configuración local y privado para almacenar tus llaves de API (nunca debe ser subido al repositorio de GitHub).

---

## 🛠️ Instalación y Requisitos

### Requisitos Previos
*   Python 3.9 o superior.
*   Gestor de paquetes `pip`.

### Instalar Dependencias
Instala los paquetes cuantitativos y de comunicación requeridos ejecutando el siguiente comando en tu terminal:
```bash
pip install requests pandas numpy python-dotenv hyperliquid
```

---

## ⚙️ Configuración del Archivo `.env`

Crea un archivo llamado `.env` dentro de la carpeta `/bot` (puedes tomar como plantilla el archivo `.env` proporcionado) y rellena tus credenciales con el siguiente formato:

```ini
# 1. Binance Futures API (USDT-M)
# Habilita el permiso "Enable Futures" en la Gestión de API de Binance.
# ¡Seguridad! NUNCA habilites el permiso "Enable Withdrawals" (Retiros).
BINANCE_API_KEY=tu_api_key_real_de_binance
BINANCE_API_SECRET=tu_api_secret_real_de_binance

# 2. Hyperliquid API (USDC Perpetuals)
# Dirección pública de Metamask para lectura de balances:
HYPERLIQUID_WALLET_ADDRESS=tu_direccion_publica_de_wallet_ethereum
# Clave privada del API Agent (Recomendado) o de tu Metamask principal:
HYPERLIQUID_SECRET_KEY=tu_clave_privada_aqui
```

*Nota:* Si no configuras las llaves de alguno de los exchanges o dejas los textos por defecto, el bot lo detectará automáticamente y omitirá ese exchange de forma elegante sin arrojar errores.

---

## 🚀 Instrucciones de Uso

### 1. Validar Conexión y Balances
Para verificar que tu autenticación y firmas criptográficas funcionan correctamente ante los servidores oficiales de los exchanges, ejecuta:
```bash
python test_auth.py
```
**Resultado esperado (ejemplo):**
```text
=====================================================================
      INICIANDO TEST DE CONEXIÓN Y AUTENTICACIÓN CON EXCHANGES
=====================================================================
Estado de Configuración:
  • Binance Futures: ✅ Configurado
  • Hyperliquid:     ❌ No Configurado (Omitido)
=====================================================================
...
--- 2. PROCESANDO BINANCE FUTURES (USDT-M) ---
✅ Conexión con Binance Futures Establecida!
  • Equidad Total de la Cuenta: $175.74 USDT
  • Margen Disponible: $175.74 USDT
  • Posiciones Abiertas: Ninguna posición activa en Binance Futures.
```

### 2. Ejecutar Escaneo del Mercado en Vivo
Para descargar las velas diarias de todos los perps en vivo, procesar los Z-Scores estadísticos y obtener tus candidatos óptimos para Shorting, ejecuta:
```bash
python run_scan.py
```
**Resultado esperado (ejemplo):**
```text
🏆 TOP 10 CANDIDATOS A SHORT (BINANCE FUTURES):
    RANGO | MONEDA     | Z-SCORE    | MÉTRICA HOY  | MEDIA 14D    | VOLATILIDAD  | VOLUMEN USD   
    -------------------------------------------------------------------------------------------
    #1    | ALLO       | 3.9420     | 0.7172       | 0.1309       | 0.1487       | $741,306,126.06
    #2    | ID         | 2.8998     | 0.1478       | 0.0697       | 0.0270       | $14,619,929.05
    #3    | BAT        | 2.6968     | 0.1692       | 0.0587       | 0.0410       | $17,545,485.52
    ...
```

---

## 📈 La Estrategia Cuantitativa (Golden Strategy)

El escáner implementa la fórmula matemática rigurosa validada en el video objetivo, la cual arroja un **80% de coincidencia** con las señales históricas:

1.  **Métrica:** Rango Diario Logarítmico:
    $$X_{\text{hoy}} = \ln\left(\frac{\text{High}_{\text{hoy}}}{\text{Low}_{\text{hoy}}}\right)$$
2.  **Lookback Baseline:** **14 días** previos (excluyendo el día de hoy en curso).
3.  **Fórmula del Z-Score:**
    $$\text{Z-Score} = \frac{X_{\text{hoy}} - \mu_{14\text{d}}}{\sigma_{14\text{d}}}$$
    *Donde $\mu$ es la media aritmética de los rangos de los 14 días anteriores y $\sigma$ es la desviación estándar de la muestra.*
4.  **Exclusiones Integradas:** Exclusión automática de monedas mayores (`BTC`, `ETH`, `SOL`) y contratos fraccionados duplicados de memecoins en Hyperliquid (los que inician con la letra `'k'`).

---

## ⚡ Rendimiento y Multi-threading

Debido a que el bot escanea el **100% del universo de perpetuos** (~583 contratos en Binance Futures y ~230 en Hyperliquid), una descarga secuencial tradicional superaría los 3 minutos de duración y causaría bloqueos por latencia de red.

Hemos implementado un pool de concurrencia **`ThreadPoolExecutor` de 15 hilos en paralelo**. Esto permite:
*   Realizar las peticiones HTTP y firmas criptográficas de forma simultánea.
*   Completar el escaneo en vivo de **583 contratos perpetuos en solo 28 segundos**.
*   Procesar toda la data en la memoria RAM del sistema sin ralentizar tu disco duro con archivos temporales CSV de desecho.

---

## 🔮 Futuro Mapa de Ruta (Roadmap)
*   [ ] **Fase 3: Integración del Bot de Telegram.** Envío automático del ranking interactivo con botones inline a tu iPhone todos los días a las 23:00 UTC.
*   [ ] **Fase 4: Ejecución semi-automatizada.** Recibir tu tap en el botón de Telegram, calcular el tamaño de posición dinámico por riesgo y abrir la orden con Stop Loss de protección mediante API.
*   [ ] **Fase 5: Módulo de Picos de Volumen Horarios.** Integrar la variable `KLINES_1H` para escanear anomalías de volumen intradía como filtro confirmatorio final.
