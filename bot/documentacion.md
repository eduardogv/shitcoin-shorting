# 📚 Documentación Técnica y del Desarrollador - Golden Strategy Trading Bot

Este documento proporciona una guía de referencia exhaustiva y de nivel de producción sobre el funcionamiento, arquitectura y diseño cuantitativo del robot de trading automatizado de la **Golden Strategy** ubicado en el directorio `bot/`. 

Esta documentación está estructurada para que desarrolladores, auditores de código o tú mismo puedan comprender cada módulo, la lógica matemática subyacente, y cómo extenderlo de forma segura en las siguientes fases del proyecto (como la integración con Telegram y ejecución de órdenes).

---

## 🛠️ Arquitectura del Sistema e Interacción de Módulos

El bot ha sido estructurado bajo el paradigma de **código limpio, desacoplamiento y concurrencia optimizada**. A diferencia de los notebooks interactivos de investigación, este motor se ejecuta de manera **100% "in-memory"** (en memoria RAM), garantizando un consumo mínimo de disco y máxima velocidad sobre servidores VPS modestos.

El siguiente diagrama de flujo describe cómo interactúan las piezas del sistema:

```mermaid
graph TD
    %% Base de Configuración
    ENV[.env] -->|Lee variables de entorno| CFG[config.py]
    
    %% Mapeo de Clientes
    CFG -->|Validaciones de API y Wallet| EXC[exchange_clients.py]
    
    %% Flujo de Diagnóstico
    EXC -->|Provee Balances y Posiciones| TST[test_auth.py]
    
    %% Lógica Cuantitativa y Ejecución
    CFG -->|Control de Toggles y Config| SCN[scanner.py]
    SCN -->|Algoritmo Golden Strategy Multi-hilo| RUN[run_scan.py]
    
    %% Exchanges Físicos (Internet)
    EXC -->|Firmas HMAC-SHA256 y API Agent| BIN_API[Binance Futures API]
    EXC -->|Web3 & EIP-712 Signatures| HL_API[Hyperliquid L1 API]
    
    SCN -->|Peticiones HTTP Concurrentes| BIN_API
    SCN -->|Consultas Concurrentes de Velas| HL_API

    style ENV fill:#f9f,stroke:#333,stroke-width:2px
    style CFG fill:#bbf,stroke:#333,stroke-width:1px
    style EXC fill:#bfb,stroke:#333,stroke-width:1px
    style SCN fill:#fbb,stroke:#333,stroke-width:1px
    style TST fill:#ddd,stroke:#333,stroke-width:1px
    style RUN fill:#fff,stroke:#333,stroke-width:2px
```

### 🗂️ Índice de Módulos y Responsabilidades

1.  **`config.py`**:
    *   **Responsabilidad:** Carga y saneamiento de variables.
    *   **Puntos clave:** Implementa una función inteligente de validación (`_is_placeholder`) que compara las API Keys reales contra plantillas genéricas. Esto previene que el código intente conectarse usando textos por defecto (como `"tu_api_key_aqui"`), evitando excepciones HTTP `401 Unauthorized` o bloqueos temporales por peticiones inválidas.
2.  **`exchange_clients.py`**:
    *   **Responsabilidad:** Capa de comunicación autenticada.
    *   **Puntos clave:** 
        *   *Binance Futures*: Ejecuta firmas encriptadas **HMAC-SHA256** utilizando la biblioteca nativa `hmac` y `hashlib` de Python en lugar de dependencias externas pesadas. Solicita balances del endpoint `/fapi/v2/balance` y posiciones activas de `/fapi/v2/positionRisk`.
        *   *Hyperliquid*: Interactúa directamente a nivel de L1 utilizando el SDK oficial de Hyperliquid (`Info`). Extrae la equidad total (`accountValue`) y las posiciones con apalancamientos y PNL dinámico.
3.  **`scanner.py`**:
    *   **Responsabilidad:** Procesamiento cuantitativo concurrente.
    *   **Puntos clave:** Descarga de velas en tiempo real, cálculo del Z-Score y procesamiento matemático sin footprint en disco.
4.  **`test_auth.py`**:
    *   **Responsabilidad:** Diagnóstico rápido de conectividad.
    *   **Puntos clave:** Verifica el estado de ambos exchanges, imprime balances de margen disponible, balances totales y formatea cualquier posición abierta en una tabla de consola limpia.
