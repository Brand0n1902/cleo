# Design

## Context

- `platform-data-model` ya creó `users`, `credentials`, `roles`, `user_roles`, `tenants`, `faq_entries` y `payment_methods`, y la semilla de "Cobranzas Demo".
- Hoy `api/app.py` carga `tenants/cobranzas-demo.yaml` al arrancar (`get_tenant()`), y `domain/tenant.py` tiene `faq_file` y `connector`. `infrastructure/company.py` arma el conector desde `tenant.connector`. Nada más usa esos dos campos.
- La plataforma Angular es un esqueleto (`app.html` con el logo) y el proxy de desarrollo ya redirige `/api` a la API. Nginx sirve la plataforma y la API desde el mismo origen, así que la cookie funciona sin CORS.
- Después de este cambio, cuatro agentes trabajarán en paralelo en el mismo árbol de trabajo (sin worktrees: casi todo el repo aún no está en git). Este diseño fija los contratos y qué archivos toca cada uno.

## Goals / Non-Goals

**Goals:**
- Autenticación y permisos que cada endpoint nuevo use con una línea.
- Una estructura de pantallas donde cada función se cuelga sin tocar la de las otras.
- `Tenant` desde la base, con la misma forma que ya usan `replies.py` y `guardrails.py`.

**Non-Goals:**
- Refresh tokens, recuperación de contraseña, bloqueo por intentos, 2FA.
- Cliente TypeScript generado desde OpenAPI (ver Decisiones).

## Decisions

### Sesión: JWT HS256 en una cookie `httpOnly`

- La cookie `cleo_session` lleva `{sub: user_id, exp: +12 h}`, firmado con `SESSION_SECRET` usando `pyjwt`.
- Atributos: `HttpOnly`, `SameSite=Lax`, `Path=/api`, y `Secure` según `SESSION_COOKIE_SECURE`. En desarrollo es `false`, porque la plataforma corre por http.
- No hay tabla de sesiones, así que la API sigue sin estado.
- *Alternativa:* una tabla `sessions`, que permitiría cerrar todas las sesiones de un usuario. Aquí lo cubre la revalidación: en cada petición se lee el usuario y su empresa, y si alguno está borrado, responde 401.
- `pyjwt` se usará también para el token de identidad del deudor (`chat-widget`).

### Contraseñas

`pwdlib` con Argon2 (`PasswordHash.recommended()`), como ya decía `stack_tecnologico.md`. El login compara contra un hash ficticio cuando el correo no existe, para que el tiempo de respuesta no revele qué correos existen.

### Contrato de la API de la plataforma

Prefijo `/api/platform`. Errores con `{"detail": "<mensaje en español para mostrar>"}`.

| Endpoint | Roles | Respuesta |
|---|---|---|
| `POST /api/platform/auth/login` `{email, password}` | — | `Me` + cookie |
| `POST /api/platform/auth/logout` | — | 204, borra la cookie |
| `GET /api/platform/auth/me` | cualquiera con sesión | `Me` |
| `GET /api/platform/tenants/options` | `OWNER` | `[{id, name, slug}]` para el selector |

`Me = {id, full_name, email, tenant: {id, name, slug} | null, roles: ["ADVISOR", …]}`

**Dependencias para los cambios siguientes** (`api/deps.py`):

```python
CurrentUser                      # dataclass: id, full_name, email, tenant_id | None, roles: frozenset[str]
current_user                     # Depends: 401 sin sesión válida
require_roles("ADMIN", "OWNER")  # Depends: devuelve CurrentUser o 403
tenant_scope                     # Depends: devuelve el tenant_id con el que opera la petición
DbSession                        # Annotated[AsyncSession, Depends(get_session)]
```

- `tenant_scope` lee el query param opcional `tenant_id`.
  - Usuario con empresa: devuelve la suya. Si pide otra, responde 403.
  - `OWNER`: exige el parámetro (si falta, 400 «Elige una empresa») y que la empresa exista y esté activa.
- **Regla para todos los endpoints de empresa:** reciben `tenant_id: Annotated[UUID, Depends(tenant_scope)]` y filtran por él y por `deleted_at IS NULL`.

### Roles por sección (fuente única: `core/navigation.ts`)

| Sección | Ruta | Roles | Cambio que la construye |
|---|---|---|---|
| Inicio | `/inicio` | todos | este |
| Dashboard | `/dashboard` | `OWNER`, `ADMIN`, `SUPERVISOR` | `tenant-dashboard` |
| Bandeja | `/bandeja` | `ADMIN`, `SUPERVISOR`, `ADVISOR` | `advisor-inbox` |
| Mi empresa | `/empresa` | `OWNER`, `ADMIN` | `tenant-settings` |
| Integraciones | `/integraciones` | `OWNER`, `ADMIN` | `tenant-integrations` |
| Usuarios | `/usuarios` | `OWNER`, `ADMIN` | `platform-admin` |
| Empresas | `/empresas` | `OWNER` | `platform-admin` |

Las rutas son en español porque las ve el asesor (`stack_tecnologico.md` §7.5).

### Estructura de la plataforma Angular

