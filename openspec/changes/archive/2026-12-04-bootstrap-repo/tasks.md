# Tasks

## 1. Base del repo

- [x] 1.1 Crear `.nvmrc` con la última Node 26.x LTS (≥ 26.13), `.env.example` (`POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`, `DATABASE_URL` con valores ficticios) y `.dockerignore` en la raíz; verificar que `git check-ignore` no ignora `.env.example` y sí ignora `.env`
- [x] 1.2 Completar `.gitignore` con lo que generen las herramientas (`apps/web/.brand/` si se usa, `apps/api/.venv/`) y verificar con `git status` que no aparecen archivos generados

## 2. API (`apps/api`)

- [x] 2.1 Crear el proyecto con uv (`pyproject.toml`, `.python-version` 3.13, `requires-python = ">=3.13,<3.14"`, layout `src/cleo/`) con fastapi, uvicorn, pydantic-settings, sqlalchemy[asyncio], psycopg[binary], alembic y, en dev, ruff, mypy, pytest, pytest-asyncio, httpx; verificar con `uv sync` y `uv run python -c "import cleo"`
- [x] 2.2 Configurar ruff (lint + formato), mypy (`--strict` sobre `src/cleo`) y pytest en `pyproject.toml`; verificar que `uv run ruff check`, `uv run ruff format --check` y `uv run mypy` pasan
- [x] 2.3 Implementar `infrastructure/settings.py` (`DATABASE_URL`) e `infrastructure/db.py` (engine async con psycopg); verificar con mypy y con un arranque que lea `DATABASE_URL` del entorno
- [x] 2.4 Implementar `api/app.py` y `api/routers/health.py` según `specs/service-health/spec.md` (200 ok, 503 por error o por timeout de 3 s, cuerpo fijo, sin autenticación ni detalles internos); verificar con tests de pytest que cubren los tres casos usando `dependency_overrides`
- [x] 2.5 Inicializar Alembic async en `apps/api/alembic/` con una migración que ejecuta `CREATE SCHEMA IF NOT EXISTS cleo`; verificar con `uv run alembic upgrade head` contra el Postgres de Compose y que el esquema existe (`\dn` en psql)
- [x] 2.6 Crear `apps/api/Dockerfile` (`python:3.13-slim` + uv; al arrancar, `alembic upgrade head` y Uvicorn en el puerto 8000); verificar con `docker build`

## 3. Web (`apps/web`)

- [x] 3.1 Crear el workspace Angular 22 con pnpm (`ng new web --create-application=false`), las aplicaciones `platform` y `widget`, `engines` (`>=26.13 <27`) y `packageManager` (`pnpm@12.10.1`); verificar que `pnpm ng build platform` y `pnpm ng build widget` compilan
- [x] 3.2 Verificar si el builder acepta `assets` con `input` en `../../identidad/...`; si no, agregar el script `brand:sync` que copia a `apps/web/.brand/` y engancharlo antes de `start`, `build` y `test`. Dejar registrada la opción elegida en `design.md`
- [x] 3.3 Instalar Tailwind v4 con `@tailwindcss/postcss`, crear `apps/web/styles/tokens.css` (tokens y `.dark` de `docs/diseno.md` §9 + `@font-face` de Inter) e importarlo en los `styles.css` de ambos proyectos; verificar en el build que existen las clases `bg-primary` y `text-text-muted`
- [x] 3.4 Configurar en `platform` los favicons, el manifest, los íconos y la fuente desde `identidad/` (o `.brand/`), con los enlaces y `theme-color` en `index.html`; verificar que en `dist/` están `favicon.ico`, `favicon.svg`, `site.webmanifest`, `icon-192.png` y la fuente
- [x] 3.5 Implementar la pantalla mínima de `platform` (logo según el esquema de color del sistema + una línea de texto con tokens) y dejar `widget` con un componente raíz vacío; verificar con un test de Vitest por proyecto (`platform`: el logo se renderiza con su `alt`; `widget`: el componente se crea)
- [x] 3.6 Configurar angular-eslint y Prettier con `prettier-plugin-tailwindcss`, con los scripts `lint`, `format:check` y `test`; verificar que los tres pasan
- [x] 3.7 Agregar `proxy.conf.json` (`/api` → `http://localhost:8000`) al `serve` de `platform`; verificar que con la API local `pnpm start` responde `/api/health` desde `http://localhost:4200`
- [x] 3.8 Crear el Dockerfile de `web` (multi-etapa: Node 26 compila `platform`; Nginx sirve los estáticos, hace *fallback* a `index.html` y redirige `/api` a `api:8000`), con contexto de build en la raíz del repo; verificar con `docker build -f apps/web/Dockerfile .`

## 4. Entorno y calidad

- [x] 4.1 Crear `docker-compose.yml` con `db` (`postgres:17`, volumen, `healthcheck` con `pg_isready`), `api` (depende de `db` saludable, `healthcheck` sobre `/api/health`) y `web` (depende de `api`); verificar que `docker compose up` deja los tres servicios saludables y que `curl localhost:8080/api/health` devuelve 200
- [x] 4.2 Verificar el estado degradado de punta a punta: con `docker compose stop db`, `curl localhost:8080/api/health` devuelve 503 con `{"status": "degraded", "database": "unavailable"}` en 3 s o menos
- [x] 4.3 Crear `.pre-commit-config.yaml` (ruff lint y formato sobre `apps/api`, Prettier local de `apps/web`, gitleaks); verificar con `pre-commit run --all-files`
- [x] 4.4 Crear `.github/workflows/api.yml` y `web.yml` con `paths:` por app y los pasos del diseño; verificar la sintaxis con `actionlint` (o, si no está disponible, ejecutando localmente cada paso del flujo)

## 5. Documentación

- [x] 5.1 Agregar al `README.md` la sección "Cómo levantar el proyecto" (requisitos con Node 26 LTS ≥ 26.13, `docker compose up`, modo desarrollo con `docker compose up db` + `uv run` + `pnpm start`, comandos de lint y tests) y verificar que cada comando documentado funciona tal como está escrito
- [x] 5.2 Actualizar `docs/arquitectura/stack_tecnologico.md` §5 (dos flujos de CI en lugar de `ci.yml`, `apps/web/styles/tokens.css`, `.brand/` si se usa) y verificar que la estructura documentada coincide con el árbol real del repo
