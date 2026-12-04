# Tasks

## 1. Usuarios (API)

- [x] 1.1 Implementar `application/users.py` (limpieza y validación de datos, contraseña ≥ 10, `check_roles` para empresa y equipo de Cléo, propios roles, errores `Invalid`/`Forbidden`/`Conflict`) y verificar con tests unitarios cada regla
- [x] 1.2 Implementar `infrastructure/users.py` (lista con roles y último ingreso, alta con credencial y roles, edición, roles con upsert, contraseña, desactivación en cascada lógica, traducción de `IntegrityError`) y `api/routers/users.py` (`document-types`, `users` con `users_scope`), registrarlo en `api/app.py`, y verificar con tests de integración los escenarios de `specs/platform-users` (lista sin desactivados ni otra empresa, 403 del supervisor, alta y login, contraseña corta, tipo desconocido, 409 de correo y documento, correo de desactivado reutilizable, `OWNER` rechazado al admin, equipo de Cléo, 404 de otra empresa, propios roles, cambio de contraseña, desactivación y autodesactivación); `ruff`, `mypy` y `pytest` pasan

## 2. Empresas (API)

- [x] 2.1 Implementar `application/companies.py` (`slugify`, validación de nombre, dirección, asistente y zona IANA, valores por defecto) con tests unitarios, e `infrastructure/companies.py` y `api/routers/companies.py` (lista con `user_count`, alta, edición, desactivación; solo `OWNER`), registrarlo en `api/app.py`, y verificar con tests de integración los escenarios de `specs/tenant-management` (403 del admin, alta con valores por defecto, zona inválida, dirección repetida e inválida, edición, desactivada fuera de la lista y sin login de sus usuarios)

## 3. Pantallas

- [x] 3.1 Crear `features/platform-admin/admin-api.ts`, `side-panel.ts` y la pantalla `users/` (tabla y tarjetas, búsqueda, chips de rol, panel de alta, edición y contraseña, confirmación en línea, avisos, estado vacío, selector «Empresa elegida · Equipo de Cléo» del owner, `?nuevo=admin`), con la entrada «Usuarios» en `NAV_ITEMS` y su ruta; verificar con tests de Vitest (confirmación en línea sin `window.confirm`, estado vacío, panel abierto con `ADMIN` desde `?nuevo=admin`, error 409 mostrado en el panel)
- [x] 3.2 Crear la pantalla `companies/` (tabla y tarjetas, búsqueda, panel con dirección derivada del nombre y editable, confirmación en línea, aviso con «Crear administrador»), el ícono `briefcase` y los que falten en `icon.ts`, `refreshOptions()` en `TenantContext` leído por el shell, la entrada «Empresas» y su ruta; verificar con tests de Vitest (`slugify`, flujo «Crear administrador» que elige la empresa y navega) y con `ng lint`, `ng test` y `ng build` de `platform`

## 4. Documentación

- [x] 4.1 Marcar el avance en `docs/plan_m2.md`, anotar en el README cómo entra una empresa nueva (owner crea la empresa y su administrador) y verificar que `openspec validate platform-admin --strict` pasa
