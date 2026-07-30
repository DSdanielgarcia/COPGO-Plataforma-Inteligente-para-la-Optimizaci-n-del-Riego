
================================================================================
  COPGO -- OPTIMIZACION INTELIGENTE DEL USO DE AGUA EN ZONAS ARIDAS
  Universidad Nacional Rosario Castellanos | Ciencia de Datos para Negocios
================================================================================
  Autores: Carlos Daniel Gallegos Garcia
           Salvador Rojas Salinas
           Brenda Michelle Rosas Mejia
================================================================================

  [Python 3.11]  [FastAPI Backend]  [Flutter Mobile]  [Firebase Firestore]
  [ESP32 IoT]    [Random Forest]    [Licencia Academica]

================================================================================
  DESCRIPCION GENERAL
================================================================================

  COPGO es una plataforma de agricultura inteligente disenada para optimizar el
  uso del agua en zonas aridas del norte de Mexico, particularmente en regiones
  como Namiquipa, Chihuahua, donde la disponibilidad hidrica depende de la
  extraccion de acuiferos profundos (100-300 m).

  El sistema integra sensores IoT (ESP32), modelos predictivos de Machine
  Learning, servicios meteorologicos, Firebase y una aplicacion movil Android
  para generar recomendaciones inteligentes de riego y automatizar la toma de
  decisiones en campo.

  Resultado clave: los experimentos muestran un potencial de ahorro hidrico
  superior al 60% respecto a esquemas de riego tradicionales.

================================================================================
  ARQUITECTURA DEL SISTEMA
================================================================================

  COPGO se organiza en cinco capas interconectadas:

  +---+-----------------------------+------------------------------------------+
  | # | Capa                        | Descripcion                              |
  +---+-----------------------------+------------------------------------------+
  | 1 | Fisica (Campo)              | Sensores de humedad, flujo, valvulas     |
  | 2 | Comunicacion (IoT)          | ESP32 con WiFi/BT; datos en JSON via HTTP|
  | 3 | Backend y Logica IA         | API FastAPI con modelo Random Forest     |
  | 4 | Datos (Nube)                | Firebase Firestore, tiempo real          |
  | 5 | Presentacion (Movil)        | App Flutter/Android, dashboard y alertas |
  +---+-----------------------------+------------------------------------------+

================================================================================
  ESTRUCTURA DEL PROYECTO
================================================================================

  COPGO/
  |
  +-- README.txt
  |
  +-- scripts/
  |   +-- setup_windows.bat          Configura el entorno completo
  |   +-- run_api.bat                Levanta la API local (FastAPI)
  |   +-- run_flutter_local.bat      Ejecuta la app contra la API local
  |   +-- train_models.bat           Re-entrena los modelos ML
  |   +-- show_ip.bat                Muestra las IPv4 disponibles
  |   +-- check_absolute_paths.bat   Detecta rutas absolutas no portables
  |   +-- check_flutter.bat          Verifica Flutter/Git en PATH
  |   +-- check_portability.bat      Verifica portabilidad general USB
  |   +-- clean_project.bat          Limpia builds, caches y temporales
  |
  +-- modelo/
  |   +-- requirements.txt
  |   +-- .env.example
  |   +-- train.py
  |   +-- predict.py
  |   +-- seed_firestore.py
  |   |
  |   +-- api/
  |   |   +-- main.py
  |   |   +-- predictor.py
  |   |   +-- firebase_config.py
  |   |   +-- schemas.py
  |   |   +-- routes/
  |   |   +-- services/
  |   |
  |   +-- src/
  |   |   +-- core/paths.py
  |   |   +-- feature_engineering/
  |   |   +-- esp32/
  |   |
  |   +-- data/raw/dataset.csv
  |   |
  |   +-- models/
  |   |   +-- random_forest_h3_20260517_171821.pkl
  |   |   +-- random_forest_h7_20260517_171821.pkl
  |   |   +-- random_forest_h14_20260517_171821.pkl
  |   |   +-- random_forest_h30_20260517_171821.pkl
  |   |   +-- cleaner_20260517_171821.pkl
  |   |
  |   +-- config/
  |   +-- outputs/
  |   +-- logs/
  |
  +-- copgo/                          Proyecto Flutter
  |   +-- pubspec.yaml
  |   +-- lib/
  |   |   +-- core/
  |   |   +-- presentation/
  |   |   +-- services/
  |   |   +-- models/
  |   +-- android/
  |   +-- web/
  |
  +-- Arduino/
      +-- COPGO_ESP32_v2_1_0/
          +-- COPGO_ESP32_v2_1_0.ino

  NOTA: todas las rutas se resuelven de forma relativa a la carpeta raiz del
  proyecto. La carpeta COPGO/ puede moverse libremente (Escritorio, USB, otra
  unidad) sin modificar el codigo fuente.

