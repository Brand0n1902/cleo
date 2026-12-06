# Proposal — El agente CLIENTE deriva a una persona (`escalate-to-human`)

## Why

Hoy solo se deriva si el cliente toca «Hablar con una persona». Si escribe «esa deuda no es mía» o «quiero hablar con un asesor», el agente solo le pide que toque el botón (`agent/prompts.py`). Las reglas de Cléo piden derivar en esos casos (`docs/reglas_negocio.md`), y es el punto 3 de la demo del M2: una derivación atendida desde la bandeja (`docs/plan_m2.md` §6). Es el paso 5 del carril de IA.

## What Changes

- **Una sola función de derivación.** La lógica que hoy vive dentro del endpoint `POST /threads/{id}/handoff` (`api/routers/chat.py: request_person`) pasa a una función del mismo módulo. La usan el botón y el agente. El comportamiento del botón no cambia.
- **Nueva tool `escalate_to_human(reason)`** en `agent/tools.py`, con `return_direct=True`: el modelo la llama y el turno termina sin otra llamada al LLM. La tool solo devuelve el motivo y no toca la base: `agent/` no importa `infrastructure/`.
- **`client_agent.reply` devuelve el texto o un pedido de derivación con su motivo.** Si el modelo llamó a `escalate_to_human`, el router ejecuta la derivación (LIVE o CALLBACK, el hilo pasa a modo asesor y se agrega el mensaje de sistema fijo). El cliente recibe una frase fija de Cléo («Entiendo. Para ayudarte mejor, te paso con una persona del equipo de {empresa}.») y después el mismo aviso que con el botón. Los dos textos los escribe el código, no el modelo; el aviso depende de la disponibilidad y del horario, que el modelo no conoce.
- **Prompt del agente:** deja de decir «toca el botón» y pide usar la tool cuando el cliente pide una persona por escrito, disputa la deuda, reclama, insulta, pide más descuento del que ofrecen las campañas o menciona una deuda judicial. También ante salud o fallecimiento, como red de seguridad del guardrail de entrada.
- **Siempre disponible:** la tool no depende de las APIs que configuró la empresa, porque derivar es una regla de Cléo.

**Quién detecta cada caso** (decidido con el usuario el 2026-12-06): salud y fallecimiento los detecta primero el código (`guardrails.check_input`, que se conecta al chat en el paso 3). Lo que exige entender la frase (persona, disputa, reclamo, insulto, más descuento, deuda judicial) lo decide el modelo con esta tool.

**Fuera de alcance:**
- Conectar `check_input` y `check_output` al chat (paso 3, guardrails en el flujo).
- Derivar tras 3 intentos fallidos (regla de Cléo, queda para el paso 3).
- La derivación en el nivel PÚBLICO sin sesión (paso 4, dispatcher y workflow PÚBLICO). Sin sesión sigue el botón.
- Cambios en el widget o en la bandeja: el widget ya muestra los mensajes `SYSTEM` y lee el modo del hilo en su consulta periódica.

## Capabilities

### New Capabilities
- Ninguna.

### Modified Capabilities
- `client-agent`: nuevo requisito; el agente deriva a una persona con una tool y el mensaje al cliente es el texto fijo de la derivación.

## Impact

- **Código:** `application/replies.py` (la frase fija de la derivación del agente), `agent/tools.py` (tool nueva), `agent/client_agent.py` (`reply` devuelve texto o derivación), `agent/prompts.py` (cuándo derivar) y `api/routers/chat.py` (función de derivación compartida y su uso en `send_message`).
- **Tests:** `tests/test_client_agent.py` (el modelo falso llama a la tool) y `tests/integration/test_conversation_api.py` (con sesión, el agente deriva y el hilo aparece en la bandeja como el del botón).
- **API pública:** sin cambios de contrato. Cuando el agente deriva, la respuesta de `POST /threads/{id}/messages` trae el mensaje `BOT` con la frase fija y después el mensaje `SYSTEM` de la derivación.
- **Docs:** `docs/plan_m2.md` §7 (IA 5) y `docs/arquitectura/propuesta_arquitectura.md` (cómo deriva el agente).
- Sin dependencias nuevas ni migraciones.
