# Proposal — `guardrails-in-flow` (IA 3)

## Why

Los guardrails de entrada y de salida ya existen y tienen tests (`cleo/guardrails.py`: `check_input`, `check_output`), pero **ningún mensaje pasa por ellos**. Hoy:
- un intento de manipulación llega al modelo;
- un mensaje sobre un fallecimiento lo responde el modelo (si no decide derivar);
- una respuesta con un monto inventado o una promesa sin respaldo llega al cliente.

Las reglas de Cléo dicen que esto se controla **en código**, no solo en el prompt, y la demo de la sustentación muestra un bloqueo del guardrail en LangSmith (`plan_m2.md` §6).

## What Changes

- **Guardrail de entrada en el flujo:** cada mensaje del cliente en modo bot (con o sin sesión) pasa por `check_input` antes de cualquier LLM.
  - Intento de manipulación: responde la frase fija de seguridad y no llama al modelo.
  - Salud o fallecimiento: responde la frase fija de dato sensible y deriva a una persona con la misma derivación del botón y del agente.
  - Vacío o largo: ya lo rechaza la API con 400 (sin cambios).
- **Guardrail de salida en el agente CLIENTE:** cada respuesta escrita por el modelo pasa por `check_output`, con los montos, descuentos y entidades de lo que devolvieron las tools en la conversación.
  - Si hay violaciones, el modelo recibe una nota con los motivos y **lo intenta una vez más**.
  - Si vuelve a fallar, el cliente recibe la respuesta fija de seguridad (`safe_response`).
  - La respuesta bloqueada no queda en la memoria del agente.
  - No se verifican los textos que escribe el código (resumen del acuerdo, derivación, fallback).
- **Nueva regla de salida `unbacked_promise`:** bloquea promesas que ninguna tool respalda («te enviaremos un correo», «te llamaremos», «te llegará la constancia»). Es el caso visto en la prueba manual del paso 1.
- **Trazas:** cada bloqueo (de entrada o de salida) queda en LangSmith con la etiqueta `guardrail` y los códigos de las violaciones, solo con texto enmascarado. Es lo que se muestra en la demo.
- **Prompt (caso anotado a):** si piden datos de otra persona, el agente dice que solo puede mostrar los del cliente con sesión.
- **Apagado de la API (caso anotado c):** la API se apaga en menos de 10 s al reiniciar el contenedor, sin que Docker tenga que matarla.

**Fuera de alcance:**
- El guardrail de salida del workflow PÚBLICO: llega con ese workflow en IA 4, con la misma función.
- Un clasificador con LLM para la entrada (sigue siendo con reglas).
- Contar los bloqueos en el «Dashboard» (métrica del producto, proyecto final).
- Derivar tras 3 intentos fallidos de entender al cliente.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `input-guardrail`: se aplica a cada mensaje en modo bot y define qué recibe el cliente en cada decisión.
- `output-guardrail`: nueva violación `unbacked_promise`; un reintento y después la respuesta segura; bloqueos trazados.
- `client-agent`: ante un pedido de datos de otra persona, responde que solo muestra los del cliente con sesión.

## Impact

- **Código:**
  - `api/routers/chat.py` (`send_message`: guardrail de entrada y derivación por dato sensible);
  - `agent/client_agent.py` (verificación de salida, reintento y respuesta segura);
  - `cleo/guardrails.py` (`unbacked_promise` y el contexto armado desde los resultados de las tools en JSON);
  - `agent/prompts.py` (caso a);
  - `api/app.py` o el `Dockerfile` (caso c).
- **Tests:** unitarios de los guardrails y del agente con el modelo falso, y de integración del chat.
- **Trazas:** LangSmith (proyecto actual), sin datos personales.
- Sin dependencias nuevas: `langsmith` ya está instalado.
