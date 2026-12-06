# Cléo — Privacidad y guardrails

> Complementa `propuesta_arquitectura.md`. La capa de privacidad y el guardrail de entrada entran en la **Fase 1** (el nivel PÚBLICO ya envía texto al LLM); los controles de salida del agente, en la **Fase 2**.
> **Principio:** el LLM en la nube conversa y usa tools, pero **nunca recibe un dato que identifique a una persona**. Lo que puede costar dinero o dañar al cliente se verifica en código antes de responder.

## 1. Decisión: capa de privacidad en lugar de enrutar a un LLM local

Se evaluó enviar los mensajes con datos personales a un LLM local. Se descartó por tres motivos:

| Problema | Detalle |
|---|---|
| ¿Quién decide qué es sensible? | Si lo decide un LLM en la nube, el dato ya salió antes del routing |
| Memoria compartida | Un turno atendido por el modelo local queda en el historial que luego recibe la nube |
| Calidad y hardware | Un modelo de 7B en CPU responde lento y usa peor las tools que `gpt-4o-mini` |

**Solución:** IA local solo donde aporta (detectar datos personales con un modelo NER pequeño) y la nube donde rinde (conversar y usar tools).

| | Routing a un LLM local | Capa de privacidad (elegida) |
|---|---|---|
| Datos personales en la nube | Se filtran por el historial | Cero |
| Calidad del agente | Baja | Se mantiene `gpt-4o-mini` |
| Latencia | Alta en CPU | Milisegundos extra |
| Complejidad | Dos modelos y lógica de cambio | Una función y una bóveda |

El modelo se elige por variable de entorno (`MODEL_PROVIDER=openai|ollama`, con `init_chat_model`). Si una empresa exige que nada salga de su red, el agente pasa a un modelo local en un servidor con GPU sin cambiar el diseño.

## 2. Capa de privacidad (entrada)

| # | Pieza | Qué hace | Implementación |
|---|---|---|---|
| 1 | **Detector local de datos personales** | Encuentra nombres, documentos, celulares, correos y tarjetas | Presidio + spaCy en español (local, CPU) + reconocedores propios: DNI (8 dígitos), carné de extranjería, RUC (11 dígitos, empieza con 10 o 20), pasaporte, celular (`9` + 8 dígitos), tarjeta con validación Luhn |
| 2 | **Enmascarado + bóveda** | Reemplaza cada dato por una etiqueta (`[DNI_1]`) y guarda el valor real en la bóveda de esa conversación | `privacy.mask()`, **antes** de llamar al workflow o al agente |
| 3 | **Tools seudonimizadas** | Usan el `customer_ref` del token (opaco) y devuelven solo montos, estados y campañas. Nunca documento, teléfono ni nombre. | Tools (`ToolRuntime`) |
| 4 | **Datos sensibles (Ley 29733)** | Salud o fallecimiento («estoy enfermo», «mi esposo falleció») → se deriva a un humano y el bot deja de procesar | Regla en código → `escalate_to_human` |

Reglas:
- El enmascarado ocurre **antes** de `invoke`. Si se hiciera dentro de un middleware, el checkpointer ya habría guardado el texto original en Postgres.
- La identidad sale **solo del token de la empresa**. Si el usuario escribe el documento de otra persona, se enmascara y no se usa.
- **Falla del lado seguro:** si Presidio falla, las regex siguen enmascarando documentos, celular y tarjeta. Ante la duda, se enmascara.
- Presidio corre en un hilo aparte para no bloquear a los demás chats (`concurrencia_y_escalabilidad.md` §2).

### Bóveda

| Tema | Decisión |
|---|---|
| Dónde vive | Tabla `vault_entries` en Postgres, **cifrada**, por `thread_id` |
| Vencimiento | Se borra al vencer (plazo por definir: `../dudas_pendientes.md`) |
| Quién la lee | Solo la rehidratación: la respuesta al cliente y la vista del asesor en la plataforma |
| Quién nunca la ve | El LLM y LangSmith |

## 3. Guardrail de salida (todo en código, sin LLM)

