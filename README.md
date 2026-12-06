# Cléo

**Asistente de atención al cliente para empresas de cobranza.** Proyecto integrador M2 · Ingeniería de Inteligencia Artificial.

> Estado: **M2 completo** (entrega 2026-12-07). La plataforma de la empresa (acceso por roles, «Mi empresa», «Integraciones», «Bandeja», «Dashboard», «Usuarios», «Empresas»), el widget con la web de demostración y la IA: guardrails y privacidad en el flujo, dispatcher, workflow PÚBLICO, agente CLIENTE con tools, memoria con resumen, derivación a una persona y trazas en LangSmith. Orden y avance: [`docs/plan_m2.md`](docs/plan_m2.md).

## Qué es

Cada empresa de cobranza inserta Cléo en su web como un **widget de chat** y lo conecta a sus propias APIs.

- **Sin sesión**, el deudor resuelve dudas desde la FAQ de la empresa (registro, acceso, cómo pagar).
- **Con sesión**, consulta sus deudas, campañas de descuento y constancia de no adeudo, y **registra un acuerdo de pago** con confirmación explícita.
- Si hace falta una persona, un asesor **continúa el mismo chat** desde la **plataforma de Cléo** (PWA, mobile first y escritorio completo).

## Cómo funciona

- **Arquitectura híbrida:** un dispatcher en código decide el nivel de cada mensaje. Sin sesión atiende un workflow predecible; con sesión, un agente ReAct (LangGraph) con tools.
- **Integración por configuración:** cada empresa registra sus APIs por tipo (deudas, campañas, acuerdos, constancia) y cómo se mapean sus campos. Ninguna empresa está escrita en el código.
- **Identidad segura:** la web de la empresa emite un token firmado de corta duración. El cliente nunca sale de lo que escribe en el chat.
- **Privacidad:** los datos personales se enmascaran localmente (Presidio + spaCy) antes de llegar al LLM (Ley 29733).
- **Guardrails en código:** ningún monto sin respaldo de una tool, cobranza ética, solo campañas vigentes.
- **Concurrencia y escala:** API sin estado en memoria; un mensaje a la vez por conversación, acuerdos sin duplicados y casos que no pueden tomar dos asesores, todo con PostgreSQL.

## Arquitectura

![Arquitectura de Cléo en el M2: la web de la empresa, cleo-api con guardrails, dispatcher, workflow PÚBLICO y agente CLIENTE, la plataforma de los asesores, PostgreSQL, OpenAI y LangSmith](docs/arquitectura/cleo_arquitectura.svg)

Cómo leerlo:

1. **Entrada.** Cada mensaje del widget pasa por el candado de su conversación y por el guardrail de entrada, que enmascara los datos personales antes de cualquier LLM.
2. **Dispatcher.** Decide en código: con un token válido de la empresa atiende el **agente CLIENTE**; sin token, el **workflow PÚBLICO**.
3. **Workflow PÚBLICO.** El LLM solo clasifica el mensaje y el código responde: textos fijos o la FAQ de la empresa tal cual.
4. **Agente CLIENTE.** Consulta las APIs de la empresa con tools y conversa; cada respuesta pasa por el guardrail de salida antes de llegar al cliente.
5. **Derivación.** Desde cualquier camino el chat puede pasar a un asesor, que lo continúa en la plataforma.

El detalle y las decisiones están en [`docs/arquitectura/propuesta_arquitectura.md`](docs/arquitectura/propuesta_arquitectura.md). El diagrama se edita en [`cleo_arquitectura.excalidraw`](docs/arquitectura/cleo_arquitectura.excalidraw) (excalidraw.com → *Open*).

## Stack

FastAPI · Python 3.13 · LangChain + LangGraph + LangSmith · Presidio + spaCy · PostgreSQL 17 · Angular 22 (widget con Angular Elements y plataforma PWA) · Tailwind CSS v4 · Docker Compose · GitHub Actions.

## Cómo levantar el proyecto

