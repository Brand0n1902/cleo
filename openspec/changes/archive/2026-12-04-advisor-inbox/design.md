# Design

## Context

- `platform-data-model` ya creó `threads` (`mode`, `last_seq`), `messages` (`seq` único por hilo, `text` enmascarado), `handoffs` y `users.is_available`. No hace falta migración.
- `platform-foundation` fijó el contrato de `/api/chat` (lo consume `chat-widget`, en paralelo) y las dependencias de la plataforma (`DbSession`, `require_roles`, `TenantScope`).
- Ya existen `privacy.mask_async`/`rehydrate`, `PostgresVaultRepository`, `replies.live_handoff`/`callback`, `customer_data.get_debts`/`get_campaigns`/`get_cna_status` y `build_company_client(session, tenant)`.
- La IA (dispatcher, workflow, agente, guardrails en el flujo, resumen) se construye después con el usuario. Este cambio deja la tubería y un punto de conexión.

## Goals / Non-Goals

**Goals:**
- Que el widget converse de punta a punta y que un asesor atienda el mismo hilo desde la plataforma.
- Las garantías de concurrencia de `concurrencia_y_escalabilidad.md` §3 (puntos 1, 3, 4 y 5) desde el primer día.

**Non-Goals:**
- Tiempo real (SSE/WebSocket): consulta periódica cada ~5 s.
- Estimar el tiempo de espera («≤ 5 min»): hoy en vivo = alguien disponible y en horario.

## Decisions

### Capas: funciones puras en `application/chat.py`, consultas en `infrastructure/conversations.py`, orquestación en los routers

- `application/chat.py`: `bot_reply` (punto de conexión), `read_identity_token`, `handoff_kind` (horario en la zona de la empresa + disponibilidad), `callback_channel`, `customer_label`, textos fijos del sistema y `mask_text`/`rehydrate_messages` (privacidad + bóveda).
- `infrastructure/conversations.py`: `lock_thread`, `append_message`, `list_messages`, `open_handoff`, `take_handoff`, etc. Una sola implementación, así que sin `Protocol` (`stack_tecnologico.md` §7.3).
- Los routers (`api/routers/chat.py`, `api/routers/inbox.py`) combinan ambas, igual que `auth.py`.
- *Alternativa:* un servicio de conversación con repositorio abstracto; más código sin una segunda implementación.

### Candado por conversación: `pg_advisory_xact_lock(hashtextextended(thread_id, 0))`

- Se toma al inicio de toda operación que lee o cambia el modo (mensaje del cliente, derivar, devolver, cerrar) y se libera al terminar la transacción. El modo se lee después del candado.
- Bloqueante, no `pg_try_…` con 409 como dice el doc: hoy el bot responde al instante y así el widget no necesita reintentos. Cuando el agente tarde segundos, se evalúa pasar a `try` + 409.

### `seq` atómico

`UPDATE threads SET last_seq = last_seq + 1 WHERE id = :id RETURNING last_seq`, luego `INSERT` del mensaje en la misma transacción. El bloqueo de fila del `UPDATE` serializa a los escritores, y si la transacción falla el número no se consume.

### Toma atómica

`UPDATE handoffs SET status='TAKEN', advisor_id=:me, taken_at=now() WHERE id=:id AND tenant_id=:t AND status='WAITING' AND deleted_at IS NULL RETURNING thread_id`. 0 filas: si el caso existe → 409 «Otro asesor ya tomó este caso»; si no → 404. Responder, devolver y cerrar exigen `status='TAKEN' AND advisor_id=:me` (si no, 409 «Este caso no está a tu cargo.»).

### Derivación

- Dentro del candado: si ya hay una derivación `WAITING`/`TAKEN` en el hilo, se devuelve esa (idempotente).
- `LIVE` si existe un usuario activo de la empresa con `is_available` y ahora (en `tenant.timezone`) es día y hora de atención; si no, `CALLBACK`.
- Mensaje de sistema: `replies.live_handoff()` o `replies.callback(tenant, canal)`. Canal: WhatsApp si la empresa lo tiene, si no teléfono, si no correo.
- Motivo por defecto: «El cliente pidió hablar con una persona.». `summary` queda vacío: lo llenará la IA.
- El hilo pasa a `ADVISOR` también en `CALLBACK` (como dice `propuesta_arquitectura.md` §4): un asesor puede tomarlo y responder si el cliente sigue ahí.

### Estados del hilo

`BOT` → (derivar) `ADVISOR` → (devolver) `BOT` · (cerrar) `CLOSED`. `CLOSED` es final: un mensaje a ese hilo recibe 409 «Esta conversación terminó.» y el widget abre otro hilo (acordado con `chat-widget`). Así el caso cerrado queda intacto para el historial.

### Identidad

- JWT HS256 `{tenant, customer_ref, exp}` (`integraciones.md` §3), verificado con `pyjwt` exigiendo `exp`, `tenant == slug` y `customer_ref` no vacío. Cualquier falla → `None` (sin sesión), nunca error.
- Secreto por empresa en la variable `IDENTITY_SECRET__<SLUG en mayúsculas con _>` (demo: `IDENTITY_SECRET__COBRANZAS_DEMO`), leída del entorno o de `.env`. *Alternativa:* guardarlo cifrado en `tenants` (lo hará la configuración de la empresa en el proyecto final); hoy requeriría migración.
- El token viaja al crear el hilo y en cada mensaje. Un hilo sin cliente que recibe un token válido queda asociado; uno asociado que recibe el token de otro cliente → 403.
- `bot_reply` recibe solo el `customer_ref` del token de ese mensaje (sin token válido, `None`): el nivel CLIENTE existe solo mientras llega un token vigente. El `customer_ref` guardado en el hilo es para la ficha del asesor.

