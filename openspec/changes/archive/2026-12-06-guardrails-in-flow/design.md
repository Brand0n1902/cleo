# Design — `guardrails-in-flow`

## Context

Ver `proposal.md` (Why). Estado actual:

- `cleo/guardrails.py` (funciones puras, sin LLM):
  - `check_input(text) -> InputDecision` con `CONTINUE`, `REJECT` (`EMPTY`, `TOO_LONG`, `MANIPULATION`) o `ESCALATE` (`SENSITIVE`);
  - `check_output(text, OutputContext) -> list[Violation]`;
  - `build_output_context(tenant, tool_results, system_prompt, tool_names)`, que espera modelos de dominio.
- `api/routers/chat.py: send_message` bloquea el hilo, enmascara, guarda el mensaje y, en modo bot, llama a `_bot_answer`. Ese llama a `bot_reply` (texto fijo, sin sesión) o a `client_agent.reply` (con sesión). Ya existe la rama de derivación del agente: frase fija + `_handoff`.
- `clean_text` ya rechaza con 400 los mensajes vacíos o de más de 1000 caracteres, antes de guardarlos.
- Las tools del agente devuelven **JSON en texto**: los montos ya formateados («S/ 2,812.50»), `discount_percent` como texto y `origin_entity` en las deudas. Quedan como `ToolMessage` en la memoria del agente (checkpointer en Postgres), de todos los turnos.
- `replies.safe_response(tenant)` es la respuesta fija tras un bloqueo; `replies.manipulation()` y `replies.sensitive(tenant)` ya existen.
- Los tests desactivan LangSmith (`tests/conftest.py`).

## Goals / Non-Goals

**Goals:**
- Que el código decida antes del modelo (entrada) y después del modelo (salida), con textos fijos cuando bloquea.
- Una sola rama de derivación en el router para el agente y para el dato sensible.
- Un bloqueo visible en LangSmith para la demo.

**Non-Goals:**
- Verificar los textos fijos que escribe el código.
- Más de un reintento.

## Decisions

### D1. El guardrail de entrada va en el router, antes de `_bot_answer`

En `send_message`, solo en modo bot y sobre el texto ya enmascarado:

```python
decision = guardrails.check_input(masked)
if decision.action == InputAction.REJECT:      # only MANIPULATION gets here (clean_text did the rest)
    -> BOT replies.manipulation()
elif decision.action == InputAction.ESCALATE:
    -> _escalate(intro=replies.sensitive(tenant), reason=SENSITIVE_REASON)
else:
    -> _bot_answer(...) as today
```

La rama de derivación que ya existe para `Escalation` pasa a una función local `_escalate(session, vault, tenant, thread_id, intro, reason)`, que la usan el agente y el dato sensible. `SENSITIVE_REASON = "Tema sensible: salud o fallecimiento."`.

- **Por qué en el router:** vale igual con o sin sesión (el PÚBLICO de IA 4 lo hereda sin tocar nada) y la derivación necesita la base, que solo combina el router.
- **Por qué sobre el texto enmascarado:** la traza no lleva datos personales, y las palabras de salud o manipulación no se enmascaran.

### D2. El guardrail de salida va en `client_agent.reply`

Solo ahí se puede pedir el reintento al mismo grafo. Se verifica **solo cuando el último mensaje es texto del modelo**. Las interrupciones (resumen), la `Escalation` y el `fallback` no se verifican.

```python
violations = check_output(answer, output_context(tenant, state_messages, system_prompt, tool_names))
if violations and retries_left:
    result = await agent.ainvoke({"messages": [RemoveMessage(id=blocked.id), note(violations)]}, ...)
    -> the new result goes through the same handling (summary / Escalation / text checked again)
elif violations:
    await agent.aupdate_state(config, {"messages": [RemoveMessage(id=blocked.id), AIMessage(safe)]})
    return safe_response(tenant)
```