**Requisitos:** Node 26 LTS (≥ 26.13, versión exacta en `.nvmrc`), pnpm 12, uv y Docker con Compose. Tu usuario debe poder usar Docker sin `sudo` (grupo `docker`).

### Todo con Docker

```sh
docker compose up --build
```

- Plataforma: http://localhost:8080
- Estado de la API: http://localhost:8080/api/health
- API de la empresa de demostración ("Cobranzas Demo"): http://localhost:8100/docs
- Web de la empresa de demostración, con el chat de Cléo: http://localhost:8090

Al arrancar, la API migra la base y carga los datos de prueba (si no existen). Usuarios de la plataforma, todos con la contraseña de desarrollo `cleo-demo-2026` (o la de `DEMO_USERS_PASSWORD`):

| Usuario | Rol | Qué ve |
|---|---|---|
| `owner@cleo.example` | Owner (equipo de Cléo) | Todas las empresas, con un selector de empresa |
| `admin@cobranzasdemo.example` | Administrador | Dashboard, Bandeja, Mi empresa, Integraciones, Usuarios |
| `supervisor@cobranzasdemo.example` | Supervisor | Dashboard y Bandeja |
| `asesor@cobranzasdemo.example` | Asesor | Bandeja |

La sesión de la plataforma es una cookie firmada con `SESSION_SECRET` (en producción, define tu propio valor y `SESSION_COOKIE_SECURE=true`).

### El chat del deudor (widget)

Abre http://localhost:8090 y toca la burbuja de abajo a la derecha. Sin sesión, Cléo atiende en el nivel público. Para el nivel cliente, elige un cliente de prueba en «Ingresa a tu cuenta» (login simulado): la web pide a `demo-api` un token de identidad (`POST /cleo/token`) y el widget lo envía con cada mensaje. «Cerrar sesión» llama a `Cleo.reset()` y el chat empieza de cero.

El nombre de la empresa, el del asistente y el color del chat salen de la configuración de la empresa en la plataforma. Una empresa instala el widget con una línea (detalle en [`docs/arquitectura/widget.md`](docs/arquitectura/widget.md)):

```html
<script src="http://localhost:8080/widget/loader.js" data-tenant="cobranzas-demo" async></script>
```

### Dar de alta una empresa nueva

1. Entra a la plataforma como owner (`owner@cleo.example`; contraseña de desarrollo `cleo-demo-2026`, o la de `DEMO_USERS_PASSWORD`).
2. En «Empresas», «Nueva empresa»: nombre y dirección (`slug`, sale del nombre). Empieza con el asistente «Cléo», zona `America/Lima` y horario de lunes a viernes de 09:00 a 18:00.
3. Pulsa «Crear administrador»: se abre «Usuarios» con esa empresa elegida. Ese administrador entra, configura «Mi empresa» y crea a sus supervisores y asesores.

Los owners (equipo de Cléo) se gestionan en «Usuarios» → «Equipo de Cléo». Desactivar un usuario o una empresa es un borrado lógico: deja de poder entrar al instante.

### Empresa de demostración: clientes de prueba

Todos los datos son ficticios y las fechas se calculan al arrancar `demo-api`, así que las campañas vigentes lo están cualquier día. Para volver a los datos iniciales: `docker compose restart demo-api`.

| `customer_ref` | Caso |
|---|---|
| `3f2a6c1e-0001-4a8b-9c10-000000000001` | Una deuda en soles con dos campañas vigentes (pago único y hasta 6 cuotas) |
| `3f2a6c1e-0002-4a8b-9c10-000000000002` | Dos deudas: una con acuerdo vigente y otra en dólares con campaña |
| `3f2a6c1e-0003-4a8b-9c10-000000000003` | Deuda en proceso judicial |
| `3f2a6c1e-0004-4a8b-9c10-000000000004` | Deuda pagada, con un duplicado de la constancia pendiente de pago |
| `3f2a6c1e-0005-4a8b-9c10-000000000005` | Deuda con campaña que solo se negocia con un asesor |
| `3f2a6c1e-0006-4a8b-9c10-000000000006` | Deuda cuya campaña ya venció |

