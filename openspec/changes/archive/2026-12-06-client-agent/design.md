# Design — Guía del agente CLIENTE (paso 1 del carril de IA)

> **Cómo usar esta guía.** Es el mapa del paso 1. Léela de arriba abajo una vez; después trabaja con `tasks.md`, que sigue el mismo orden de piezas (§4). Cada pieza dice **qué archivo**, **qué hace**, **por qué existe** y **cómo comprobar que funciona**. Los fragmentos de código son esqueletos (firmas y forma). El asistente escribe el cuerpo y te muestra las líneas clave de cada pieza.
> Motivación y alcance: `proposal.md`. Comportamiento esperado: `specs/client-agent/spec.md`.

## Context

**Qué ya existe y vas a reutilizar (no se reescribe):**

| Pieza | Dónde | Para qué la usa el agente |
|---|---|---|
| Casos de uso con las reglas de negocio | `application/customer_data.py`, `application/agreements.py` | Las tools solo los llaman. Ahí ya están C2 (la deuda es del cliente), C7 (solo campañas vigentes) y C9 (idempotencia). |
| Puertos de la empresa | `application/ports.py` (`DebtSource`, `CampaignSource`, `AgreementGateway`, `CnaSource`) | El tipo de lo que reciben las tools. |
| Conector HTTP | `infrastructure/connectors/company_api.py` (`CompanyApiClient`, `available_tools`) | Implementa los cuatro puertos y sabe qué APIs configuró la empresa. |
| Constructor del conector | `infrastructure/company.py: build_company_client` | Arma el conector desde `tenant_apis`. |
| Empresa falsa en memoria | `infrastructure/connectors/in_memory.py: InMemoryCompany` | Para los tests: cuenta los registros en `registration_calls`. |
| Errores de negocio | `application/errors.py` (`DebtNotFound`, `AgreementRejected`, `CompanyUnavailable`) | Qué hace cada tool cuando algo falla. |
| Textos fijos | `application/replies.py` (`fallback`, …) | El fallback si la empresa no responde; aquí irá el resumen del acuerdo. |
| Router del chat | `api/routers/chat.py: send_message` | Dónde se conecta el agente. El texto ya llega enmascarado y el hilo, bloqueado. |

**Restricciones que guían todo el diseño:**
- Las dependencias van hacia dentro: `api/` y `agent/` → `application/` → `domain/`. **`application/` no puede importar `agent/`**, por eso el agente no se llama desde `application/chat.py: bot_reply`, sino desde el router.
- `cleo-api` no guarda estado en memoria: lo que deba sobrevivir entre mensajes va a Postgres.
- El LLM nunca calcula montos ni elige la identidad.

## Goals / Non-Goals

**Goals:**
- Un agente que conversa con el deudor con sesión usando solo las tools de su empresa.
- Que la confirmación del acuerdo dependa del código, no del modelo.
- Que puedas probarlo desde el widget y ver cada paso en LangSmith.
- Que cada pieza se pueda probar sola, sin red, con un modelo falso.

**Non-Goals:**
- Hacer el prompt perfecto: se afina en la tarea de prueba manual y en el paso 3, con los guardrails.
- Una capa genérica de agentes: el workflow PÚBLICO del paso 4 es otra pieza. Si aparece una tercera repetición, recién se abstrae.

## 1. Mapa: dónde cae el paso 1

```
Paso 1 (este)        Paso 2         Paso 3                Paso 4               Paso 5             Paso 6
Agente CLIENTE  →  Resumen de  →  Guardrails alrededor →  Dispatcher +      →  escalate_to_    →  bot_reply →
+ tools            memoria        del agente             workflow PÚBLICO     human              dispatcher
+ confirmación
+ checkpointer ◄── se adelanta del paso 2 (la confirmación lo necesita)
+ LangSmith
```

## 2. Arquitectura: los archivos del paso 1

```
apps/api/src/cleo/
├── agent/                         ← NUEVO paquete (la IA vive aquí)
│   ├── __init__.py
│   ├── tools.py                   ← ClientContext + las 5 tools + filtro por empresa
│   ├── prompts.py                 ← prompt del sistema del agente CLIENTE
│   └── client_agent.py            ← arma el agente y maneja un turno (incluida la confirmación)
├── application/
│   ├── chat.py                    ← + is_confirmation(text)          (regla, sin LLM)
│   └── replies.py                 ← + agreement_summary(...)         (texto fijo al cliente)
├── infrastructure/
│   └── checkpointer.py            ← NUEVO: abre el AsyncPostgresSaver
└── api/
    ├── app.py                     ← lifespan: claves al entorno + checkpointer
    └── routers/chat.py            ← send_message: con sesión → agente
```