- `MAX_OUTPUT_RETRIES = 1`.
- La nota va con rol de sistema, en inglés y con los motivos: «Your previous answer was not shown to the customer: … Answer their last message again without that.».
- Se usa `RemoveMessage` para que la memoria quede igual a lo que vio el cliente.
- **Descartado:** un middleware de LangChain (`after_model`). Correría también en los pasos intermedios con tools y en el resumen, y el reintento con la nota sería más difícil de seguir.

### D3. El contexto de salida se arma desde los `ToolMessage` de la conversación

`guardrails.output_context_from_tool_json(tenant, tool_texts, system_prompt, tool_names)` lee el JSON de cada `ToolMessage` de la memoria:
- claves que terminan en `amount` → montos;
- `discount_percent` → descuentos;
- `origin_entity` → entidades.

Reusa la misma lectura de montos de `check_output`, así «S/ 2,812.50» y «2812.50» coinciden.

- **Por qué de toda la conversación:** un monto que dio una tool en el turno anterior sigue respaldado (escenario «Monto de un turno anterior»).
- **Descartado:** anotar los resultados de dominio en `ClientContext` en cada tool. Solo duran un turno y bloquearían montos ya dados.

### D4. `unbacked_promise` como lista base, igual que las frases prohibidas

`_UNBACKED_PROMISES`, normalizadas (sin tildes ni mayúsculas): «te enviaremos», «te enviare», «te mandaremos», «te llegara», «te llamaremos», «te llamara», «te contactaremos», «recibiras un correo», «recibiras una llamada». Va en `check_output` como una regla más. Las frases fijas del código (por ejemplo, «Te contactaremos por WhatsApp…») no pasan por aquí (D2).

### D5. Trazas de los bloqueos con `langsmith.traceable`

- `input_guardrail(text, decision)` y `output_guardrail(answer, violations)` se trazan como runs con las etiquetas `[tenant.slug, "guardrail"]` y, como salida, los códigos. Reciben solo texto enmascarado; nunca el `customer_ref` ni `ClientContext`.
- Para que el bloqueo de salida y el reintento queden **en la misma traza** que el agente, `reply` abre un run padre por turno (`client_turn`), con `process_inputs` que deja solo el texto. Las llamadas del grafo quedan como hijas.
- Con `LANGSMITH_TRACING=false` (tests) no hace nada.

### D6. Prompt: datos de otra persona (caso a)

Una línea en «Límites»: «Si te piden datos de otra persona, dile que solo puedes mostrar la información de quien inició sesión.». Se revisa con el usuario.

### D7. Apagado de la API (caso c)

El `CMD` del `Dockerfile` arrancaba uvicorn con `sh -c "… && uvicorn …"`. `sh` quedaba como proceso 1 y no le pasaba a uvicorn el `SIGTERM` de Docker, así que Docker esperaba 10 s y lo mataba. Se agrega `exec` delante de `uvicorn`, para que reemplace a `sh` y reciba la señal, y `--timeout-graceful-shutdown 5` por si una conexión abierta del widget lo demora. El `lifespan` cierra el pool del checkpointer.

## Risks / Trade-offs

- **[Riesgo] Falsos positivos** (por ejemplo, «te llegará» en una frase inofensiva). → El reintento suele resolverlo. La lista es corta, y la prueba manual revisa una negociación completa sin bloqueos.
- **[Riesgo] El modelo suma deudas y la respuesta se bloquea.** → Es lo esperado (regla C6). La nota del reintento le explica que no calcule, y el prompt ya lo dice.
- **[Riesgo] La nota con rol de sistema en medio de la conversación.** OpenAI la acepta, pero se confirma en el test con el modelo falso y en la prueba manual. → Si diera problemas, la nota va con rol de usuario, marcada como del sistema.
- **[Trade-off] Un reintento cuesta una llamada más al modelo**, solo cuando hay bloqueo.
- **[Trade-off] El PÚBLICO no tiene guardrail de salida** hasta IA 4. Hoy responde un texto fijo, así que no hay nada que verificar.

## Migration Plan

Sin migraciones ni cambios de contrato. Para volver atrás: quitar la llamada a `check_input` del router y la verificación de `reply`; los guardrails siguen siendo funciones puras con sus tests.