Ejemplo:

```sh
curl -H "X-Api-Key: demo-api-key-change-me" \
  http://localhost:8100/customers/3f2a6c1e-0002-4a8b-9c10-000000000002/debts
```

Los valores por defecto coinciden con `.env.example`; un archivo `.env` en la raíz los reemplaza. Es el **único** `.env` del repo: lo leen Docker Compose y la API en modo desarrollo. Copia la plantilla con `cp .env.example .env` y agrega ahí tus claves de OpenAI y LangSmith.

Si el puerto 5432 ya está ocupado por otro Postgres, define otro en `.env` (por ejemplo `DB_PORT=55432`) y usa ese mismo puerto en el `DATABASE_URL` del modo desarrollo.

### Modo desarrollo

```sh
docker compose up -d db                      # solo la base de datos

cd apps/api                                  # lee el .env de la raíz (DATABASE_URL apunta a localhost)
uv sync
uv run alembic upgrade head
uv run python -m cleo.infrastructure.seed   # "Cobranzas Demo", sus usuarios y sus APIs (si no existen)
uv run uvicorn cleo.api.app:app --reload     # http://localhost:8000/api/health

cd apps/web                                  # en otra terminal
pnpm install
pnpm start                                   # http://localhost:4200 (redirige /api a la API local)
```

La semilla registra las APIs de "Cobranzas Demo" con `COBRANZAS_DEMO_API_URL`: `http://localhost:8100` en modo desarrollo y `http://demo-api:8100` dentro de Docker. Como ambos modos comparten la base, si cambias de modo actualiza la URL en «Integraciones» (o vuelve a subir el JSON).

### Calidad

```sh
# apps/api
uv run ruff check && uv run ruff format --check && uv run mypy && uv run pytest

# apps/api, contrato contra la empresa de demostración (con docker compose levantado)
COBRANZAS_DEMO_API_URL=http://localhost:8100 COBRANZAS_DEMO_API_KEY=demo-api-key-change-me uv run pytest tests/integration

# sandbox/demo-api
uv run ruff check && uv run mypy && uv run pytest

# apps/web
pnpm lint && pnpm format:check && pnpm test && pnpm build

# Hooks antes de cada commit (una sola vez, desde la raíz)
uvx pre-commit install
```

## Documentación

| Tema | Documento |
|---|---|
| Producto, actores, hoja de ruta y métricas | [`docs/producto.md`](docs/producto.md) |
| Plan y avance de la entrega M2 | [`docs/plan_m2.md`](docs/plan_m2.md) |
| Reglas de negocio | [`docs/reglas_negocio.md`](docs/reglas_negocio.md) |
| Sistema de diseño | [`docs/diseno.md`](docs/diseno.md) |
| Arquitectura general | [`docs/arquitectura/propuesta_arquitectura.md`](docs/arquitectura/propuesta_arquitectura.md) |
| Integraciones con cada empresa | [`docs/arquitectura/integraciones.md`](docs/arquitectura/integraciones.md) |
| Widget | [`docs/arquitectura/widget.md`](docs/arquitectura/widget.md) |
| Concurrencia y escalabilidad | [`docs/arquitectura/concurrencia_y_escalabilidad.md`](docs/arquitectura/concurrencia_y_escalabilidad.md) |
| Privacidad y guardrails | [`docs/arquitectura/privacidad_y_guardrails.md`](docs/arquitectura/privacidad_y_guardrails.md) |
| Stack, estructura y convenciones | [`docs/arquitectura/stack_tecnologico.md`](docs/arquitectura/stack_tecnologico.md) |
| Dudas abiertas | [`docs/dudas_pendientes.md`](docs/dudas_pendientes.md) |

## Datos

Todos los datos del repositorio son **ficticios**. La empresa de demostración, "Cobranzas Demo", no existe.
