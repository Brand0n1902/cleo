# Proposal

## Why

La empresa quiere ver, al entrar a la plataforma, si Cléo le está quitando trabajo a sus asesores: cuántas conversaciones hubo cada mes y cuántas tuvieron que pasar a una persona (historia del product owner). Es la métrica de contención de `docs/producto.md` §7, y hoy no hay ninguna pantalla que la muestre.

## What Changes

- **API de métricas:** `GET /api/platform/dashboard?months=6` devuelve, por mes (en la zona horaria de la empresa), las conversaciones, las derivadas a un asesor y las resueltas sin una persona, incluidos los meses sin conversaciones. Solo cuenta filas no borradas y solo de la empresa con la que opera la petición.
- **Pantalla «Dashboard»** (`/dashboard`, roles `OWNER`, `ADMIN`, `SUPERVISOR`): indicadores del mes actual (conversaciones, derivadas a un asesor, resueltas por Cléo, % resuelto sin humano) con su variación frente al mes anterior, y un gráfico de barras mensual accesible, con su tabla de datos y un estado vacío.
- El owner ve la empresa elegida en el selector del shell, y la pantalla se actualiza al cambiarla.

**Fuera de alcance:** acuerdos registrados y monto comprometido (necesitan registrar los acuerdos en la base, que hoy no se guardan), tiempo hasta que un asesor toma el caso, bloqueos de guardrails, costo por conversación, filtros por fecha a medida, exportar a Excel y actualización en tiempo real.

## Capabilities

### New Capabilities
- `conversation-metrics`: conteo mensual de conversaciones, derivaciones y contención de una empresa.
- `tenant-dashboard-screen`: pantalla de la plataforma que muestra esas métricas a la empresa.

### Modified Capabilities
<!-- Ninguna. -->

## Impact

- API: `application/dashboard.py`, `infrastructure/dashboard.py`, `api/routers/dashboard.py` y una línea en `api/app.py`. Sin migraciones: usa `threads` y `handoffs` (con el índice `ix_threads_tenant_created`).
- Web: `features/tenant-dashboard/`, una entrada en `core/navigation.ts` y una ruta en `app.routes.ts`.
- Documentación: `docs/plan_m2.md` (avance).