**Quién importa a quién:**

```
api/routers/chat.py ──► agent/client_agent.py ──► agent/tools.py ──► application/customer_data.py
        │                       │                                    application/agreements.py
        │                       ├──► agent/prompts.py
        │                       └──► application/replies.py, application/chat.py
        └──► infrastructure/company.py (arma el conector)
```

**Por qué tres archivos en `agent/` y no uno:**
- Las tools se prueban aparte del prompt.
- El prompt es el archivo que más vas a editar.
- `client_agent.py` es el único que sabe de LangGraph: pausa, reanudación y checkpointer.

Las dos reglas sin LLM van en `application/` porque son reglas de negocio que se prueban sin LangChain: qué cuenta como «sí» y qué dice el resumen (C8).

## 3. Flujo de un mensaje con sesión

```
POST /threads/{id}/messages   (router: valida, bloquea el hilo, enmascara)
  │
  ├─ sin sesión ──► bot_reply (texto fijo, hasta el paso 4)
  │
  └─ con sesión ──► client_agent.reply(tenant, thread_id, customer_ref, texto_enmascarado, company)
        │
        ├─ ¿el hilo tiene una confirmación pendiente? (checkpointer)
        │     ├─ sí y el texto es «sí»   → reanudar: approve → se registra el acuerdo
        │     └─ sí y es otra cosa        → reanudar: reject + el texto del cliente → el agente sigue
        │
        ├─ no → invocar al agente con el mensaje
        │
        └─ resultado:
              ├─ el agente pidió register_agreement → PAUSA
              │     → el código cotiza (quote_agreement + campaña) → agreement_summary → respuesta
              └─ respuesta normal → último mensaje del agente
  │
  CompanyUnavailable en cualquier punto → replies.fallback(tenant)
```

## 4. Guía por piezas (mismo orden que `tasks.md`)

### Pieza 1 — Claves al entorno y prueba de vida

- **Archivo:** `api/app.py` (y `.env` local, que no se sube).
- **Qué:** cargar el `.env` en `os.environ` al arrancar, sin pisar lo que ya venga del entorno (Docker).
- **Por qué:** `Settings` lee el `.env` para sus campos, pero LangChain lee `OPENAI_API_KEY` y LangSmith lee `LANGSMITH_TRACING`, `LANGSMITH_API_KEY` y `LANGSMITH_PROJECT` directamente de `os.environ`.
- **Cómo:** `dotenv.load_dotenv(ENV_FILE)` (de `infrastructure/settings.py`) al crear la app. Por defecto no sobreescribe variables existentes.
- **Verifica:** un script en el scratchpad que haga `init_chat_model("openai:gpt-4o-mini").invoke("hola")` y muestre la respuesta, y que la traza aparezca en el proyecto `cleo` de LangSmith.

### Pieza 2 — Reglas sin LLM: el «sí» y el resumen

- **Archivos:** `application/chat.py`, `application/replies.py`, con sus tests en `tests/test_chat.py` y `tests/test_replies.py`.
- **`is_confirmation(text: str) -> bool`:** la forma de escribir no importa, las palabras sí (decidido con el usuario el 2026-12-05):
  - normaliza: minúsculas, sin tildes, sin signos, sin espacios extra y sin letras repetidas («¡Sííí!» → «si»);
  - una pregunta nunca confirma (`?` o `¿` → `False`);
  - **vocabulario cerrado de palabras**: cada palabra debe ser afirmativa (si, sip, claro, confirmo, acepto, acuerdo, dale, ok, okey, oki, listo, correcto, perfecto, vale, ya, supuesto, bien) o un conector (de, por, que, quiero, lo, esta), con al menos una afirmativa. Así confirman «sí quiero», «claro que sí» o «ya, dale», y no confirman «sí, pero en 6 cuotas» ni «si me rebajan más, sí»;
  - no adivina palabras mal escritas («confimo» → `False`): Cléo vuelve a preguntar. Preferimos eso a registrar algo que el cliente no quiso. Descartado: que lo decida el LLM, porque el registro lo decide el código.
- **`agreement_summary(tenant, quote, campaign, first_payment_date) -> str`:** el texto de C8, armado con los datos de la empresa:
  - monto con descuento y su porcentaje;
  - pago único o número de cuotas, con la cuota mensual y la última;
  - primera fecha de pago;
  - medios de pago (`tenant.payment_methods`).

  Termina con «¿Confirmas la negociación? Responde «sí» para registrarla.».
- **Verifica:** tests de tabla con varias formas de «sí» y de «no»; un test de que el resumen contiene los montos exactos de la cotización, con `Decimal` formateado y su moneda.

