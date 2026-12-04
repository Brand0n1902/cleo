# Cléo — Stack tecnológico

> Complementa `propuesta_arquitectura.md`. Criterio: lo que se usa en producción real **para el tamaño de este problema**, no lo que usaría una empresa con 50 ingenieros.
> Versiones verificadas al 2026-12-03.

---

## 0. Resumen de decisiones

| Capa | Decisión |
|---|---|
| Backend | **Un backend: `cleo-api`** (FastAPI · Python 3.13 · uv · Pydantic v2). El backend de cada empresa es suyo y se integra por HTTP. |
| IA | LangChain `create_agent` + LangGraph + LangSmith · Presidio + spaCy |
| Widget | **Angular Elements** + `loader.js` liviano, en Shadow DOM |
| Plataforma | **Angular PWA**, pensada primero para el celular y completa en el escritorio |
| Estilos | Tailwind CSS v4 + Angular CDK/Aria · Atomic Design en `shared/ui` · diseño minimalista con modo claro y oscuro (`../diseno.md`) |
| Base de datos | PostgreSQL 17 + SQLAlchemy 2 (async) + Alembic |
| Contrato front ↔ back | OpenAPI generado por FastAPI → cliente TypeScript generado |
| Chat | `POST` + SSE (eventos de progreso y mensaje final ya validado) |
| Metodología | Clean Architecture pragmática, sin sobreingeniería (§7) |
| Idioma | Código en inglés · documentación y textos al cliente en español (§7.5) |
| Paquetes | uv (Python) · pnpm (JS) · Node 26 LTS |
| Calidad | ruff · mypy · pytest · ESLint · Prettier · Vitest · Playwright · k6 |
| Entorno | Docker Compose · GitHub Actions · pre-commit (con gitleaks) |

---

## 1. Backends: uno para Cléo, el de cada empresa es suyo

**Historia de la decisión:** al inicio se propuso Express (negocio) + FastAPI (IA). Se descartó: las reglas, los modelos y la validación de la identidad quedaban duplicados en dos servicios sin ningún motivo de arquitectura.

Después, Cléo pasó a ser **un producto** que usan distintas empresas. Ahí sí aparece una separación real, pero por **dueño**, no por lenguaje:

| Sistema | Dueño | Se comunica con Cléo por |
|---|---|---|
| `cleo-api` | Cléo | — |
| Backend de cada empresa | La empresa (cualquier lenguaje) | Token de identidad + sus APIs (`integraciones.md`) |

Dentro de Cléo hay **un solo backend**: separarlo en microservicios exigiría equipos, escalados o ciclos de despliegue distintos, y aquí no hay ninguno de los tres. Es un **monolito modular**: módulos bien separados que se pueden extraer si algún día hace falta.

---

## 2. Frontend: dos apps Angular

### 2.1 Por qué Angular

- Es muy común en banca y financieras de Perú y LatAm, el mercado de Cléo.
- Una sola tecnología para el widget y la plataforma.
- "Angular con TypeScript" es redundante: Angular solo funciona con TypeScript (v22 exige TypeScript 6).

### 2.2 Las dos apps

| App | Qué es | Particularidades |
|---|---|---|
| **widget** | Chat que se inserta en la web de cada empresa | Angular Elements (custom element `<cleo-chat>`), Shadow DOM, `loader.js` mínimo que carga el panel al hacer clic, URL con versión mayor. Ver `widget.md`. |
| **platform** | App de los asesores | PWA instalable (`@angular/pwa`, service worker). Diseño desde el celular (una vista a la vez) y escritorio completo (tres columnas, atajos de teclado). |

Las dos viven en **un workspace de Angular** (`apps/web`) con dos proyectos: una sola instalación de dependencias y la opción de compartir una librería cuando haga falta.

### 2.3 Estilo de Angular

