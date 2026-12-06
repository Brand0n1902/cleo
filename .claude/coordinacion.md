# Coordinación entre agentes

> Más de un agente trabaja en este repo. Para no pisarse, **solo uno edita a la vez**.
> Léelo **antes de tocar cualquier archivo** y actualízalo al empezar y al terminar.

## 1. Turno actual

| Campo | Valor |
|---|---|
| Agente activo | **nadie** |
| Desde | — |
| Cambio de OpenSpec | — |
| Archivos o carpetas que va a tocar | — |

## 2. Reglas

1. **Al empezar:** si «Agente activo» no dice **nadie**, no edites nada: avisa al usuario y espera. Si dice **nadie**, escribe tu nombre (por ejemplo, «Claude, sesión de la IA» o «Codex, plataforma»), la fecha y hora, el cambio de OpenSpec y los archivos que vas a tocar.
2. **Al terminar o pausar:** actualiza §3 (qué quedó hecho y qué falta) y vuelve a poner **nadie** en el turno.
3. **Docker:** no reinicies ni recrees contenedores (`docker compose up --build`, `restart`, `down`) sin anotarlo en §4. Cortan las pruebas que esté haciendo el otro agente o el usuario.
4. **OpenSpec:** antes de marcar tareas o archivar un cambio, revisa `openspec list` y anota aquí qué marcaste. No marques una tarea cuya verificación es «revisión conjunta» sin la confirmación del usuario.
5. **Commits:** ningún agente hace commits; los hace el usuario (`.claude/CLAUDE.md` §1).
6. La IA (agente, tools, prompts, memoria, dispatcher) se construye **con el usuario** (`.claude/CLAUDE.md` §2): predecir → leer → explicar.

## 3. Estado del proyecto (actualizado 2026-12-06, 10:50)

### Cambios de OpenSpec

| Cambio | Estado |
|---|---|
| `escalate-to-human` (IA 5) | Archivado el 2026-12-06 (`archive/2026-12-06-escalate-to-human`). El usuario aprobó el prompt (3.1) y el router (4.1). Spec `client-agent` sincronizada (requisito «El agente deriva a una persona»). |
| `guardrails-in-flow` (IA 3) | Archivado el 2026-12-06 (`archive/2026-12-06-guardrails-in-flow`). El usuario aprobó el reintento y el prompt. Specs sincronizadas: `input-guardrail`, `output-guardrail` y `client-agent`. |
| `per-day-business-hours` | Archivado el 2026-12-06. El usuario activó el sábado en «Mi empresa» (09:00–12:30). Specs `tenant-settings` y `chat-conversation` sincronizadas. |
| `conversation-summary` (IA 2) | Archivado el 2026-12-06. El usuario aprobó las instrucciones del resumen. Spec `client-agent` sincronizada. |
| `public-workflow` (IA 4 + IA 6) | Archivado el 2026-12-06. El usuario aprobó el prompt del clasificador. Nueva spec `public-workflow`; `chat-conversation` sin el requisito provisional. |
| `client-agent` (IA 1) | Archivado el 2026-12-06 (`archive/2026-12-06-client-agent`). La 7.1 la confirmó el usuario. Specs sincronizadas: nueva `client-agent` y `chat-conversation` actualizada. |
| `brand-assets-in-web`, `login-glass-style`, `home-glass-cards`, `chat-bubbles-instant-send` | Archivados el 2026-12-06 en `openspec/changes/archive/`. La spec principal de `chat-widget` ya está sincronizada. |

### Lo que falta del M2 (entrega lunes 2026-12-07; avance en `docs/plan_m2.md` §7)

1. ~~**IA 2. Memoria:**~~ ✅ resumen de la conversación (middleware). El checkpointer en Postgres ya está hecho en IA 1.
2. ~~**IA 3. Guardrails y privacidad en el flujo.**~~ ✅ Casos anotados en `openspec/changes/client-agent/tasks.md` (pieza 8):
   - (a) si piden datos de un tercero, el agente muestra los propios sin decir que solo puede ver los suyos;
   - (b) ~~los tests enviaban trazas a LangSmith~~: resuelto con `apps/api/tests/conftest.py`;
   - (c) al reiniciar la API, uvicorn tarda 10 s en apagarse y Docker lo mata: revisar el cierre del `lifespan` (`api/app.py`).
3. **IA 4.** Dispatcher + workflow PÚBLICO.
4. ~~**IA 5.** `escalate_to_human`~~ ✅. Limitación anotada en `dudas_pendientes.md` H1: la derivación en vivo no pasa a pedido de contacto si nadie la toma en 5 minutos.
5. **IA 6.** `bot_reply` conectado y prueba de punta a punta.
6. ~~Archivar el OpenSpec de la IA y rehacer el diagrama.~~ ✅ (diagrama en `.excalidraw`, `.svg` y README).

### Pendientes menores

- Prompt del agente: a veces agrega «que está vencida y se puede negociar en línea» (suena técnico).
- `docs/dudas_pendientes.md` S3: descuentos por tipo de cliente en la demo (no entra en el M2).
- Nada está commiteado desde `2e7bccd`: hay mucho trabajo sin commit. Lo decide el usuario.