================================================================================
  PRE-REQUISITOS
================================================================================

-- Hardware

  +----------------------------------+-------------------------------------+
  | Componente                       | Descripcion                         |
  +----------------------------------+-------------------------------------+
  | ESP32                            | Microcontrolador principal          |
  | Sensores capacitivos             | Medicion de humedad del suelo       |
  | Sensor de flujo                  | Medicion de caudal                  |
  | Reles + electrovalvula 12V       | Control de actuadores               |
  | Bomba de agua + fuente externa   | Accionamiento del riego             |
  | Cable USB                        | Programacion del ESP32              |
  +----------------------------------+-------------------------------------+

-- Software

  +---------------------+---------------------------------------------+
  | Herramienta         | Version / Nota                              |
  +---------------------+---------------------------------------------+
  | Windows             | 10 u 11                                     |
  | Python              | 3.11 (recomendado)                          |
  | Flutter SDK         | Instalado en la PC y disponible en PATH     |
  | Android Studio      | Para emulacion / depuracion Android         |
  | Arduino IDE         | Para cargar firmware al ESP32               |
  | Firebase            | Cuenta con proyecto activo                  |
  | Git                 | Instalado en la PC y disponible en PATH     |
  +---------------------+---------------------------------------------+

================================================================================
  EJECUCION DESDE USB
================================================================================

  COPGO puede estar en una USB, pero la PC destino debe tener instalado:

     Python 3.10, 3.11 o 3.12
     Flutter
     Git

  Los tres deben estar disponibles en PATH:

     python --version
     flutter --version
     git --version

  Ya no se soporta Flutter portable ni Git portable dentro de COPGO\tools.

  El entorno virtual Python ya no se guarda en la USB. Se crea automaticamente
  en almacenamiento local de la PC:

     %LOCALAPPDATA%\COPGO\venv

  Para verificar todo antes de ejecutar:

     .\scripts\check_portability.bat

  Para configurar por primera vez:

     .\scripts\setup_windows.bat

  Para correr la API local:

     .\scripts\run_api.bat

  Para correr Flutter contra la API local:

     .\scripts\run_flutter_local.bat

  Para correr Flutter contra Cloud Run:

     cd copgo
     flutter run --dart-define=API_BASE_URL=https://copgo-api-298029391170.us-central1.run.app

  Para limpiar builds, caches y temporales reconstruibles:

     .\scripts\clean_project.bat

  Para verificar rutas absolutas peligrosas:

     .\scripts\check_absolute_paths.bat

  build, .dart_tool, .gradle, __pycache__ y archivos .pyc/.log/.tmp pueden
  regenerarse. Los modelos, dataset, credenciales, assets, codigo fuente y
  firmware no deben eliminarse.

================================================================================
  INSTALACION Y CONFIGURACION
================================================================================

--------------------------------------------------------------------------------
  1. VARIABLES DE ENTORNO
--------------------------------------------------------------------------------

  El proyecto incluye modelo/.env.example. Si modelo/.env no existe,
  scripts\setup_windows.bat y scripts\run_api.bat lo crean automaticamente
  copiando modelo/.env.example.

     COPGO_ENV=local
     API_HOST=0.0.0.0
     API_PORT=8000
     API_BASE_URL=http://localhost:8000

     FIREBASE_CREDENTIALS=api/app3-bf300-firebase-adminsdk-fbsvc-48a2b5b1b8.json

     DATASET_PATH=data/raw/dataset.csv

--------------------------------------------------------------------------------
  2. SETUP INICIAL (PRIMERA VEZ)
--------------------------------------------------------------------------------

  Desde PowerShell, en la carpeta raiz del proyecto:

     .\scripts\setup_windows.bat

  Este script crea el entorno virtual local en %LOCALAPPDATA%\COPGO\venv,
  instala requirements.txt y ejecuta flutter pub get. Si el entorno ya existe,
  lo reutiliza.

--------------------------------------------------------------------------------
  3. CONFIGURACION DE FIREBASE