| Tema | Decisión | Por qué |
|---|---|---|
| Versión | **Angular 22** (junio 2026; activa hasta junio 2027, LTS hasta junio 2028) | Última mayor; Angular pasó a un ciclo anual |
| Componentes | **Standalone** (sin `NgModule`) | Default actual |
| Reactividad | **Signals** (`signal`, `computed`, `resource`/`httpResource`). RxJS solo donde aporta: SSE y el interceptor HTTP. | Modelo actual |
| Detección de cambios | **Zoneless + OnPush** (default en apps nuevas). Además evita conflictos con la web de la empresa en el widget. | |
| Inputs/outputs | `input()`, `output()`, `model()` | |
| Control de flujo | `@if`, `@for`, `@switch` | |
| Formularios | **Reactive Forms** | Más material que Signal Forms |
| Estado | **Servicios con signals.** Nada de NgRx. | NgRx sería sobreingeniería aquí |
| SSR | **No** | Apps detrás de login o insertadas en otra web |

### 2.4 Tailwind

| Tema | Decisión |
|---|---|
| Versión | **Tailwind CSS v4** (configuración en CSS con `@theme`) |
| Tokens | Paleta azul, celeste y blanco (negro en oscuro), Inter y espaciados definidos una sola vez en `@theme`, según `../diseno.md` §9. En el widget, el color principal de cada empresa entra como variable CSS. |
| Condición | Las clases de Tailwind viven **dentro de los átomos**. Una page usa `<ui-button>`, no `class="px-4 py-2 …"`. |
| Comportamiento accesible | **Angular CDK / Aria** (diálogos, menús, foco) sin estilos, con Tailwind encima |
| Librería de componentes | **Sin Angular Material ni PrimeNG**: chocan con Tailwind y con los átomos propios |
| Formato | `prettier-plugin-tailwindcss` |
| Mobile first | Las clases base son para el celular; `md:` y `lg:` amplían al escritorio. Botones táctiles de al menos 44 px. |

---

## 3. Backend: `cleo-api`

| Tema | Decisión | Por qué |
|---|---|---|
| Python | **3.13** (no 3.14) | `presidio-analyzer` todavía declara `<3.14` |
| Framework | **FastAPI** + Uvicorn | Async y OpenAPI automático |
| Validación | **Pydantic v2** | El mismo que usa LangChain; valida también las respuestas de las APIs de cada empresa |
| Cliente HTTP | **httpx** (async) | Para los conectores, con timeout por tipo |
| Configuración | **pydantic-settings** + `.env`; empresas en `tenants/*.yaml` | Configuración tipada y validada al arrancar |
| Montos | **`Decimal`**, nunca `float`; string en el JSON, siempre con `currency` | |
| Agente | LangChain `create_agent` + LangGraph (checkpointer Postgres) + LangSmith | |
| Privacidad | Presidio + spaCy (`es_core_news_md`), en un hilo aparte | |
| Identidad del deudor | JWT de la empresa (HS256 con un secreto por empresa) | `integraciones.md` §3 |
| Sesión del asesor | Cookie `httpOnly` + `Secure` + `SameSite=Lax`; contraseñas con **Argon2** (`pwdlib`) | El token no va en `localStorage` |

### 3.1 Streaming vs. guardrail de salida

Si los tokens del LLM se envían a medida que se generan, el cliente vería un monto **antes** de que el guardrail lo valide. Por eso:
- **SSE** con eventos de **progreso**: `{"type": "status", "text": "Consultando tus deudas…"}`.
- El **mensaje final se envía completo**, ya validado y rehidratado: `{"type": "message", …}`.
- No se envían tokens sueltos del LLM.

Con mensajes cortos, la espera es de 2–4 s y el indicador de progreso la cubre.

---

## 4. Base de datos

| Tema | Decisión |
|---|---|
| Motor | **PostgreSQL 17** |
| Acceso | **SQLAlchemy 2.0** (async) + `psycopg` 3 (el mismo driver del checkpointer de LangGraph) |
| Migraciones | **Alembic**. Nunca `create_all()` en producción. |
| Esquemas | `cleo` (tablas de `propuesta_arquitectura.md` §5) y el del checkpointer, separados |
| Concurrencia | Candados por conversación, `UPDATE` condicionales y claves únicas (`concurrencia_y_escalabilidad.md`) |