5.  **`run_scan.py`**:
    *   **Responsabilidad:** Punto de entrada principal y daemon de ejecución continua.
    *   **Puntos clave:** Cuenta con doble funcionalidad. Por defecto, corre el escaneo inmediato e imprime los rankings en vivo. Si es invocado con el argumento `--scheduler` o `-s`, arranca un bucle continuo (modo daemon) sondeando el reloj del sistema en UTC y disparando el escáner diario exactamente a la hora programada.
6.  **`test_schedule.py`**:
    *   **Responsabilidad:** Validación interactiva y prueba de humo del scheduler.
    *   **Puntos clave:** Script interactivo que obtiene la hora UTC actual, le suma exactamente 1 minuto, configura temporalmente ese valor en memoria y realiza una cuenta regresiva en vivo con barra de progreso hasta disparar con éxito el escáner real, validando la estabilidad del programador.
7.  **`execution.py`**:
    *   **Responsabilidad:** Módulo de operaciones unificado y motor transaccional.
    *   **Puntos clave:** Centraliza el cálculo de tamaño de posiciones, configuración de apalancamiento, y el envío firmado de órdenes cortas (Short) de Binance Futures y Hyperliquid. Envía notificaciones detalladas de ejecución al chat de Telegram si se le provee un ID de chat activo.
8.  **`test_auto_scheduler.py`**:
    *   **Responsabilidad:** Validación en caliente del programador y auto-cierre.
    *   **Puntos clave:** Arranca el scheduler configurándolo a `T+2 minutos` en UTC con auto-entrada habilitada. Una vez ejecutado el disparo diario en vivo y abiertas las posiciones en futuros, el script espera 15 segundos y coloca órdenes de mercado inversas (`BUY MARKET`) para cerrar automáticamente todas las posiciones abiertas, previniendo dejar operaciones flotantes con riesgo de mercado.

---


## 📈 Algoritmo de la Golden Strategy

El núcleo del escáner implementa con total precisión matemática la **Golden Strategy** (Estrategia de Oro) para la identificación de anomalías de sobrecompra en "shitcoins" o monedas altamente volátiles.

### 📐 Definición Matemática

Para cada activo $i$ dentro del universo de perpetuos:

1.  **Cálculo del Rango Diario Logarítmico ($X$):**
    Representa la volatilidad intradiaria normalizada logarítmicamente para evitar distorsiones de escala en activos de precios extremadamente bajos o altos:
    $$X_{\text{hoy}} = \ln\left(\frac{\text{High}_{\text{hoy}}}{\text{Low}_{\text{hoy}}}\right)$$

2.  **Línea Base Histórica (Baseline Lookback):**
    Se recopila una muestra histórica de los últimos **14 días anteriores** a la vela diaria en curso (excluyendo el día de hoy):
    $$\mathcal{B} = \{X_{t-1}, X_{t-2}, \dots, X_{t-14}\}$$

3.  **Estadísticas de la Línea Base:**
    *   **Media Aritmética ($\mu$):**
        $$\mu_{14\text{d}} = \frac{1}{14} \sum_{k=1}^{14} X_{t-k}$$
    *   **Desviación Estándar Muestral ($\sigma$):**
        $$\sigma_{14\text{d}} = \sqrt{\frac{1}{13} \sum_{k=1}^{14} (X_{t-k} - \mu_{14\text{d}})^2}$$

4.  **Z-Score de Volatilidad Intradiaria:**
    Determina cuántas desviaciones estándar se ha desviado el rango de hoy respecto a su comportamiento promedio de las últimas dos semanas:
    $$\text{Z-Score} = \frac{X_{\text{hoy}} - \mu_{14\text{d}}}{\sigma_{14\text{d}}}$$

> [!NOTE]
> Un Z-Score superior a **2.0** indica una expansión de volatilidad estadísticamente significativa (dentro del 5% superior de la distribución normal). Valores por encima de **3.0** representan anomalías extremas de sobrecompra e inyección masiva de volumen intradiario ("pumps"), ideales para reversiones cortas (Shorting).

