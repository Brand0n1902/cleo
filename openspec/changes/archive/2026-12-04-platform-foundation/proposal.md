# Proposal

## Why

Todas las historias de la plataforma (configuración, integraciones, bandeja, dashboard, usuarios) necesitan saber **quién entra y qué puede hacer**, y una estructura común de pantallas donde colgar cada función. Además, con varias empresas en la base, Cléo ya no puede leer una sola empresa de un YAML al arrancar. Este cambio deja esa base lista, junto con los contratos que usarán los cambios que se construirán en paralelo.

## What Changes

- **Login y sesión:** el usuario entra con correo y contraseña (hash Argon2). La sesión es una cookie `httpOnly` firmada y con vencimiento, y la API no guarda sesiones en memoria. Incluye cerrar sesión y «quién soy» (nombre, empresa y roles).
- **Permisos por rol y por empresa:** cada endpoint de la plataforma declara qué roles lo usan. Un usuario de una empresa solo ve los datos de su empresa; el `OWNER` (equipo de Cléo) elige la empresa con la que trabaja.
- **Usuarios de prueba** de "Cobranzas Demo" (administrador, supervisor y asesor) y un owner, cargados por la semilla.
- **Estructura de la plataforma (Angular):** pantalla de login, menú lateral en escritorio y barra inferior en el celular, menú filtrado por rol, selector de empresa para el owner, cierre de sesión y una pantalla de inicio. Cada función posterior agrega su ruta y su entrada de menú.
- **La empresa se lee de la base:** el modelo `Tenant` de Cléo se arma desde Postgres (por `slug` o por id), con su FAQ y sus medios de pago. **BREAKING:** la API deja de cargar `tenants/cobranzas-demo.yaml` al arrancar; el YAML queda solo como semilla.
- **El conector de la empresa** se sigue construyendo con las variables de entorno de "Cobranzas Demo" hasta que `tenant-integrations` lo lea de `tenant_apis`, sin cambiar su firma.

**Fuera de alcance:** las pantallas de cada función (configuración, integraciones, bandeja, dashboard, usuarios y empresas), el chat del widget y el token de identidad del deudor. Cada uno es un cambio propio, con su contrato fijado en design.md. Tampoco entran la recuperación de contraseña ni el bloqueo por intentos fallidos.

## Capabilities

### New Capabilities
- `platform-auth`: login, sesión, cierre de sesión y permisos por rol y por empresa en la API de la plataforma.
- `platform-shell`: estructura de la plataforma web: login, navegación según el rol, selector de empresa y sesión.
- `tenant-directory`: obtener la empresa y lo que Cléo informa en su nombre desde la base de datos.

### Modified Capabilities
<!-- Ninguna en openspec/specs/. `tenant-configuration` (cambio collections-core, sin archivar) queda reemplazada por `tenant-directory`. -->

## Impact

- API: `pwdlib[argon2]` y `pyjwt`; `SESSION_SECRET` y `SESSION_COOKIE_SECURE` en `Settings`; `api/deps.py`, `api/routers/auth.py`, `application/accounts.py`, `infrastructure/tenants.py`, `infrastructure/company.py`, `domain/tenant.py`, `api/app.py`, la semilla y sus tests.
- Web: `projects/platform/src/app/` (`core/`, `layouts/`, `features/auth/`, `features/home/`).
- Docker Compose y `.env.example`: `SESSION_SECRET`, semilla al arrancar.
- Documentación: README (usuarios de prueba), `stack_tecnologico.md` §7.2 y §7.4.