--------------------------------------------------------------------------------

  1. Crear un proyecto en Firebase Console (https://console.firebase.google.com).
  2. Activar Firestore Database.
  3. Activar Authentication si se requiere.
  4. Usar la Service Account Key compartida incluida en modelo/api/, o
     descargar otra desde Firebase Console si se necesita cambiar de proyecto.
  5. Si se usa otra credencial, colocar el archivo en modelo/api/.
  6. Si se usa otra credencial, actualizar modelo/.env:

        FIREBASE_CREDENTIALS=api/NOMBRE_DEL_ARCHIVO_FIREBASE.json

  Si Firebase falla, verificar:

  * Que el archivo .json exista en la ruta indicada.
  * Que la ruta en FIREBASE_CREDENTIALS sea relativa a modelo/.
  * Que la credencial compartida exista en modelo/api/.
  * Que Firestore este activo en el proyecto de Firebase.
  * Que Firebase no se este inicializando mas de una vez.

================================================================================
  GUIA DE USO
================================================================================

--------------------------------------------------------------------------------
  1. LEVANTAR LA API LOCAL
--------------------------------------------------------------------------------

     .\scripts\run_api.bat

  La API queda disponible en http://localhost:8000
  La documentacion interactiva (Swagger) se abre en http://localhost:8000/docs

  Nota: Uvicorn ocupa la terminal mientras corre. Para usar Flutter al mismo
  tiempo, abrir una segunda terminal.

  Para dispositivos externos (celular fisico, ESP32) en la misma red WiFi,
  usar la IP local de la PC en lugar de localhost:

     http://192.168.0.18:8000

--------------------------------------------------------------------------------
  2. OBTENER LA IP LOCAL DE LA PC
--------------------------------------------------------------------------------

     .\scripts\show_ip.bat

  Muestra todas las IPv4 disponibles. Para celular fisico o ESP32, elegir la
  que pertenezca a la red WiFi local (normalmente 192.168.x.x).

--------------------------------------------------------------------------------
  3. EJECUTAR LA APP FLUTTER CON API LOCAL
--------------------------------------------------------------------------------

  Con la API ya corriendo, abrir otra terminal y ejecutar:

     .\scripts\run_flutter_local.bat

  El script solicita la IP local y ejecuta:

     call "%FLUTTER_CMD%" run --dart-define=API_BASE_URL=http://IP_LOCAL:8000

  Referencia de URLs segun dispositivo:

  +-------------------------+----------------------------------+
  | Dispositivo             | URL a usar                       |
  +-------------------------+----------------------------------+
  | Celular fisico          | http://192.168.x.x:8000          |
  | Emulador Android        | http://10.0.2.2:8000             |
  | Chrome / Web            | http://localhost:8000            |
  +-------------------------+----------------------------------+

  Importante: no usar localhost en un celular fisico; apunta al propio celular,
  no a la PC.

--------------------------------------------------------------------------------
  4. EJECUTAR LA APP FLUTTER CON CLOUD RUN
--------------------------------------------------------------------------------

  No requiere tener la API local encendida:

     cd copgo
     flutter run --dart-define=API_BASE_URL=https://copgo-api-298029391170.us-central1.run.app

  Modo recomendado para demostraciones remotas o cuando no se dispone de
  computadora local.

--------------------------------------------------------------------------------
  5. RE-ENTRENAR LOS MODELOS
--------------------------------------------------------------------------------

     .\scripts\train_models.bat

  Lee modelo/data/raw/dataset.csv y actualiza los modelos en modelo/models/.

  Si falla, verificar:
  * Que dataset.csv exista.
  * Que el entorno virtual tenga todas las dependencias.
  * Que las rutas usen src/core/paths.py.
  * Que no existan rutas absolutas antiguas.

--------------------------------------------------------------------------------
  6. VERIFICAR PORTABILIDAD
--------------------------------------------------------------------------------

     .\scripts\check_absolute_paths.bat

  Busca rutas absolutas no portables en el codigo fuente y las reporta para
  su correccion.

================================================================================
  MODOS DE EJECUCION
================================================================================

  +------------------+-----------+-----------------+-----------+--------------+
  | Modo             | API       | App Flutter     | ESP32     | Cuando usarlo|
  +------------------+-----------+-----------------+-----------+--------------+
  | Produccion/Nube  | Cloud Run | -> Cloud Run    | Cloud Run | Demos,       |
  |                  |           |                 |           | sin PC local |
  +------------------+-----------+-----------------+-----------+--------------+
  | Desarrollo local | FastAPI   | -> IP local PC  | IP local  | Debug,       |
  |                  | en la PC  |                 | de la PC  | desarrollo   |
  +------------------+-----------+-----------------+-----------+--------------+

================================================================================
  REFERENCIA RAPIDA DE COMANDOS
================================================================================

  +-------------------------------------------+------------------------------+
  | Accion                                    | Comando                      |
  +-------------------------------------------+------------------------------+
  | Setup inicial                             | .\scripts\setup_windows.bat  |
  | Levantar API local                        | .\scripts\run_api.bat        |
  | Ver docs Swagger                          | http://localhost:8000/docs   |
  | Obtener IP local                          | .\scripts\show_ip.bat        |
  | Check portabilidad USB                    | .\scripts\check_portability  |
  | Flutter con API local                     | .\scripts\run_flutter_local  |
  | Flutter con Cloud Run                     | cd copgo && flutter run...   |
  | Limpiar proyecto                          | .\scripts\clean_project.bat  |
  | Re-entrenar modelos                       | .\scripts\train_models.bat   |
  | Verificar rutas                           | .\scripts\check_absolute...  |
  +-------------------------------------------+------------------------------+

================================================================================
  DIAGRAMA DE ARQUITECTURA
================================================================================

  +----------------------------+     +----------------------------+
  |  SENSORES DE CAMPO         |     |  FUENTES EXTERNAS          |
  |                            |     |                            |
  |  [Sensor Humedad Suelo]    |     |  [Open-Meteo API]          |
  |  [Sensor Flujo de Agua]    |     |  [NASA POWER]              |
  |  [Electrovalvulas]         |     |  [INECC]                   |
  |  [Bomba de Riego]          |     +------------+---------------+
  +----------+-----------------+                  |
             |                                    |
             v                                    |
  +----------+---------------------------------+  |
  |  MICROCONTROLADOR ESP32                    |  |
  |                                            |  |
  |  - Doble nucleo / WiFi / BT               |  |
  |  - Lectura continua de sensores            |  |
  |  - Control de reles y actuadores           |  |
  |  - Empaqueta y envia JSON:                 |  |
  |    { "sensor_id": "ESP32_CAMPO_01",        |  |
  |      "humedad_mm": 42.3,                   |  |
  |      "caudal_l_min": 3.5, ... }            |  |
  +----------+----------------------------------+  |
             |  HTTP POST (API Key por nodo)        |
             v                                     v
  +---------------------------------------------+------------------+
  |  BACKEND: FastAPI (Python / ASGI)                              |
  |                                                                |
  |  +-----------------------+--------+-------------------------+  |
  |  | Endpoint              | Metodo | Funcion                 |  |
  |  +-----------------------+--------+-------------------------+  |
  |  | /iot/predict          | POST   | Recibe ESP32, consulta  |  |
  |  |                       |        | clima, ejecuta IA,      |  |
  |  |                       |        | retorna decision riego  |  |
  |  | /parcelas             | GET    | CRUD de parcelas        |  |
  |  |                       | POST   | registradas             |  |
  |  | /dashboard/{parcela}  | GET    | Datos del dashboard     |  |
  |  | /clima/{lat}/{lon}    | GET    | Clima Open-Meteo (cache)|  |
  |  +-----------------------+--------+-------------------------+  |
  |                                                                |
  |  Seguridad: API Keys por nodo + validacion Pydantic           |
  |  Docs: OpenAPI / Swagger (autogenerada en /docs)              |
  +--------------------+----------------------------+-------------+
                       |                            |
            IA predict |                            | Almacenamiento
                       v                            v
  +--------------------+--------+ +----------------+--------------+
  |  MODELO: Random Forest      | |  FIREBASE FIRESTORE           |
  |                             | |                               |
  |  Entradas:                  | |  /parcelas/{id}               |
  |  - Variables climaticas     | |    /sensores                  |
  |  - Humedad del suelo        | |    /lecturas                  |
  |  - Lags 3/7/14 dias         | |    /predicciones              |
  |  - Balance hidrico          | |    /clima                     |
  |                             | |  /usuarios/{id}               |
  |  Salidas:                   | |    /parcelas_asociadas        |
  |  - Humedad futura (3-30 d)  | |    /configuracion             |
  |  - Riesgo sequia (B/M/A)    | |    /notificaciones            |
  |  - Recomendacion de riego   | |                               |
  |  Metricas: RMSE, MAE, R^2   | |  Sincronizacion en tiempo     |
  |  Validacion: k-fold CV      | |  real hacia app movil         |
  +-----------------------------+ +----------------+--------------+
                                                   |
                                                   v (tiempo real)
                              +--------------------+--------------+
                              |  APP MOVIL (Flutter / Android)   |
                              |                                  |
                              |  - Dashboard: humedad actual,    |
                              |    riesgo sequia, clima, riego   |
                              |  - Historico por parcela         |
                              |  - Control manual de riego       |
                              |  - Alertas (humedad critica,     |
                              |    temperatura extrema, fallos)  |
                              |                                  |
                              |  Disenio: Material Design        |
                              +----------------------------------+

================================================================================
  FLUJO DE DATOS
================================================================================

  [SENSOR]       Lectura continua
      |
      v
  [ESP32]        Empaqueta JSON + API Key
      |
      v  HTTP POST
  [FastAPI]      Valida esquema (Pydantic)
      |
      +---------> [Open-Meteo]    Enriquece con clima actual / pronostico
      |
      +---------> [Random Forest] Genera prediccion de humedad y riego
      |
      +---------> [Firestore]     Almacena resultado
      |
      +---------> [ESP32]         Responde: activar / desactivar riego
                  (ESP32 acciona rele -> bomba / valvula)
      |
      v  Tiempo real
  [App Flutter]  Muestra dashboard al productor


================================================================================
  COPGO (c) 2026 | Grupo 601 | Casco de Santo Tomas
  Universidad Nacional Rosario Castellanos
================================================================================