### ❌ Exclusiones y Filtros de Calidad de Datos
Para asegurar que los candidatos seleccionados tengan el perfil correcto de riesgo/recompensa, el escáner realiza las siguientes exclusiones automáticas en caliente:
*   **Monedas Principales (Blue Chips):** Exclusión estricta de `BTC`, `ETH` y `SOL`. Al ser activos de gran liquidez y estabilidad institucional, sus retrocesos tras expansiones de volatilidad no siguen la dinámica de colapso rápido típica de las shitcoins.
*   **Contratos Fraccionados de Hyperliquid:** Exclusión automática de todos los activos que comiencen con la letra **'k'** (ej. `kPEPE`, `kSHIB`, `kFLOKI`). Estos son sub-contratos creados con multiplicadores de denominación y su inclusión duplicaría las alertas innecesariamente, además de poseer spreads menos eficientes que sus contrapartes principales.

---

## ⏰ Programador de Escaneo en UTC (Scheduler)

El robot está equipado con un motor de programación continua diseñado para funcionar de manera estable y autónoma como un proceso persistente en segundo plano (daemon) en cualquier servidor VPS.

### ⚙️ Configuración del Disparo Diario
La hora exacta del escaneo diario se configura mediante la variable `SCAN_TIME_UTC` en el archivo `.env`.
*   **Formato de Tiempo:** Formato de 24 horas (`HH:MM`) en tiempo UTC absoluto.
*   **Valor por Defecto:** `"22:58"` UTC (aproximadamente 2 minutos antes del cierre del día operativo de los mercados de futuros cripto, permitiendo capturar el Z-score de cierre diario intradiario).

### 🤖 Apertura Automática de Posiciones
El scheduler permite automatizar la entrada a operaciones en vivo al cumplirse la hora destino mediante dos banderas en el archivo `.env`:
*   `AUTO_ENTRY_BINANCE=True/False`: Activa o desactiva la apertura automática de posiciones en Binance Futures.
*   `AUTO_ENTRY_HYPERLIQUID=True/False`: Activa o desactiva la apertura automática de posiciones en Hyperliquid.

Si alguna de estas banderas es `True`, el scheduler invocará el módulo `execution.py` en el minuto programado para realizar el escaneo en vivo, calcular el tamaño del 5% del saldo total por posición, cambiar apalancamiento, y colocar las 5 órdenes cortas (`SELL MARKET`) en el exchange correspondiente. Adicionalmente, si el bot de Telegram está configurado, enviará un informe detallado de las ejecuciones de forma automática a tu chat de Telegram.

Si ambas banderas están en `False`, el bot únicamente imprimirá la tabla de resultados en la consola del servidor y enviará una notificación con la lista a Telegram si el bot está activo.

### 🔄 Bucle de Control y Seguridad Daemon
Cuando invocas el modo programador mediante `python run_scan.py --scheduler` (o `-s`), el sistema ejecuta el siguiente algoritmo de control:
1.  **Sondeo del Reloj UTC:** El bot realiza lecturas continuas del reloj del sistema en tiempo universal coordinado (`datetime.timezone.utc`) con intervalos de 1 segundo, asegurando un consumo despreciable de CPU.
2.  **Comparación de Minutos:** Evalúa si la cadena de caracteres `"HH:MM"` actual del reloj coincide exactamente con la hora configurada de disparo.
3.  **Bloqueo Antirrepetitivo:** Para evitar que el escaneo se dispare múltiples veces durante el mismo minuto (dado que el escaneo dura unos 28 segundos y el minuto tiene 60 segundos), el sistema implementa una compuerta lógica. Al dispararse, almacena la fecha en `last_trigger_date` y duerme inmediatamente al proceso durante **60 segundos**. Esto garantiza un disparo único e inequívoco por día.
4.  **Resiliencia ante Desconexiones:** Si se produce un fallo de red temporal o un rate limit por parte de las APIs durante la ejecución a las 22:58, el bot captura la excepción de forma segura, mantiene el daemon activo y realiza reintentos automáticos tras 10 segundos, asegurando que el bot no se caiga ni muera.

---

## ⚡ Concurrencia de Alto Rendimiento

Escanear secuencialmente el 100% de los perpetuos disponibles en el mercado es inviable debido a los tiempos de espera de red (I/O Bottleneck). 

*   **Binance Futures (USDT-M):** ~583 contratos activos.
*   **Hyperliquid Perps:** ~230 contratos activos.

Un escaneo secuencial tardaría aproximadamente **3 a 4 minutos**, violando el principio de inmediatez requerido a las 23:00 UTC y aumentando las probabilidades de fallos por desconexión de red o penalización por límites de rate limits.

