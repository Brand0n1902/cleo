# Tasks

> El asistente escribe el código y el usuario toma las decisiones de diseño (método *predecir → leer → explicar*). Antes de editar, revisar el turno en `.claude/coordinacion.md`. Comandos desde `apps/api`: `uv run pytest`, `uv run ruff check .`, `uv run mypy`. Los tests de integración necesitan `TEST_DATABASE_URL` y la API de demostración recién iniciada.

## 1. Una sola función de derivación (D1, D4)

- [x] 1.1 En `api/routers/chat.py`, sacar el cuerpo de `request_person` a `_handoff(session, vault, tenant, thread_id, reason)`: devuelve la derivación abierta si existe; si no, elige `LIVE`/`CALLBACK`, enmascara el motivo (o usa el motivo por defecto), crea la derivación, pasa el hilo a `ADVISOR` y agrega el mensaje `SYSTEM`. Sin bloquear el hilo ni hacer commit. `request_person` bloquea, llama a `_handoff` y hace commit. Verifica: los tests de integración del botón (`test_live_handoff_moves_the_thread_to_an_advisor` y los de la bandeja) siguen en verde sin cambios.

## 2. La tool y la respuesta del agente (D2, D3, D6)

- [x] 2.0 En `application/replies.py`, `escalation_intro(tenant)` con la frase de D6. Verifica: test en `tests/test_replies.py` de que el texto es «Entiendo. Para ayudarte mejor, te paso con una persona del equipo de Cobranzas Demo.».
- [x] 2.1 En `agent/tools.py`, `escalate_to_human(reason)` con `@tool(return_direct=True)`, que devuelve el motivo; docstring en inglés con los casos en que se usa y el motivo breve en español. `client_tools(available)` la incluye siempre. Verifica: en `tests/test_client_agent.py`, `client_tools(frozenset())` devuelve solo `escalate_to_human` y con las cinco APIs devuelve seis tools.
- [x] 2.2 En `agent/client_agent.py`, la dataclass `Escalation(reason)` y `reply(...) -> str | Escalation`: si el último mensaje del resultado es el `ToolMessage` de `escalate_to_human`, devuelve `Escalation` con su contenido. Verifica: un test donde el modelo falso llama a `escalate_to_human("El cliente disputa la deuda")` y `reply` devuelve `Escalation` con ese motivo, sin otra llamada al modelo; los tests anteriores del agente siguen en verde.

## 3. Prompt (D5)

- [x] 3.1 En `agent/prompts.py`, reemplazar «dile que toque el botón» por usar la herramienta de derivación en los casos de la spec (persona, disputa, reclamo, insulto, más descuento, deuda judicial, salud o fallecimiento), con un motivo breve en español y sin datos personales. Verifica: revisión conjunta del texto con el usuario; `uv run pytest tests/test_client_agent.py` en verde.

## 4. Conectar al chat

- [x] 4.1 En `api/routers/chat.py: send_message`, si `_bot_answer` devuelve `Escalation`, guardar el mensaje `BOT` con `replies.escalation_intro(tenant)`, llamar a `_handoff` con su motivo y responder con los dos mensajes (`BOT` y luego `SYSTEM`). Verifica: revisión conjunta.
- [x] 4.2 Test de integración en `tests/integration/test_conversation_api.py`: con sesión y el modelo falso llamando a `escalate_to_human`, la respuesta trae el mensaje `BOT` con la frase fija y después el `SYSTEM` de la derivación, el hilo queda en `ADVISOR` y el caso aparece en la bandeja con el motivo; si ya había una derivación abierta, no se crea otra. Verifica: `TEST_DATABASE_URL=... uv run pytest tests/integration` en verde.

## 5. Prueba manual y cierre

- [x] 5.1 Con el stack levantado (anotar en `.claude/coordinacion.md` si se reinician contenedores) y un cliente con sesión, escribir «quiero hablar con un asesor» y «esa deuda no es mía»; después, «¿cuánto debo?» en otro hilo. Verifica: los dos primeros terminan en la bandeja de la plataforma con su motivo y el tercero no deriva; la traza de LangSmith muestra la tool `escalate_to_human`.
  **Resultado (2026-12-06, domingo):** «quiero hablar con un asesor» y «esa deuda de Caja Sol no es mía» derivaron con la frase fija y el aviso `CALLBACK` (fuera de horario), con los motivos «El cliente quiere hablar con un asesor.» y «El cliente disputa la deuda.» en la bandeja; «¿cuánto debo?» no derivó. Trazas: [asesor](https://smith.langchain.com/o/2833dd09-851e-412c-92be-edb46ff8751f/projects/p/e735d468-609e-47ca-92fa-305ab3f72bea/r/01a24c53-a866-71aa-beeb-b63733d5976b) y [disputa](https://smith.langchain.com/o/2833dd09-851e-412c-92be-edb46ff8751f/projects/p/e735d468-609e-47ca-92fa-305ab3f72bea/r/01a24c53-db33-7033-9bd0-3893683261c0).
- [x] 5.2 Docs: en `docs/arquitectura/propuesta_arquitectura.md`, cómo deriva el agente (la tool devuelve el motivo y el código hace la derivación); en `docs/plan_m2.md` §7, marcar «IA 5. `escalate_to_human`». Verifica: los docs dicen lo mismo que el código.
- [x] 5.3 `uv run ruff check .`, `uv run mypy` y `uv run pytest` (con y sin `TEST_DATABASE_URL`). Verifica: los tres en verde.
