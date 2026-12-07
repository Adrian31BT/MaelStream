# Plan de construcción — maelstream-engine (backend)

Pasos pequeños: cada uno termina con algo que se puede **ejecutar o probar**. Marcar `[x]` al terminar.
La visión completa está en el [README](../README.md).

---

## Fase 0 — Estructura ✅ objetivo: esqueleto sólido

- [x] 0.1 Monorepo base: `.gitignore`, `.env.example`, carpetas
- [x] 0.2 `pyproject.toml` con dependencias, CLI `maelstream` y configuración de pytest/ruff
- [x] 0.3 `core/`: configuración (`config.py`), rutas de datos (`paths.py`), logs, base de datos SQLite (`db.py`), secretos en keyring (`secrets.py`), arranque (`bootstrap.py`)
- [x] 0.4 Modelos: Profile, Channel, SocialAccount, Stream, ChatMessage, Clip, Publication, Job, AppSetting
- [x] 0.5 Alembic: primera migración, aplicada sola al arrancar
- [x] 0.6 Módulo `profiles/` + CLI: `maelstream info`, `maelstream profile create/list`
- [x] 0.7 API mínima: `GET /health`
- [x] 0.8 Tests: migraciones = modelos, relaciones, borrado en cascada, CLI y API

**Hecho cuando:** `pytest` pasa y `maelstream profile create "Yo"` crea el perfil y sus carpetas.

---

## Fase 1 — Motor básico 🎬 objetivo: VOD → un clip 9:16 con subtítulos

- [x] 1.1 FFmpeg instalado + comando `maelstream doctor` (FFmpeg, NVENC, Whisper, GPU, disco)
- [x] 1.2 `capture/downloader.py` (yt-dlp) + `capture/service.py`: VOD por enlace o archivo local → `Stream`
- [x] 1.3 Corte exacto: integrado en el renderizado (`-ss` antes de `-i` + recodificado)
- [x] 1.4 `detection/transcriber.py`: faster-whisper con tiempos por palabra, GPU con respaldo en CPU
- [x] 1.5 `editing/subtitles.py`: `.ass` palabra por palabra, estilo TikTok
- [x] 1.6 `editing/reframe.py`: los tres diseños (`center_crop`, `blur_background`, `facecam_top`)
- [x] 1.7 `editing/service.py` + CLI: `maelstream clip <enlace|archivo|id> --start 0:12:30 --end 0:13:05`
- [x] 1.8 Tests con FFmpeg real (78 en total)
- [ ] 1.9 **Probar con un VOD real de Kick** (la descarga con yt-dlp solo está probada con simulación)
- [ ] 1.10 Ajustar la región de la cámara (`facecam_top`) a tu overlay y decidir el modelo de Whisper

**Hecho cuando:** con un link de un VOD y dos tiempos sale un `.mp4` vertical con subtítulos. ✅
con archivo local y voz sintética; falta el paso 1.9 con Kick.

---

## Fase 2 — Detección inteligente 🧠 objetivo: el motor elige los momentos

- [ ] 2.1 `capture/chat_logger.py`: obtener el chat del VOD/directo → `ChatMessage`
- [ ] 2.2 `detection/chat_signals.py`: picos de mensajes por ventana + palabras clave y emotes
- [ ] 2.3 `detection/audio_signals.py`: picos de volumen (RMS por segundo)
- [ ] 2.4 Unir señales → ventanas candidatas con puntuación previa
- [ ] 2.5 `detection/ai_scorer.py`: Claude puntúa, ajusta inicio/fin y propone título + hashtags (salida JSON validada)
- [ ] 2.6 `detection/service.py` + CLI: `maelstream detect <stream_id>` → clips `proposed`
- [ ] 2.7 `maelstream render <clip_id>` y `maelstream run <url>` (todo el pipeline)
- [ ] 2.8 Probar con 3–5 streams reales y ajustar umbrales

**Hecho cuando:** de un stream de 2–3 h salen 5–10 clips propuestos razonables.

---

## Fase 3 — API + jobs 🔌 objetivo: el engine listo para la interfaz

- [ ] 3.1 `schemas/` (Pydantic) y routers: profiles, channels, streams, clips, jobs, settings
- [ ] 3.2 `core/jobs.py`: cola Huey sobre SQLite + `worker.py`
- [ ] 3.3 Jobs: `ingest_stream`, `detect_moments`, `render_clip` con progreso en la tabla `Job`
- [ ] 3.4 `core/events.py`: progreso en tiempo real por WebSocket
- [ ] 3.5 Seguridad local: solo `127.0.0.1` + token de sesión
- [ ] 3.6 Servir archivos de clips y miniaturas para previsualizar
- [ ] 3.7 Tests de la API

**Hecho cuando:** se puede hacer todo el flujo con peticiones HTTP y ver el progreso de los jobs.

---

## Después (ver README)

- **Fase 4:** `maelstream-ui` + `maelstream-desktop`
- **Fase 5:** `publishing/` (YouTube primero) + `scheduler/` + `maelstream-cloud`
- **Fase 6:** modo automático (detectar directo → grabar → procesar → publicar)
- **Fase 7:** producto (licencias, instalador firmado, auto-update)