Las deudas y campañas **no se guardan**: se leen de la API de cada empresa.

---

## 5. Repositorio y entorno

### 5.1 Estructura (monorepo modular, solo Cléo)

```
cleo/
├── apps/
│   ├── api/                 cleo-api · FastAPI · uv · pyproject.toml
│   └── web/                 Workspace Angular · pnpm
│       ├── projects/
│       │   ├── widget/      <cleo-chat> + loader.js
│       │   └── platform/    PWA de los asesores; public/ guarda logos, favicons e Inter (docs/diseno.md §8)
│       └── styles/tokens.css   Tokens de Tailwind (docs/diseno.md §9), compartidos por ambos proyectos
├── sandbox/                 Empresa de demostración "Cobranzas Demo"
│   ├── demo-api/            API simulada (FastAPI, un archivo, datos ficticios)
│   └── demo-web/            Web de demostración que inserta el widget
├── tenants/                 semilla de "Cobranzas Demo": cobranzas-demo.yaml + cobranzas-demo.faq.md
├── docs/
├── docker-compose.yml       db · api · web · demo-api · demo-web
├── .github/workflows/       api.yml · web.yml · sandbox.yml (uno por app, filtrado por ruta)
├── .pre-commit-config.yaml
├── .gitignore
├── .nvmrc                   Node 26 LTS exacto
└── .env.example
```

Reglas:
- `sandbox/` simula a una empresa externa: **no importa nada de `apps/`**. Solo habla con Cléo como lo haría cualquier cliente.
- Cada app tiene su propio manifiesto, su Dockerfile y su job de CI (filtrado por ruta).

### 5.2 Herramientas

| Tema | Decisión |
|---|---|
| Python | **uv** (`uv sync`, `uv run`, `uv.lock` en git) |
| JavaScript | **pnpm** (`pnpm-lock.yaml` en git) |
| Node | **Node 26 LTS** (la línea 26 pasó a LTS con la 26.13.0, en octubre de 2026; activa hasta octubre de 2027). Se fija la versión exacta en `.nvmrc` y el mínimo `>=26.13` en `engines`. Angular 22 la soporta. |
| Contenedores | **Docker Compose**: un solo comando levanta Cléo y la empresa de demostración. Las imágenes son de "producción": la API con Uvicorn y la plataforma compilada servida por Nginx, que redirige `/api` a la API (mismo origen). Para desarrollar: `docker compose up db` + `uv run` + `pnpm start` (con proxy de `/api`). |
| CI | **GitHub Actions**: un flujo por app (`api.yml`, `web.yml`), cada uno filtrado por la ruta de su app; lint → tipos → tests → build en cada PR y en `main` |
| Hooks locales | **pre-commit**: ruff, Prettier y `gitleaks` (el repo es público) |
| Carga | **k6** o Locust para la prueba de concurrencia |

---

## 6. Contrato entre frontend y backend

Pydantic es la **única fuente de verdad**:

```
Modelos Pydantic ──► openapi.json ──► openapi-generator (typescript-angular) ──► apps/web/projects/*/src/app/core/api/
```

- Se genera con `pnpm gen:api`. El código generado **no se edita a mano**.
- CI falla si el cliente generado no coincide con el `openapi.json` actual.

> **Pospuesto en el M2 (2026-12-04):** varias funciones de la plataforma se construyeron en paralelo, y un archivo generado común habría chocado entre ellas. Mientras tanto, cada feature declara a mano sus interfaces y llama a la API con `HttpClient`. El cliente generado se adopta al cerrar el M2 o en el proyecto final.

---

## 7. Metodología

### 7.1 Clean Architecture pragmática

Se toma **lo que da valor aquí**:

1. **La regla de dependencia:** las capas internas no conocen a las externas.
2. **Reglas de negocio aisladas y testeables** sin base de datos, sin FastAPI, sin LLM y sin la API de ninguna empresa.
3. **Puertos por tipo de integración:** el núcleo no sabe de qué empresa viene un dato ni cómo se obtuvo.

No se toma la ceremonia de libro: interfaces para todo, DTOs por capa, mappers entre cuatro modelos, *use case classes* con un solo `execute()`.

### 7.2 Backend: capas y archivos

```
apps/api/src/cleo/
├── domain/                  Modelo de Cléo. Solo Python + Decimal + Pydantic.
│   ├── collections.py       Debt, Campaign, AgreementRequest, AgreementQuote, Agreement, CnaStatus
│   └── tenant.py            Tenant, Support, BusinessHours, PaymentMethod, FaqEntry
├── application/             Casos de uso como FUNCIONES
│   ├── ports.py             Protocol: puertos de conectores (DebtSource, …) y bóveda
│   ├── customer_data.py     get_debts(), get_campaigns(), get_cna_status()
│   ├── agreements.py        quote_agreement(), register_agreement()  ← propiedad (C2) e idempotencia (C9)
│   ├── chat.py              mensajes del chat, derivación y bot_reply()  ← aquí se conecta la IA
│   ├── accounts.py          contraseñas y token de sesión; CurrentUser
│   ├── tenant_settings.py · integrations.py · dashboard.py · users.py · companies.py
│   ├── replies.py           respuestas fijas
│   └── errors.py
├── agent/                   (con el usuario) create_agent, workflow, tools, prompts
├── privacy.py               mask() / rehydrate()
├── guardrails.py            guardrail de entrada y de salida
├── infrastructure/
│   ├── db.py · models.py    engine, sesión y tablas SQLAlchemy (auditoría y borrado lógico)
│   ├── tenants.py           empresa desde la base; lectura del YAML para la semilla
│   ├── accounts.py · conversations.py · tenant_settings.py · integrations.py
│   │   · dashboard.py · users.py · companies.py      consultas de cada función
│   ├── vault.py             bóveda cifrada (Postgres y en memoria)
│   ├── company.py           build_company_client(session, tenant) desde tenant_apis
│   ├── connectors/
│   │   ├── company_api.py   cliente HTTP del contrato estándar, un endpoint por tool
│   │   └── in_memory.py     tests y demos
│   ├── seed.py              datos de prueba
│   └── settings.py          pydantic-settings
└── api/
    ├── deps.py              DbSession, SignedIn, require_roles(), TenantScope
    └── routers/             health · auth · chat (widget, público) · inbox · tenant_settings
                             · integrations · dashboard · users · companies
```

**Reglas de dependencia:**
1. `api/` y `agent/` → `application/` → `domain/`. Nunca al revés.
2. `domain/` no importa FastAPI, SQLAlchemy, LangChain ni httpx. Pydantic sí.
3. `application/` no importa `infrastructure/`: recibe repositorios y conectores por parámetro, tipados con los `Protocol` de `ports.py`. FastAPI los inyecta con `Depends`.
4. **La tool del agente y el endpoint de la plataforma llaman a la misma función de `application/`** (por ejemplo, la ficha del cliente y `get_debts` usan `get_debts()`).
5. El `customer_ref` entra solo por el token verificado (`api/deps.py`) o por `ToolRuntime` (`agent/`), nunca como parámetro que el usuario controle.

Ejemplo del tamaño esperado de un caso de uso:

```python
# application/agreements.py
async def register_agreement(
    tenant: Tenant,
    customer_ref: str,
    request: AgreementRequest,
    idempotency_key: str,
    debts: DebtSource,
    gateway: AgreementGateway,
    keys: IdempotencyRepository,
) -> Agreement:
    if previous := await keys.get(tenant.id, idempotency_key):
        return previous
    # The debt must belong to the token's customer (rule C2)
    customer_debts = await debts.list_for_customer(tenant, customer_ref)
    if request.debt_id not in {debt.id for debt in customer_debts}:
        raise DebtNotFound(request.debt_id)
    agreement = await gateway.register(tenant, customer_ref, request, idempotency_key)
    await keys.save(tenant.id, idempotency_key, agreement)
    return agreement
```

