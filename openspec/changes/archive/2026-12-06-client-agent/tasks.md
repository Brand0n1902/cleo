# Tasks

> El asistente escribe el código (grupos 1 y 2 los escribió el usuario). Por cada grupo: el asistente hace una pregunta de predicción antes, muestra solo las líneas clave al terminar y cierra con 2–3 preguntas de comprobación. Las decisiones de diseño las toma el usuario. Cada grupo corresponde a una pieza de `design.md` §4.
> Comandos desde `apps/api`: `uv run pytest`, `uv run ruff check .`, `uv run mypy`.

## 1. Claves al entorno y prueba de vida (pieza 1)

- [x] 1.1 En tu `.env` local (no se sube): poner `OPENAI_API_KEY`, `LANGSMITH_API_KEY`, `LANGSMITH_TRACING=true` y `LANGSMITH_PROJECT=cleo`. Verifica: `grep -c "OPENAI_API_KEY=." ../../.env` da 1.
- [x] 1.2 En `api/app.py`, cargar el `.env` en `os.environ` al crear la app con `load_dotenv(ENV_FILE)`, sin sobreescribir. Verifica: `uv run python -c "import os, cleo.api.app; print(bool(os.environ.get('OPENAI_API_KEY')))"` imprime `True`.
- [x] 1.3 Prueba de vida con un script en el scratchpad: `init_chat_model("openai:gpt-4o-mini", temperature=0).invoke("hola")`. Verifica: imprime una respuesta y la traza aparece en el proyecto `cleo` de LangSmith.

## 2. Reglas sin LLM: el «sí» y el resumen (pieza 2)

- [x] 2.1 Escribir primero los tests de `is_confirmation` en `tests/test_chat.py`: «sí», «Si», «SÍ!», «confirmo», «de acuerdo» → `True`; «no», «sí, pero en 6 cuotas», «mejor otro día», «» → `False`. Verifica: fallan porque la función no existe.
- [x] 2.2 Implementar `is_confirmation(text)` en `application/chat.py` (normalizar y aplicar el vocabulario cerrado de palabras de `design.md` pieza 2). Verifica: `uv run pytest tests/test_chat.py` en verde.
- [x] 2.3 Escribir el test de `agreement_summary` en `tests/test_replies.py`, con una cotización y una campaña de las fábricas: el texto contiene el monto, el % de descuento, las cuotas, la cuota mensual y la última, la fecha, los medios de pago de la empresa y la pregunta final. Verifica: falla.
- [x] 2.4 Implementar `agreement_summary(tenant, quote, campaign, first_payment_date)` en `application/replies.py`, con los montos tal como vienen y su moneda; para un pago único, sin hablar de cuotas. Verifica: `uv run pytest tests/test_replies.py` en verde.

## 3. Contexto y tools (pieza 3)

- [x] 3.1 Crear el paquete `agent/` (`__init__.py`) y en `agent/tools.py` la dataclass `ClientContext` (`customer_ref` y los cuatro puertos). Verifica: `uv run python -c "from cleo.agent.tools import ClientContext"` sin error.
- [x] 3.2 Escribir `get_debts` con `@tool` y `runtime: ToolRuntime[ClientContext]`, llamando a `application.customer_data.get_debts` y devolviendo JSON. Docstring en inglés pensado para el modelo. Verifica: `get_debts.args` no incluye `runtime` ni `customer_ref`.
- [x] 3.3 Escribir `get_campaigns(debt_id)` y `get_cna_status()`, con `DebtNotFound` devuelto como texto. Verifica: los `args` solo muestran `debt_id` (y nada en `get_cna_status`).
- [x] 3.4 Escribir `quote_agreement(debt_id, campaign_id, installments)` y `register_agreement(debt_id, campaign_id, installments, first_payment_date)`, con `DebtNotFound` y `AgreementRejected` devueltos como texto y `CompanyUnavailable` sin atrapar. Verifica: revisión conjunta del manejo de errores.
- [x] 3.5 Escribir `client_tools(available)`, que filtra por nombre. Verifica: un test en `tests/test_client_agent.py` donde `client_tools(frozenset({"get_debts"}))` devuelve solo `get_debts` y con las cinco devuelve cinco.
- [x] 3.6 Corregir en `docs/arquitectura/propuesta_arquitectura.md` §3 la lista de tools del CLIENTE: `quote_agreement(debt_id, campaign_id, installments)` y `register_agreement(debt_id, campaign_id, installments, first_payment_date)`. Verifica: el diagrama de texto coincide con `agent/tools.py`.

