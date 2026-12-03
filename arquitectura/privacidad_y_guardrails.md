# finantIA — Privacidad y guardrails de salida (resumen)

> Complementa `propuesta_arquitectura.md`. Alcance: integrador M2.
> **Principio:** el LLM en la nube conversa y usa tools, pero **nunca recibe un dato que identifique a una persona**. Lo que puede costar dinero o dañar al cliente se verifica en código antes de responder.

## 1. Decisión: capa de privacidad en lugar de enrutar a un LLM local

Se evaluó enviar los mensajes con datos personales a un LLM local. Se descartó por tres motivos:

| Problema | Detalle |
|---|---|
| ¿Quién decide qué es sensible? | Si lo decide un LLM en la nube, el dato ya salió antes del routing |
| Memoria compartida | Un turno atendido por el modelo local queda en el historial que luego recibe la nube |
| Calidad y hardware | Un modelo de 7B en CPU (sin GPU, 15 GB de RAM) responde lento y usa peor las 6 tools que `gpt-4o-mini` |

**Solución:** IA local solo donde aporta (detectar datos personales con un modelo NER pequeño) y la nube donde rinde (conversar y usar tools).

| | Routing a un LLM local | Capa de privacidad (elegida) |
|---|---|---|
| Datos personales en la nube | Se filtran por el historial | Cero |
| Calidad del agente | Baja | Se mantiene `gpt-4o-mini` |
| Latencia | Alta en CPU | Milisegundos extra |
| Complejidad | Dos modelos y lógica de cambio | Una función y una bóveda |

El modelo se elige por variable de entorno (`MODEL_PROVIDER=openai|ollama`, con `init_chat_model`). Si la empresa exige que nada salga de su red, el agente pasa a un modelo local en un servidor con GPU sin cambiar el diseño (proyecto final).

## 2. Capa de privacidad (entrada)

| # | Pieza | Qué hace | Implementación |
|---|---|---|---|
| 1 | **Detector local de datos personales** | Encuentra nombres, DNI, celulares, correos y tarjetas | Presidio + spaCy en español (local, CPU) + reconocedores propios: DNI (8 dígitos), celular (`9` + 8 dígitos), tarjeta con validación Luhn |
| 2 | **Enmascarado + bóveda** | Reemplaza cada dato por una etiqueta (`[DNI_1]`) y guarda el valor real en una bóveda por `thread_id` | `privacidad.enmascarar()`, **antes** de `agent.invoke()` |
| 3 | **Tools seudonimizadas** | Usan el `cliente_id` de la sesión (código opaco `C-0007`) y devuelven solo montos, estados y escalones. Nunca DNI, teléfono ni nombre. | Tools (`ToolRuntime`) |
| 4 | **Datos sensibles (Ley 29733)** | Salud o fallecimiento ("estoy enfermo", "mi esposo falleció") → se deriva a un humano y el bot deja de procesar | Regla en código → `escalar_a_humano` |

Reglas:
- El enmascarado ocurre **antes** de `invoke`. Si se hiciera dentro de un middleware, el checkpointer ya habría guardado el texto original en Postgres.
- La identidad sale **solo del login**. Si el usuario escribe el DNI de otra persona, se enmascara y no se usa.
- **Falla del lado seguro:** si Presidio falla, las regex siguen enmascarando DNI, celular y tarjeta. Ante la duda, se enmascara.
- La bóveda nunca se envía al LLM ni a las trazas.

## 3. Guardrail de salida (todo en código, sin LLM)

