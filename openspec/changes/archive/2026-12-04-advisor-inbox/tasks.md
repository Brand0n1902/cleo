# Tasks

## 1. Núcleo de la conversación (API)

- [x] 1.1 Implementar `application/chat.py` (`bot_reply` como punto de conexión documentado, `read_identity_token`, `handoff_kind` con horario en la zona de la empresa, `callback_channel`, `customer_label`, textos de sistema, `mask_text` y `rehydrate_messages`); verificar con tests unitarios (token válido/vencido/alterado/otra empresa, horario dentro y fuera, domingo, canal, enmascarado y rehidratación con bóveda en memoria)
- [x] 1.2 Implementar `infrastructure/conversations.py` (crear hilo, candado por hilo, `append_message` con `seq` atómico, listar mensajes después de `seq`, derivación abierta, crear/tomar/terminar derivación, listas y contadores por pestaña, disponibilidad); verificar con tests de integración que filtran borrados y con tests de concurrencia reales (dos conexiones) de `seq` sin huecos y de toma atómica con un solo ganador

## 2. API pública del chat

- [x] 2.1 Agregar `CHAT_ALLOWED_ORIGINS` e `identity_secret(slug)` a `infrastructure/settings.py`, y `IDENTITY_SECRET__COBRANZAS_DEMO` a `.env.example`, `apps/api/.env` y al servicio `api` de `docker-compose.yml`; verificar que la API arranca y lee el secreto
- [x] 2.2 Implementar `api/routers/chat.py` (apariencia, crear hilo, enviar mensaje, leer con `after_seq`, pedir persona) con el CORS solo para `/api/chat` en `api/app.py`; verificar con tests de API los escenarios de `specs/chat-conversation` (404, token válido/inválido, token de otro cliente → 403, modo bot vs. asesor, 400 por vacío o largo, hilo cerrado, enmascarado en base y rehidratado al leer, LIVE vs. CALLBACK, derivación idempotente, CORS solo en `/api/chat`)

## 3. API de la bandeja

- [x] 3.1 Implementar `api/routers/inbox.py` (lista por pestaña con contadores y disponibilidad, detalle con `after_seq`, ficha del cliente con `CompanyUnavailable` controlado, tomar, responder, devolver, cerrar con resultado, disponibilidad) e incluirlo en `api/app.py`; verificar con tests de API los escenarios de `specs/advisor-inbox` (403 por rol, 404 de otra empresa, pestañas y contadores, «Visitante sin sesión», 409 al tomar uno ya tomado y al responder uno ajeno, respuesta del asesor visible en el chat con su nombre, devolver → el bot responde, cerrar con resultado inválido → 400, ficha con la empresa caída, nadie disponible → CALLBACK)

## 4. Pantalla de la bandeja (Angular)

- [x] 4.1 Crear `features/advisor-inbox/inbox.service.ts` con las interfaces y las llamadas (`withTenant`); verificar con un test de Vitest que arma las URLs y los parámetros
- [x] 4.2 Crear la página (`inbox.ts`) y sus paneles (`case-list.ts`, `conversation.ts`, `customer-panel.ts`): pestañas con contadores, consulta cada 5 s, «Tomar caso», caja de respuesta (Enter envía, Shift+Enter salto de línea), «Devolver a Cléo», «Cerrar» con selector de resultado, «Disponible / No disponible», burbujas de `diseno.md` §5.1, estados vacío/cargando/error, una vista a la vez en el celular y tres columnas en escritorio; agregar la entrada en `NAV_ITEMS`, la ruta `/bandeja` con `data: { roles }` y los íconos necesarios; verificar con tests de Vitest (contadores, tomar caso, Enter envía y Shift+Enter no, burbuja del asesor con su etiqueta, aviso de la ficha caída), `pnpm -s ng lint platform` y `pnpm -s ng build platform`

## 5. Documentación e integración

- [x] 5.1 Actualizar `docs/arquitectura/propuesta_arquitectura.md` §4 (la bandeja de la plataforma atiende los casos; la respuesta del bot es un punto de conexión) e `integraciones.md` §3 (secreto `IDENTITY_SECRET__<SLUG>` y CORS); verificar que el texto coincide con la API implementada
- [x] 5.2 Integración: `uv run ruff check`, `uv run mypy`, `pytest` con `TEST_DATABASE_URL`, `pnpm -s ng lint platform`, `pnpm -s ng test platform --watch=false`, `pnpm -s ng build platform` y `openspec validate advisor-inbox --strict` en verde (fallas de otros cambios, anotadas)