Una función, dependencias explícitas y las reglas de la empresa en la empresa. Sin clases `RegisterAgreementUseCase` ni `execute()`.

### 7.3 Reglas contra la sobreingeniería

Aplican al backend y al frontend. Si una revisión encuentra una de estas, se simplifica.

| # | Regla | En la práctica |
|---|---|---|
| 1 | **Un `Protocol` solo si hay dos implementaciones reales** | Dos casos lo cumplen: los **repositorios** (Postgres y en memoria para tests, como la bóveda) y los **puertos de conectores** (`company_api` e `in_memory`). Nada más: el LLM ya se cambia con `init_chat_model`. |
| 2 | **Casos de uso como funciones** | Una clase solo si guarda estado. Un `execute()` solitario es una función disfrazada. |
| 3 | **Un modelo por concepto, no uno por capa** | Si la respuesta de la API es igual al modelo de dominio, se reutiliza. Solo se mapea tabla ↔ dominio (en las consultas de `infrastructure/`) y API de la empresa ↔ dominio (en `connectors/company_api.py`). |
| 4 | **Sin clases base genéricas** | Nada de `BaseRepository[T]`, `BaseService` ni `BaseUseCase` |
| 5 | **Sin patrones "por si acaso"** | Factory, Strategy, Mediator, CQRS, event bus o Unit of Work propio (la sesión de SQLAlchemy ya lo es) solo con un segundo caso real |
| 6 | **Regla de tres** | Se duplica una vez; se abstrae a la tercera repetición |
| 7 | **Sin archivos ni carpetas vacíos** | Nada de `services/` o `utils/` "para cuando haga falta". Una carpeta con un solo archivo debería ser ese archivo. |
| 8 | **Sin configuración especulativa** | Ninguna variable de entorno, flag ni campo de YAML que hoy nadie use |
| 9 | **Comentarios solo para el porqué** | `# Mask here: the checkpointer persists messages before any middleware runs` sí; `# sum the amounts` no |
| 10 | **Frontend: un átomo nace cuando se reutiliza** | El HTML de una sola pantalla se queda en su organismo o page. Estado con servicios con signals. Una librería compartida entre widget y plataforma solo cuando un componente se repita en ambas. |

### 7.4 Frontend: Atomic Design acotado

Atomic Design se usa para la **UI reutilizable** de cada app; las funcionalidades se organizan **por dominio**.

```
apps/web/projects/platform/src/app/
├── core/                  auth.service, auth.guard, tenant-context (selector del owner), navigation (menú por rol)
├── shared/ui/             icon (Lucide); los átomos nacen cuando se reutilizan
├── layouts/shell/         menú lateral (escritorio) / barra inferior (celular), usuario, selector de empresa
└── features/
    ├── auth/login/
    ├── home/
    ├── tenant-dashboard/      /dashboard
    ├── advisor-inbox/         /bandeja (lista · conversación · ficha del cliente)
    ├── tenant-settings/       /empresa (perfil y chat · FAQ · medios de pago)
    ├── tenant-integrations/   /integraciones
    └── platform-admin/        /usuarios · /empresas

apps/web/projects/widget/src/
├── main.ts                <cleo-chat> con Angular Elements, en Shadow DOM
├── app/                   chat.service (estado, sondeo, token) · chat-widget (panel)
└── public/loader.js       script que pega la empresa
```

**Reglas de comunicación entre componentes:**