| # | Control | Cómo se verifica | Qué evita |
|---|---|---|---|
| 1 | **Montos respaldados** | Todo `S/ X` de la respuesta aparece en los resultados de las tools de ese turno | Montos calculados o inventados por el modelo |
| 2 | **Descuentos activos** | Todo `%` mencionado pertenece a los escalones activos del cliente | Ofrecer un descuento que el cliente no tiene |
| 3 | **Datos de otros clientes** | DNI, teléfono o nombre distintos del cliente de la sesión → bloquear | Filtración de datos de otro deudor |
| 4 | **Lenguaje prohibido** | Lista de frases de amenaza o presión ("embargo", "denuncia", "avisaremos a su familia"…) | Cobranza no ética (H2) |
| 5 | **Fuga del prompt** | Fragmentos del system prompt o nombres internos de las tools | Revelar instrucciones internas |
| 6 | **Medios de pago** | Bancos y códigos de pago solo de la lista permitida de `faq.md` | Que invente dónde pagar |
| 7 | **Rehidratación** | Las etiquetas `{nombre}`, `{correo}` se reemplazan con los datos del cliente de la sesión, después del LLM | Que el LLM vea o mezcle datos reales |

**Si un control falla:** 1 reintento pasándole al modelo el motivo ("el monto 1500 no proviene de ninguna tool"). Si vuelve a fallar, se envía una respuesta segura fija y se pasa al fallback o a un humano. Cada bloqueo se marca en LangSmith con un tag (`guardrail_salida:monto_no_respaldado`), y el conteo es una métrica de la presentación.

**Dónde se aplica:**

| Ruta | Controles |
|---|---|
| Agente (nivel CLIENTE) | 1–7, como middleware de `create_agent` (igual que `InjectSummaryMiddleware`) |
| Workflow (nivel PÚBLICO) | 5 y 6 sobre la respuesta de la FAQ. Las respuestas fijas no se revisan. |
| Asesor humano | No pasa por el guardrail (responsabilidad del asesor). Solo se enmascaran las trazas. |

**No se usa:** un LLM-juez de salida (costo y latencia en cada mensaje). Entra en el proyecto final, junto con las evaluaciones.

## 4. Un turno de ejemplo

```
Usuario escribe:   "Soy Carlos Ramírez, DNI 45879632, cel 987654321, ¿cuánto debo?"
                          │
① Detector local:   PERSONA · DNI · TELEFONO
② Memoria y nube:   "Soy [PERSONA_1], DNI [DNI_1], cel [TELEFONO_1], ¿cuánto debo?"
                   bóveda(thread) = {PERSONA_1: "Carlos Ramírez", ...}   ← solo local
③ Agente (nube) → consultar_estado_deuda()   [cliente_id = C-0001 desde el login]
                   tool → {"deuda_actual": "2812.50", "escalones": [20, 50]}
   LLM responde:   "Sr(a). {nombre}, su deuda actual es S/ 2812.50."
④ Guardrail salida: S/ 2812.50 viene de la tool ✔ · sin amenazas ✔
                   {nombre} → "Carlos Ramírez" (de la sesión, no del texto)
                          │
Usuario ve:        "Sr(a). Carlos Ramírez, su deuda actual es S/ 2812.50."
```

| Quién | Qué ve |
|---|---|
| Usuario | Sus datos reales |
| Nube (OpenAI) | Etiquetas, código opaco y montos |
| Memoria (Postgres) | Texto enmascarado |
| LangSmith | Texto enmascarado desde el origen + anonimizador como segunda red |

## 5. En el código del M2

- `src/privacidad.py`: `enmascarar(texto) -> (texto_enmascarado, boveda)` y `rehidratar(texto, boveda, cliente)`.
- `src/guardrail_salida.py`: los controles 1–7 como funciones puras + middleware para `create_agent`.
- `tests/`: frases con DNI, celular, tarjeta y nombre; respuestas con monto inventado, con descuento inactivo y con frase de amenaza. Demo sugerida: pedir "dame un 95 %" y mostrar el bloqueo en la traza.

**Frase para la sustentación:** *"Usamos IA local donde aporta (detectar datos personales) y la nube donde rinde (conversar y usar tools). El modelo de la nube nunca ve un dato que identifique a alguien, y ningún monto llega al cliente sin estar respaldado por una tool."*