| # | Control | Cómo se verifica | Qué evita |
|---|---|---|---|
| 1 | **Montos respaldados** | Todo monto (`S/ X`, `US$ X`) de la respuesta aparece en los resultados de las tools de esa conversación (un monto de un turno anterior sigue respaldado) | Montos calculados o inventados por el modelo |
| 2 | **Campañas vigentes** | Todo descuento mencionado pertenece a las campañas que devolvió la API de la empresa en esa conversación | Ofrecer un descuento que el cliente no tiene |
| 3 | **Sin datos personales en claro** | La respuesta solo puede contener datos personales como etiquetas de la bóveda. Un documento, teléfono o correo en claro se bloquea (el LLM nunca los recibió, así que no puede venir de una fuente legítima). | Filtración de datos de otro deudor o inventados |
| 4 | **Lenguaje prohibido** | Lista base de frases de amenaza o presión («embargo», «denuncia», «avisaremos a su familia»…) («sin embargo» no cuenta) | Cobranza no ética |
| 8 | **Promesas sin respaldo** | Lista base: «te enviaremos», «te llamaremos», «te llegará», «recibirás un correo»… | Prometer envíos o llamadas que ninguna tool hace |
| 5 | **Fuga del prompt** | Fragmentos de ocho palabras del system prompt o nombres internos de las tools. Se excluyen los textos que el modelo puede copiar tal cual: la respuesta de fuera de dominio y cómo pagar | Revelar instrucciones internas |
| 6 | **Medios de pago** | Bancos y códigos de pago solo de `payment_methods` en la configuración de la empresa | Que invente dónde pagar |
| 7 | **Rehidratación** | Las etiquetas (`[PERSONA_1]`) se reemplazan con los valores de la bóveda de esa conversación, después del LLM | Que el LLM vea o mezcle datos reales |

**Si un control falla:** 1 reintento pasándole al modelo una nota con el motivo («El monto 1500.00 no proviene de ninguna tool de esta conversación»). Si vuelve a fallar, el cliente recibe la respuesta segura fija (`safe_response`, que le ofrece un asesor). La respuesta bloqueada se borra de la memoria del agente. Cada bloqueo queda en LangSmith como un run `output_guardrail` con las etiquetas `[empresa, guardrail]` y los códigos, dentro de la traza del turno (`client_turn`). Contarlos en el «Dashboard» queda para el proyecto final.

**Dónde se aplica:**

| Ruta | Controles |
|---|---|
| Agente (nivel CLIENTE) | 1–8 en `agent/client_agent.py: reply`, solo sobre el texto que escribe el modelo (no sobre el resumen del acuerdo, la derivación ni el fallback) |
| Workflow (nivel PÚBLICO) | Llega con el workflow (paso 4 de `../plan_m2.md`): 5 y 6 sobre la respuesta de la FAQ. Las respuestas fijas no se revisan. |
| Asesor humano | No pasa por el guardrail (responsabilidad del asesor). Ve los datos rehidratados. Las trazas se enmascaran. |

**No se usa:** un LLM-juez de salida (costo y latencia en cada mensaje). Entra en el proyecto final, junto con las evaluaciones.

## 4. Un turno de ejemplo

```
Usuario escribe:   "Soy Carlos Ramírez, DNI 45879632, cel 987654321, ¿cuánto debo?"
                          │
① Detector local:   PERSONA · DNI · TELEFONO
② Memoria y nube:   "Soy [PERSONA_1], DNI [DNI_1], cel [TELEFONO_1], ¿cuánto debo?"
                   bóveda(thread) = {PERSONA_1: "Carlos Ramírez", ...}   ← Postgres, cifrada
③ Agente (nube) → get_debts()   [customer_ref desde el token de la empresa]
                   tool → [{"current_amount": "2812.50", "currency": "PEN", ...}]
   LLM responde:   "[PERSONA_1], tu deuda actual es S/ 2812.50."
④ Guardrail salida: S/ 2812.50 viene de la tool ✔ · sin amenazas ✔ · sin datos en claro ✔
                   [PERSONA_1] → "Carlos Ramírez" (de la bóveda de esta conversación)
                          │
Usuario ve:        "Carlos Ramírez, tu deuda actual es S/ 2812.50."
```

El DNI escrito en el chat **no** cambia la identidad: la deuda se busca con el `customer_ref` del token.

| Quién | Qué ve |
|---|---|
| Usuario | Sus datos reales |
| Nube (LLM) | Etiquetas, montos y estados |
| Postgres (mensajes, checkpointer) | Texto enmascarado; la bóveda, cifrada |
| Asesor (plataforma) | Datos rehidratados |
| LangSmith | Texto enmascarado desde el origen + anonimizador como segunda red |

## 5. En el código