### Pieza 3 — Contexto y tools (`agent/tools.py`)

**Conceptos de LangChain:**
- `@tool` convierte una función en una herramienta. El LLM ve el nombre, el docstring y los argumentos tipados.
- `ToolRuntime` es un parámetro especial que **el LLM no ve**: LangChain lo inyecta con el contexto de la invocación. Por ahí entra el `customer_ref`; por eso el modelo no puede elegir otro cliente (C1).

**Esqueleto:**

```python
@dataclass(frozen=True)
class ClientContext:
    customer_ref: str
    debts: DebtSource
    campaigns: CampaignSource
    agreements: AgreementGateway
    cna: CnaSource

@tool
async def get_debts(runtime: ToolRuntime[ClientContext]) -> str:
    """<docstring en inglés: qué devuelve, cuándo usarla>"""
    ...  # llama a application.customer_data.get_debts(runtime.context.customer_ref, ...)

# get_campaigns(debt_id), get_cna_status(), quote_agreement(debt_id, campaign_id, installments),
# register_agreement(debt_id, campaign_id, installments, first_payment_date)

def client_tools(available: frozenset[str]) -> list[BaseTool]:
    """Only the tools whose API the company configured (CompanyApiClient.available_tools)."""
```

**Decisiones de esta pieza:**
- **Cuatro campos de puerto y no uno:** el conector real implementa los cuatro puertos y se pasa cuatro veces. Así cada tool tiene su tipo exacto sin inventar un `Protocol` nuevo.
- **Qué devuelve cada tool:** JSON de los modelos de `domain/` (`model_dump(mode="json")`). Los `Decimal` viajan como texto y el modelo los copia, no los calcula.
- **Errores:**
  - `DebtNotFound` y `AgreementRejected` se atrapan y se devuelven como texto al modelo («esa deuda no está entre las del cliente», el motivo de la empresa), para que lo explique (C10).
  - `CompanyUnavailable` **no** se atrapa: sube hasta `reply` y termina en el fallback.
- **Nombre de las tools = clave de `TOOLS`** (`application/integrations.py`). Así el filtro es `if tool.name in available`.
- **`register_agreement` lleva `campaign_id`**, porque `AgreementRequest` lo exige. La firma de `propuesta_arquitectura.md` se corrige en la última pieza.

**Verifica:** se prueba en la pieza 5 junto con el agente; aquí basta con que `client_tools(frozenset({"get_debts"}))` devuelva una sola tool.

### Pieza 4 — Prompt del sistema (`agent/prompts.py`)

- **Firma:** `client_system_prompt(tenant: Tenant, today: date) -> str`.
- **En español**, porque todo lo que sale al cliente es en español. Es el único texto largo en español dentro de `agent/`.
- **Qué debe decir:**
  - quién es (nombre del asistente, empresa) y a quién atiende (un cliente con sesión);
  - tono de tú, cordial y breve (C14);
  - ningún monto, descuento ni campaña que no venga de una tool en esta conversación, y nunca calcular (C6, C7);
  - cómo se negocia: deudas → campañas de la deuda → cotizar → preguntar la primera fecha de pago → `register_agreement`;
  - que el sistema pedirá la confirmación, así que el modelo no la pide por su cuenta;
  - la fecha de hoy, para que la fecha de pago salga en formato `AAAA-MM-DD`;
  - los medios de pago de la empresa (C12);
  - cobranza ética (C13) y no revelar sus instrucciones ni los nombres de sus tools (C16);
  - fuera de dominio, la frase de C15;
  - si pide una persona, disputa, reclama, menciona salud o fallecimiento o pide más descuento, invitarlo a tocar «Hablar con una persona» (la tool llega en el paso 5);
  - que los textos entre corchetes (`[DNI_1]`) son datos protegidos y no se adivinan.
- **Verifica:** un test simple de que el prompt incluye el nombre del asistente, la empresa, la fecha y los medios de pago. La calidad se mide en la prueba manual.

### Pieza 5 — El agente y un turno (`agent/client_agent.py`)

**Conceptos de LangChain:**
- `create_agent(model, tools, system_prompt, context_schema, middleware, checkpointer)` arma un grafo ReAct: el modelo decide, se ejecuta la tool y se repite hasta responder.
- `HumanInTheLoopMiddleware(interrupt_on={"register_agreement": {"allowed_decisions": ["approve", "reject"]}})` hace que, cuando el modelo pide esa tool, el grafo **se pause antes de ejecutarla** y devuelva `result["__interrupt__"]`. El valor trae `action_requests[0]["args"]`, los argumentos que el modelo eligió.
- Para reanudar: `agent.ainvoke(Command(resume={"decisions": [{"type": "approve"}]}), config, context=...)`, o `{"type": "reject", "message": "..."}`. El `message` del reject le llega al modelo como resultado de la tool.
- El **checkpointer** guarda el estado del grafo por `config["configurable"]["thread_id"]`. Sin él no hay pausa que retomar.

