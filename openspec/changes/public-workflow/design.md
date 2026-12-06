# Design — `public-workflow`

## Context

Ver `proposal.md` (Why). Estado actual:

- **Dispatcher:** `api/routers/chat.py: _bot_answer` ya decide en código. Sin `customer_ref` llama a `chat.bot_reply` (texto fijo); con `customer_ref`, al agente CLIENTE. Antes de eso, el guardrail de entrada ya filtró manipulación y temas sensibles.
- **FAQ:** `infrastructure/tenants.get_faq(session, tenant_id) -> list[FaqEntry]` (pregunta y respuesta, en el orden de la empresa). La empresa la edita en «Mi empresa». La demo tiene 15 preguntas.
- **Textos fijos** en `application/replies.py`: `login_required`, `out_of_domain`, `safe_response`, `escalation_intro`.
- **Derivación:** `_escalate(intro, reason)` en el router (frase fija + `_handoff`). El agente la pide devolviendo `client_agent.Escalation(reason)`.
- **Capas:** `agent/` no importa `infrastructure/`; la FAQ se la pasa el router.
- **Tests:** `FakeModel` (`tests/factories.py`) devuelve mensajes guionados y su `bind_tools` se devuelve a sí mismo.

## Goals / Non-Goals

**Goals:**
- Pasos fijos: el LLM solo clasifica y el código responde.
- Ningún texto escrito por el modelo llega al visitante.
- Una llamada al LLM por mensaje.

**Non-Goals:**
- Contexto entre mensajes del visitante.
- Respuestas redactadas por el modelo a partir de la FAQ.

## Decisions

### D1. Una función, no un grafo

`agent/public_workflow.py: reply(tenant, text, faq, model=None) -> str | Escalation`: clasificar y después un `match` sobre la intención. Son dos pasos sin ciclos ni pausas, así que no necesitan estado ni checkpointer.

- **Descartado:** un `StateGraph` de LangGraph con un nodo por rama. Dibuja el flujo en LangSmith, pero son el doble de líneas para el mismo `if`.

### D2. Clasificación con salida estructurada

```python
class PublicIntent(BaseModel):
    intent: Literal["GREETING", "FAQ", "PERSONAL", "OUT_OF_DOMAIN", "HUMAN"]
    faq_number: int | None = None   # the FAQ question that answers it, when intent is FAQ
```

- `init_chat_model(MODEL, temperature=0).with_structured_output(PublicIntent)`.
- El prompt (en inglés, con los criterios de cada intención) lleva las preguntas de la FAQ numeradas, **sin las respuestas**: menos tokens, y el modelo no tiene texto que copiar.
- Pydantic rechaza cualquier intención fuera de las cinco.
- **Para la sustentación:** aunque una inyección engañe al clasificador, en el peor caso elige otra de las cinco ramas, y todas son seguras.

### D3. La respuesta de la FAQ es la de la empresa, tal cual

Si `intent == "FAQ"` y `faq_number` corresponde a una pregunta, se devuelve su respuesta guardada. Si el número falta o no existe, se devuelve `replies.no_faq_match(tenant)`: «No tengo esa información. Si quieres, toca «Hablar con una persona» y te ayuda alguien del equipo de {empresa}.».

- **Por qué:** la empresa escribió esa respuesta para sus clientes y es su política. Además, sin texto del modelo no hace falta el guardrail de salida.
- **Descartado:** que el modelo redacte la respuesta con la FAQ como contexto. Suena más natural, pero puede inventar y obliga a pasar el guardrail de salida (fuga del prompt, medios de pago).

### D4. Ramas

| Intención | Respuesta |
|---|---|
| `GREETING` | `replies.greeting(tenant)` (nuevo): «Hola, soy {asistente}, de {empresa}. Puedo responder tus dudas sobre registro, acceso, pagos y horarios. Para ver tu deuda, inicia sesión en la web.» |
| `FAQ` | D3 |
| `PERSONAL` | `replies.login_required(tenant)` |
| `OUT_OF_DOMAIN` | `replies.out_of_domain(tenant)` |
| `HUMAN` | `Escalation(PUBLIC_HANDOFF_REASON)` → el router usa `_escalate` con `escalation_intro`, igual que con el agente |

`PUBLIC_HANDOFF_REASON = "El visitante sin sesión pidió hablar con una persona."`.

- **Sin coincidencia en la FAQ ≠ derivar:** si cada pregunta desconocida creara un caso, la bandeja se llenaría. El visitante decide con el botón.

### D5. El router pasa la FAQ y deja de usar `bot_reply`

```python
if customer_ref is None:
    faq = await get_faq(session, tenant.id)
    return await public_workflow.reply(tenant, text, faq, agent.public_model)
```

`AgentDeps` suma un `public_model: BaseChatModel | None`, para que los tests inyecten el modelo falso. Se borran `chat.bot_reply` y su test.

### D6. Errores y trazas

- Cualquier excepción del clasificador (red, salida inválida) → `replies.safe_response(tenant)`. Se registra en el log, sin el texto.
- `reply` abre un run `public_turn` con `langsmith.trace`, las etiquetas `[slug, "publico"]`, el texto enmascarado como entrada y la intención como salida; la llamada al modelo queda como hija.

## Risks / Trade-offs

- **[Riesgo] El clasificador confunde intenciones** (por ejemplo, «¿cómo me registro?» como `PERSONAL`). → Los criterios van con ejemplos en el prompt. La prueba manual recorre las cinco ramas con OpenAI, y en el peor caso la respuesta sigue siendo segura.
- **[Trade-off] Sin memoria entre mensajes:** «¿y los sábados?» después de preguntar el horario se clasifica solo. → Suele caer en la misma pregunta de la FAQ o en «sin coincidencia», que ofrece una persona.
- **[Trade-off] Respuestas de la FAQ largas o poco conversacionales:** son las que escribió la empresa, que puede editarlas en «Mi empresa».
- **[Riesgo] FAQ vacía:** todo cae en «sin coincidencia» o en las otras ramas. → No se rompe nada.

## Migration Plan

Sin migraciones. Para volver atrás: restaurar `bot_reply` en `_bot_answer`.