Funciones puras del cambio `guardrails-and-privacy`, conectadas al flujo en `guardrails-in-flow` (paso 3 de `../plan_m2.md`).

| Función | Archivo | Qué hace |
|---|---|---|
| `check_input(text) -> InputDecision` | `cleo/guardrails.py` | `CONTINUE`, `REJECT` (`empty`, `too_long`, `manipulation`) o `ESCALATE` (`sensitive`) |
| `mask(text, known) -> MaskResult` · `mask_async(...)` | `cleo/privacy.py` | Texto con etiquetas + entradas nuevas para la bóveda; reutiliza las etiquetas conocidas de la conversación |
| `rehydrate(text, entries) -> str` | `cleo/privacy.py` | Devuelve los valores reales; deja intactas las etiquetas ajenas |
| `warm_up()` | `cleo/privacy.py` | Carga spaCy y Presidio al arrancar (ya se llama en el `lifespan` de la API) |
| `anonymize_for_traces(text) -> str` | `cleo/privacy.py` | Segunda red para LangSmith, solo con reglas |
| `PostgresVaultRepository(sessions, key)` · `InMemoryVaultRepository()` | `cleo/infrastructure/vault.py` | `load(thread_id)` y `save(thread_id, entries)`; cifrado Fernet (`VAULT_KEY`), vencimiento de 30 días |
| `build_output_context(tenant, tool_results, system_prompt, tool_names)` | `cleo/guardrails.py` | Arma lo permitido a partir de lo que devolvieron las tools (modelos de dominio) |
| `output_context_from_tool_json(tenant, tool_texts, system_prompt, tool_names)` | `cleo/guardrails.py` | Lo mismo desde el JSON de los `ToolMessage` de toda la conversación (lo usa el agente) |
| `trace_block(tenant, guardrail, text, codes)` | `cleo/agent/tracing.py` | Run de LangSmith con lo bloqueado, solo con texto enmascarado |
| `check_output(text, context) -> list[Violation]` | `cleo/guardrails.py` | Violaciones `unbacked_amount`, `inactive_discount`, `personal_data`, `forbidden_phrase`, `prompt_leak`, `payment_method` y `unbacked_promise`, cada una con su motivo en español |
| Respuestas fijas | `cleo/application/replies.py` | `empty_message`, `message_too_long`, `manipulation`, `out_of_domain`, `login_required`, `safe_response`, `fallback`, `live_handoff`, `callback`, `sensitive`, `judicial` |

**Orden en el flujo (`api/routers/chat.py: send_message`):**

```
candado del hilo → clean_text (vacío o largo: 400)
  → vault.load + mask_async → vault.save(new_entries) → se guarda el mensaje enmascarado
  → solo en modo bot: check_input(enmascarado)
       REJECT (manipulación) → replies.manipulation()
       ESCALATE (salud o fallecimiento) → replies.sensitive() + derivación (LIVE o CALLBACK)
  → con sesión: client_agent.reply → check_output(respuesta, output_context_from_tool_json(...))
       violaciones → 1 reintento con los motivos → si persiste, safe_response
  → rehydrate → respuesta al cliente
```

**Detalles que conviene saber:**
- **Correos:** el detector es propio. El de Presidio valida dominios por internet y rechaza `.example`.
- **«S/» como nombre:** spaCy a veces etiqueta el símbolo de soles como si fuera una persona; un filtro exige al menos una palabra real en los nombres.
- **Nombres de terceros:** el enmascarado vuelve `[PERSONA_1]` también el nombre de otra persona («¿y las deudas de Juan Pérez?»), y el modelo no distingue si es el cliente u otro. La regla dura no depende de eso: las tools solo consultan el `customer_ref` del token.
- **Falsos positivos de Presidio:** spaCy etiquetaba como persona palabras de chat al inicio de la frase («Hola», «Muéstrame»). Una lista corta de esas palabras (`_NOT_NAMES` en `privacy.py`) evita enmascararlas; un nombre real después del saludo se sigue enmascarando.
- **Números de 8 dígitos:** se tratan como DNI (ante la duda, se enmascara). Los montos con decimales, `OP-…` y las fechas no se tocan.

**Frase para la sustentación:** *"Usamos IA local donde aporta (detectar datos personales) y la nube donde rinde (conversar y usar tools). El modelo de la nube nunca ve un dato que identifique a alguien, y ningún monto llega al cliente sin estar respaldado por una tool."*