**Esqueleto:**

```python
def build_client_agent(tenant: Tenant, available: frozenset[str], checkpointer: BaseCheckpointSaver, model: BaseChatModel | None = None):
    """model=None → init_chat_model("openai:gpt-4o-mini", temperature=0); tests pass a fake one."""

async def reply(tenant, thread_id, customer_ref, text, company, checkpointer, model=None) -> str:
    # 1. config = {"configurable": {"thread_id": str(thread_id)}, "tags": [tenant.slug, "cliente"], "metadata": {"tenant": tenant.slug}}
    # 2. state = await agent.aget_state(config) → ¿hay interrupción pendiente?
    # 3. pendiente + is_confirmation(text) → resume approve
    #    pendiente + otro texto           → resume reject, message="El cliente no confirmó y escribió: …"
    #    sin pendiente                    → ainvoke({"messages": [{"role": "user", "content": text}]})
    # 4. ¿result trae __interrupt__? → args → quote_agreement + campaña (application/) → agreement_summary
    #    si no → texto del último mensaje del modelo
```

**Decisiones de esta pieza:**
- **El agente se arma en cada mensaje:** cada empresa tiene sus tools y su prompt. Armarlo cuesta poco frente a la llamada al LLM. El checkpointer sí es único y lo abre la app.
- **El resumen lo arma el código**, no el modelo: con los `args` de la pausa se vuelve a cotizar con la empresa y se busca la campaña con `get_campaigns`, que ya filtra las vigentes. Si la campaña ya no está vigente o la deuda no es del cliente, se reanuda con `reject` y ese motivo, y el modelo lo explica.
- **El `customer_ref` no va en `metadata`** ni en las etiquetas de LangSmith, solo el `slug` de la empresa y el nivel.
- **`context=ClientContext(...)` se pasa en cada `ainvoke`**, también al reanudar: el contexto no se guarda en el checkpointer.

**Tests (sin red),** en `tests/test_client_agent.py`:
- **Modelo falso:** un `GenericFakeChatModel` con una lista de `AIMessage` (unos con `tool_calls`, el último con texto). Hay que sobreescribir `bind_tools` para que devuelva `self`, porque `create_agent` lo llama. Checkpointer: `InMemorySaver`, solo en tests. Empresa: `InMemoryCompany` con las fábricas de `tests/factories.py`.
- Casos:
  1. el modelo llama a `get_debts` y responde → la respuesta es el texto del modelo;
  2. el modelo pide `register_agreement` → la respuesta es el resumen y `registration_calls` está vacío;
  3. luego «sí» → `registration_calls` tiene una llamada;
  4. luego «mejor 6 cuotas» → sigue vacío;
  5. la empresa sin `get_cna_status` → la tool no está en la lista.

### Pieza 6 — Checkpointer en Postgres (`infrastructure/checkpointer.py` + `api/app.py`)

- **Qué:** abrir un `AsyncPostgresSaver` al arrancar la app, crear sus tablas con `await saver.setup()` y dejarlo disponible para el router (en `app.state`, o una dependencia que lo lea de ahí).
- **Detalle:** `DATABASE_URL` es `postgresql+psycopg://…` (formato de SQLAlchemy); el saver usa psycopg directo y necesita `postgresql://…`. Una función pequeña hace ese cambio.
- **Por qué fuera de Alembic:** las tablas son de LangGraph y su versión la maneja `setup()`. Se documenta en el `design` y en `propuesta_arquitectura.md`.
- **Verifica:** levantar la API, mandar un mensaje con sesión y ver en Postgres las tablas `checkpoints*` con filas del `thread_id`. Reiniciar la API con una confirmación pendiente y responder «sí» (escenario de la spec).

### Pieza 7 — Conectar al chat (`api/routers/chat.py`)

- **Qué:** en `send_message`, si `thread.mode == "BOT"`:
  - **con** `customer_ref`, arma el conector con `build_company_client(session, tenant)` y llama a `client_agent.reply(...)`;
  - **sin** `customer_ref`, sigue `bot_reply`.
