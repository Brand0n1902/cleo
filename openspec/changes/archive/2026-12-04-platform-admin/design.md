# Design

## Context

- Tablas `tenants`, `users`, `credentials`, `roles`, `user_roles` y `document_types` con borrado lógico e índices únicos parciales (`platform-data-model`): `uq_users_email`, `uq_users_tenant_document`, `uq_credentials_user`, `uq_tenants_slug`.
- `api/deps.py` da `require_roles`, `TenantScope` y `SignedIn`; `load_current_user` ya rechaza usuarios borrados o de una empresa borrada en cada petición, así que desactivar corta la sesión abierta sin más trabajo (`platform-foundation`).
- El owner no tiene empresa (`tenant_id` nulo) y `tenant_scope` le exige `tenant_id`.
- Angular CDK no está instalado.

## Goals / Non-Goals

**Goals:**
- Reglas de acceso en `application/`, probadas sin base; consultas en `infrastructure/`; routers delgados.
- Mensajes de error en español listos para mostrar (`{"detail": "…"}`).

**Non-Goals:**
- Reactivar usuarios o empresas desactivados (se crean de nuevo).
- Paginación: una empresa de cobranza tiene decenas de usuarios, no miles.

## Decisions

### Contrato

| Endpoint | Roles | Respuesta |
|---|---|---|
| `GET /api/platform/document-types` | `OWNER`, `ADMIN` | `[{code, name}]` |
| `GET /api/platform/users?tenant_id=…` o `?team=true` | `OWNER`, `ADMIN` | `PlatformUser[]` |
| `POST /api/platform/users?tenant_id=…` o `?team=true` | `OWNER`, `ADMIN` | 201 `PlatformUser` |
| `PUT /api/platform/users/{id}` | `OWNER`, `ADMIN` | `PlatformUser` |
| `PUT /api/platform/users/{id}/password` `{password}` | `OWNER`, `ADMIN` | 204 |
| `DELETE /api/platform/users/{id}` | `OWNER`, `ADMIN` | 204 |
| `GET /api/platform/companies` | `OWNER` | `Company[]` |
| `POST /api/platform/companies` | `OWNER` | 201 `Company` |
| `PUT /api/platform/companies/{id}` `{name, slug, description}` | `OWNER` | `Company` |
| `DELETE /api/platform/companies/{id}` | `OWNER` | 204 |

- `PlatformUser = {id, first_name, paternal_surname, maternal_surname, full_name, document_type, document_number, email, roles, is_available, last_login_at}`.
- Alta: `{first_name, paternal_surname, maternal_surname?, document_type, document_number, email, password, roles}`. Edición: lo mismo sin `password` (reemplaza todo: el formulario siempre envía todos los campos, por eso `PUT`).
- `Company = {id, name, slug, description, assistant_name, timezone, user_count, created_at}`. Alta: `{name, description?, slug?, assistant_name?, timezone?}`.

### Owners: el «equipo de Cléo» en la misma pantalla

Los owners no tienen empresa, así que no salen en la lista de ninguna. Se gestionan en la misma pantalla «Usuarios» con un selector «Empresa elegida · Equipo de Cléo», visible solo para el owner:

- `users_scope` (en el router) devuelve `UUID | None`: con `team=true` exige `OWNER` y devuelve `None` (equipo de Cléo); si no, delega en `tenant_scope`. Las mismas funciones sirven para los dos casos.
- Un usuario del equipo de Cléo tiene solo `OWNER`; uno de empresa, solo `ADMIN`, `SUPERVISOR` o `ADVISOR`. Así «solo un owner da `OWNER`» sale solo: el `ADMIN` no llega al equipo (403) y en su empresa `OWNER` no es un rol válido (422).
- Los endpoints de un usuario (`/users/{id}`) no reciben `tenant_id`: cargan al usuario y comprueban el acceso. El owner accede a todos; el `ADMIN`, solo a los de su empresa (404 para el resto, para no revelar que existen).
- *Alternativa más corta:* owners solo por la semilla, sin pantalla. Se descarta porque el equipo de Cléo no podría sumar ni quitar a nadie sin tocar la base.

### Reglas (`application/users.py`, `application/companies.py`)