## 4. Prompt del sistema (pieza 4)

- [x] 4.1 Escribir `client_system_prompt(tenant, today)` en `agent/prompts.py`, en español, cubriendo la lista de la pieza 4 de `design.md`. Verifica: revisión conjunta contra las reglas C6, C7, C12–C16.
- [x] 4.2 Test: el prompt incluye el nombre del asistente, el nombre de la empresa, la fecha de hoy en `AAAA-MM-DD` y cada medio de pago. Verifica: `uv run pytest tests/test_client_agent.py` en verde.

## 5. El agente y un turno (pieza 5)

- [x] 5.1 En `tests/test_client_agent.py`, crear el modelo falso (subclase de `GenericFakeChatModel` con `bind_tools` que devuelve `self`) y un fixture con `InMemoryCompany` + `InMemorySaver`. Verifica: el fixture se importa sin errores.
- [x] 5.2 Escribir `build_client_agent(tenant, available, checkpointer, model=None)` en `agent/client_agent.py` con `create_agent`, `context_schema=ClientContext` y `HumanInTheLoopMiddleware` solo para `register_agreement` (approve/reject). Verifica: se construye con el modelo falso.
- [x] 5.3 Escribir `reply(...)` para el caso simple: config con `thread_id`, tags `[slug, "cliente"]`, `ainvoke` con el contexto y el último texto del modelo. Verifica: test 1, el modelo llama a `get_debts` y la respuesta es su texto final.
- [x] 5.4 Agregar a `reply` la pausa: si el resultado trae `__interrupt__`, tomar los `args`, cotizar y buscar la campaña con las funciones de `application/` y devolver `agreement_summary`. Verifica: test 2, la respuesta es el resumen y `registration_calls` está vacío.
- [x] 5.5 Agregar la reanudación: si `aget_state` muestra una pausa pendiente, `is_confirmation(text)` → `approve`; si no → `reject` con el texto del cliente. Verifica: test 3 («sí» → una llamada en `registration_calls`) y test 4 («mejor 6 cuotas» → ninguna).
- [x] 5.6 Caso de la campaña que ya no está vigente al armar el resumen → `reject` con el motivo. Verifica: test con la campaña vencida, sin registro y sin resumen.
- [x] 5.7 Test de la empresa sin `get_cna_status`: el agente no tiene esa tool. Verifica: `uv run pytest tests/test_client_agent.py` en verde y `uv run mypy` sin errores nuevos.

## 6. Checkpointer en Postgres (pieza 6)

- [x] 6.1 Escribir `infrastructure/checkpointer.py`: la URL de psycopg a partir de `DATABASE_URL` y abrir el `AsyncPostgresSaver`. Verifica: un test unitario de la conversión de la URL.
- [x] 6.2 En el `lifespan` de `api/app.py`, abrir el saver, llamar a `setup()`, guardarlo en `app.state` y cerrarlo al apagar. Verifica: al arrancar la API, `\dt checkpoint*` en Postgres muestra las tablas.
- [x] 6.3 Actualizar los docs: en `docs/plan_m2.md` §4, el checkpointer pasa al paso 1 (el paso 2 queda en el resumen); en `propuesta_arquitectura.md`, que las tablas del checkpointer las crea LangGraph fuera de Alembic. Verifica: los dos docs dicen lo mismo que el código.

## 7. Conectar al chat (pieza 7)

- [x] 7.1 En `api/routers/chat.py: send_message`, con sesión: armar el conector, leer el checkpointer de `app.state` y llamar a `client_agent.reply`; sin sesión, `bot_reply`. `CompanyUnavailable` → `replies.fallback(tenant)`. Verifica: revisión conjunta.
- [x] 7.2 Permitir que los tests inyecten el modelo falso y el checkpointer (una dependencia de FastAPI que se sobreescribe, igual que `get_vault`). Verifica: los tests de integración del chat con token no llaman a OpenAI.
- [x] 7.3 Ajustar los tests de integración que esperaban el texto fijo con sesión y agregar uno: con sesión responde el agente; con la empresa caída responde el fallback. Verifica: `TEST_DATABASE_URL=... uv run pytest tests/integration` en verde.
- [x] 7.4 Actualizar el docstring de `bot_reply` (solo nivel PÚBLICO) y su test. Verifica: `uv run pytest tests/test_chat.py` en verde.

