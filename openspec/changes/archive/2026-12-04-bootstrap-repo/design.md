# Design

## Context

El repo solo tiene `docs/`, `identidad/`, `openspec/` y `.claude/`. No hay código. La estructura objetivo, las herramientas y las reglas contra la sobreingeniería están en `docs/arquitectura/stack_tecnologico.md` (§5 y §7.3); la paleta y los tokens, en `docs/diseno.md` §9; los recursos de marca, en `identidad/`. Motivación: ver `proposal.md`.

Entorno local verificado: pnpm 12.10.1, uv 0.13.0, Python 3.13 disponible vía uv, Docker 29 con Compose 5, Node 26.7.0 (anterior a la 26.13.0, con la que la línea 26 pasó a LTS).

## Goals / Non-Goals

**Goals:**
- Que `docker compose up` levante base, API y plataforma, y que `GET /api/health` responda.
- Que cada app tenga lint, tipos, tests y build funcionando en local y en CI desde el primer commit.
- Que la plataforma ya muestre la marca real (logo, Inter, favicons, tokens) para detectar temprano problemas de recursos.

**Non-Goals:**
- No crear carpetas de capas vacías (`domain/`, `application/`, `features/`): cada una nace con su primer archivo en el cambio que la necesite (regla 7 de §7.3).
- No configurar todavía el cliente OpenAPI generado, `eslint-plugin-boundaries`, el service worker ni el modo oscuro con selector.

## Decisions

### API

- **Estructura mínima del paquete** (`apps/api/src/cleo/`): `api/app.py` (crea la app y monta routers), `api/routers/health.py`, `infrastructure/settings.py` (pydantic-settings: `DATABASE_URL`) e `infrastructure/db.py` (engine async de SQLAlchemy con `psycopg`). Nada más.
- **Health con plazo propio:** `SELECT 1` con un plazo interno de 2.5 s (margen para responder dentro de los 3 s de la spec). Cualquier excepción o plazo vencido → 503 con el cuerpo fijo de la spec; el detalle va al log, nunca a la respuesta.
  - **Ajuste al implementar:** `asyncio.wait_for` no sirve: espera a que termine la limpieza de la tarea cancelada, y contra una base pausada esa limpieza también se cuelga (se midieron 13 s). Se usa `asyncio.wait` con plazo, se cancela la tarea sin esperarla y se guarda la referencia hasta que termine. Además, `connect_timeout=3` en el driver para que una conexión nueva no se quede colgada.
- **Prefijo `/api`** en la app desde ahora, para que Nginx y el proxy de desarrollo de Angular enruten igual que en producción.
- **Alembic async** en `apps/api/alembic/`, con una sola migración que ejecuta `CREATE SCHEMA IF NOT EXISTS cleo`. Así `versions/` no queda vacío y el esquema de `propuesta_arquitectura.md` §5 ya existe. La API aplica `alembic upgrade head` al arrancar en Compose.
- **Tests sin base de datos:** el test del health reemplaza la verificación de la base con `app.dependency_overrides` para cubrir los casos 200, 503 por error y 503 por timeout. *Alternativa:* Postgres de prueba en CI; llega con el primer cambio que tenga tablas.
- **Versiones:** `requires-python = ">=3.13,<3.14"` y `.python-version` 3.13 (Presidio aún no acepta 3.14).

### Web

- **Un workspace Angular** en `apps/web` (`ng new --create-application=false`) con dos aplicaciones generadas por el CLI: `platform` y `widget`. Zoneless, standalone y Vitest son los valores por defecto de Angular 22.
- **Tokens compartidos en un solo CSS:** `apps/web/styles/tokens.css` con `@import "tailwindcss"`, el `@theme` y la clase `.dark` de `docs/diseno.md` §9, más el `@font-face` de Inter. Los `styles.css` de ambos proyectos lo importan. *Alternativa:* una librería de Angular compartida; sería sobreingeniería para un archivo CSS.
- **Tailwind v4 con PostCSS** (`@tailwindcss/postcss` y `.postcssrc.json`), que es la integración que soporta el builder de Angular.
- **Recursos desde `identidad/`, sin copiarlos:** en `angular.json` de `platform`, entradas `assets` con `input` en `../../identidad/favicons`, `../../identidad/web` (íconos y manifest) y `../../identidad/fuentes`, publicadas en `/`, `/` y `/fonts`. `index.html` enlaza favicon, `apple-touch-icon`, manifest y `theme-color` (claro `#1D4ED8`, oscuro `#000000`). El logo se referencia desde `identidad/logos` de la misma forma.
- **Pantalla mínima de `platform`:** el logo según el esquema de color del sistema (`cleo-logo-principal.svg` o `cleo-logo-inverso.svg`) y una línea de texto con los tokens. Sirve para comprobar marca, fuente y tokens; las pantallas reales llegan en `platform-web`.
- **`widget` vacío:** una app que compila con un componente raíz sin contenido. Angular Elements y `loader.js` llegan en su propio cambio.
- **Proxy de desarrollo:** `proxy.conf.json` envía `/api` a `http://localhost:8000`, así `pnpm start` funciona contra la API local con el mismo origen que tendrá en producción.
- **Lint y formato:** angular-eslint (configuración recomendada) y Prettier con `prettier-plugin-tailwindcss`.
- **Versiones:** `.nvmrc` en la raíz con la última 26.x LTS disponible al implementar (≥ 26.13); en `package.json`, `"engines": {"node": ">=26.13 <27"}` y `"packageManager": "pnpm@12.10.1"`.