## 4. Registro

| Fecha y hora | Agente | Qué hizo |
|---|---|---|
| 2026-12-06 10:30 | (otro agente) | Recreó el contenedor `api`. |
| 2026-12-06 10:40–10:42 | (otro agente) | `tests/conftest.py` (sin trazas en los tests); marcó 7.1 y 9.2 de `client-agent`; IA 1 ✅ en `plan_m2.md`. |
| 2026-12-06 10:30–10:45 | Claude (sesión de aprendizaje de la IA) | Es el «otro agente» de las dos filas anteriores. También: segunda prueba de punta a punta con OpenAI (reinicio de la API con la pausa pendiente, «no», injection, fuera de dominio), ajustes del prompt y del docstring de `get_debts`, y reinicios de `demo-api` para los tests de integración (330 en verde). |
| 2026-12-06 10:50 | Claude (sesión de la IA y del widget) | Archivó los cuatro cambios terminados; pieza 8 de `client-agent` (LangSmith y bordes); creó este archivo. Deja el turno libre. |
| 2026-12-06 11:01 | Claude (sesión de aprendizaje de la IA) | Toma el turno. Desmarca la 7.1 de `client-agent` hasta que el usuario confirme la revisión conjunta. |
| 2026-12-06 11:10 | Claude (sesión de aprendizaje de la IA) | El usuario confirmó la 7.1; sincronizó las specs y archivó `client-agent`. Sigue con el turno para IA 5. |
| 2026-12-06 11:20 | Claude (sesión de aprendizaje de la IA) | Propuesta de OpenSpec `escalate-to-human` (IA 5): proposal, spec delta de `client-agent`, design y tasks. Sin código todavía; espera «aplícalo». Sigue con el turno. |
| 2026-12-06 11:30 | Claude (sesión de aprendizaje de la IA) | `escalate-to-human`: el usuario eligió una frase fija de Cléo antes del aviso de derivación (D6). Actualizados proposal, spec, design y tasks. Sigue con el turno. |
| 2026-12-06 11:40 | Claude (sesión de aprendizaje de la IA) | Aplica `escalate-to-human`. Reinicia `demo-api` para los tests de integración (guarda acuerdos en memoria). |
| 2026-12-06 11:55 | Claude (sesión de aprendizaje de la IA) | Reinicia `demo-api` otra vez: los tests de la ficha del cliente fallan si una corrida previa registró un acuerdo. |
| 2026-12-06 12:00 | Claude (sesión de aprendizaje de la IA) | Reconstruye el contenedor `api` (`up -d --build api`) para la prueba manual de `escalate-to-human`. |
| 2026-12-06 12:15 | Claude (sesión de aprendizaje de la IA) | `escalate-to-human`: 7/10 tareas. Reinició `demo-api` para la corrida final (333 tests en verde). Faltan la revisión conjunta de 3.1 (prompt) y 4.1 (router) y, tras ella, marcar IA 5 en `plan_m2.md` (5.2). Sigue con el turno. |
| 2026-12-06 12:40 | Claude (sesión de aprendizaje de la IA) | El usuario aprobó 3.1 y 4.1; marcó 5.2 (IA 5 ✅ en `plan_m2.md`), sincronizó la spec `client-agent` y archivó `escalate-to-human`. Anotó la limitación de los 5 minutos en `dudas_pendientes.md` H1. Creó la propuesta `per-day-business-hours` (solo planificación). Deja el turno libre. |
| 2026-12-06 13:00 | Claude (sesión de aprendizaje de la IA) | Toma el turno para la propuesta de IA 3 (guardrails en el flujo). |
| 2026-12-06 13:20 | Claude (sesión de aprendizaje de la IA) | Propuesta `guardrails-in-flow` (IA 3): proposal, specs de `input-guardrail`, `output-guardrail` y `client-agent`, design y tasks. Sin código. Deja el turno libre. |
| 2026-12-06 13:30 | Claude (sesión de aprendizaje de la IA) | Toma el turno: aplica `guardrails-in-flow` y después `per-day-business-hours`. |
| 2026-12-06 14:00 | Claude (sesión de aprendizaje de la IA) | Reconstruye el contenedor `api` (`up -d --build --wait api`) para probar `guardrails-in-flow` (apagado y prueba manual). |
| 2026-12-06 14:15 | Claude (sesión de aprendizaje de la IA) | Reconstruye `api` dos veces más para probar el prompt ajustado. |
| 2026-12-06 14:30 | Claude (sesión de aprendizaje de la IA) | Reconstruye `api` para la prueba manual final de `guardrails-in-flow`. |
| 2026-12-06 14:45 | Claude (sesión de aprendizaje de la IA) | Reconstruye `api` tras corregir el falso positivo «sin embargo» del guardrail de salida. |
| 2026-12-06 15:00 | Claude (sesión de aprendizaje de la IA) | Reinicia `demo-api` (la prueba manual registró el acuerdo AC-00002) para la corrida final de tests. |
| 2026-12-06 15:05 | Claude (sesión de aprendizaje de la IA) | `guardrails-in-flow`: 7/10 (faltan la revisión conjunta de 3.1 y 5.1 y marcar IA 3). Empieza a aplicar `per-day-business-hours`. |
| 2026-12-06 15:30 | Claude (sesión de aprendizaje de la IA) | `per-day-business-hours`: aplica la migración `0004` a la base local (prueba `downgrade 0003` y `upgrade` otra vez) y reconstruye `api`. |
| 2026-12-06 15:40 | Claude (sesión de aprendizaje de la IA) | Reinicia `demo-api` (acuerdo en memoria de la corrida anterior de tests). |
| 2026-12-06 15:50 | Claude (sesión de aprendizaje de la IA) | Reinicia `demo-api` otra vez para la corrida completa (350 tests en verde). |
| 2026-12-06 16:10 | Claude (sesión de aprendizaje de la IA) | Reconstruye `web` (`up -d --build --wait web`) con el formulario de horario por día. |
| 2026-12-06 16:20 | Claude (sesión de aprendizaje de la IA) | Reinicia `demo-api` para la corrida final de `per-day-business-hours`. |
| 2026-12-06 16:30 | Claude (sesión de aprendizaje de la IA) | Reinicia `demo-api` dos veces más para corridas completas de tests. |
| 2026-12-06 16:35 | Claude (sesión de aprendizaje de la IA) | `guardrails-in-flow` 7/10 y `per-day-business-hours` 9/10, ambos esperando revisión del usuario. 352 tests de integración en verde. Deja el turno libre. |
| 2026-12-06 16:55 | Claude (sesión de aprendizaje de la IA) | El usuario aprobó 3.1 y 5.1 de `guardrails-in-flow`; IA 3 ✅ en `plan_m2.md`, specs sincronizadas y cambio archivado. Deja el turno libre. |
| 2026-12-06 17:20 | Claude (sesión de aprendizaje de la IA) | Archivó `per-day-business-hours` (6.1 confirmada por el usuario). Propuesta `public-workflow` (IA 4 + IA 6), sin código. Deja el turno libre. |
| 2026-12-06 17:40 | Claude (sesión de aprendizaje de la IA) | Toma el turno: aplica `public-workflow`. |
| 2026-12-06 18:00 | Claude (sesión de aprendizaje de la IA) | Reconstruye `api` para la prueba manual de `public-workflow`. |
| 2026-12-06 18:15 | Claude (sesión de aprendizaje de la IA) | Reconstruye `api` tras corregir el falso positivo de Presidio («hola») y el prompt del clasificador. |
| 2026-12-06 18:25 | Claude (sesión de aprendizaje de la IA) | Reconstruye `api` tras ajustar la definición de fuera de dominio del clasificador. |
| 2026-12-06 18:35 | Claude (sesión de aprendizaje de la IA) | Reinicia `demo-api` para la corrida final de `public-workflow`. |
| 2026-12-06 18:40 | Claude (sesión de aprendizaje de la IA) | `public-workflow` 4/6, esperando la revisión del prompt del clasificador. 368 tests en verde. Deja el turno libre. |
| 2026-12-06 19:00 | Claude (sesión de aprendizaje de la IA) | El usuario aprobó el prompt del clasificador; IA 4 e IA 6 ✅ en `plan_m2.md`, specs sincronizadas y `public-workflow` archivado. Deja el turno libre. |
| 2026-12-06 19:20 | Claude (sesión de aprendizaje de la IA) | Propuesta `conversation-summary` (IA 2), sin código. Deja el turno libre. |
| 2026-12-06 19:40 | Claude (sesión de aprendizaje de la IA) | Ajusta la propuesta `conversation-summary` con la decisión del usuario (conservar los datos de las tools). Sin código. Deja el turno libre. |
| 2026-12-06 19:45 | Claude (sesión de aprendizaje de la IA) | Toma el turno: aplica `conversation-summary`. |
| 2026-12-06 20:05 | Claude (sesión de aprendizaje de la IA) | Reinicia `demo-api` y reconstruye `api` para la verificación final de `conversation-summary`. |
| 2026-12-06 20:10 | Claude (sesión de aprendizaje de la IA) | `conversation-summary` 4/6, esperando la revisión del prompt del resumen. 372 tests en verde. Deja el turno libre. |
| 2026-12-06 20:20 | Claude (sesión de aprendizaje de la IA) | El usuario aprobó el prompt del resumen; IA 2 y «OpenSpec de la IA archivado» ✅ en `plan_m2.md`, spec sincronizada y `conversation-summary` archivado. Toda la IA del M2 terminada. |
| 2026-12-06 20:40 | Claude (sesión de aprendizaje de la IA) | Toma el turno: rehace el diagrama de arquitectura y lo agrega al README. |
| 2026-12-06 20:55 | Claude (sesión de aprendizaje de la IA) | Rehízo el diagrama (`cleo_arquitectura.excalidraw`, `.svg` y `_preview.png`), lo agregó al README (sección «Arquitectura» y estado del M2) y marcó Diagrama ✅ en `plan_m2.md`. Todo el plan del M2 en ✅. Deja el turno libre. |