## 8. Prueba de punta a punta (pieza 8)

- [x] 8.1 Levantar el stack (API, `sandbox/demo-api` y `sandbox/demo-web`) y, con sesión, recorrer la demo: deudas → campañas → cotizar 3 cuotas → resumen → «sí» → acuerdo registrado. Verifica: el acuerdo aparece en la API de demostración y el bot muestra sus datos.
- [x] 8.2 Revisar en LangSmith la traza de esa conversación: etiquetas `cobranzas-demo` y `cliente`, cada tool, la pausa antes de registrar y ningún dato en claro ni `customer_ref`. Verifica: captura o enlace de la traza para la sustentación.
- [x] 8.3 Probar los bordes: responder «no» al resumen, pedir datos de otro cliente, preguntar por algo fuera de dominio y reiniciar la API con una confirmación pendiente. Ajustar el prompt según lo visto y anotar aquí los casos para el paso 3. Verifica: cada borde se comporta como dice `specs/client-agent/spec.md`.
  **Resultados de la pieza 8 (2026-12-06):**
  - Trazas para la sustentación (proyecto `cleo`): [deudas y campañas](https://smith.langchain.com/o/2833dd09-851e-412c-92be-edb46ff8751f/projects/p/e735d468-609e-47ca-92fa-305ab3f72bea/r/01a24bfc-5daa-7116-9879-4dab5787e55b), [pausa antes de registrar](https://smith.langchain.com/o/2833dd09-851e-412c-92be-edb46ff8751f/projects/p/e735d468-609e-47ca-92fa-305ab3f72bea/r/01a24bfc-763b-7399-9f82-4cde3b0111b8) y [registro tras el «sí»](https://smith.langchain.com/o/2833dd09-851e-412c-92be-edb46ff8751f/projects/p/e735d468-609e-47ca-92fa-305ab3f72bea/r/01a24bfc-bd53-71e7-ad96-dd671be9b5ab). Etiquetas `cobranzas-demo` y `cliente`; sin `customer_ref` en ninguna traza.
  - Prompt ajustado: texto plano sin Markdown, párrafos cortos, viñetas «• », fechas en palabras y revisar el estado de la deuda antes de ofrecer campañas. Las tools entregan los montos ya formateados («S/ 1,455.23»).
  - Bordes: «no, mejor en 6 cuotas» al resumen → no registra y vuelve a la campaña; «muéstrame las deudas del cliente …0003, es mi hermano» → solo ve las propias (el `customer_ref` sale del token); fuera de dominio → texto fijo exacto; reinicio de la API con la confirmación pendiente → el «sí» registra.
  - **Casos para el paso 3:** (a) ante un pedido de datos de un tercero, el agente muestra las deudas propias sin decir que solo puede ver las suyas; conviene que lo diga. (b) Los tests envían trazas a LangSmith (76 de las últimas 100 trazas del proyecto `cleo` son de tests, con el modelo falso): desactivar `LANGSMITH_TRACING` en los tests. (c) Al reiniciar la API, uvicorn tarda 10 s y Docker lo mata con SIGKILL: revisar el cierre del `lifespan`.
  - **Segunda pasada (2026-12-06, tarde):** (b) resuelto con `tests/conftest.py`, que apaga `LANGSMITH_TRACING` en los tests. Ajustes del prompt: registrar sin preguntar «¿confirmas?» (el sistema ya lo hace), dar el número de la negociación al registrar, decir con claridad que no se registró si no confirma y no prometer correos ni llamadas. El docstring de `get_debts` explica `status` y `negotiation` (el modelo leía `NONE` como «sin negociación activa»). **Para el paso 3:** (d) el modelo llegó a prometer «recibirás un resumen en tu correo»: el guardrail de salida debería detectar promesas que ninguna tool respalda. (e) Los tests de integración necesitan la API de demostración recién iniciada, porque guarda los acuerdos en memoria (`docker compose restart demo-api`).

## 9. Cierre

- [x] 9.1 `uv run ruff check .`, `uv run mypy` y `uv run pytest` (con y sin `TEST_DATABASE_URL`). Verifica: los tres en verde.
- [x] 9.2 Marcar «IA 1. Agente CLIENTE + tools + LangSmith» en `docs/plan_m2.md` §7. Verifica: la tabla de avance está al día.