### Entorno

- **Puerto de la base configurable en el equipo** (`DB_PORT`, 5432 por defecto): al implementar, el 5432 ya estaba ocupado por otro Postgres local.
- **Compose con imágenes de "producción":** `db` (`postgres:17`, volumen y `healthcheck` con `pg_isready`), `api` (imagen `python:3.13-slim` con uv; migra y arranca Uvicorn; `healthcheck` sobre `/api/health`) y `web` (build multi-etapa: Node 26 compila `platform`, Nginx sirve los estáticos y redirige `/api` a `api`). *Alternativa:* `ng serve` dentro de un contenedor; lento y distinto a producción. Para desarrollar se usa `docker compose up db` + `uv run` + `pnpm start`.
- **Contexto de build de `web` = raíz del repo**, porque la imagen necesita `identidad/` además de `apps/web/`. Un `.dockerignore` en la raíz excluye `node_modules`, `.venv`, `docs/`, `openspec/` y el ZIP de la identidad.
- **Mismo origen para web y API** (Nginx en producción, proxy en desarrollo): evita CORS en la plataforma y deja lista la cookie de sesión del asesor (`SameSite=Lax`) para `platform-api`.
- **CI: dos flujos** (`.github/workflows/api.yml` y `web.yml`), cada uno con `paths:` de su app. *Alternativa:* un solo `ci.yml` con un filtro de rutas por job; requiere una acción externa para lo mismo.
  - `api.yml`: `uv sync --frozen` → `ruff check` → `ruff format --check` → `mypy` → `pytest`.
  - `web.yml`: `pnpm install --frozen-lockfile` → `lint` → `prettier --check` → `test` → build de `platform` y `widget`.
- **pre-commit** en la raíz: ruff (lint y formato) sobre `apps/api`, Prettier como hook local que usa el de `apps/web`, y gitleaks.
- **`.env.example`**: `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` y `DATABASE_URL`, con valores de desarrollo evidentemente ficticios.

## Risks / Trade-offs

- [El builder de Angular podría rechazar `assets` fuera del workspace (`../../identidad`)] → Primera tarea de la web: verificarlo. Si falla, un script `pnpm brand:sync` copia los recursos a `apps/web/.brand/` (ignorado por git) antes de `start`, `build` y `test`, y `angular.json` apunta ahí. `identidad/` sigue siendo la fuente única.
  - **Resultado (verificado al implementar):** Angular 22 rechaza la ruta (*"asset path must be within the workspace root"*). Se usa `scripts/sync-brand.mjs` (`pnpm brand:sync`), que copia a `apps/web/.brand/` solo los 11 archivos que usan las apps. `start` y `build` lo ejecutan primero.
- [Node 26.7.0 instalado no es LTS] → `.nvmrc` y `engines` fallan rápido; el README indica actualizar.
- [Inter variable pesa 876 KB] → Se carga con `font-display: swap`; convertirla a WOFF2 o recortarla se evalúa cuando se mida el rendimiento de la plataforma.
- [El `@font-face` no aplica dentro del Shadow DOM del widget] → No afecta a este cambio (el widget está vacío); se resuelve en el cambio del widget declarando la fuente en el documento anfitrión.
- [La API migra al arrancar] → Aceptable con una sola instancia; con varias copias, la migración pasa a un paso previo del despliegue.

## Migration Plan

No hay nada que migrar: es el primer código del repo. Para deshacerlo basta con borrar los archivos nuevos.
