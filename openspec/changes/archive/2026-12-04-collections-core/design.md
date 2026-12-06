# Design

## Context

Después de `bootstrap-repo`, `apps/api/src/cleo/` solo tiene `api/` (app y health) e `infrastructure/` (settings y engine). No existen `domain/` ni `application/`. Postgres, Docker Compose y la CI ya funcionan. El modelo de cobranza y las reglas están en `docs/reglas_negocio.md` (§2 y §4); los conectores y la configuración por empresa, en `docs/arquitectura/integraciones.md`. Motivación y alcance: ver `proposal.md`.

Quien consumirá este cambio son las tools del agente, que se escriben con el usuario: cada tool será un adaptador de pocas líneas que llama a una función de `application/`.

## Goals / Non-Goals

**Goals:**
- Que una tool pueda hacer `await get_debts(customer_ref, company)` y recibir deudas del modelo de Cléo, o un error tipado que pueda convertir en una respuesta segura.
- Que la demo tenga una empresa real por HTTP, con datos que cubran todos los casos y que funcione cualquier día.

**Non-Goals:**
- No decidir nada de la IA: firmas de tools, prompts o cómo el agente usa los errores.
- No guardar nada de la empresa en la base de Cléo (deudas, campañas ni acuerdos).

## Decisions

### Modelo (`domain/`)

- **Pydantic con `frozen=True`** para `Debt`, `Campaign`, `Agreement`, `AgreementRequest`, `CnaStatus` y `CnaStage`, más los enums `Currency`, `DebtStatus`, `Negotiation`, `CampaignKind` y `CnaKind`. Pydantic valida las respuestas de la empresa sin una capa de mapeo aparte (regla 3 de §7.3: un modelo por concepto).
- **Montos `Decimal` con moneda en cada entidad que tiene montos** (`Debt`, `Campaign`, `Agreement`, el pago de la constancia), para que ningún monto viaje sin su moneda.
- `Campaign.is_active(today)` es la única regla que vive en el dominio: la vigencia.

### Funciones de negocio (`application/`)

- **`errors.py`:** `DebtNotFound`, `AgreementRejected(code, message)` y `CompanyUnavailable`. Son los únicos errores que verá una tool.
- **`ports.py`:** `DebtSource`, `CampaignSource`, `AgreementGateway`, `CnaSource`. Un puerto por tipo, porque en el producto cada empresa puede no tener todos (por ejemplo, sin constancia).
- **`customer_data.py`:** `get_debts`, `get_campaigns` (comprueba la propiedad con `DebtSource` y filtra por `is_active(today)`) y `get_cna_status`. `today` entra como parámetro con valor por defecto, para que los tests no dependan del reloj.
- **`agreements.py`:** `register_agreement` comprueba la propiedad y llama al gateway con una **clave de idempotencia determinista**: SHA-256 de `customer_ref` + deuda + campaña + cuotas + fecha. *Alternativa:* una tabla de claves en Postgres; no aporta nada en el M2, porque un mismo acuerdo repetido siempre produce la misma clave y la empresa ya deduplica por ella.
- **Las funciones reciben los puertos ya construidos para una empresa**, sin parámetro `tenant`. Con una sola empresa en el M2 no hace falta, y en el producto quien construye el adaptador ya sabe de qué empresa es.

### Adaptadores (`infrastructure/connectors/`)

- **`company_api.py` (`CompanyApiClient`):** una sola clase que cumple los cuatro puertos de forma estructural (no hereda de nada). Usa `httpx.AsyncClient` por petición, con `base_url`, timeout y el encabezado `X-Api-Key`.
  - `TimeoutException`, errores de conexión, 5xx y respuestas que no validan → `CompanyUnavailable`.
  - 404 en una deuda → `DebtNotFound`.
  - 409 y 422 al registrar → `AgreementRejected` con el `code` y el `message` de la empresa.
  - El registro no se reintenta.
  - *Alternativa:* un cliente HTTP compartido; mejor para volumen, innecesario hoy.
- **`in_memory.py` (`InMemoryCompany`):** la misma interfaz con datos en diccionarios, para los tests de `application/`. Es la segunda implementación real que justifica los `Protocol`.

### Configuración de la empresa

