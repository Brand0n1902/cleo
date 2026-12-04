# Proposal

## Why

Historia: «Como cliente, mis asesores deben poder contestar a los clientes desde la plataforma, sabiendo cuál es su consulta, con un contexto de la conversación y los datos del cliente». Hoy no existe la conversación en la API: no hay hilos, ni mensajes, ni derivaciones, así que ni el widget (`chat-widget`, en paralelo) puede hablar con Cléo ni un asesor puede atender un caso derivado.

## What Changes

- **Núcleo de la conversación** (sin IA): abrir un hilo, agregar mensajes con `seq` atómico, candado por conversación (el modo se lee dentro del candado), derivar (en vivo o pedido de contacto, según asesores disponibles y horario de la empresa), tomar un caso de forma atómica, responder como asesor, devolver a Cléo y cerrar con un resultado.
- **API pública del chat** (`/api/chat`, contrato fijado en `platform-foundation`): apariencia, crear hilo, enviar mensaje, leer mensajes nuevos y pedir una persona. CORS solo para `/api/chat`. Token de identidad opcional (JWT HS256 firmado por la empresa) que da el `customer_ref`; un token inválido o vencido equivale a no tener sesión.
- **Privacidad:** todo texto escrito por el cliente o el asesor se guarda enmascarado (bóveda por hilo) y se devuelve rehidratado a quien tiene derecho a verlo.
- **Punto de conexión de la IA:** la respuesta del bot es por ahora un texto fijo que presenta al asistente, dice que todavía está aprendiendo y ofrece «Hablar con una persona». El agente y el workflow, construidos con el usuario, lo reemplazan.
- **Bandeja del asesor** (API `/api/platform/inbox` y pantalla `/bandeja`): pestañas con contador (en espera, pedidos de contacto, míos en atención, cerrados hoy), conversación con historial, motivo y consulta, ficha del cliente (deudas, campañas vigentes por deuda y constancia de no adeudo, leídas en el momento desde la API de la empresa), tomar, responder, devolver a Cléo, cerrar con resultado y «Disponible / No disponible». Consulta periódica cada ~5 s.

**Fuera de alcance:** el agente, el workflow, los guardrails en el flujo y el resumen de la conversación (IA, con el usuario); el widget y la web de demostración (`chat-widget`); SSE y WebSocket (se usa consulta periódica); notificaciones push o sonido; notas internas y respuestas predefinidas; registrar un acuerdo desde la plataforma (duda H5); reasignar casos entre asesores; métricas (`tenant-dashboard`).

## Capabilities

### New Capabilities
- `chat-conversation`: la conversación del deudor con Cléo por la API pública: hilos, mensajes ordenados, identidad por token de la empresa, privacidad del texto, punto de conexión del bot y pedido de una persona.
- `advisor-inbox`: la atención de casos derivados por los asesores de la empresa: bandeja, toma atómica, respuesta en el mismo hilo, ficha del cliente, devolución, cierre y disponibilidad.

### Modified Capabilities
<!-- Ninguna: no hay specs archivadas en openspec/specs/. -->

## Impact

- API: `application/chat.py`, `infrastructure/conversations.py`, `api/routers/chat.py`, `api/routers/inbox.py`; mínimo en `api/app.py` (routers y CORS de `/api/chat`) y `infrastructure/settings.py` (`CHAT_ALLOWED_ORIGINS`, secreto de identidad por empresa). Sin migraciones: usa `threads`, `messages`, `handoffs` y `users.is_available` de `platform-data-model`.
- Web: `features/advisor-inbox/`; una entrada en `core/navigation.ts`, una ruta en `app.routes.ts` y algunos íconos en `shared/ui/icon.ts`.
- Entorno: `CHAT_ALLOWED_ORIGINS` e `IDENTITY_SECRET__COBRANZAS_DEMO` en `.env.example`, `apps/api/.env` y `docker-compose.yml`.
- Documentación: `docs/arquitectura/propuesta_arquitectura.md` §4 (la plataforma reemplaza a la consola por terminal) e `integraciones.md` §3 (cómo se configura el secreto del token).