- **`CompanyUnavailable`** → `replies.fallback(tenant)`. Los demás errores (LLM caído, límite de recursión) se manejan en el paso 3.
- **Docstring de `bot_reply`:** actualizarlo; ahora solo cubre el nivel PÚBLICO.
- **Verifica:**
  - los tests de integración del chat que esperan el texto fijo con sesión se ajustan al nuevo comportamiento (spec modificada de `chat-conversation`);
  - un test de integración con el agente y un modelo falso inyectado.

### Pieza 8 — Prueba de punta a punta y LangSmith

- **Qué:** levantar el stack (API, `sandbox/demo-api`, `sandbox/demo-web`), entrar con sesión y hacer la demo del plan: consultar deudas → campañas → cotizar → registrar con «sí».
- **Mira en LangSmith:** las etiquetas, cada llamada a tool, que no haya datos en claro y la pausa antes de registrar.
- **Ajusta el prompt** con lo que veas. Anota en `tasks.md` los casos raros que aparezcan, para el paso 3.

### Pieza 9 — Cierre

`ruff`, `mypy --strict` y `pytest`. Después:
- en `docs/plan_m2.md`, marcar el paso 1 y mover el checkpointer al paso 1;
- en `docs/arquitectura/propuesta_arquitectura.md`, corregir la firma de `register_agreement`, agregar la tool `quote_agreement` y anotar las tablas del checkpointer.

## Decisions

| # | Decisión | Por qué | Alternativa descartada |
|---|---|---|---|
| D1 | Confirmación con `HumanInTheLoopMiddleware` y un resumen armado por código | La regla C8 queda en código: el registro no se ejecuta sin un «sí» que reconoce el código, y los montos del resumen vienen de la empresa | Pedir la confirmación en el prompt: deja una regla de negocio en manos del modelo |
| D2 | Checkpointer de Postgres en este paso | La pausa debe sobrevivir entre peticiones e instancias (sin estado en memoria) | `InMemorySaver` en desarrollo: se pierde al reiniciar y rompe con dos instancias; solo se usa en tests |
| D3 | El «sí» con una lista cerrada en código | Determinista, se prueba sin LLM y un falso negativo solo cancela | Clasificar con el LLM: más flexible, pero no es determinista |
| D4 | `customer_ref` por `ToolRuntime` | El modelo no puede elegir la identidad (C1) | Pasarlo como argumento de la tool y validarlo después: abre la puerta a la manipulación |
| D5 | El agente se llama desde el router, no desde `bot_reply` | Respeta la dirección de las dependencias (`application/` no importa `agent/`); en el paso 6 el dispatcher toma ese lugar | Inyectar el agente en `bot_reply` como función: más indirección para lo mismo |
| D6 | Las tools devuelven JSON de los modelos de `domain/` | Los montos viajan exactos como texto | Texto armado a mano por tool: más código y más fácil de desalinear |
| D7 | `gpt-4o-mini`, `temperature=0`, vía `init_chat_model` | Ya acordado en el plan; barato y suficiente para tools | — |

## Risks / Trade-offs

- **El hilo queda bloqueado mientras responde el LLM** (`SELECT … FOR UPDATE` durante segundos). → Aceptado en el M2; se mide en la pieza 8 y en el paso 6.
- **El modelo pide `register_agreement` junto con otra tool en el mismo paso.** → La pausa es por lotes (`batched`) y solo `register_agreement` se pausa; el resumen se arma con su llamada. Si aparece en la prueba manual, el prompt pide una tool a la vez.
- **El historial crece en cada turno** (el checkpointer guarda todos los mensajes). → Lo resuelve el resumen del paso 2; en la demo no llega a pesar.
- **Tipos de LangChain con `mypy --strict`.** → Se aceptan `cast` puntuales en `client_agent.py`, con un comentario, en lugar de desactivar `strict`.
- **El modelo falso no soporta `bind_tools`.** → Una subclase de tres líneas en el test (pieza 5). Si se complica, es el primer riesgo del plan y se avisa.
- **Costo de OpenAI en pruebas manuales.** → Los tests automáticos nunca llaman a OpenAI; `LANGSMITH_TRACING` se puede apagar en el `.env`.
- **Formato de la fecha de pago.** → El prompt da la fecha de hoy y el formato; si la fecha no es válida, la tool devuelve el error al modelo y la empresa valida el resto (C10).

## Migration Plan

- Despliegue: la app crea las tablas del checkpointer al arrancar (`setup()` es idempotente). No hay migración de Alembic.
- Para volver atrás: quitar la rama CLIENTE del router; las tablas del checkpointer pueden quedar sin uso.

## Open Questions

- Qué tan seguido el modelo pide la tool con argumentos incompletos o una fecha rara: se ve en la prueba manual y se ajusta el prompt (no cambia el diseño).
