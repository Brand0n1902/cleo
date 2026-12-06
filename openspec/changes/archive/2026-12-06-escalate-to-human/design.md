# Design — `escalate-to-human`

## Context

- La derivación vive hoy dentro del endpoint `request_person` (`api/routers/chat.py`):
  1. bloquea el hilo;
  2. si ya hay una derivación abierta, la devuelve;
  3. si no, decide `LIVE` o `CALLBACK` (`chat.handoff_kind`), enmascara el motivo, crea la derivación, pasa el hilo a `ADVISOR`, agrega el mensaje `SYSTEM` y hace commit.
- `send_message` ya tiene el hilo bloqueado cuando llama al agente (`_bot_answer`).
- **Dependencias:** `agent/` → `application/` → `domain/`. Ni `agent/` ni `application/` importan `infrastructure/` (`conversations`, bóveda). Quien combina la base con la lógica es el router.
- El agente se arma con `create_agent`. Una tool con `return_direct=True` termina el turno al ejecutarse, sin otra llamada al modelo.
- El widget ya dibuja los mensajes `SYSTEM` y actualiza el modo del hilo en su consulta periódica (`chat.service.ts`).

## Goals / Non-Goals

**Goals:**
- Una sola implementación de la derivación para el botón y para el agente.
- Que el modelo decida *cuándo* derivar, pero el *cómo* (tipo, mensaje, modo del hilo) lo haga el código.
- Tests sin red: el modelo falso llama a la tool.

**Non-Goals:**
- Conectar los guardrails al flujo (paso 3).
- Que el widget cambie de modo en la misma respuesta del `POST`: le basta con su consulta periódica.

## Decisions

### D1. La función de derivación queda en el router, no en `application/`

`_handoff(session, vault, tenant, thread_id, reason) -> HandoffOutcome` en `api/routers/chat.py`. Asume el hilo ya bloqueado y no hace commit; lo hace quien la llama. `request_person` y `send_message` la usan.

- **Por qué:** usa `conversations` y la bóveda, que son de `infrastructure/`. Sus dos usuarios están en el mismo módulo.
- **Descartado:** moverla a `application/` con puertos nuevos para las conversaciones; son dos `Protocol` más para una sola implementación.

### D2. La tool solo devuelve el motivo y el turno termina

```python
@tool(return_direct=True)
async def escalate_to_human(reason: str) -> str:
    """Hand the conversation to a person of the company. Use it when ... reason: short, in Spanish."""
    return reason
```

`client_agent.reply` devuelve `str | Escalation`, donde `Escalation` es una dataclass con `reason`. Detecta la derivación porque el último mensaje del resultado es el `ToolMessage` de `escalate_to_human`. El router, si recibe `Escalation`, guarda un mensaje `BOT` con la frase fija de D6, llama a `_handoff` y responde con los dos mensajes.

- **Por qué:** `agent/` sigue sin tocar la base y el mensaje al cliente es el texto fijo de la derivación (el mismo del botón), no uno escrito por el modelo.
- **Descartado:** inyectar en `ClientContext` una función que derive dentro de la tool. Es una dependencia más en el contexto y el mensaje final lo escribiría el modelo.

### D3. Derivar no depende de las APIs de la empresa

`client_tools(available)` agrega siempre `escalate_to_human`. Las otras cinco siguen filtradas por `available`. Derivar es una regla de Cléo, no una API de la empresa.

### D4. El motivo pasa por el enmascarado

`_handoff` enmascara siempre el motivo con `chat.mask_text`, igual que hoy con el del botón. El motivo del modelo ya parte de texto enmascarado, pero así la regla queda en un solo lugar. Las etiquetas (`[DNI_1]`) no se vuelven a enmascarar.

### D5. Prompt

La sección «Límites» reemplaza «dile que toque el botón» por usar la tool en esos casos, con un motivo breve en español. El texto se escribe con el usuario en la tarea del prompt (método predecir → leer → explicar).

### D6. Una frase fija de Cléo antes del aviso (decidido con el usuario)

`replies.escalation_intro(tenant)` → «Entiendo. Para ayudarte mejor, te paso con una persona del equipo de {empresa}.». Va como mensaje `BOT`, y después llega el `SYSTEM` de `LIVE` o `CALLBACK`.

- **Por qué:** el aviso solo es neutro. Si el cliente contó algo delicado (un fallecimiento, una disputa), una frase de Cléo suaviza el paso. «Entiendo» sirve para todos los casos, incluso para «quiero un asesor» o un insulto.
- **Solo cuando deriva el agente:** con el botón, el cliente ya eligió hablar con una persona y el aviso basta.
- **Descartado:** que la frase la escriba el modelo; podría prometer tiempos o resultados.

## Risks / Trade-offs

- **[Riesgo] El modelo no deriva cuando debía** (no llama a la tool). → Para salud y fallecimiento, el guardrail de entrada lo detecta por código en el paso 3. Para los demás casos, el cliente sigue teniendo el botón. Se prueba con OpenAI en la prueba manual.
- **[Riesgo] El modelo deriva de más** (por ejemplo, ante una duda simple). → El prompt lista los casos. En la prueba manual se revisa una consulta normal.
- **[Riesgo] El modelo llama a la tool junto con otra en el mismo paso.** → El prompt ya pide una herramienta a la vez. Si pasa, `return_direct` solo termina el turno si *todas* las tools ejecutadas son directas, y la derivación no se detecta. Se ve en la prueba manual.
- **[Trade-off] El botón sigue visible unos segundos tras derivar,** hasta la consulta periódica del widget. → Si el cliente lo toca, `request_person` devuelve la derivación abierta sin crear otra (comportamiento actual).

## Migration Plan

Sin migraciones ni cambios de contrato. Para volver atrás: quitar la tool de `client_tools`; `_handoff` sigue sirviendo al botón.
