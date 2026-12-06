# Tasks

> IA con el usuario: el asistente escribe el código y el usuario decide y aprende con el método *predecir → leer → explicar*. Antes de editar, revisar el turno en `.claude/coordinacion.md`. Comandos desde `apps/api`: `uv run pytest`, `uv run ruff check .`, `uv run mypy`.

## 1. Resumen en dos partes (D2, D4)

- [x] 1.1 En `agent/prompts.py`, `SUMMARY_PROMPT` para la parte conversacional (D2). Verifica: pide lo elegido, el acuerdo y lo pendiente, y prohíbe montos; revisión conjunta del texto con el usuario.
- [x] 1.2 `agent/memory.py`: `latest_tool_results(messages)` (último JSON por tool y argumentos, sin errores), `summarize` (parte 1 del modelo + parte 2 del código) y `tool_data_in(messages)`. Verifica: en `tests/test_memory.py`, tres `get_debts` dejan solo el último; `get_campaigns` de dos deudas quedan las dos; un error que no es JSON no entra; el texto tiene las dos partes y `tool_data_in` devuelve el JSON de la parte 2.

## 2. Conectar al agente (D1, D3)

- [x] 2.1 En `agent/client_agent.py`, `SUMMARY_TRIGGER_TOKENS`, `SUMMARY_KEEP_MESSAGES` y `SummarizationMiddleware(summarizer=…, trim_tokens_to_summarize=None)` antes del de confirmación; `_output_context` suma `tool_data_in`. Verifica: en `tests/test_client_agent.py`, con un umbral bajo (monkeypatch) y el modelo falso: tras varios turnos la memoria empieza por el resumen y conserva los últimos mensajes; «¿cuánto era mi deuda?» después del resumen se responde con el monto de la parte 2 sin llamar a `get_debts` y el guardrail lo acepta; los tests anteriores del agente siguen en verde.

## 3. Prueba manual y cierre

- [x] 3.1 Con el stack levantado y OpenAI, una negociación larga con sesión y el umbral temporalmente bajo para forzar el resumen. Verifica: la traza de LangSmith muestra el resumen; la parte 1 no tiene montos ni datos en claro; la parte 2 tiene el último JSON de cada consulta; después del resumen el agente responde un monto ya consultado sin volver a llamar a la tool y continúa la negociación sin preguntar lo elegido. Anotar los resultados aquí y restaurar el umbral.
  **Resultado (2026-12-06, OpenAI):** se corrió el agente real desde un script local con el umbral bajo (1200 tokens, 4 mensajes) solo en ese proceso; el código del repo no cambió. Una negociación de 8 mensajes con dos deudas, dos campañas y dos cotizaciones:
  - el resumen se disparó y la parte 2 guardó un resultado por consulta (las tres llamadas a `quote_agreement` con distintos argumentos quedaron separadas; las repetidas, solo la última);
  - «¿cuánto era lo que debo en D-1?» se respondió con S/ 4,850.75 **sin llamar a `get_debts`** (visto en LangSmith) y el guardrail lo aceptó;
  - la negociación siguió sin volver a preguntar deuda, campaña ni cuotas, y llegó al resumen para confirmar.
  - Primero, la parte 1 inventaba marcadores como `[DEUDA_ID]` en vez de «D-1» (mezclaba «copia los corchetes» con «sin valores de cuotas»). Se aclaró el prompt: los ids, las cuotas y las fechas sí se escriben; solo se prohíben montos y porcentajes, y nunca se inventan corchetes.
- [x] 3.2 Docs: `docs/arquitectura/propuesta_arquitectura.md` (memoria: checkpointer + resumen en dos partes) y `docs/plan_m2.md` §7 (IA 2 y «OpenSpec de la IA archivado»). Verifica: los docs dicen lo mismo que el código.
- [x] 3.3 `uv run ruff check .`, `uv run mypy` y `uv run pytest` (con y sin `TEST_DATABASE_URL`). Verifica: los tres en verde.
  **Resultado:** ruff y mypy limpios; 258 tests sin base y 372 con Postgres.
