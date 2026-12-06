# Proposal

## Why

Hoy Cléo llama a la API de "Cobranzas Demo" con una URL y una API key de variables de entorno, iguales para todas las empresas. Para atender a varias empresas, cada una debe registrar las APIs que usarán las tools de Cléo, con su secreto guardado de forma segura. Historias del product owner:

- «Como cliente la plataforma debe permitirme gestionar las APIs que va a consumir, gestionando cuáles son privadas y cuáles públicas».
- «Como cliente mi desarrollador debe poder subir mis APIs por medio de un JSON a la plataforma» (el JSON lista las APIs que usarán las tools de Cléo).

## What Changes

- **Formato JSON de Cléo** para declarar las APIs de una empresa: por cada tool (`get_debts`, `get_campaigns`, `quote_agreement`, `register_agreement`, `get_cna_status`), su visibilidad (`PUBLIC` o `PRIVATE`), método, URL con marcadores (`{customer_ref}`, `{debt_id}`), autenticación y tiempo de espera. Se documenta en `docs/arquitectura/integraciones.md` y se descarga como plantilla.
- **Regla de Cléo:** toda API que recibe `customer_ref` es `PRIVATE` (solo nivel CLIENTE). Subir una así marcada `PUBLIC` se rechaza con un mensaje claro. Hoy las cinco tools reciben `customer_ref`, así que todas son privadas.
- **API de integraciones** (`/api/platform/integrations`, roles `OWNER` y `ADMIN`): listar por tool, subir el JSON (todo o nada, con errores por elemento; reemplaza por tool), activar o desactivar, borrar (borrado lógico) y descargar la plantilla. Los secretos se cifran con Fernet y nunca se devuelven (`has_secret`).
- **El conector usa la configuración de cada empresa:** `build_company_client(session, tenant)` (misma firma) arma el cliente con las APIs activas de la empresa; si falta la API de una operación, esa operación responde «empresa no disponible» y entra el fallback.
- **Semilla:** crea las APIs de "Cobranzas Demo" desde `COBRANZAS_DEMO_API_URL` y `COBRANZAS_DEMO_API_KEY`, para que la demo siga funcionando.
- **Pantalla «Integraciones»** (`/integraciones`): las tools con su API, insignia PÚBLICA/PRIVADA, interruptor de activación, «secreto configurado», subida por archivo o pegando el JSON, «Descargar plantilla», errores por elemento y un estado vacío que explica al desarrollador qué hacer.

**Fuera de alcance:** el mapeo declarativo de campos (las respuestas siguen el contrato estándar de Cléo; queda para el proyecto final), otros tipos de autenticación (OAuth, mTLS), probar la conexión desde la pantalla, la protección contra SSRF que resuelve DNS al llamar, y ofrecer al agente solo las tools configuradas (lo conectamos con el usuario al construir el agente).

## Capabilities

### New Capabilities
- `tenant-integrations`: la empresa declara y gestiona las APIs que usan las tools de Cléo, y Cléo las llama con esa configuración.

### Modified Capabilities
<!-- Ninguna en openspec/specs/. -->

## Impact

- API: `application/integrations.py`, `infrastructure/integrations.py`, `api/routers/integrations.py`, `infrastructure/company.py`, `infrastructure/connectors/company_api.py`, `infrastructure/seed.py`, `Settings` (`COMPANY_API_ALLOW_HTTP`), una línea en `api/app.py`, tests.
- Web: `projects/platform/src/app/features/tenant-integrations/`, una entrada en `NAV_ITEMS`, una ruta.
- `.env.example`, `docker-compose.yml`, `docs/arquitectura/integraciones.md`.
- Sin migraciones: `tenant_apis` ya existe.