### La Solución: `ThreadPoolExecutor`

El módulo `scanner.py` implementa pools de subprocesos concurrentes mediante **hilos en paralelo** (`ThreadPoolExecutor`) gestionando **15 trabajadores simultáneos**.

*   **Rendimiento en Binance:** Escanea, descarga y procesa matemáticamente los 583 contratos en **solo 28 segundos**.
*   **Rendimiento en Hyperliquid:** Completa el universo entero en aproximadamente **12-14 segundos**.
*   **Seguridad contra Rate-Limits:** El pool está calibrado a 15 hilos para maximizar la velocidad sin llegar a saturar el límite de peticiones de los servidores de Binance o causar bloqueos de IP.

---

## 🔐 Guía Completa de Configuración y Seguridad de Cuentas

Para utilizar el bot de forma segura, es imperativo configurar adecuadamente tus accesos API en cada exchange. A continuación, se detallan las directrices técnicas para cada uno.

### 🟡 1. Binance Futures (USDT-M)

Para configurar Binance de forma segura:

1.  Ve a la sección **Gestión de API** en tu cuenta de Binance.
2.  Crea una nueva API Key de tipo **System-generated** (Generada por el sistema).
3.  **Configura los Permisos estrictamente:**
    *   ✅ **Enable Reading** (Habilitado por defecto).
    *   ✅ **Enable Futures** (Requerido para consultar balances de futuros y abrir posiciones).
    *   ❌ **DEJA DESHABILITADO "Enable Spot & Margin Trading"**.
    *   ❌ **DEJA DESHABILITADO ABSOLUTAMENTE "Enable Withdrawals" (Retiros)**. Bajo ninguna circunstancia el bot requiere retirar dinero. Mantener esto deshabilitado protege tus fondos al 100% ante cualquier compromiso de llaves.
4.  **Restricción de IP (Recomendado):**
    *   Si ejecutas el bot desde una PC con IP estática o un VPS (ej. AWS, DigitalOcean, Hetzner), marca **"Restrict access to trusted IPs only"** e ingresa la dirección IP de tu servidor. Esto garantiza que nadie pueda usar tus API Keys incluso si logran robarlas.

### 🟣 2. Hyperliquid (USDC Perps)

Hyperliquid es una blockchain L1 basada en Arbitrum. Para operar en ella de manera automatizada de forma segura, se recomienda el uso de un **API Agent**.

> [!WARNING]
> **¡Evita usar tu Clave Privada de MetaMask principal!** 
> Aunque puedes colocar la clave privada de tu wallet principal de Ethereum en `HYPERLIQUID_SECRET_KEY`, es una **mala práctica de seguridad**. Si tu servidor o máquina se ve comprometida, perderías todo el control de tu wallet y todos los activos contenidos en ella (no solo los de Hyperliquid).

