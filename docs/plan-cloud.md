# Plan de construcción — maelstream-cloud (cuentas, suscripciones y licencias)

Servidor central de MaelStream. Controla **quién puede usar la app**: cuentas con login,
suscripciones, límite de dispositivos y permisos con caducidad. Los videos y clips
**nunca** pasan por aquí: se quedan en el PC del cliente.

Marcar `[x]` al terminar cada paso.

---

## Arquitectura

```
 App de escritorio ──HTTPS──▶ maelstream-cloud (FastAPI) ──▶ PostgreSQL
                                    ▲
                                    └── webhooks de cobro (Lemon Squeezy / Stripe)
```

| Pieza | Tecnología |
|---|---|
| API | Python 3.12+ · FastAPI |
| Base de datos | **PostgreSQL 17** (Docker en desarrollo) · SQLAlchemy 2 · Alembic |
| Driver | `pg8000` (Python puro: sin DLLs que bloquee Smart App Control) |
| Contraseñas | **Argon2id** (`argon2-cffi`) |
| Tokens | Access token **JWT firmado con Ed25519** (15 min) + refresh token opaco con rotación (30 días) |

### Tokens

- **Access token (JWT, 15 min):** va en cada petición (`Authorization: Bearer ...`). Firmado con
  la clave privada del servidor; la app puede comprobarlo con la clave pública sin conexión.
- **Refresh token (aleatorio, 30 días):** sirve para pedir un access token nuevo. En la base de
  datos solo se guarda su hash. Cada uso lo **rota** (se invalida y se entrega otro).
  Si alguien reutiliza uno ya rotado → se asume robo y se cierran **todas** las sesiones.

---

## Modelo de datos (PostgreSQL)

```
users ──< auth_sessions
  │
  ├──< devices
  └──< subscriptions >── plans
```

| Tabla | Campos principales | Fase |
|---|---|---|
| **users** | id (uuid), email (único, minúsculas), password_hash, display_name, is_active, email_verified_at, last_login_at | C1 |
| **auth_sessions** | id, user_id, token_hash (sha256), user_agent, created_at, expires_at, revoked_at, replaced_by_id | C1 |
| **devices** | id, user_id, fingerprint (hash del equipo), name, platform, app_version, activated_at, last_seen_at, revoked_at | C2 |
| **plans** | code (`trial`/`monthly`/`yearly`), name, max_devices, ai_monthly_quota, price | C3 |
| **subscriptions** | id, user_id, plan_code, status (`trialing`/`active`/`past_due`/`canceled`/`expired`), provider, provider_subscription_id, current_period_end | C3 |
| **ai_usage** | id, user_id, month, tokens_in, tokens_out | C5 |

---

## Fases

### C0 — Infraestructura ✅
- [x] `docker-compose.yml` con PostgreSQL 17 (+ base de datos de tests)
- [x] Proyecto `maelstream-cloud`: configuración, conexión, Alembic
- [x] `GET /health` (comprueba la base de datos)

### C1 — Cuentas y login ✅
- [x] Tablas `users` y `auth_sessions` (migración 0001)
- [x] `POST /auth/register`, `POST /auth/login`, `POST /auth/refresh`, `POST /auth/logout`, `GET /auth/me`
- [x] Rotación de refresh tokens + detección de reutilización
- [x] `GET /auth/public-key` (para que la app verifique tokens sin conexión)
- [x] Tests contra PostgreSQL real

### C2 — Dispositivos y permiso de uso
- [ ] Tabla `devices` (migración 0002)
- [ ] `POST /devices/activate`: registra el PC; rechaza si se supera `max_devices`
- [ ] `GET /devices`, `DELETE /devices/{id}` (liberar un PC desde otro)
- [ ] `POST /entitlement`: **permiso firmado** (JWT) con plan, dispositivo y caducidad (7 días) → la app funciona sin conexión hasta esa fecha

### C3 — Planes y suscripciones
- [ ] Tablas `plans` y `subscriptions`
- [ ] Prueba gratuita automática al registrarse
- [ ] Webhooks del proveedor de cobro (firma verificada): pagó, renovó, canceló, falló el pago
- [ ] El permiso de C2 solo se emite con suscripción activa

### C4 — Integración con la app de escritorio
- [ ] Pantalla de login en `maelstream-ui`
- [ ] El engine guarda los tokens en keyring y el permiso en local
- [ ] Renovación automática del permiso; aviso al caducar

### C5 — IA incluida
- [ ] `POST /ai/score`: proxy a Claude con la clave del servidor y cuota por plan

### C6 — Producción
- [ ] Verificación de email y recuperación de contraseña
- [ ] Límite de intentos de login (rate limiting)
- [ ] `Dockerfile` de la API, despliegue, HTTPS, copias de seguridad de PostgreSQL

---

## Desarrollo local

```powershell
cd maelstream-cloud
docker compose up -d              # PostgreSQL en localhost:5433
py -3.14 -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
copy .env.example .env
python -m alembic upgrade head    # crea las tablas
uvicorn maelstream_cloud.main:app --reload --port 8800
# Documentación interactiva: http://localhost:8800/docs
pytest
```
