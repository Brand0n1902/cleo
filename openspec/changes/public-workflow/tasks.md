# Tasks

> IA con el usuario: el asistente escribe el código y el usuario decide y aprende con el método *predecir → leer → explicar*. Antes de editar, revisar el turno en `.claude/coordinacion.md`. Comandos desde `apps/api`: `uv run pytest`, `uv run ruff check .`, `uv run mypy`; los tests de integración necesitan `TEST_DATABASE_URL` y la API de demostración recién iniciada.

## 1. Textos fijos (D3, D4)

- [x] 1.1 En `application/replies.py`, `greeting(tenant)` y `no_faq_match(tenant)` con los textos de D3 y D4. Verifica: en `tests/test_replies.py`, los dos nombran a la empresa (y el saludo al asistente) y entran en la lista de textos informales y sin montos.

## 2. El workflow (D1, D2, D3, D4, D6)

- [ ] 2.1 `agent/public_workflow.py`: `PublicIntent`, el prompt del clasificador con las preguntas numeradas y `reply(tenant, text, faq, model=None) -> str | Escalation` con las ramas de D4, la respuesta segura ante errores y el run `public_turn`. Verifica: en `tests/test_public_workflow.py`, con el modelo falso devolviendo cada intención, las cinco ramas dan el texto esperado; un `faq_number` inexistente da `no_faq_match`; un error del modelo da `safe_response`; el prompt incluye las preguntas y no las respuestas de la FAQ. Revisión conjunta del prompt del clasificador con el usuario.

## 3. Conectar al chat (D5)

- [x] 3.1 `api/routers/chat.py`: `AgentDeps.public_model`, `_bot_answer` sin sesión lee la FAQ y llama al workflow; `Escalation` del workflow usa la misma rama `_escalate`. Borrar `chat.bot_reply` y su test. Verifica: en `tests/integration/test_conversation_api.py`, sin sesión: una pregunta de la FAQ responde su respuesta guardada, «quiero hablar con alguien» deriva (BOT + SYSTEM, modo ADVISOR) y el test que esperaba el texto provisional pasa a esperar el workflow; con sesión sigue respondiendo el agente.

## 4. Prueba manual y cierre

- [x] 4.1 Con el stack levantado y OpenAI, sin sesión en la web de demostración: «hola», «¿cómo me registro?», «¿cómo puedo pagar?», «¿cuánto debo?», «¿quién ganó el partido?», «¿tienen oficinas en Cusco?» y «quiero hablar con alguien». Verifica: cada uno cae en su rama de la spec; la traza `public_turn` aparece en LangSmith con la etiqueta `publico`. Anotar los resultados aquí.
  **Resultado (2026-12-06, OpenAI):** las cinco ramas responden como en la spec: «hola» → saludo; «¿cómo me registro?», «¿cómo puedo pagar?», «¿cuál es el horario…?» y «Muéstrame cómo inicio sesión» → la respuesta de la FAQ tal cual; «¿cuánto debo?» → iniciar sesión; «¿quién ganó el partido?» → fuera de dominio; «¿tienen oficinas en Cusco?» → sin coincidencia; «quiero hablar con alguien» → derivación (`CALLBACK`, domingo). La traza `public_turn` aparece con la etiqueta `publico` y la intención como salida.
  - Primero «hola» caía en fuera de dominio: **Presidio lo enmascaraba como `[PERSONA_1]`**. Corregido en `privacy.py` (palabras de chat que no son nombres), con tests.
  - Primero «oficinas en Cusco» elegía una pregunta de la FAQ parecida y después caía en fuera de dominio: se ajustaron en el prompt las definiciones de FAQ (la pregunta debe preguntar lo mismo) y de fuera de dominio (nada sobre la empresa).
  - La FAQ guardada de la demo dice el horario sin el sábado (la semilla no toca una empresa existente): se edita en «Mi empresa».
- [ ] 4.2 Docs: `docs/arquitectura/propuesta_arquitectura.md` (workflow PÚBLICO tal como quedó: cinco intenciones, respuesta de la FAQ tal cual, sin `search_faq` para CLIENTE todavía) y `docs/plan_m2.md` §7 (IA 4 e IA 6). Verifica: los docs dicen lo mismo que el código.
- [x] 4.3 `uv run ruff check .`, `uv run mypy` y `uv run pytest` (con y sin `TEST_DATABASE_URL`). Verifica: los tres en verde.
  **Resultado:** ruff y mypy limpios; 254 tests sin base y 368 con Postgres.
