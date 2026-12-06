# Proposal

## Why

Hoy el chat responde con un texto fijo (`application/chat.py: bot_reply`): el deudor con sesión no puede consultar sus deudas ni negociar, que es el valor principal de Cléo y lo que más pesa en la rúbrica del M2. Es el paso 1 del carril de IA (`docs/plan_m2.md` §4) y la base sobre la que se montan la memoria, los guardrails, el dispatcher y la derivación.

Este cambio se construye en **pair programming**: el usuario escribe el código y el asistente guía, explica y revisa. Por eso `design.md` está escrito como una guía paso a paso y `tasks.md` como el checklist para saber dónde se está y qué sigue.

## What Changes

- **Agente CLIENTE** con `create_agent` de LangChain (`gpt-4o-mini` vía `init_chat_model`, `temperature=0`) para el deudor con sesión (token de identidad válido).
- **Tools** que envuelven las funciones de negocio que ya existen en `application/`: `get_debts`, `get_campaigns`, `get_cna_status`, `quote_agreement` y `register_agreement` (con `campaign_id`). El `customer_ref` llega por contexto (`ToolRuntime`), nunca como argumento que el LLM pueda elegir. El agente recibe solo las tools de las APIs que la empresa configuró.
- **Confirmación explícita en código** antes de registrar un acuerdo: el grafo se detiene (`HumanInTheLoopMiddleware`), el código arma el resumen con la cotización de la empresa y sus medios de pago, y solo un «sí» reconocido por el código aprueba el registro.
- **Checkpointer de LangGraph en Postgres** por `thread_id`, sin resumen. Se adelanta del paso 2 porque la confirmación necesita que la conversación pausada sobreviva entre peticiones e instancias.
- **LangSmith** desde el inicio: las claves de OpenAI y LangSmith del `.env` pasan al entorno del proceso y cada traza lleva etiquetas de empresa y nivel.
- **Conexión provisional al chat:** un mensaje con sesión lo responde el agente; sin sesión se mantiene el texto fijo hasta el paso 4. Si la API de la empresa no responde, se muestra el mensaje de fallback de la empresa.

**Fuera de alcance** (pasos siguientes del plan):
- Resumen de la conversación (middleware de resumen) → paso 2.
- Guardrail de entrada, enmascarado alrededor del agente, guardrail de salida, reintento y rehidratación dentro del flujo → paso 3. Hoy el texto ya llega enmascarado desde el router.
- Dispatcher, workflow PÚBLICO y `search_faq` → paso 4.
- `escalate_to_human` como tool → paso 5. Mientras tanto el agente invita a usar «Hablar con una persona».
- SSE, botones de Confirmar/Cancelar en el widget y evaluaciones en LangSmith.

## Capabilities

### New Capabilities
- `client-agent`: el asistente de IA que atiende al deudor con sesión: tools sobre la API de la empresa, identidad inyectada, confirmación del acuerdo en código, estado de la conversación en Postgres y trazas en LangSmith.

### Modified Capabilities
- `chat-conversation`: la «Respuesta provisional del bot» queda solo para el nivel PÚBLICO (sin sesión); con sesión responde el agente CLIENTE.

## Impact

- **Código nuevo:** `apps/api/src/cleo/agent/` (`tools.py`, `prompts.py`, `client_agent.py`) e `infrastructure/checkpointer.py`.
- **Código modificado:** `application/chat.py` (reconocer el «sí»), `application/replies.py` (resumen del acuerdo), `api/routers/chat.py` (rama CLIENTE), `api/app.py` (checkpointer y claves al entorno).
- **Base de datos:** las tablas del checkpointer las crea LangGraph (`setup()`), fuera de Alembic.
- **Dependencias:** ninguna nueva (`langchain`, `langchain-openai`, `langgraph`, `langgraph-checkpoint-postgres` ya están).
- **Servicios externos:** OpenAI (costo por mensaje con sesión) y LangSmith (trazas con texto enmascarado).
- **Docs:** `docs/plan_m2.md` (checkpointer en el paso 1 y avance) y `docs/arquitectura/propuesta_arquitectura.md` (firma de `register_agreement` y tool `quote_agreement`).