- Funciones puras que limpian y validan los datos (recortan espacios, correo en minúsculas, longitudes del esquema, DNI de 8 dígitos, contraseña ≥ 10, zona IANA con `zoneinfo`, `slugify`) y comprueban los roles (`check_roles(actor, scope_is_team, roles, target_id)`).
- Lanzan `Invalid` (422), `Forbidden` (403) o `Conflict` (409), con el mensaje para el usuario. El router los convierte en `HTTPException` con un context manager (`rejections_as_http`).
- Las reglas no dependen de FastAPI ni de SQLAlchemy.

### Unicidad: la base decide

- El alta y la edición se hacen dentro de un `begin_nested()`; un `IntegrityError` se traduce según `constraint_name`: `uq_users_email` → «Ya existe un usuario con ese correo.», `uq_users_tenant_document` → «Ya existe un usuario de esta empresa con ese documento.», la FK de `document_type` → «Elige un tipo de documento válido.», `uq_tenants_slug` → «Ya existe una empresa con esa dirección.».
- Sin consultas previas: el índice parcial ya ignora los desactivados y cubre la carrera entre dos altas simultáneas.
- *Alternativa:* comprobar antes con un `SELECT`; dejaría la carrera abierta y duplicaría la regla.

### Roles, contraseña y desactivación

- Roles: `INSERT … ON CONFLICT (user_id, role_code) DO UPDATE SET deleted_at = NULL` para los que se dan, y `UPDATE … SET deleted_at = now()` para los que se quitan.
- Contraseña: se actualiza el `password_hash` de la credencial activa (una por usuario); `modified_at` queda como rastro.
- Desactivar: un `UPDATE` con `deleted_at = now()` sobre el usuario, su credencial y sus roles, en la misma transacción.
- Desactivar una empresa solo la marca: el login y `load_current_user` ya rechazan a sus usuarios. *Alternativa:* desactivar también a sus usuarios; se descarta porque perdería quién tenía acceso si la empresa vuelve.

### Empresas

- Alta con `business_days = MON…FRI`, `09:00`–`18:00`, asistente «Cléo» y `America/Lima` por defecto; el color del chat queda con el de la base.
- La edición cubre nombre, dirección y descripción. El asistente, el horario y los contactos se editan en «Mi empresa» (`tenant-settings`), y la pantalla lo dice.
- `user_count` cuenta usuarios activos; la pantalla lo usa para destacar «Crear administrador» en las empresas sin usuarios.

### Pantallas (`features/platform-admin/`)

- `admin-api.ts`: interfaces y llamadas HTTP de las dos pantallas.
- `side-panel.ts`: panel lateral propio (`role="dialog"`, `aria-modal`, Escape cierra, foco al primer campo, pantalla completa en el celular). Se usa en las dos pantallas; sin CDK porque no está instalado y el panel es pequeño.
- `users/users-page` y `companies/companies-page`: tabla en `md:` y tarjetas debajo; búsqueda en el navegador; confirmación en línea que reemplaza las acciones de la fila; aviso `role="status"` para el éxito y `role="alert"` para los errores en el panel.
- Flujo del primer administrador: tras crear una empresa, un aviso con «Crear administrador» elige la empresa en `TenantContext`, pide al shell que recargue sus opciones y navega a `/usuarios?nuevo=admin`, que abre el alta con `ADMIN` marcado.
- `TenantContext` gana `optionsVersion` y `refreshOptions()`, y el `effect` del shell que carga las empresas lee esa señal: así el selector muestra la empresa recién creada y deja de mostrar la desactivada.
- Ícono de «Empresas»: `briefcase` (Lucide), porque «Mi empresa» ya usa `building`.

## Risks / Trade-offs

- [El 409 de correo repetido revela a un `ADMIN` que ese correo existe en otra empresa] → es el mismo dato que revelaría el login; el correo es único en toda la plataforma porque es el usuario de entrada.
- [Un usuario de una empresa desactivada sigue ocupando su correo] → caso raro; se resuelve desactivando al usuario antes o con otro correo.
- [Cambiar la dirección de una empresa rompe el widget ya instalado] → el panel de edición lo advierte.

## Migration Plan

Sin migración. Rollback: quitar los routers, las rutas y las entradas del menú.
