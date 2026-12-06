# Cléo — Arquitectura

> Vista general del producto: componentes, contratos, flujo conversacional, derivación a humano y datos.
> Detalle por tema: `integraciones.md` (empresas y conectores), `widget.md`, `concurrencia_y_escalabilidad.md`, `privacidad_y_guardrails.md`, `stack_tecnologico.md`.
> Qué se construye para el M2 y en qué orden: `../plan_m2.md`.
> El diagrama se deriva de este documento: `cleo_arquitectura.excalidraw` (editable), `cleo_arquitectura.svg` (el que muestra el README) y `cleo_arquitectura_preview.png`. Actualizado el 2026-12-06 con la arquitectura del M2. Si se edita en Excalidraw, exportar después el `.svg` y el `.png` con el mismo nombre para que el README no quede desactualizado.

## 1. Componentes

```
        Web de la empresa (su dominio)                             Cléo
┌─────────────────────────────────────────┐        ┌──────────────────────────────────────────┐
│ Su página                               │        │ cleo-widget (Angular Elements)           │
│   <cleo-chat tenant="…"> ───────────────┼── ① ──►│   loader.js liviano + panel de chat      │
│                                         │        │            │                             │
│ Su backend                              │        │            ▼                             │
│   emite el token del cliente ───────────┼── ② ──►│ cleo-api (FastAPI + LangGraph)           │
│   expone sus APIs (deudas, campañas…) ◄─┼── ③ ───┤   dispatcher · workflow · agente         │
│                                         │        │   privacidad · guardrails · handoff      │
└─────────────────────────────────────────┘        │   conectores por tipo · config por empresa│
                                                   │            ▲                             │
                     Asesores de la empresa ──────►│ cleo-platform (Angular PWA)              │
                                                   │            │                             │
                                                   │ PostgreSQL (esquema cleo + checkpointer) │
                                                   └──────────────────────────────────────────┘
```

| Componente | Qué hace |
|---|---|
| **cleo-widget** | Chat que la empresa inserta en su web. Ver `widget.md`. |
| **cleo-api** | Todo el comportamiento: recibe mensajes, decide el nivel, ejecuta el workflow o el agente, llama a las APIs de la empresa, aplica privacidad y guardrails, gestiona la derivación. |
| **cleo-platform** | PWA para los asesores (bandeja, conversación, ficha del cliente). Pensada primero para el celular, completa en el escritorio. |
| **PostgreSQL** | Conversaciones, mensajes, derivaciones, bóveda de privacidad, claves de idempotencia, asesores y el checkpointer de LangGraph. |
| **Configuración por empresa** | `tenants/<empresa>.yaml` + su FAQ. Ver `integraciones.md`. |
| **Empresa de demostración** | "Cobranzas Demo": API simulada + web de demostración, dentro del repo (`../producto.md` §5). |

## 2. Los tres contratos con la empresa

| # | Contrato | Resumen | Detalle |
|---|---|---|---|
| ① | **Widget** | La empresa agrega un `<script>` y `<cleo-chat tenant="…">`. Sin token, nivel PÚBLICO. | `widget.md` |
| ② | **Identidad** | El backend de la empresa emite un JWT de 15 min, firmado con su secreto: `{tenant, customer_ref, exp}`. El widget lo envía con cada mensaje. Cléo lo verifica y habilita el nivel CLIENTE. `customer_ref` es opaco: Cléo nunca recibe el documento del cliente. | `integraciones.md` §3 |
| ③ | **Conectores** | Cléo llama a las APIs de la empresa de servidor a servidor, por tipo (deudas, campañas, acuerdos, constancia), y traduce sus respuestas al modelo de Cléo según la configuración. | `integraciones.md` §4 |

## 3. Flujo conversacional (arquitectura híbrida)

Un **dispatcher determinista** no separa usuarios: **habilita niveles de permiso anidados**.

```
Nivel PÚBLICO = { FAQ, derivar a humano }
Nivel CLIENTE = PÚBLICO ∪ { deudas, campañas, constancia, registrar acuerdo }
```

