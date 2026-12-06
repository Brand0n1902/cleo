# Proposal — `public-workflow` (IA 4 + IA 6)

## Why

Hoy, quien escribe sin iniciar sesión recibe siempre el mismo texto provisional («Todavía estoy aprendiendo… toca "Hablar con una persona"») (`application/chat.py: bot_reply`). La demo de la sustentación abre con una pregunta sin sesión (`plan_m2.md` §6), y el caso de referencia son justamente las ≈ 17 h al mes de asesores respondiendo cómo registrarse, iniciar sesión o pagar. Eso está en la FAQ de cada empresa, que Cléo ya guarda en la base pero todavía no usa.

## What Changes

- **Workflow PÚBLICO**, con pasos fijos y no un agente. Una sola llamada al LLM clasifica el mensaje en una de cinco intenciones, y el código decide qué responder:
  - **Saludo** → texto fijo de presentación: quién es Cléo y qué puede hacer.
  - **Pregunta de la FAQ** → la respuesta de esa pregunta **tal como la escribió la empresa**. Si ninguna pregunta coincide, un texto fijo que ofrece «Hablar con una persona».
  - **Consulta personal** («¿cuánto debo?») → texto fijo que pide iniciar sesión.
  - **Fuera de dominio** → el texto fijo de fuera de dominio.
  - **Pide una persona, reclama o insulta** → la misma derivación que el botón y el agente (frase fija + aviso `LIVE` o `CALLBACK`).
- **Ningún texto del nivel PÚBLICO lo escribe el modelo**: todos son fijos o vienen de la FAQ de la empresa. Por eso no necesitan el guardrail de salida.
- **Dispatcher:** sigue en el router, en código. Sin token responde el workflow; con token, el agente CLIENTE. Se borra `bot_reply` (IA 6: la IA reemplaza al texto fijo).
- Si el LLM falla, el visitante recibe la respuesta segura fija.
- Cada turno queda trazado en LangSmith con las etiquetas de la empresa y `publico`, solo con texto enmascarado.

**Fuera de alcance:**
- Memoria en el nivel PÚBLICO: cada mensaje se clasifica solo, sin los anteriores.
- La tool `search_faq` para el agente CLIENTE: el cliente con sesión sigue sin consultar la FAQ.
- Un límite de mensajes por visitante y el resumen de la conversación (IA 2).
- Búsqueda semántica (embeddings) en la FAQ: con 10–20 preguntas basta con dárselas al clasificador.

## Capabilities

### New Capabilities

- `public-workflow`: cómo responde Cléo a un visitante sin sesión (clasificación, respuestas fijas o de la FAQ, derivación, errores y trazas).

### Modified Capabilities

- `chat-conversation`: se quita el requisito «Respuesta provisional del bot»; la respuesta sin sesión pasa a `public-workflow`.

## Impact

- **Código nuevo:** `agent/public_workflow.py` (clasificación y decisión) y textos fijos nuevos en `application/replies.py` (saludo y sin coincidencia en la FAQ).
- **Código que cambia:** `api/routers/chat.py: _bot_answer` (lee la FAQ con `infrastructure/tenants.get_faq` y llama al workflow); se borra `application/chat.py: bot_reply` y su test.
- **Tests:** unitarios del workflow con el modelo falso (salida estructurada) e integración del chat sin sesión.
- **Docs:** `propuesta_arquitectura.md` (workflow tal como queda) y `plan_m2.md` §7 (IA 4 e IA 6).
- Sin dependencias nuevas.
