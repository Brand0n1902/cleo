# Proposal

## Why

El repo de Cléo hoy solo tiene documentación. Antes de construir la API de la plataforma, la plataforma Angular y el sandbox, hace falta una base común que compile, se pruebe y se levante con un solo comando, para que cada cambio siguiente se concentre en funcionalidad y no en configuración.

## What Changes

- **`apps/api`**: proyecto Python 3.13 con uv y el paquete `cleo`. App FastAPI con un endpoint `GET /api/health` que informa si la API y la base de datos responden. Configuración con pydantic-settings, conexión async a PostgreSQL y Alembic con una migración inicial que solo crea el esquema `cleo`.
- **`apps/web`**: workspace Angular 22 con dos proyectos que compilan: `platform` (pantalla mínima con el logo, para validar marca y tokens) y `widget` (vacío). Tailwind v4 con los tokens de `docs/diseno.md` §9, la fuente Inter y los favicons/manifest tomados de `identidad/`.
- **Entorno**: Docker Compose con `db` (Postgres 17), `api` y `web` (Nginx sirviendo la plataforma y redirigiendo `/api` a la API). `.env.example`, `.nvmrc` (Node 26 LTS), `.python-version`.
- **Calidad**: ruff, mypy y pytest en la API; ESLint (angular-eslint), Prettier y Vitest en la web; un test mínimo por app. pre-commit con ruff, Prettier y gitleaks. GitHub Actions con un flujo por app (lint, tipos, tests, build).
- **Documentación**: sección "Cómo levantar el proyecto" en el `README.md` y ajuste de la estructura en `docs/arquitectura/stack_tecnologico.md`.

**Fuera de alcance:**
- Todo lo de IA: dispatcher, workflow, agente, tools, prompts, memoria, privacidad (Presidio/spaCy), guardrails, LangSmith. Se hace con el usuario.
- Tablas y endpoints de negocio (conversaciones, derivaciones, asesores), autenticación y cliente OpenAPI generado: cambio `platform-api`.
- Pantallas de la plataforma, modo oscuro con selector, PWA (service worker) y `eslint-plugin-boundaries`: cambio `platform-web`.
- Widget con Angular Elements y `loader.js`: cambio propio.
- Configuración de empresas, conectores y sandbox ("Cobranzas Demo"): cambio `tenants-and-connectors`.

## Capabilities

### New Capabilities
- `service-health`: la API informa su estado y el de la base de datos, para Docker Compose, CI y monitoreo.

### Modified Capabilities
<!-- Ninguna: no hay specs previas. -->

## Impact

- **Código nuevo**: `apps/api/`, `apps/web/`, `docker-compose.yml`, `.github/workflows/`, `.pre-commit-config.yaml`, `.env.example`, `.nvmrc`.
- **Dependencias Python**: fastapi, uvicorn, pydantic-settings, sqlalchemy (async), psycopg 3, alembic; dev: ruff, mypy, pytest, httpx.
- **Dependencias JS**: Angular 22, Tailwind CSS v4 (`@tailwindcss/postcss`), angular-eslint, Prettier con `prettier-plugin-tailwindcss`, Vitest.
- **Requisitos locales**: Node 26 LTS (≥ 26.13; hoy está instalada la 26.7.0, hay que actualizarla), pnpm, uv, Docker.
- **Documentos**: `README.md`, `docs/arquitectura/stack_tecnologico.md` §5.