```
Mensaje del widget (tenant, thread_id, texto, token?)
  │
  ▼
⓪ Candado de la conversación (un mensaje a la vez por thread_id) · ver concurrencia
  │
  ▼
① Guardrail de entrada · código
   - vacío o > 1000 caracteres → pedir reformular
   - patrones de prompt injection → respuesta fija
   - capa de privacidad: Presidio + spaCy (local) enmascara documento, celular, nombre,
     correo y tarjeta ANTES de llamar al LLM; los valores reales van a la bóveda
   - salud o fallecimiento → derivar a humano
  │
  ▼
② Dispatcher · código (no LLM), en cada mensaje
   - ¿la conversación está en modo ASESOR? → el mensaje va a la plataforma, no al bot
   - ¿token válido? → nivel CLIENTE con su customer_ref · si no → nivel PÚBLICO
  │
  ├── PÚBLICO ─► ③A Workflow (agent/public_workflow.py): una llamada al LLM solo para clasificar
  │       (salida estructurada Pydantic, con las preguntas de la FAQ numeradas, sin respuestas)
  │         ├─ GREETING → presentación fija
  │         ├─ FAQ → la respuesta de la empresa tal cual · sin pregunta que coincida → texto fijo
  │         │        que ofrece «Hablar con una persona» (no deriva solo)
  │         ├─ PERSONAL → "Inicia sesión en la web de {empresa}" (respuesta fija)
  │         ├─ OUT_OF_DOMAIN → respuesta fija
  │         └─ HUMAN (pide persona, reclama, insulta) → ⑥ derivación
  │       Ningún texto lo escribe el modelo: no necesita guardrail de salida. Sin memoria entre mensajes.
  │
  └── CLIENTE ─► ③B Agente ReAct (create_agent), hereda el nivel PÚBLICO
          contexto: tenant + customer_ref inyectados (ToolRuntime), nunca del texto
          tools PÚBLICO:  escalate_to_human(reason) · search_faq(question) (pendiente: el agente
                          todavía no consulta la FAQ)
          tools CLIENTE (solo las que la empresa configuró):
            get_debts() · get_campaigns(debt_id) · get_cna_status()
            quote_agreement(debt_id, campaign_id, installments)
            register_agreement(debt_id, campaign_id, installments, first_payment_date)  ← ④ confirmación
          ⑤ memoria: checkpointer Postgres por thread_id + resumen (SummarizationMiddleware a los
            4000 tokens, conserva los últimos 12 mensajes). Resumen en dos partes (agent/memory.py):
            la conversación, escrita por el modelo y sin montos, y el último resultado de cada
            tool, copiado por el código tal cual (el guardrail los sigue tomando como respaldados
            y el agente no vuelve a consultarlos)
          límites: recursion_limit, temperature = 0
  │
  ▼
Guardrail de salida · código, sin LLM (ver privacidad_y_guardrails.md)
   montos respaldados · campañas vigentes · sin datos de otros · sin frases prohibidas
   · sin fuga del prompt · medios de pago de la empresa · rehidratación
   falla → 1 reintento con el motivo → si persiste, respuesta segura + derivación
  │
  ▼
Respuesta al widget (SSE: eventos de progreso + mensaje final completo)
   En el M2: el widget recibe el mensaje final en la respuesta del POST y consulta los nuevos cada pocos segundos (sin SSE)

⑦ Fallback (ruta de error): API de la empresa caída o con timeout, respuesta inválida,
   GraphRecursionError, LLM caído → mensaje fijo con los canales de la empresa + derivación
Transversal: ⑧ LangSmith (trazas con tags por ruta y por empresa, datos enmascarados)
```

- El workflow lee la FAQ de la empresa con `infrastructure/tenants.get_faq` (se la pasa el router). Que el agente CLIENTE también la consulte (`search_faq`) queda pendiente.
- El agente solo recibe las tools de los tipos que la empresa configuró: si no tiene constancias, `get_cna_status` no existe para él.
- `register_agreement` muestra el resumen, espera el "sí" explícito y envía la clave de idempotencia (`concurrencia_y_escalabilidad.md`).

## 4. Derivación a humano (handoff)

Cuando el workflow no encuentra respuesta, el agente llama a `escalate_to_human` o una regla lo exige (`../reglas_negocio.md` §2.4):

1. **Registro:** se crea un `handoff` (motivo, resumen de la conversación, estado `WAITING`) y la conversación pasa a modo **ASESOR**.
2. **¿Hay un asesor disponible en horario y en ≤ 5 min?** (horario y tiempo, de la configuración de la empresa)
   - **Sí → en vivo:** aviso «Un asesor continuará este chat en unos minutos». El asesor lo toma en la plataforma (toma atómica), ve el resumen, el historial y la ficha del cliente, y responde en el **mismo `thread_id`**.
   - **No → pedido de contacto:** aviso «Te contactaremos por {canal} en {horario}». El handoff queda como `CALLBACK`.
3. **Mientras está en modo ASESOR**, los mensajes del cliente van a la plataforma, no al bot.
4. **Cierre:** el asesor devuelve el chat al bot (modo BOT) o lo cierra. Como sus mensajes quedan en el mismo hilo, el bot retoma sabiendo lo acordado.

En el M2, el asesor atiende desde la **bandeja** de la plataforma, y el widget y la bandeja consultan los mensajes nuevos cada pocos segundos. El tiempo real (WebSocket) llega en el proyecto final.

