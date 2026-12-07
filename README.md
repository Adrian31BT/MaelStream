# 🌀 MaelStream

> Aplicación de escritorio que convierte los streams de un creador en clips verticales y los publica automáticamente en TikTok, Instagram, Facebook y YouTube Shorts.

*Maelstrom* es un remolino gigante en el mar; **MaelStream** es el remolino que se traga el stream y escupe clips listos para redes.

---

## 📌 Índice

1. [Objetivo](#-objetivo)
2. [Cómo funciona](#-cómo-funciona)
3. [Arquitectura](#-arquitectura)
4. [Stack tecnológico](#-stack-tecnológico)
5. [Estructura del repositorio](#-estructura-del-repositorio)
6. [maelstream-engine (Python)](#-maelstream-engine-python)
7. [maelstream-ui (Angular)](#-maelstream-ui-angular)
8. [maelstream-desktop (Tauri)](#-maelstream-desktop-tauri)
9. [maelstream-cloud](#-maelstream-cloud)
10. [Modelo de datos](#-modelo-de-datos)
11. [Datos en el PC del usuario](#-datos-en-el-pc-del-usuario)
12. [Fases de desarrollo](#-fases-de-desarrollo)
13. [Costes estimados](#-costes-estimados)
14. [Requisitos](#-requisitos)
15. [Riesgos y reglas](#-riesgos-y-reglas)
16. [Puesta en marcha](#-puesta-en-marcha)

---

## 🎯 Objetivo

Un **producto de escritorio** que se vende ya terminado: el cliente lo compra, lo descarga, lo instala y saca clips de **sus propios streams**.

- **Primer usuario:** yo, con mis streams de **Kick**.
- **Distribución:** instalador para Windows. Para usarlo hace falta una **cuenta con login y suscripción activa** (por tiempo), controlada por `maelstream-cloud`, con límite de PCs por cuenta.
- **Entrada:** un stream en directo o un VOD.
- **Salida:** clips verticales (9:16) con subtítulos, título y hashtags, publicados a la hora programada.
- **Modos de trabajo:**
  - **Semiautomático:** la IA propone clips y el usuario los aprueba desde la app.
  - **Automático:** detecta, edita y publica sin intervención.
- **Varios perfiles por instalación:** un mismo PC puede gestionar varios creadores o canales (por ejemplo, un editor que lleva a dos streamers).

---

## 🔄 Cómo funciona

```
 ┌─────────────┐   ┌──────────────┐   ┌──────────────┐   ┌─────────────┐   ┌──────────────┐
 │ 1. CAPTURA  │──▶│ 2. DETECCIÓN │──▶│  3. EDICIÓN  │──▶│ 4. REVISIÓN │──▶│ 5. PUBLICAR  │
 │ Stream/VOD  │   │ Mejores      │   │ Vertical 9:16│   │ App de      │   │ TikTok · IG  │
 │ + chat      │   │ momentos     │   │ + subtítulos │   │ escritorio  │   │ FB · YouTube │
 └─────────────┘   └──────────────┘   └──────────────┘   └─────────────┘   └──────────────┘
```

1. **Captura:** detecta cuándo el canal está en directo (API oficial de Kick) o recibe el link de un VOD. Descarga el video y guarda el chat con marcas de tiempo.
2. **Detección:** busca los mejores momentos con tres filtros, del más barato al más caro:
   1. **Señales gratis:** picos de mensajes en el chat, picos de volumen (gritos, risas), donaciones y suscripciones.
   2. **Transcripción:** Whisper (local, gratis) transcribe solo los trozos candidatos.
   3. **IA (Claude):** puntúa cada candidato, ajusta inicio y fin, y propone título y hashtags.
3. **Edición:** FFmpeg recorta a 9:16 (cámara arriba y juego abajo, o encuadre centrado en la cara) y quema subtítulos estilo TikTok.
4. **Revisión:** en la app se aprueba, descarta o edita cada clip y se eligen redes y horario.
5. **Publicación:** subida con las **APIs oficiales** según un calendario.

---

## 🏛️ Arquitectura

Todo se ejecuta **en el PC del cliente**. No hay microservicios: es **una sola aplicación instalable**, dividida en módulos con fronteras claras. El trabajo pesado (transcribir, renderizar) corre en un **proceso worker aparte** para que la interfaz no se congele nunca.

```
┌──────────────────────────────── PC del usuario ────────────────────────────────┐
│                                                                                 │
│  ┌──────────────────────────┐   HTTP + WebSocket   ┌──────────────────────────┐ │
│  │ maelstream-desktop       │  (127.0.0.1, token)  │ maelstream-engine        │ │
│  │ Tauri                    │◀────────────────────▶│ Python · FastAPI local   │ │
│  │  └─ maelstream-ui        │                      │                          │ │
│  │     (Angular)            │                      │  API ──▶ cola de tareas  │ │
│  │ ventana · bandeja ·      │                      │            │ (SQLite)    │ │
│  │ licencia · auto-update   │                      │            ▼             │ │
│  └──────────────────────────┘                      │  Worker: capture ·       │ │
│                                                    │  detection · editing ·   │ │
│                                                    │  publishing              │ │
│                                                    └─────────────┬────────────┘ │
│                                                                  │              │
│        SQLite  ·  carpeta de media  ·  FFmpeg  ·  modelos Whisper ·  keyring    │
└──────────────────────────────────────────────────────────────────┼──────────────┘
                                                                   │ Internet
                         Kick · YouTube · Instagram · Facebook · TikTok · Claude API
                                       maelstream-cloud (OAuth + licencias)
```

**Reglas de diseño**

- La **UI nunca toca archivos ni la base de datos**: todo pasa por la API del engine.
- Cada módulo del engine (`capture`, `detection`, `editing`, `publishing`) expone un `service.py` y no importa el código interno de los demás. Así se puede probar, cambiar o separar cada uno sin romper el resto.
- Las tareas largas se encolan como **jobs**; la UI muestra su progreso en tiempo real por WebSocket.
- Todo dato pertenece a un **perfil** (`profile_id`), así una instalación soporta varios creadores.
- Los **tokens y claves** se guardan en el almacén seguro del sistema operativo (Windows Credential Manager), nunca en la base de datos ni en texto plano.

---

## 🧰 Stack tecnológico

| Capa | Tecnología | Por qué |
|---|---|---|
| Motor | **Python 3.12 + FastAPI** (servidor local) | Todo el ecosistema de video e IA está en Python |
| Cola de tareas | **Huey** con almacenamiento **SQLite** | Cola persistente sin instalar Redis en el PC del cliente |
| Base de datos | **SQLite** | Un solo archivo, cero configuración, ideal para escritorio |
| ORM / migraciones | **SQLAlchemy 2 + Alembic** | Las migraciones se aplican solas al actualizar la app |
| Descarga / grabación | **yt-dlp**, **streamlink** | Descargar VODs y grabar directos |
| Transcripción | **faster-whisper** | Local y gratis; GPU NVIDIA si hay, CPU si no |
| Video | **FFmpeg** (incluido en el instalador) | Cortar, reencuadrar, subtítulos, audio |
| Visión (opcional) | **MediaPipe / OpenCV** | Detectar la cara para el encuadre vertical |
| IA | **Claude API** (Haiku / Sonnet) | Elegir momentos, títulos y hashtags |
| Secretos | **keyring** | Tokens OAuth y claves en el almacén seguro de Windows |
| Interfaz | **Angular** | Panel para revisar, aprobar y programar |
| App de escritorio | **Tauri 2** | Ligera, instalador .msi/.exe, auto-update, engine como *sidecar* |
| Empaquetado del motor | **PyInstaller** | Convierte el engine en un ejecutable que Tauri arranca |
| Servidor central | **maelstream-cloud**: FastAPI + **PostgreSQL** (Docker en desarrollo) | Cuentas, login, suscripciones, dispositivos, OAuth de TikTok/Meta |
| Seguridad de cuentas | **Argon2id** + JWT **Ed25519** + refresh tokens con rotación | Contraseñas nunca en claro; la app verifica permisos sin conexión |
| Cobro | **Lemon Squeezy**, **Paddle** o **Stripe** (webhooks) | Cobro, impuestos y estado de la suscripción |

---

## 🗂️ Estructura del repositorio

Monorepo: un solo git con los cuatro proyectos.

```
MaelStream/
├── README.md
├── .gitignore
├── .env.example                      ← variables de desarrollo (sin valores reales)
│
├── maelstream-engine/                ← 🐍 Python: toda la lógica
│   ├── pyproject.toml
│   ├── alembic.ini                   ← solo para crear migraciones en desarrollo
│   ├── src/maelstream_engine/
│   │   ├── main.py                   ← arranca la API local
│   │   ├── worker.py                 ← arranca el proceso worker (fase 3)
│   │   ├── cli.py                    ← uso por consola
│   │   ├── core/                     ← infraestructura común
│   │   │   ├── config.py             ← ajustes (.env / variables de entorno)
│   │   │   ├── paths.py              ← carpetas de datos y de cada perfil
│   │   │   ├── db.py                 ← SQLite + sesiones SQLAlchemy
│   │   │   ├── migrations.py         ← aplica las migraciones desde código
│   │   │   ├── bootstrap.py          ← arranque común: carpetas + logs + migraciones
│   │   │   ├── secrets.py            ← lectura/escritura en keyring
│   │   │   ├── logging.py
│   │   │   ├── jobs.py               ← definición de la cola (Huey) (fase 3)
│   │   │   └── events.py             ← progreso de jobs → WebSocket (fase 3)
│   │   ├── migrations/               ← Alembic (dentro del paquete para empaquetarlas)
│   │   │   └── versions/
│   │   ├── models/                   ← tablas (SQLAlchemy), un archivo por tabla
│   │   ├── schemas/                  ← modelos de entrada/salida de la API (Pydantic)
│   │   ├── profiles/                 ← perfiles: crear, listar, carpetas
│   │   │   └── service.py
│   │   ├── api/                      ← endpoints REST
│   │   │   ├── health.py
│   │   │   ├── profiles.py
│   │   │   ├── channels.py
│   │   │   ├── social_accounts.py
│   │   │   ├── streams.py
│   │   │   ├── clips.py
│   │   │   ├── publications.py
│   │   │   ├── jobs.py
│   │   │   └── settings.py
│   │   ├── capture/                  ← 1. CAPTURA
│   │   │   ├── service.py
│   │   │   ├── kick_client.py        ← estado del directo y chat de Kick
│   │   │   ├── downloader.py         ← yt-dlp / streamlink
│   │   │   └── chat_logger.py        ← chat con marcas de tiempo
│   │   ├── detection/                ← 2. DETECCIÓN
│   │   │   ├── service.py            ← une señales → candidatos → puntuación
│   │   │   ├── chat_signals.py
│   │   │   ├── audio_signals.py
│   │   │   ├── transcriber.py        ← faster-whisper
│   │   │   └── ai_scorer.py          ← Claude: puntuación, título y hashtags
│   │   ├── editing/                  ← 3. EDICIÓN
│   │   │   ├── service.py
│   │   │   ├── cutter.py
│   │   │   ├── reframe.py            ← 16:9 → 9:16 (layouts)
│   │   │   ├── subtitles.py          ← subtítulos .ass palabra por palabra
│   │   │   └── templates/            ← layouts, fuentes, estilos
│   │   ├── publishing/               ← 5. PUBLICACIÓN
│   │   │   ├── service.py
│   │   │   ├── base.py               ← interfaz común de las redes
│   │   │   ├── youtube.py
│   │   │   ├── instagram.py
│   │   │   ├── facebook.py
│   │   │   └── tiktok.py
│   │   └── scheduler/                ← calendario: lanza publicaciones a su hora
│   └── tests/
│
├── maelstream-ui/                    ← 🅰️ Angular: la interfaz
│   ├── angular.json
│   ├── package.json
│   └── src/app/
│       ├── core/                     ← cliente de la API, WebSocket, guards, interceptores
│       ├── shared/                   ← componentes y pipes reutilizables
│       ├── layout/                   ← barra lateral, cabecera, selector de perfil
│       └── features/
│           ├── onboarding/           ← primer arranque: licencia, perfil, cuentas
│           ├── dashboard/            ← resumen: streams, clips, publicaciones, jobs
│           ├── streams/              ← streams y VODs procesados
│           ├── clips/                ← revisar, aprobar y editar clips
│           ├── calendar/             ← publicaciones programadas
│           ├── accounts/             ← canales de origen y redes conectadas
│           └── settings/             ← layouts, subtítulos, modo automático, IA
│
├── maelstream-desktop/               ← 🦀 Tauri: empaqueta UI + engine
│   ├── package.json
│   └── src-tauri/
│       ├── tauri.conf.json           ← ventana, sidecar, updater
│       ├── src/                      ← arranque/parada del engine, bandeja, licencia
│       ├── binaries/                 ← engine (PyInstaller) + FFmpeg (no se suben a git)
│       └── icons/
│
├── maelstream-cloud/                 ← ☁️ servidor central (cuentas y suscripciones)
│   ├── docker-compose.yml            ← PostgreSQL 17 para desarrollo
│   ├── pyproject.toml
│   ├── alembic.ini
│   ├── src/maelstream_cloud/
│   │   ├── main.py                   ← API (FastAPI)
│   │   ├── config.py · db.py
│   │   ├── models/                   ← tablas de PostgreSQL
│   │   ├── migrations/               ← Alembic
│   │   ├── security/                 ← contraseñas (Argon2), claves y tokens (JWT Ed25519)
│   │   ├── auth/                     ← registro, login, refresh, logout, /me
│   │   ├── devices/                  ← (C2) PCs activados por cuenta
│   │   ├── billing/                  ← (C3) planes, suscripciones, webhooks de cobro
│   │   └── oauth/                    ← (fase 5) intercambio de tokens de TikTok y Meta
│   └── tests/                        ← contra PostgreSQL real
│
├── scripts/                          ← utilidades: build del instalador, dev, etc.
└── docs/                             ← documentación adicional y entregas del programa
```

---

## 🐍 maelstream-engine (Python)

### Capas

| Capa | Carpeta | Responsabilidad |
|---|---|---|
| API | `api/` + `schemas/` | Recibir peticiones de la UI, validar y delegar en los servicios. Sin lógica de negocio |
| Servicios | `*/service.py` | La lógica de cada módulo |
| Datos | `models/` + `core/db.py` | Tablas y acceso a SQLite |
| Jobs | `core/jobs.py` + `worker.py` | Ejecutar en segundo plano lo que tarda más de un segundo |

### 1. `capture/` — Captura
| Archivo | Responsabilidad |
|---|---|
| `kick_client.py` | Saber si el canal está en directo y leer los eventos y el chat de Kick (API oficial) |
| `downloader.py` | Descargar un VOD (`yt-dlp`) o grabar el directo (`streamlink`) |
| `chat_logger.py` | Guardar cada mensaje del chat con su segundo exacto respecto al inicio del stream |

### 2. `detection/` — Detección de momentos
| Archivo | Responsabilidad |
|---|---|
| `chat_signals.py` | Picos de mensajes por minuto y palabras clave ("JAJA", "CLIP", "WTF", emotes) |
| `audio_signals.py` | Picos de volumen (gritos, risas) con FFmpeg o numpy |
| `transcriber.py` | Transcribir con faster-whisper solo las ventanas candidatas |
| `ai_scorer.py` | Claude → nota de 0 a 10, tipo de momento, inicio y fin ajustados, título y hashtags |
| `service.py` | Señales → candidatos → transcribir → puntuar → guardar los clips propuestos |

### 3. `editing/` — Edición
| Archivo | Responsabilidad |
|---|---|
| `cutter.py` | Cortar el fragmento exacto del video original |
| `reframe.py` | Convertir a 1080×1920. Layouts: `facecam_top`, `center_crop`, `blur_background` |
| `subtitles.py` | Generar subtítulos palabra por palabra (.ass) y quemarlos con FFmpeg |

### 4. `publishing/` — Publicación
Todas las redes implementan la misma interfaz (`base.py`): `upload(clip, title, description, hashtags, schedule)`.
Orden de implementación: **YouTube → Instagram / Facebook → TikTok**.

### 5. `scheduler/` — Calendario
- Revisa cada minuto las publicaciones pendientes y encola las que ya tocan.
- Reintenta con espera creciente si una subida falla.
- En modo automático, encadena: fin del directo → detección → edición → publicación.

### Jobs

| Job | Qué hace |
|---|---|
| `ingest_stream` | Descarga o graba el video y guarda el chat |
| `detect_moments` | Genera los clips propuestos |
| `render_clip` | Produce el archivo 9:16 final |
| `publish_clip` | Sube el clip a una red |

---

## 🅰️ maelstream-ui (Angular)

| Pantalla | Qué permite |
|---|---|
| **Onboarding** | Activar la licencia, crear el primer perfil, conectar Kick y las redes |
| **Dashboard** | Streams procesados, clips pendientes, próximas publicaciones y jobs en curso |
| **Streams** | Añadir un VOD, ver el estado de cada stream, relanzar la detección |
| **Clips** | Previsualizar, aprobar o descartar, editar título y hashtags, ajustar inicio y fin |
| **Calendario** | Ver y mover las publicaciones programadas por red |
| **Cuentas** | Canales de origen (Kick) y redes de destino conectadas (OAuth) |
| **Ajustes** | Layout por defecto, estilo de subtítulos, modo automático, clave de Claude |

- **Selector de perfil** en la barra lateral: todo lo que se ve pertenece al perfil activo.
- Componentes *standalone*, rutas con *lazy loading* por feature y estado con *signals*.

---

## 🦀 maelstream-desktop (Tauri)

- Arranca el engine (*sidecar*) al abrir la app y lo cierra al salir.
- Genera un **token aleatorio por sesión**: el engine solo acepta peticiones con ese token y solo en `127.0.0.1`.
- Icono en la bandeja del sistema: la app sigue grabando y publicando con la ventana cerrada.
- Comprueba la licencia al arrancar.
- **Auto-update** firmado.
- Produce el instalador `.msi` / `.exe` (firmado con certificado de código).

---

## ☁️ maelstream-cloud

Servidor central que decide **quién puede usar la app**. Plan detallado: [docs/plan-cloud.md](docs/plan-cloud.md).

| Módulo | Para qué |
|---|---|
| `auth/` ✅ | Registro, login, sesiones con refresh tokens rotativos |
| `devices/` | Máximo de PCs por cuenta (evita compartir la cuenta) |
| `billing/` | Planes y suscripciones por tiempo, sincronizados con la plataforma de cobro |
| entitlement | **Permiso firmado con caducidad**: la app funciona sin conexión hasta esa fecha y luego debe renovarlo |
| `oauth/` | Intercambiar códigos OAuth de TikTok y Meta sin exponer el *client secret* en el .exe |
| `ai/` | IA incluida en el plan, con la clave de Claude del servidor y cuota por plan |

**Dos bases de datos, cada una con su papel:**

| Base de datos | Dónde | Qué guarda |
|---|---|---|
| **PostgreSQL** | Servidor (`maelstream-cloud`) | Usuarios, contraseñas (hash), sesiones, dispositivos, suscripciones |
| **SQLite** | PC de cada cliente (`maelstream-engine`) | Su trabajo: streams, clips, publicaciones |

Los videos y clips **nunca** se suben al servidor.

---

## 🗃️ Modelo de datos

Base de datos **SQLite local** en cada instalación. Todo cuelga de un **perfil**.

```
Profile ──< Channel ──< Stream ──< Clip ──< Publication >── SocialAccount >── Profile
                           │
                           └──< ChatMessage

Job        (cola y progreso de tareas)
AppSetting (ajustes globales de la instalación)
```

| Tabla | Campos principales |
|---|---|
| **Profile** | id, name, avatar_path, default_layout, subtitle_style, auto_mode, created_at |
| **Channel** | id, profile_id, platform (`kick`, `twitch`…), handle, external_id, is_active |
| **SocialAccount** | id, profile_id, network (`youtube`/`instagram`/`facebook`/`tiktok`), account_name, external_id, token_ref → keyring, status, connected_at |
| **Stream** | id, profile_id, channel_id, source (`live`/`vod`), source_url, title, started_at, duration_s, status, raw_path |
| **ChatMessage** | id, stream_id, t_s, author, text, kind (`message`/`sub`/`donation`/`raid`) |
| **Clip** | id, profile_id, stream_id, start_s, end_s, score, kind, title, description, hashtags, transcript, layout, status (`proposed`/`approved`/`rejected`/`rendering`/`rendered`), file_path, thumbnail_path |
| **Publication** | id, clip_id, social_account_id, scheduled_at, published_at, status (`scheduled`/`uploading`/`published`/`failed`), external_id, attempts, error |
| **Job** | id, profile_id, type, ref_id, status, progress (0–100), error, created_at, finished_at |
| **AppSetting** | key, value |

- Los **tokens** no están en la base de datos: `token_ref` apunta a la entrada en keyring.
- Los **compradores** de la app no están aquí: los gestiona la plataforma de venta mediante su licencia.

---

## 💾 Datos en el PC del usuario

Nada de esto se guarda junto al programa ni se sube a git:

```
%APPDATA%\MaelStream\
├── maelstream.db              ← SQLite
├── logs\
├── models\                    ← modelos de Whisper (se descargan en el primer arranque)
└── media\<profile_id>\
    ├── raw\                   ← streams y VODs completos
    ├── work\                  ← audio y archivos temporales
    └── clips\                 ← clips terminados
```

- La carpeta de media se puede mover a otro disco desde Ajustes.
- En desarrollo se usa `./.data/` en la raíz del repositorio.
- Borrado automático configurable de los videos crudos tras X días.

---

## 🚀 Fases de desarrollo

| Fase | Qué se construye | Resultado | Estado |
|---|---|---|---|
| **0. Estructura** | Monorepo, `maelstream-engine` con `core/`, modelos, migraciones y CLI de perfiles | Esqueleto listo | ✅ |
| **1. Motor básico** | CLI: link de un VOD → descarga → transcripción → clip 9:16 con subtítulos | Primer clip automático | ✅ (falta probar con un VOD real de Kick) |
| **2. Detección inteligente** | Señales de chat y audio + Claude | 5–10 buenos clips por stream | ⬜ |
| **3. API + jobs + UI** | FastAPI local, worker Huey, `maelstream-ui` con perfiles, streams y clips | Control visual en el navegador | ⬜ |
| **4. App de escritorio** | `maelstream-desktop`: Tauri + engine empaquetado + bandeja | La app instalada en mi PC | ⬜ |
| **5. Publicación** | YouTube → Instagram / Facebook → TikTok + calendario + `maelstream-cloud` (OAuth) | Publicación programada | ⬜ |
| **6. Automatización total** | Detecta el directo, graba y procesa al terminar | Stream → clips sin tocar nada | ⬜ |
| **7. Producto** | Licencias, onboarding, instalador firmado, auto-update, beta con streamers | Listo para vender | ⬜ |

> Cada fase deja algo que funciona por sí solo. Marcar ✅ al terminarla.
> Plan detallado paso a paso del backend: [docs/plan-engine.md](docs/plan-engine.md).
> Cuentas, login y suscripciones (en paralelo): [docs/plan-cloud.md](docs/plan-cloud.md) — C0 y C1 ✅.

---

## 💰 Costes estimados

| Concepto | Coste |
|---|---|
| Descarga, FFmpeg, Whisper local | Gratis (corre en el PC del usuario) |
| APIs de redes sociales | Gratis |
| Claude (solo texto de los candidatos) | ~$0,002 por hora de stream con Haiku · ~$0,04 con Sonnet |
| maelstream-cloud | Gratis o casi en el plan gratuito de Cloudflare Workers |
| Certificado de firma de código | Coste anual (necesario para vender en Windows) |
| Plataforma de venta | Comisión por venta |

> ⚠️ **Lo que encarece:** mandar fotogramas del video a la IA (~1 $ por hora con Sonnet). Por eso primero se filtra con señales gratis.

---

## ✅ Requisitos

**Para desarrollar**
- Python 3.12+
- Node.js LTS + Angular CLI
- Rust (para Tauri)
- FFmpeg en el PATH
- Git
- Recomendado: GPU NVIDIA

**Para el usuario final**
- Windows 10/11 de 64 bits
- GPU NVIDIA recomendada (sin GPU funciona con un modelo de Whisper más pequeño)
- Espacio en disco para los streams (varios GB por stream)

**Cuentas de desarrollador**
- [ ] Anthropic Console: clave de la API de Claude
- [ ] Kick: app en el portal de desarrolladores
- [ ] Google Cloud: proyecto con YouTube Data API v3
- [ ] Meta for Developers: app con Instagram Graph API y Facebook Pages
- [ ] TikTok for Developers: app con Content Posting API

---

## ⚠️ Riesgos y reglas

- **Solo APIs oficiales.** Nada de bots que simulen clics, porque provocan baneos de cuenta.
- **Música con copyright:** si suena en el stream, Instagram y TikTok pueden silenciar o bloquear el clip.
- **Secretos:** nunca en el código ni en git. En desarrollo, en `.env`; en la app, en keyring; los *client secrets* de OAuth, solo en `maelstream-cloud`.
- **Archivos pesados:** fuera del repositorio (`.data/`, `binaries/`).
- **Límites y revisiones de las APIs:** se tratarán en la fase 5.

---

## 🏁 Puesta en marcha

> Se completará a medida que avancen las fases.

```powershell
# Engine (fases 0–2)
cd maelstream-engine
winget install --id Gyan.FFmpeg -e   # FFmpeg (una vez; reiniciar la terminal después)

py -3.14 -m venv .venv               # Python oficial de python.org (firmado)
.venv\Scripts\activate
pip install -e ".[dev,gpu]"          # "gpu" = DLLs de CUDA para Whisper (omitir sin NVIDIA)

# Smart App Control bloquea la extensión compilada de SQLAlchemy (.pyd sin firmar):
# se reinstala en Python puro.
$env:DISABLE_SQLALCHEMY_CEXT = "1"
pip install --force-reinstall --no-deps --no-binary sqlalchemy sqlalchemy

copy ..\.env.example ..\.env         # y rellenar las claves
maelstream --help                    # o: python -m maelstream_engine --help
maelstream doctor                    # comprueba FFmpeg, GPU, Whisper, disco
maelstream profile create "Mi perfil"
maelstream stream add "https://kick.com/..."           # descarga un VOD (o una ruta de archivo)
maelstream clip 1 --start 0:12:30 --end 0:13:05        # clip vertical con subtítulos del stream #1
maelstream clip "C:\videos\directo.mp4" -s 90 -e 150 -l blur_background   # directo desde un archivo
pytest                               # tests
ruff check src tests                 # linter

# La base de datos se crea y se migra sola al arrancar.
# Nueva migración tras cambiar un modelo:
python -m alembic revision --autogenerate -m "descripcion"

# Engine como API + worker (fase 3)
uvicorn maelstream_engine.main:app --reload --port 8765
python -m maelstream_engine.worker

# Servidor central (cuentas) — ver docs/plan-cloud.md
cd maelstream-cloud
docker compose up -d                 # PostgreSQL en localhost:5433
py -3.14 -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
copy .env.example .env
python -m alembic upgrade head
uvicorn maelstream_cloud.main:app --reload --port 8800   # docs: http://localhost:8800/docs
pytest

# UI (fase 3)
cd maelstream-ui
npm install
ng serve

# App de escritorio (fase 4)
cd maelstream-desktop
npm install
npm run tauri dev
```
