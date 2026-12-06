# Design — `conversation-summary`

## Context

- `agent/client_agent.py: build_client_agent` arma el agente con `create_agent`, el checkpointer de Postgres y un middleware: `HumanInTheLoopMiddleware` (pausa antes de `register_agreement`).
- LangChain 1.5 trae `SummarizationMiddleware(model, trigger=…, keep=…, summary_prompt=…)`:
  - antes de cada llamada al modelo cuenta los tokens del historial (cuenta aproximada, sin red);
  - si pasa el `trigger`, resume los mensajes viejos con un modelo y conserva los últimos según `keep`;
  - nunca separa un `AIMessage` con tool calls de sus `ToolMessage`;
  - el resumen reemplaza a los mensajes viejos en el estado, así que queda guardado en el checkpointer.
- El guardrail de salida arma los montos respaldados con los `ToolMessage` del estado (`_output_context`). Si el resumen los quita, esos montos dejan de estar respaldados.
- Los tests usan `FakeModel` y desactivan LangSmith.

## Goals / Non-Goals

**Goals:**
- Un historial acotado en negociaciones largas, sin perder el hilo de la negociación.
- Usar la pieza estándar de LangChain para decidir cuándo resumir, y escribir solo el texto del resumen.
- No volver a llamar a las tools por datos que ya se consultaron.

**Non-Goals:**
- Afinar el umbral con métricas reales: se fija un valor razonable y se ajusta después.

## Decisions

### D1. `SummarizationMiddleware` antes del de confirmación

```python
middleware=[
    SummarizationMiddleware(
        llm,                                   # the same model: gpt-4o-mini, or the fake in tests
        trigger=("tokens", SUMMARY_TRIGGER_TOKENS),   # 4000
        keep=("messages", SUMMARY_KEEP_MESSAGES),     # 12
        summarizer=summarize,                   # D2: two parts
        trim_tokens_to_summarize=None,
    ),
    HumanInTheLoopMiddleware(...),
]
```

- **Por qué tokens y no cantidad de mensajes:** un JSON de deudas pesa mucho más que un «sí». 4000 tokens son unas 8–10 idas y vueltas con tools, y el cambio se nota en costo sin cortar una negociación normal.
- **Por qué 12 mensajes:** alcanzan para los últimos 3–4 turnos con sus tools, que es lo que el modelo necesita completo.
- **Descartado:** recortar sin resumir (`trim_messages`). Es más simple, pero olvida qué eligió el cliente.

### D2. Resumen en dos partes con un `summarizer` propio (`agent/memory.py`)

El middleware acepta un `summarizer`: él decide **cuándo** y **qué mensajes** se resumen, y nosotros armamos el texto. Se pasa `trim_tokens_to_summarize=None` para recibir todos los mensajes viejos, también los de las tools.

```python
async def summarize(messages) -> str:
    talk = await llm.ainvoke([("system", SUMMARY_PROMPT), *messages])   # short, no amounts
    data = latest_tool_results(messages)        # code: the last JSON of each tool call
    return f"{talk.text}\n\n{TOOL_DATA_HEADER}\n" + "\n".join(f"{name}: {json}" for ...)
```

- **Parte 1, conversación (modelo):** `SUMMARY_PROMPT` en `agent/prompts.py`, en inglés. Pide unas pocas líneas con qué quiere el cliente, lo que eligió (deuda, campaña, cuotas, fecha), si aceptó o registró un acuerdo y su número, y lo pendiente. **Nunca montos, descuentos ni cuotas en números** (están en la parte 2). Las etiquetas entre corchetes se copian tal cual.
- **Parte 2, datos (código):** recorre los `ToolMessage` con su llamada (`AIMessage.tool_calls`) y se queda con el último resultado por tool y argumentos. Por ejemplo, `get_campaigns(D-1)` y `get_campaigns(D-2)` quedan las dos, pero tres `get_debts` dejan solo el último. Los errores (texto que no es JSON) se descartan.
- **Por qué así:** el modelo nunca reescribe un monto. Los datos de la parte 2 son el JSON original de la empresa, igual de confiables que antes del resumen, así que no hace falta volver a llamar a las tools.
- **Descartado:** que el modelo copie los montos en el resumen. Podría equivocarse (2,500 en vez de 2,812.50), y el guardrail ya no distinguiría un monto real de uno mal copiado (regla C6).

### D3. El guardrail reconoce los datos del resumen

`client_agent._output_context` suma a los `ToolMessage` el JSON que está bajo `TOOL_DATA_HEADER` en el mensaje de resumen (`memory.tool_data_in(messages)`). Así, «¿cuánto era mi deuda?» después del resumen se responde sin otra llamada y el guardrail lo acepta.

### D4. Mismo modelo para resumir

La parte 1 usa el mismo `llm` del agente: en producción `gpt-4o-mini`, en los tests el modelo falso.

## Risks / Trade-offs

- **[Riesgo] El resumen omite algo que el cliente eligió.** → Las instrucciones lo piden de forma explícita. Además, los últimos 12 mensajes quedan completos y el resumen solo toca lo más viejo.
- **[Trade-off] Una llamada extra al modelo** cada vez que se resume (no en cada mensaje).
- **[Riesgo] Datos viejos en la parte 2** (una campaña que venció durante la charla). → Registrar un acuerdo vuelve a cotizar con la empresa y revisa la vigencia en código (`_summary`), así que nunca se registra con datos vencidos. El modelo puede volver a consultar si el cliente lo pide.
- **[Riesgo] La parte 2 sola supera el umbral** (decenas de consultas distintas): el resumen se dispararía en cada llamada al modelo. Con el umbral bajo de la prueba manual pasó; con 4000 tokens hacen falta unas 25 consultas distintas en un mismo chat. → Si aparece, subir el umbral o guardar solo la última cotización.
- **[Trade-off] La parte 2 ocupa tokens:** es el último JSON de cada consulta, mucho menos que todas las repeticiones, pero no es cero.
- **[Riesgo] Resumen con una confirmación pendiente.** El middleware corre antes de cada llamada al modelo, no durante la pausa de confirmación. Al reanudar, la llamada a `register_agreement` y su resultado se mantienen juntos.

## Migration Plan

Sin migraciones. Para volver atrás: quitar el middleware de `build_client_agent`.