| Nivel | Puede | No puede |
|---|---|---|
| Átomo | `input()`, `output()`, tokens de Tailwind | Importar moléculas u organismos, inyectar servicios, hacer HTTP |
| Molécula | Componer átomos | Inyectar servicios de negocio |
| Organismo | Componer moléculas y átomos; estado de UI local | Llamar a la API |
| Layout | Estructura con `<ng-content>` | Lógica de negocio |
| Page | Inyectar servicios, leer signals, pasar datos hacia abajo y reaccionar a eventos | Estilos propios complejos |

- **Los datos bajan (inputs) y los eventos suben (outputs).** Solo las pages hablan con servicios.
- Se hace cumplir con **`eslint-plugin-boundaries`**.

### 7.5 Idioma y glosario

| Qué | Idioma | Ejemplo |
|---|---|---|
| Identificadores, archivos, carpetas, rutas de la API, tablas y columnas | **Inglés** | `register_agreement()`, `/api/chat/messages`, tabla `handoffs` |
| Nombres de las tools del agente | **Inglés** | `get_debts`, `escalate_to_human` |
| Comentarios, docstrings y commits (Conventional Commits) | **Inglés** | `feat: take handoff atomically` |
| Documentación interna (`docs/`, README) | **Español** | Este documento |
| Textos al cliente o al asesor: UI, respuestas del bot, system prompts, FAQ | **Español**, de tú (`../reglas_negocio.md` C14) | «Tu deuda actual es S/ 2812.50» |
| Rutas del navegador de la plataforma (las ve el asesor) | **Español** | `/bandeja`, `/conversacion/:id` |

**Glosario** (fuente única para traducir; un término nuevo se agrega aquí antes de usarlo en el código):

| Español | Código | Nota |
|---|---|---|
| empresa cliente de Cléo | `tenant` | |
| cliente / deudor | `customer` | El deudor de una empresa |
| referencia del cliente | `customer_ref` | Identificador opaco que entrega la empresa en el token |
| token de identidad | `identity token` | JWT emitido por la empresa |
| tipo de API / capacidad | `capability` | `debts`, `campaigns`, `agreements`, `cna` |
| conector · puerto | `connector` · `port` | Adaptador que traduce la API de una empresa |
| deuda | `debt` | |
| estado de la deuda: vencida · con acuerdo · pagada · judicial | `DebtStatus`: `OVERDUE` · `IN_AGREEMENT` · `PAID` · `JUDICIAL` | |
| negociación: en línea · con asesor · no disponible | `Negotiation`: `ONLINE` · `ADVISOR` · `NONE` | |
| campaña · pago único · en cuotas | `campaign` · `LUMP_SUM` · `INSTALLMENTS` | |
| cuota | `installment` | |
| negociación (acuerdo de pago registrado) · cotización | `agreement` · `agreement_quote` | Al cliente siempre se le dice **negociación**; en el código es `agreement` |
| vigencia | `valid_until` | |
| monto · descuento | `amount` · `discount` | |
| moneda: soles · dólares | `PEN` · `USD` | ISO 4217 |
| entidad de origen | `origin_entity` | Banco que cedió la deuda |
| CNA (constancia de no adeudo) · original · duplicado · etapa | `cna` · `ORIGINAL` · `DUPLICATE` · `stage` | |
| tipo de documento: DNI · carné de extranjería · RUC · pasaporte | `DNI` · `FOREIGN_ID` · `RUC` · `PASSPORT` | Para el detector de privacidad |
| conversación · mensaje · número de orden | `thread` · `message` · `seq` | |
| usuario de la plataforma · credenciales (login) · rol de un usuario | `user` · `credential` · `user_role` | Tablas `users`, `credentials`, `user_roles` |
| rol: owner · administrador · supervisor · asesor | `OWNER` · `ADMIN` · `SUPERVISOR` · `ADVISOR` | `OWNER` es del equipo de Cléo (sin empresa) |
| tipo de documento (catálogo) | `document_type` | Tabla `document_types` |
| API de la empresa · pública · privada | `tenant_api` · `PUBLIC` · `PRIVATE` | Una por tool de Cléo |
| pregunta frecuente · medio de pago | `faq_entry` · `payment_method` | |
| creado · modificado · borrado (auditoría) | `created_at` · `modified_at` · `deleted_at` | Borrado lógico: se llena `deleted_at` |
| modo de la conversación: bot · asesor · cerrada | `ThreadMode`: `BOT` · `ADVISOR` · `CLOSED` | |
| autor: cliente · bot · asesor · sistema | `Author`: `CUSTOMER` · `BOT` · `ADVISOR` · `SYSTEM` | |
| asesor humano | `advisor` | **No `agent`**: `agent` es el agente de IA |
| supervisor | `supervisor` | Después del M2 |
| derivar a un humano | `escalate_to_human` | |
| derivación · en vivo · pedido de contacto | `handoff` · `LIVE` · `CALLBACK` | |
| tomar un caso | `take_handoff` | |
| estado de la derivación: en espera · tomada · devuelta a Cléo · cerrada | `HandoffStatus`: `WAITING` · `TAKEN` · `RETURNED` · `CLOSED` | |
| resultado: resuelto · acuerdo registrado · sin respuesta · otro canal | `HandoffOutcome`: `RESOLVED` · `AGREEMENT_REGISTERED` · `NO_RESPONSE` · `OTHER_CHANNEL` | |
| disponible (asesor) | `is_available` | |
| nota interna · respuesta predefinida | `handoff_note` · `canned_reply` | |
| clave de idempotencia | `idempotency_key` | |
| enmascarar · rehidratar · bóveda | `mask` · `rehydrate` · `vault` | |
| nivel PÚBLICO · nivel CLIENTE | `PUBLIC` · `CUSTOMER` | Niveles del dispatcher |
| FAQ · buscar en la FAQ | `faq` · `search_faq` | |
| plataforma · widget · empresa de demostración | `platform` · `widget` · `sandbox` | |