- **Subconjunto del M2** del formato de `integraciones.md` §2: `id`, `display_name`, `assistant_name`, `timezone`, `support` (horario, teléfono, WhatsApp, correo, contacto judicial), `payment_methods`, `faq_file` y `connector` (`base_url_env`, `api_key_env`, `timeout_seconds`). No se incluyen `widget`, `identity`, `limits` ni el mapeo por tipo: nadie los usa todavía (regla 8 de §7.3).
- **La URL también va por variable de entorno**, no solo la API key: en Compose la empresa es `http://demo-api:8100` y en desarrollo `http://localhost:8100`. La URL es del despliegue, no de la empresa.
- **`domain/tenant.py`** define el modelo (Pydantic); **`infrastructure/tenants.py`** lee el YAML (`pyyaml`), resuelve las variables de entorno y verifica la FAQ. La ruta del archivo viene de `TENANT_CONFIG_PATH` en `Settings`.
- **Arranque rápido con fallo temprano:** la app carga la configuración en su `lifespan`; si falla, Uvicorn no arranca y el log muestra el campo o la variable que falta, nunca el valor de un secreto.
- **`infrastructure/company.py`:** `build_company_client(tenant)` devuelve el `CompanyApiClient` listo. Es lo que usarán las tools.

### Empresa de demostración (`sandbox/demo-api/`)

- **Un FastAPI en `main.py`**, con su propio `pyproject.toml` (uv), `Dockerfile` y tests. No importa nada de `apps/`: habla con Cléo solo por HTTP.
- **Contrato estándar** (mismos campos que el modelo de Cléo):
  - `GET /customers/{ref}/debts`
  - `GET /customers/{ref}/debts/{debt_id}/campaigns`
  - `GET /customers/{ref}/cna`
  - `POST /customers/{ref}/agreements` con el encabezado `Idempotency-Key`
- **Datos en memoria con fechas relativas** al arranque (`date.today()`), para que las campañas vigentes lo estén cualquier día. Los acuerdos se guardan en memoria: se pierden al reiniciar la empresa, lo cual es aceptable para una demo.
- **La empresa valida y calcula:** la cuota es `discounted_amount / installments` redondeada al céntimo; la última cuota absorbe la diferencia, y la respuesta informa la cuota regular. Errores con `{"detail": {"code", "message"}}` en español, de tú.
- **`customer_ref` opacos** con forma de UUID, fijos en los datos, para que la demo use siempre los mismos clientes.
- **Compose:** servicio `demo-api` (puerto 8100, `DEMO_API_KEY`). La API de Cléo recibe `TENANT_CONFIG_PATH`, `COBRANZAS_DEMO_API_URL=http://demo-api:8100` y `COBRANZAS_DEMO_API_KEY`. La imagen de la API copia `tenants/`.

### Pruebas

- `application/` contra `InMemoryCompany` (propiedad, vigencia, idempotencia, rechazo).
- `CompanyApiClient` contra `httpx.MockTransport` (éxito, timeout, 5xx, 404, 409/422, respuesta inválida, encabezados).
- La configuración: el YAML incluido es válido; campo ausente, variable ausente y FAQ inexistente fallan con un mensaje claro.
- El sandbox: autenticación, contrato, cada validación de acuerdos e idempotencia.
- **Contrato de punta a punta** (`tests/integration/`): `CompanyApiClient` contra la API de demostración real. Se ejecuta cuando `COBRANZAS_DEMO_API_URL` está definida y se omite si no, para que la CI de la API no dependa del sandbox.

## Risks / Trade-offs

- [El contrato estándar y la API de demostración podrían desalinearse] → El test de contrato de punta a punta se ejecuta en la verificación final con Compose.
- [Los acuerdos de la demo se pierden al reiniciar `demo-api`] → Aceptable; el guion de la demo lo tiene en cuenta (reiniciar antes de grabar deja los datos limpios).
- **Encontrado al implementar:** Nginx (servicio `web`) resolvía la IP de la API solo al arrancar; al recrear el contenedor de la API, la web respondía 502. Se agregó el DNS de Docker (`resolver 127.0.0.11 valid=10s`) y `proxy_pass` con variable para que vuelva a resolver el nombre.
- [`httpx.AsyncClient` por petición] → Un poco más de latencia por conexión; irrelevante con el tráfico del M2.
- [La clave de idempotencia depende solo de los datos] → Si el mismo cliente quisiera dos acuerdos idénticos, el segundo devolvería el primero; no puede pasar, porque la empresa no permite dos acuerdos vigentes sobre la misma deuda.

## Migration Plan

No hay migraciones de base de datos. Para deshacer el cambio basta con quitar los archivos nuevos, el servicio `demo-api` de Compose y las variables nuevas.
