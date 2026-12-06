# Proposal — `conversation-summary` (IA 2)

## Why

El agente CLIENTE guarda la conversación en el checkpointer de Postgres y, en cada mensaje, le manda al modelo **todo** el historial: mensajes del cliente, respuestas y los JSON de las tools. En una negociación larga el historial crece sin límite. Eso trae tres problemas: cuesta más (se paga cada token en cada mensaje), responde más lento y el modelo presta menos atención a lo importante. El alcance del M2 dice «checkpointer en Postgres + resumen» y la rúbrica evalúa la memoria del agente.

## What Changes

- **Resumen automático de la conversación** en el agente CLIENTE con el `SummarizationMiddleware` de LangChain. Cuando el historial pasa un umbral de tokens, los mensajes viejos se reemplazan por un resumen y los últimos se conservan completos.
- **Un resumen en dos partes** (decidido con el usuario):
  1. **Conversación, escrita por el modelo y corta:** qué quiere el cliente, qué eligió (deuda, campaña, cuotas, fecha), si aceptó o registró un acuerdo y su número, y lo pendiente. **Sin montos.**
  2. **Datos de las tools, copiados por el código tal cual:** el último resultado de cada consulta (deudas, campañas de cada deuda, cotización, acuerdo). Así el agente tiene montos y campañas **sin volver a llamar a las tools**, y el guardrail de salida los sigue reconociendo como respaldados.
- El resumen se escribe a partir del texto ya enmascarado, así que no contiene datos personales en claro.
- La traza de LangSmith muestra la llamada de resumen dentro del turno.

**Fuera de alcance:**
- Memoria en el nivel PÚBLICO (cada mensaje se clasifica solo).
- El resumen del caso para el asesor en la bandeja (`handoffs.summary`).
- Memoria entre conversaciones distintas del mismo cliente.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `client-agent`: nuevo requisito «Memoria resumida en conversaciones largas».

## Impact

- **Código:** `agent/memory.py` (nuevo: arma el resumen en dos partes); `agent/client_agent.py` (middleware, umbrales y montos respaldados también desde los datos del resumen); `agent/prompts.py` (instrucciones de la parte conversacional).
- **Tests:** `tests/test_client_agent.py`, con el modelo falso y un umbral bajo.
- **Docs:** `propuesta_arquitectura.md` (memoria) y `plan_m2.md` §7 (IA 2 y «OpenSpec de la IA archivado»).
- Sin dependencias nuevas ni migraciones: el resumen vive en el mismo checkpointer.