```
projects/platform/src/app/
├── core/
│   ├── auth.service.ts       signal `me`, login(), logout(), loadMe()
│   ├── auth.guard.ts         sin sesión → /login?volver=<ruta>; rol sin permiso → /inicio
│   ├── tenant-context.ts     signal `tenantId` (la propia o la elegida por el owner) y withTenant(params)
│   └── navigation.ts         NAV_ITEMS: {label, path, icon, roles}
├── shared/ui/icon.ts         <cleo-icon name="…">: íconos Lucide (se agregan rutas según se necesiten)
├── layouts/shell/            menú lateral (≥ md) / barra inferior (< md), usuario, selector de empresa
└── features/
    ├── auth/login/
    └── home/
```

- `app.routes.ts`: `/login` va fuera del shell; todo lo demás es hijo del shell, con `canActivate` y `data: {roles}`.
- **Cada cambio posterior** crea `features/<sección>/`, agrega **una** entrada en `NAV_ITEMS` y **un** bloque de rutas hijas con `loadComponent`/`loadChildren`. Nada más fuera de su carpeta.
- Estado con signals en servicios. HTTP con `HttpClient` e interfaces escritas a mano en cada feature.
- *Alternativa:* el cliente generado desde OpenAPI. Se pospone porque con cuatro agentes regenerando el mismo archivo en paralelo habría choques; se adopta al final del M2 o en el proyecto final (decisión registrada en `stack_tecnologico.md` §6).
- La UI usa solo los tokens de `tokens.css`. Mobile first: el celular es el diseño base y el escritorio se agrega con `md:`.

### `Tenant` desde la base

- `domain/tenant.py` pierde `faq_file` y `connector`, y gana `slug`, `description` y `chat_color`. `id` pasa a ser `UUID`. `display_name`, `support` y `payment_methods` conservan su nombre, para no tocar `replies.py` ni `guardrails.py`.
- `infrastructure/tenants.py` agrega:
  - `async get_tenant_by_slug(session, slug) -> Tenant | None`
  - `async get_tenant_by_id(session, tenant_id) -> Tenant | None`
  - `async get_faq(session, tenant_id) -> list[FaqEntry]`, donde `FaqEntry(question, answer)` es un modelo de dominio.

  Conserva `read_tenant_file` para la semilla. Se elimina `load_tenant`/`get_tenant` (YAML con secretos), igual que su carga en el `lifespan`.
- `infrastructure/company.py`: `async build_company_client(session, tenant) -> CompanyApiClient` es la firma definitiva (la sesión la usará `tenant-integrations`). Mientras tanto lee `COBRANZAS_DEMO_API_URL` y `COBRANZAS_DEMO_API_KEY` de `Settings`. `tenant-integrations` lo cambia por `tenant_apis` sin tocar a quien lo llama.

### Semilla de usuarios

- `seed.py` también crea, si no existen, estos usuarios:
  - `owner@cleo.example` (`OWNER`, sin empresa)
  - `admin@cobranzasdemo.example` (`ADMIN`)
  - `supervisor@cobranzasdemo.example` (`SUPERVISOR`)
  - `asesor@cobranzasdemo.example` (`ADVISOR`, disponible)
- Todos tienen DNI ficticio y la contraseña de `DEMO_USERS_PASSWORD` (por defecto `cleo-demo-2026`, solo para desarrollo).
- El contenedor de la API ejecuta la semilla después de migrar, así que `docker compose up` deja todo listo para entrar.

### Contratos de los cambios paralelos (resumen; cada uno los detalla en su propuesta)

- **`chat-widget` ↔ `advisor-inbox`.** API pública del chat, con CORS solo para `/api/chat`:
  - `GET /api/chat/{slug}/appearance` → `{company_name, assistant_name, chat_color}`
  - `POST /api/chat/{slug}/threads` `{identity_token?}` → `{thread_id}`
  - `POST /api/chat/threads/{id}/messages` `{text, identity_token?}` → `{messages: Message[]}`
  - `GET /api/chat/threads/{id}/messages?after_seq=N` → `{mode, messages: Message[]}`
  - `POST /api/chat/threads/{id}/handoff` `{reason?}` → `{kind, message}`
  - `Message = {seq, author, text, created_at}`

  `advisor-inbox` implementa la API y `chat-widget` la consume. La respuesta del bot es un **punto de conexión** (`application/chat.py: bot_reply`) que conectaremos con el usuario al agente.
- **`tenant-integrations`** es dueño de `infrastructure/company.py` y de `tenant_apis`.
- **`tenant-settings`** es dueño de los endpoints que escriben `tenants`, `faq_entries` y `payment_methods`.

## Risks / Trade-offs

- [Cuatro agentes editan `app.routes.ts`, `navigation.ts` y `api/app.py` a la vez] → cada uno agrega solo su bloque, vuelve a leer el archivo justo antes de editarlo, y el integrador revisa al final con lint, tests y build.
- [JWT sin lista de revocación: una cookie robada sirve hasta que vence] → 12 horas, `httpOnly` y revalidación del usuario en cada petición. El proyecto final puede agregar una tabla de sesiones si se pide «cerrar todas las sesiones».
- [Contraseña de prueba conocida] → solo se usa si `DEMO_USERS_PASSWORD` no está definida, y los usuarios son ficticios.

## Migration Plan

- Sin migración nueva: las tablas ya existen.
- La API deja de necesitar `TENANT_CONFIG_PATH` en tiempo de ejecución, salvo para la semilla.
- Rollback: volver al YAML en el `lifespan`.
