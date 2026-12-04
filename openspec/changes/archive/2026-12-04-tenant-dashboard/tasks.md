# Tasks

## 1. API de métricas

- [x] 1.1 Implementar `application/dashboard.py` (`month_starts`, `fill_months`) y verificar con tests unitarios la serie de 6 meses, el cruce de año y los meses vacíos en cero
- [x] 1.2 Implementar `infrastructure/dashboard.py` (conteo agrupado por mes en la zona de la empresa, derivadas una vez por conversación, sin filas borradas) y `api/routers/dashboard.py` (`GET /api/platform/dashboard`, roles `OWNER`, `ADMIN`, `SUPERVISOR`, `TenantScope`, `months` 2–24), registrarlo en `api/app.py`, y verificar con tests de integración los escenarios de `specs/conversation-metrics` (meses vacíos, zona horaria, doble derivación, conversación y derivación borradas, otra empresa, 403 del asesor, 422 fuera de rango); `ruff`, `mypy` y `pytest` pasan

## 2. Pantalla «Dashboard»

- [x] 2.1 Crear `features/tenant-dashboard/` (indicadores con variación, gráfico de barras accesible con tabla, estados vacío, cargando, error y sin empresa), la entrada «Dashboard» (`/dashboard`, ícono `chart`) en `NAV_ITEMS` y su ruta con `data: { roles }`; verificar con tests de Vitest los escenarios de `specs/tenant-dashboard-screen` (cálculo de indicadores y variaciones, sin división por cero, estado vacío, nueva petición al cambiar de empresa) y con `ng lint`, `ng test` y `ng build` de `platform`

## 3. Documentación

- [x] 3.1 Marcar el avance en `docs/plan_m2.md` y verificar que `openspec validate tenant-dashboard --strict` pasa
