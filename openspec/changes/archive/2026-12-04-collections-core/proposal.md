# Proposal

## Why

El lunes 2026-12-07 se entrega Cléo híbrido, y las horas con el usuario son pocas y van a la IA (dispatcher, workflow, agente, tools, memoria). Para que esas horas rindan, las tools tienen que encontrar listo todo lo que no es IA: el modelo de cobranza, las reglas de Cléo, el acceso por HTTP a la API de la empresa y una empresa de demostración con datos.

## What Changes

- **Modelo de cobranza de Cléo** (`domain/`): `Debt`, `Campaign`, `Agreement`, `AgreementRequest`, `CnaStatus`, con montos `Decimal` siempre acompañados de su moneda.
- **Funciones de negocio** (`application/`): `get_debts`, `get_campaigns`, `get_cna_status` y `register_agreement`. Aplican las reglas de Cléo: la deuda debe pertenecer al cliente (C2), solo campañas vigentes (C7), clave de idempotencia en cada registro (C9) y el motivo de la empresa cuando rechaza (C10). Son las funciones que las tools llamarán.
- **Puertos por tipo** (`DebtSource`, `CampaignSource`, `AgreementGateway`, `CnaSource`) con dos adaptadores: **HTTP** contra la API de la empresa (timeout, API key, errores tipados) y **en memoria** para los tests.
- **Configuración de la empresa** en `tenants/cobranzas-demo.yaml`: nombre, asistente, horario, contacto, contacto judicial, medios de pago, archivo de FAQ y conector (URL y API key por variable de entorno). Se valida al arrancar la API.
- **FAQ ficticia** de "Cobranzas Demo" (`tenants/cobranzas-demo.faq.md`), de tú y cordial.
- **API de la empresa de demostración** en `sandbox/demo-api`: un FastAPI con el contrato estándar de Cléo, datos ficticios que cubren los casos de la demo y validación de acuerdos (como lo haría una empresa real). Servicio nuevo en Docker Compose.

**Fuera de alcance** (se hace con el usuario o en el proyecto final):
- Tools de LangChain, agente, workflow, dispatcher, prompts, memoria/checkpointer y LangSmith: **con el usuario**.
- Mapeo declarativo con YAML (`http_mapped`): la API de demostración habla el contrato estándar.
- Token de identidad de la empresa: en el M2 la sesión del cliente se simula en la demo.
- Presidio, guardrail de salida, plataforma, widget, derivación con handoff: proyecto final.
- Idempotencia guardada en la base de Cléo: no hace falta (ver `design.md`).

## Capabilities

### New Capabilities
- `company-data-access`: Cléo lee de la API de la empresa las deudas, campañas y constancia de un cliente, aplica sus reglas (propiedad, vigencia) y falla de forma segura si la empresa no responde.
- `agreement-registration`: Cléo registra un acuerdo de pago en la API de la empresa sin duplicados y comunica el motivo cuando la empresa lo rechaza.
- `tenant-configuration`: Cléo carga y valida la configuración de una empresa, con los secretos fuera del archivo.
- `demo-company-api`: la empresa de demostración expone el contrato estándar de Cléo con datos ficticios y valida los acuerdos como lo haría una empresa real.

### Modified Capabilities
<!-- Ninguna: `service-health` no cambia. -->

## Impact

- **Código nuevo:** `apps/api/src/cleo/domain/`, `application/`, `infrastructure/connectors/`, `infrastructure/tenants.py`; `sandbox/demo-api/`; `tenants/`.
- **Dependencias:** `httpx` y `pyyaml` en la API; `fastapi` y `uvicorn` en el sandbox.
- **Entorno:** servicio `demo-api` (puerto 8100) en Compose; nuevas variables en `.env.example`; la imagen de la API incluye `tenants/`; un flujo de CI para el sandbox.
- **Documentos:** `docs/arquitectura/integraciones.md` (contrato estándar y subconjunto de configuración del M2).
