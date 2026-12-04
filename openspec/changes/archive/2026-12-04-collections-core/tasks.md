# Tasks

## 1. Modelo de cobranza (`domain/`)

- [x] 1.1 Crear `domain/collections.py` con los enums (`Currency`, `DebtStatus`, `Negotiation`, `CampaignKind`, `CnaKind`) y los modelos inmutables `Debt`, `Campaign` (con `is_active(today)`), `AgreementRequest`, `Agreement`, `CnaStage`, `CnaPayment` y `CnaStatus`, con montos `Decimal` y moneda; verificar con tests que rechazan una deuda sin moneda o con un monto no numérico y que `is_active` respeta el límite del día
- [x] 1.2 Crear `domain/tenant.py` con el modelo de configuración del M2 (`Tenant`, `Support`, `BusinessHours`, `PaymentMethod`, `ConnectorSettings`); verificar con mypy estricto

## 2. Funciones de negocio (`application/`)

- [x] 2.1 Crear `application/errors.py` (`DebtNotFound`, `AgreementRejected(code, message)`, `CompanyUnavailable`) y `application/ports.py` (`DebtSource`, `CampaignSource`, `AgreementGateway`, `CnaSource`); verificar con mypy estricto
- [x] 2.2 Crear `infrastructure/connectors/in_memory.py` (`InMemoryCompany`, que cumple los cuatro puertos); verificar con mypy que satisface cada `Protocol`
- [x] 2.3 Implementar `application/customer_data.py` (`get_debts`, `get_campaigns` con propiedad y vigencia, `get_cna_status`); verificar con tests contra `InMemoryCompany` que cubren los escenarios de `specs/company-data-access/spec.md` (deudas, sin deudas, deuda ajena, campaña vencida filtrada, constancia con y sin tipo)
- [x] 2.4 Implementar `application/agreements.py` (`register_agreement` con propiedad y clave de idempotencia determinista); verificar con tests de los escenarios de `specs/agreement-registration/spec.md` (aceptado, deuda ajena sin llamar al gateway, misma clave para los mismos datos, clave distinta con otras cuotas, rechazo propagado)

## 3. Conector HTTP

- [x] 3.1 Agregar `httpx` a las dependencias de la API e implementar `infrastructure/connectors/company_api.py` (`CompanyApiClient`); verificar con tests sobre `httpx.MockTransport`: éxito por cada operación, envío de `X-Api-Key` e `Idempotency-Key`, timeout y 5xx → `CompanyUnavailable`, respuesta sin moneda → `CompanyUnavailable`, 404 → `DebtNotFound`, 409/422 → `AgreementRejected` con el mensaje de la empresa, y una sola petición de registro cuando la empresa falla

## 4. Configuración de la empresa

- [x] 4.1 Crear `tenants/cobranzas-demo.yaml` con datos ficticios (dominios `.example`, bancos y billeteras con "Demo" en el nombre) y `tenants/cobranzas-demo.faq.md` con 10–15 preguntas de tú (registro, acceso, recuperar contraseña, cómo pagar, horarios, constancia de no adeudo, derivación a una persona, datos personales); verificar que ninguno menciona empresas reales
- [x] 4.2 Agregar `pyyaml`, `TENANT_CONFIG_PATH` en `Settings` e implementar `infrastructure/tenants.py` (lee el YAML, resuelve las variables de entorno, verifica la FAQ) e `infrastructure/company.py` (`build_company_client`); verificar con tests de los escenarios de `specs/tenant-configuration/spec.md` (YAML incluido válido, `payment_methods` ausente, variable de la API key ausente sin mostrar secretos, FAQ inexistente)
- [x] 4.3 Cargar la configuración en el `lifespan` de la app; verificar que la API no arranca con una variable ausente y que el test de health sigue pasando

## 5. Empresa de demostración (`sandbox/demo-api/`)

- [x] 5.1 Crear el proyecto uv (`pyproject.toml`, `.python-version`, ruff, mypy, pytest) y `main.py` con el contrato estándar, la API key y los datos ficticios con fechas relativas (los seis casos del spec); verificar con `uv run ruff check`, `uv run mypy` y un test por endpoint de lectura (incluido el 404 y el 401)
- [x] 5.2 Implementar `POST /customers/{ref}/agreements` con todas las validaciones del spec, el cálculo de la cuota y la idempotencia; verificar con un test por cada validación, el caso válido (201 y la deuda pasa a "con acuerdo") y la repetición con la misma clave
- [x] 5.3 Crear `sandbox/demo-api/Dockerfile` y `.github/workflows/sandbox.yml` (lint, tipos, tests, con `paths: sandbox/**`); verificar con `docker build` y `actionlint`

## 6. Entorno, integración y documentación

- [x] 6.1 Agregar el servicio `demo-api` a `docker-compose.yml` (puerto 8100, healthcheck) y a la API las variables `TENANT_CONFIG_PATH`, `COBRANZAS_DEMO_API_URL` y `COBRANZAS_DEMO_API_KEY`; copiar `tenants/` en la imagen de la API; actualizar `.env.example`; verificar que `docker compose up --build` deja los cuatro servicios saludables
- [x] 6.2 Crear `apps/api/tests/integration/test_company_contract.py` (se omite sin `COBRANZAS_DEMO_API_URL`) que recorre con `CompanyApiClient` las tres lecturas, un registro válido, su repetición idempotente y un rechazo contra la API de demostración real; verificar que pasa con Compose levantado y que se omite en la CI
- [x] 6.3 Actualizar `docs/arquitectura/integraciones.md` (contrato estándar con sus endpoints, subconjunto de configuración del M2, URL por variable de entorno) y el README (servicio `demo-api` y clientes de prueba con su `customer_ref`); verificar que los `customer_ref` y comandos documentados funcionan contra Compose