**Cómo está construido hoy (cambio `advisor-inbox`):**
- API pública `/api/chat` (widget) y bandeja `/api/platform/inbox` (pestañas «En espera», «Pedidos de contacto», «Míos», «Cerrados hoy»; tomar, responder, devolver a Cléo, cerrar con resultado, «Disponible / No disponible»).
- **En vivo** = algún usuario de la empresa marcado «Disponible» y ahora dentro de su horario (en su zona horaria); el «≤ 5 min» aún no se estima. Canal del pedido de contacto: WhatsApp, si no teléfono, si no correo.
- Un hilo cerrado es final: el widget abre otro. Devolver a Cléo deja el hilo en modo BOT.

**Cómo deriva el agente CLIENTE (cambio `escalate-to-human`):**
- El modelo decide **cuándo**: llama a `escalate_to_human(reason)` si el cliente pide una persona por escrito, disputa la deuda, reclama, insulta, pide más descuento del que ofrecen las campañas, menciona una deuda judicial o habla de salud o de un fallecimiento. La tool está siempre disponible (no depende de las APIs de la empresa) y termina el turno sin otra llamada al modelo (`return_direct`).
- El código decide **cómo**: la tool solo devuelve el motivo y el router ejecuta la misma derivación que el botón «Hablar con una persona» (`LIVE` o `CALLBACK`, modo ASESOR, motivo enmascarado). Si ya hay una derivación abierta, no crea otra.
- El cliente recibe dos textos fijos: la frase de Cléo «Entiendo. Para ayudarte mejor, te paso con una persona del equipo de {empresa}.» y después el aviso de la derivación. El modelo no los escribe, porque no sabe si hay asesores disponibles ni el horario.
- Salud y fallecimiento los detecta primero el código (`guardrails.check_input`), que se conecta al flujo en el paso 3; la tool es la red de seguridad.
- El texto del cliente y del asesor se guarda enmascarado y se muestra rehidratado; la ficha del cliente se lee en el momento de la API de la empresa.
- **Punto de conexión de la IA:** `application/chat.py: bot_reply()` devuelve por ahora un texto fijo («todavía estoy aprendiendo… Hablar con una persona»). El dispatcher, el workflow y el agente lo reemplazan; el resumen del handoff (`summary`) también queda para la IA.

## 5. Datos de Cléo (PostgreSQL)

Esquema `cleo`, creado por las migraciones `0001`–`0003` (cambio `platform-data-model`).

**Reglas de todas las tablas de negocio:**
- **Auditoría:** `created_at`, `modified_at` y `deleted_at`. `modified_at` lo mantiene un trigger de la base, así que se cumple también en los `UPDATE` escritos a mano (por ejemplo, la toma atómica de un caso).
- **Borrado lógico:** borrar es llenar `deleted_at`. Las claves únicas son índices parciales `WHERE deleted_at IS NULL`, así que un registro borrado no impide crear otro igual. Toda consulta filtra `deleted_at IS NULL`.
- **Aislamiento por empresa:** toda tabla con datos de una empresa tiene `tenant_id` obligatorio. Las conversaciones de todas las empresas viven en las mismas tablas, nunca en una tabla por empresa.
- **Excepciones por privacidad:** la bóveda (`vault_entries`) se elimina físicamente al vencer, y las tablas del checkpointer de LangGraph son de LangGraph. Ninguna de las dos usa borrado lógico.