---

## 8. Calidad y pruebas

| Área | `apps/api` | `apps/web` |
|---|---|---|
| Formato | `ruff format` | Prettier + `prettier-plugin-tailwindcss` |
| Lint | `ruff check` | ESLint (`angular-eslint`) + `eslint-plugin-boundaries` |
| Tipos | `mypy --strict` en `domain/` y `application/` | `strict: true` |
| Unitarias | `pytest`: dominio, mapeo de conectores, guardrails, privacidad | Vitest |
| Integración | `pytest` + `httpx` contra FastAPI, Postgres de prueba y la API simulada | — |
| Concurrencia | Tests de los choques de `concurrencia_y_escalabilidad.md` §3; prueba de carga con k6 | — |
| E2E | — | Playwright: widget en la web de demostración → consultar deuda → registrar acuerdo → derivar → el asesor responde en la plataforma |
| Evaluación del LLM | Datasets y evaluadores en LangSmith (proyecto final) | — |

---

## 9. Hoja de ruta

Ver `../producto.md` §6. Orden y avance de la entrega M2: `../plan_m2.md`.

---

## 10. Decisiones

| # | Decisión | Estado |
|---|---|---|
| T1 | Un solo backend para Cléo (se descartó Express + FastAPI) | ✅ |
| T2 | Angular para el widget y la plataforma | ✅ |
| T3 | Código en inglés; documentación y textos al cliente en español | ✅ |
| T4 | No enviar tokens del LLM en streaming (§3.1) | ✅ |
| T5 | Python 3.13, Node 26 LTS, Angular 22, Tailwind v4, Postgres 17 | ✅ |
| T6 | Este repo contiene solo Cléo como producto; cada empresa es un cliente con su configuración | ✅ |
| T7 | Widget con Angular Elements + `loader.js` liviano, en Shadow DOM | ✅ |
| T8 | Plataforma como PWA, mobile first y escritorio completo | ✅ |
| T9 | Conectores por tipo con mapeo declarativo; `Protocol` también para sus puertos | ✅ |
| T10 | Concurrencia resuelta con Postgres; sin Redis hasta que una métrica lo pida | ✅ |