### Privacidad

- Texto del cliente y del asesor: `mask_async` con las etiquetas conocidas de la bóveda del hilo → se guardan las entradas nuevas → se guarda el texto enmascarado. Los textos fijos del bot y del sistema no se enmascaran.
- Toda lectura (widget o bandeja) rehidrata con la bóveda del hilo.
- La bóveda es una dependencia de FastAPI (`get_vault`), así los tests usan `InMemoryVaultRepository`.
- El `thread_id` (UUID aleatorio) funciona como secreto de la conversación para el widget, que no tiene cookie.

### CORS solo para `/api/chat`

Una subclase de `CORSMiddleware` que actúa solo si la ruta empieza con `/api/chat/`. Orígenes de `CHAT_ALLOWED_ORIGINS` (separados por coma; por defecto `http://localhost:8090`). Sin credenciales: el widget no usa cookies. *Alternativa:* montar una sub-app con su propio CORS; pierde los `dependency_overrides` y el OpenAPI común.

### API de la bandeja (`/api/platform/inbox`, roles `ADMIN`, `SUPERVISOR`, `ADVISOR`, `TenantScope`)

| Endpoint | Respuesta |
|---|---|
| `GET /handoffs?tab=waiting\|callbacks\|mine\|closed_today` | `{counts: {waiting, callbacks, mine, closed_today}, is_available, items: [HandoffItem]}` |
| `GET /handoffs/{id}?after_seq=N` | `{handoff: HandoffItem, summary, mode, messages: [Message]}` |
| `GET /handoffs/{id}/customer` | `{has_session, customer_label, available, notice, debts: [{…debt, campaigns}], cna}` |
| `POST /handoffs/{id}/take` | `HandoffItem` (409 si otro lo tomó) |
| `POST /handoffs/{id}/messages` `{text}` | `{messages: [Message]}` |
| `POST /handoffs/{id}/return` | `HandoffItem` |
| `POST /handoffs/{id}/close` `{outcome}` | `HandoffItem` |
| `PUT /availability` `{is_available}` | `{is_available}` |

`HandoffItem = {id, thread_id, kind, status, reason, customer_label, has_session, preview, created_at, taken_at, ended_at, outcome, advisor_id, advisor_name}`. `preview` es el último mensaje del cliente, rehidratado. Una sola llamada de la lista trae contadores y disponibilidad, para una consulta periódica barata.

### Ficha del cliente

`get_debts` y, por cada deuda, `get_campaigns` (solo vigentes, regla C7) y `get_cna_status`, con `build_company_client(session, tenant)`. `CompanyUnavailable` → `available: false` y aviso. Los montos van como texto (`Decimal` serializado) con su moneda; la pantalla no calcula nada.

### Plataforma (`features/advisor-inbox/`)

- `inbox.service.ts`: HTTP e interfaces escritas a mano (`withTenant`).
- `inbox.ts`: página con estado en signals, consulta cada 5 s (lista + conversación abierta con `after_seq`), y tres paneles: `case-list.ts`, `conversation.ts`, `customer-panel.ts`.
- Celular: una vista a la vez (bandeja → conversación → ficha) con botón «Volver». Escritorio (`md:`): tres columnas 320 px · flexible · 360 px separadas por `border` (`diseno.md` §5.3).
- Burbujas según `diseno.md` §5.1: cliente `primary` a la derecha, Cléo `surface`, asesor `accent-soft` con «Asesor · {nombre}», sistema centrado en `text-muted`.

## Risks / Trade-offs

- [El `thread_id` filtrado permite leer la conversación] → UUID v4 (122 bits) que solo conoce el navegador del cliente; el proyecto final puede exigir el token también para leer.
- [`POST messages` devuelve solo lo creado en esa petición; si el asesor escribió justo antes, el widget podría saltarse un `seq` si avanza `after_seq` con esa respuesta] → el widget debe avanzar `after_seq` solo con lo que trae el `GET` o deduplicar por `seq`. Se avisa al equipo de `chat-widget`.
- [Pedido de contacto de un visitante sin sesión: la empresa no sabe a quién contactar] → queda como decisión abierta; hoy el asesor puede responder en el mismo hilo si el cliente vuelve.
- [El candado bloqueante deja esperando un segundo mensaje mientras el agente responde] → aceptable con el bot fijo; revisar al conectar la IA.
- [La consulta periódica cada 5 s por asesor] → consultas indexadas (`handoffs (tenant_id, status)`, `messages (thread_id, seq)`); WebSocket en el proyecto final.

## Migration Plan

Sin migración. Desplegar la API con las nuevas variables (`CHAT_ALLOWED_ORIGINS`, `IDENTITY_SECRET__<SLUG>`). Rollback: quitar los dos routers de `app.py`.

## Open Questions

- ¿El canal del pedido de contacto lo elige la empresa (configuración) o el cliente? Hoy: WhatsApp → teléfono → correo.
- ¿Pedir un dato de contacto al visitante sin sesión que deja un pedido de contacto?
- ¿Supervisores y administradores pueden responder o cerrar casos tomados por otro asesor? Hoy solo quien lo tomó.
