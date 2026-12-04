# Tasks

## 1. Empresa desde la base

- [x] 1.1 Cambiar `domain/tenant.py` (`id: UUID`, `slug`, `description`, `chat_color`; sin `faq_file` ni `connector`; nuevo `FaqEntry`) e implementar en `infrastructure/tenants.py` `get_tenant_by_slug`, `get_tenant_by_id` y `get_faq` (solo activos, en orden); quitar `load_tenant`/`get_tenant` y su carga en el `lifespan`; `company.py` lee la URL y la API key de `Settings`; verificar con tests de integración los escenarios de `specs/tenant-directory` y que `test_replies.py`, `test_output_guardrail.py` y `test_health.py` siguen pasando

## 2. Autenticación y permisos (API)

- [x] 2.1 Agregar `pwdlib[argon2]` y `pyjwt`; `SESSION_SECRET`, `SESSION_COOKIE_SECURE` y `DEMO_USERS_PASSWORD` en `Settings` y `.env.example`; implementar `application/accounts.py` (verificar credenciales con hash ficticio si no existe el correo, emitir y leer el token de sesión) con tests unitarios
- [x] 2.2 Implementar `api/deps.py` (`DbSession`, `CurrentUser`, `current_user`, `require_roles`, `tenant_scope`) y `api/routers/auth.py` (login, logout, me) y `GET /api/platform/tenants/options`; verificar con tests de API los escenarios de `specs/platform-auth` (login correcto, error idéntico, usuario borrado, cookie vencida o alterada, borrado con sesión abierta, logout, 403 por rol, 403 por otra empresa, 400 del owner sin empresa)
- [x] 2.3 Extender la semilla con los cuatro usuarios de prueba y sus roles (idempotente) y ejecutarla en el `CMD` del contenedor después de migrar; verificar con el test de la semilla y con `docker compose up --build` entrando con cada usuario

## 3. Estructura de la plataforma (Angular)

- [x] 3.1 Crear `core/` (`auth.service.ts`, `auth.guard.ts`, `tenant-context.ts` con `withTenant`, `navigation.ts`) y `shared/ui/icon.ts`, `provideHttpClient` y las rutas (`/login` fuera del shell; `/inicio` dentro); verificar con tests de Vitest del guard (sin sesión → login con `volver`; rol sin permiso → inicio) y del filtro de navegación por rol
- [x] 3.2 Crear la pantalla de login (correo, contraseña, «Entrar», cargando, error que conserva el correo) y el shell (menú lateral ≥ md, barra inferior < md, nombre y empresa, selector de empresa del owner persistido, «Cerrar sesión») con la pantalla de inicio (saludo y accesos a las secciones del rol); verificar con tests de componentes de los escenarios de `specs/platform-shell`, `pnpm lint`, `pnpm build` y entrando con los cuatro usuarios en el navegador

## 4. Documentación

- [x] 4.1 Actualizar el README (usuarios de prueba y contraseña de desarrollo, `SESSION_SECRET`), `stack_tecnologico.md` §6 (cliente generado pospuesto), §7.2 y §7.4 (estructura real de `api/` y de la plataforma) y `integraciones.md` (la empresa se lee de la base); verificar que los comandos documentados funcionan