#### Instrucciones para crear un API Agent seguro en Hyperliquid:
1.  Ingresa al sitio oficial de [Hyperliquid](https://hyperliquid.xyz) y conecta tu wallet MetaMask (o la que uses).
2.  Dirígete a la sección de **Settings** (Configuración) arriba a la derecha.
3.  Busca la pestaña **API / Agents** (o similar dentro del menú de tu cuenta).
4.  Haz clic en **"Approve Agent"** (Aprobar Agente) o **"Create Agent"**.
5.  El sistema generará una dirección Ethereum secundaria y te pedirán firmar un mensaje en tu MetaMask para autorizar a esta nueva dirección para operar (abrir/cerrar posiciones) en tu nombre.
6.  **Copia la Clave Privada de este Agente generado** y colócala en la variable `HYPERLIQUID_SECRET_KEY` de tu archivo `.env`.
7.  Copia la **dirección pública de tu MetaMask principal** y colócala en `HYPERLIQUID_WALLET_ADDRESS` (se utilizará para consultar los saldos de margen).

*¿Por qué es seguro este método?* Un API Agent tiene permisos únicamente para **firmar transacciones de trading** dentro de Hyperliquid. **No puede transferir fondos fuera de tu cuenta ni retirar USDC**. Los retiros solo pueden ser firmados y autorizados por la llave MetaMask principal original.

---

## 🛣️ Funcionalidades Implementadas (Fases 3 y 4)

El bot ha sido actualizado a su versión interactiva de producción, incorporando por completo la conectividad móvil bidireccional y la ejecución algorítmica de órdenes en exchanges.

### 📱 Fase 3: Controlador Interactivo de Telegram (Long-polling Nacio)
Hemos diseñado un bot de Telegram integrado en `telegram_bot.py` que opera de forma autónoma mediante encuestas directas HTTP al API oficial de Telegram, eliminando dependencias externas de librerías para garantizar un despliegue instantáneo en cualquier VPS.

*   **Menú de Teclado Físico (ReplyKeyboardMarkup):** Al iniciar el bot (`/start`), se despliega un teclado integrado directamente en la interfaz de Telegram para controlar el sistema sin escribir comandos:
    1.  `🔍 1. Test exchanges`: Corre el test de balances de forma in-memory y retorna un bloque de código formateado con los resultados.
    2.  `📊 2. Run Scan`: Gatilla el escáner de la Golden Strategy en vivo y devuelve el ranking del Top 10 para los exchanges activos.
    3.  `🟡 3. Binance-Scan and enter positions`: Escanea Binance, calcula posiciones y abre en vivo los 5 shorts más altos de la tabla.
    4.  `🟣 4. Hyperliquid-Scan and enter positions`: Escanea Hyperliquid, calcula posiciones y abre en vivo los 5 shorts más altos de la L1.
    5.  `⏰ 5. Check scheduler status`: Consulta los parámetros de riesgo configurados y la hora del programador diario.
    6.  `💼 6. Show open positions`: Muestra en una tabla las posiciones activas en vivo en ambos exchanges (incluyendo leverage y PnL).
*   **Seguridad Whitelisting:** El bot realiza una verificación estricta del Chat ID emisor contra la variable `TELEGRAM_USER_ID`. Si otro usuario intenta enviar un comando, el bot rechaza la interacción de inmediato y alerta del intruso en los logs del servidor.

### 🛒 Fase 4: Motor de Órdenes & Gestión de Riesgo (Hedge Mode Auto-detect)
El bot cuenta con un motor transaccional robusto en `exchange_clients.py` para abrir y cerrar posiciones cortas de futuros:
*   **Gestión de Riesgo Configurable:** 
    *   `POSITION_SIZE_PCT`: Define qué fracción de tu balance total se asignará a cada posición (ej. `0.05` para abrir posiciones equivalentes al 5% de tu cuenta).
    *   `DEFAULT_LEVERAGE`: Apalancamiento asignado de forma dinámica a la moneda en Binance/Hyperliquid antes de abrir el trade (ej. `5x`).
    *   *Fórmula de Posición:*
        $$\text{Nominal USD Size} = \text{Balance Total} \times \text{POSITION\_SIZE\_PCT}$$
        $$\text{Coin Quantity} = \frac{\text{Nominal USD Size}}{\text{Precio Actual de Mercado}}$$
*   **Adaptación Dinámica a Modo Hedge:** Binance Futures soporta el modo unidireccional y el modo cobertura (Hedge Mode). Si tu cuenta está en Hedge Mode, el bot lo **detecta automáticamente** mediante `/fapi/v1/positionSide/dual` y añade el parámetro `positionSide='SHORT'` a las órdenes, evitando el error API `4061` y permitiendo una ejecución fluida en cualquier cuenta.
*   **Precisión de Lote (LOT_SIZE):** El bot descarga la información de `/fapi/v1/exchangeInfo` para obtener el `stepSize` de cada activo y realizar un redondeo matemático al piso para evitar reyecciones por exceso de precisión de decimales.

---

### 📊 Fase 5: Filtro Confirmatorio de Velas de 1 Hora

Para activar la variable `KLINES_1H` en el futuro:
1.  Cuando la variable esté activa en la configuración, para el top de monedas seleccionadas por Z-Score diario, se descargarán las últimas velas de 1 hora.
2.  Se evaluará si el volumen de la última hora supera en más de **3x** el promedio móvil de volumen de las últimas 24 horas, confirmando si el movimiento de sobrecompra intradiaria sigue inyectado de liquidez y es óptimo para entrar al cortocircuito.

---

## 🛡️ Mantenimiento de la Documentación

> [!IMPORTANT]
> Cada vez que realices adiciones de código, implementes las siguientes fases o modifiques parámetros matemáticos de la Golden Strategy, debes **actualizar este archivo en consecuencia** para que la información reflejada en tu repositorio de GitHub sea siempre una representación 100% exacta del estado actual del bot de producción.