| Tabla | Columnas principales | Nota |
|---|---|---|
| `tenants` | `slug`, `name`, `description`, `assistant_name`, `timezone`, `chat_color`, `business_days`, `opens_at`, `closes_at`, `phone`, `whatsapp`, `email`, `judicial_contact` | La empresa y lo que Cléo informa en su nombre |
| `faq_entries` | `tenant_id`, `question`, `answer`, `position` | FAQ que usan el workflow y `search_faq` |
| `payment_methods` | `tenant_id`, `name`, `instructions`, `position` | Únicos medios de pago que Cléo puede mencionar |
| `document_types` | `code` (`DNI`, `FOREIGN_ID`, `RUC`, `PASSPORT`), `name` | Catálogo |
| `users` | `tenant_id` (nulo = equipo de Cléo), `first_name`, `paternal_surname`, `maternal_surname`, `full_name` (generada), `document_type`, `document_number`, `email`, `is_available` | Personas que entran a la plataforma. `is_available` decide si una derivación es en vivo o pedido de contacto. |
| `credentials` | `user_id`, `password_hash`, `last_login_at` | Contraseña solo como hash, aparte de `users` |
| `roles` | `code` (`OWNER`, `ADMIN`, `SUPERVISOR`, `ADVISOR`), `name`, `description` | Catálogo |
| `user_roles` | PK (`user_id`, `role_code`) | Volver a asignar un rol quitado limpia su `deleted_at` |
| `tenant_apis` | `tenant_id`, `tool`, `visibility` (`PUBLIC`, `PRIVATE`), `definition` (JSON), `secret_ciphertext`, `is_enabled` | Una API de la empresa por tool de Cléo; el secreto, cifrado |
| `threads` | `tenant_id`, `customer_ref` (nulo sin sesión), `mode` (`BOT`, `ADVISOR`, `CLOSED`), `last_seq` | Una conversación |
| `messages` | `thread_id`, `seq`, `author` (`CUSTOMER`, `BOT`, `ADVISOR`, `SYSTEM`), `advisor_id`, `text` (enmascarado) | Transcripción que leen el widget y la plataforma. `seq` es único por conversación. |
| `handoffs` | `tenant_id`, `thread_id`, `kind` (`LIVE`, `CALLBACK`), `reason`, `summary`, `status` (`WAITING`, `TAKEN`, `RETURNED`, `CLOSED`), `outcome`, `advisor_id`, `taken_at`, `ended_at` | Una conversación puede tener varias derivaciones. `outcome` solo al cerrar: `RESOLVED`, `AGREEMENT_REGISTERED`, `NO_RESPONSE`, `OTHER_CHANNEL`. |
| `vault_entries` | `thread_id`, `tag`, `ciphertext`, `expires_at` | Bóveda de privacidad, cifrada y con vencimiento |
| *(checkpointer)* | `checkpoints`, `checkpoint_writes`, `checkpoint_blobs`, `checkpoint_migrations` (de LangGraph) | Estado del agente por `thread_id`, enmascarado; ahí queda la confirmación pendiente de un acuerdo. Las crea `AsyncPostgresSaver.setup()` al arrancar la API (`infrastructure/checkpointer.py`), **fuera de Alembic**: su versión la maneja LangGraph. |

`messages` y el checkpointer no se duplican: el checkpointer guarda el estado interno del agente; `messages` es la transcripción visible, incluidos los mensajes del workflow y del asesor.

Las deudas, campañas y acuerdos **no se guardan en Cléo**: se leen de la API de la empresa en cada consulta. Guardarlos significaría mostrar montos viejos.

**Datos de prueba:** `uv run python -m cleo.infrastructure.seed` crea "Cobranzas Demo" a partir de `tenants/` (empresa, FAQ y medios de pago) si todavía no existe.

**Para después:** notas internas (`handoff_notes`), respuestas predefinidas (`canned_replies`) y claves de idempotencia propias (`idempotency_keys`), cuando una pantalla o un flujo las use.

## 6. Decisiones y componentes descartados

| Componente | Por qué no ahora | Cuándo entra |
|---|---|---|
| RAG | La FAQ de cada empresa es corta y cabe en un `.md` | Si las FAQ crecen |
| Caché de datos de la empresa | Mostraría montos viejos | Solo para datos que no cambian (catálogos) |
| LLM-juez de calidad o de salida | Costo y latencia en cada mensaje; los controles en código cubren lo medible | Proyecto final, con evaluaciones |
| Segundo agente para el nivel PÚBLICO | Su flujo es predecible | Si aparecen tareas multipaso sin sesión |
| LLM local para datos sensibles | El historial compartido igual filtra datos; un 7B en CPU degrada al agente | Si una empresa exige que nada salga de su red |
| Redis, colas, varias copias de la API | No hay tráfico que lo pida | Ver `concurrencia_y_escalabilidad.md` §4 |
| Iframe para el widget | Choca con el bloqueo de cookies de terceros y complica tamaño y comunicación | Si una empresa exige aislamiento total |

## 7. Por qué esta arquitectura

| Decisión | Por qué |
|---|---|
| Dispatcher en código | Determinista, gratis y no se equivoca: el LLM no decide quién es el cliente |
| CLIENTE hereda PÚBLICO | Un cliente con sesión puede hacer todo lo que hace un anónimo, y más. Una sola FAQ. |
| Workflow para el nivel PÚBLICO | Preguntas predecibles: no necesitan un agente |
| Identidad por token de la empresa | Cléo no maneja contraseñas de deudores y no puede recibir el documento de nadie desde el chat |
| Conectores por tipo + configuración | Ninguna empresa está escrita en el código: Cléo es un producto, no un desarrollo a medida |
| Guardrails en código | Medibles y auditables; ningún monto llega sin respaldo |
| Capa de privacidad local | La nube nunca ve datos que identifiquen a alguien (Ley 29733) |
| Datos de la empresa leídos en vivo | La empresa es la fuente de verdad; Cléo nunca muestra un monto viejo |
