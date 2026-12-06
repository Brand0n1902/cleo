# Design

## Context

- Hoy la base solo tiene el esquema `cleo` (0001) y `vault_entries` (0002). `alembic/env.py` no tiene `target_metadata`: las migraciones se escriben a mano.
- La empresa vive en `tenants/cobranzas-demo.yaml` y su FAQ en un `.md`. `infrastructure/tenants.py` valida el YAML con `extra="forbid"`: un campo nuevo en el YAML rompe el arranque si el modelo del archivo no lo conoce.
- Cuatro cambios posteriores (`tenant-settings`, `tenant-integrations`, `advisor-inbox`, `tenant-dashboard`) se construirán en paralelo, cada uno en su worktree. Ver proposal.md, Why.

## Goals / Non-Goals

**Goals:**
- Una sola migración con todas las tablas que necesita la plataforma del M2, para que nadie más toque el esquema en paralelo.
- Reglas de auditoría y borrado lógico que se cumplan aunque el código se olvide de ellas.

**Non-Goals:**
- Repositorios o consultas de cada pantalla: los escribe el cambio que las usa.
- Autogenerar migraciones con Alembic: se sigue escribiendo a mano.

## Decisions

### Tablas (esquema `cleo`)

Todas llevan `created_at`, `modified_at` y `deleted_at`, salvo donde se indica. Las claves primarias son `uuid` con `gen_random_uuid()` (nativo de Postgres 17), salvo los catálogos.

| Tabla | Columnas propias | Claves e índices |
|---|---|---|
| `tenants` | `slug`, `name`, `description`, `assistant_name`, `timezone`, `chat_color` (hex `#RRGGBB`), `business_days` (`text[]`), `opens_at`, `closes_at` (`time`), `phone`, `whatsapp`, `email`, `judicial_contact` | `slug` único entre activos |
| `faq_entries` | `tenant_id`, `question`, `answer`, `position` | índice (`tenant_id`, `position`) |
| `payment_methods` | `tenant_id`, `name`, `instructions`, `position` | índice (`tenant_id`, `position`) |
| `document_types` | `code` (PK: `DNI`, `FOREIGN_ID`, `RUC`, `PASSPORT`), `name` | |
| `users` | `tenant_id` (nulo = equipo de Cléo), `first_name`, `paternal_surname`, `maternal_surname` (nulo), `full_name` (generada), `document_type` → `document_types.code`, `document_number`, `email`, `is_available` (falso por defecto) | `email` único entre activos; (`tenant_id`, `document_type`, `document_number`) único entre activos |
| `credentials` | `user_id`, `password_hash`, `last_login_at` (nulo) | `user_id` único entre activos |
| `roles` | `code` (PK: `OWNER`, `ADMIN`, `SUPERVISOR`, `ADVISOR`), `name`, `description` | |
| `user_roles` | `user_id`, `role_code` | PK (`user_id`, `role_code`) |
| `tenant_apis` | `tenant_id`, `tool`, `visibility` (`PUBLIC`, `PRIVATE`), `definition` (`jsonb`), `secret_ciphertext` (`bytea`, nulo), `is_enabled` | (`tenant_id`, `tool`) único entre activos |
| `threads` | `tenant_id`, `customer_ref` (nulo sin sesión), `mode` (`BOT`, `ADVISOR`, `CLOSED`), `last_seq` | índice (`tenant_id`, `created_at`) para el dashboard |
| `messages` | `thread_id`, `seq`, `author` (`CUSTOMER`, `BOT`, `ADVISOR`, `SYSTEM`), `advisor_id` → `users` (nulo), `text` (enmascarado) | (`thread_id`, `seq`) único |
| `handoffs` | `tenant_id`, `thread_id`, `kind` (`LIVE`, `CALLBACK`), `reason`, `summary`, `status` (`WAITING`, `TAKEN`, `RETURNED`, `CLOSED`), `outcome` (nulo: `RESOLVED`, `AGREEMENT_REGISTERED`, `NO_RESPONSE`, `OTHER_CHANNEL`), `advisor_id` → `users` (nulo), `taken_at`, `ended_at` | índice (`tenant_id`, `status`) para la bandeja |

- **Nombres:** en inglés, según el glosario (`stack_tecnologico.md` §7.5). La tabla de "login" se llama `credentials`, y la de "rolUsuario", `user_roles`.
- **Estados como `text` con `CHECK`**, no como `ENUM` de Postgres: agregar un valor después es cambiar un `CHECK`, no reescribir el tipo.
- **Catálogos con código como clave** (`roles.code`, `document_types.code`): el código es estable y legible en las consultas y en las semillas. Una clave `uuid` obligaría a buscar el id en cada consulta.
- **Contactos y horario en `tenants`**, no en tablas aparte: son 1 a 1 con la empresa. Las listas (FAQ y medios de pago) sí son tablas, con `position` para que la empresa las ordene.
- **`tenant_apis.definition` en `jsonb`:** guarda lo que la empresa sube (URL, método, mapeo). Su forma la define y valida `tenant-integrations`. Aquí solo se fijan las columnas que se consultan: empresa, tool, visibilidad y si está activa.
- **`tool`** es el nombre de la tool de Cléo que usa esa API (`get_debts`, `get_campaigns`, `quote_agreement`, `register_agreement`, `get_cna_status`). La lista válida la decide `tenant-integrations`, así que aquí va sin `CHECK`.
- **`full_name`:** `GENERATED ALWAYS AS (first_name || ' ' || paternal_surname || coalesce(' ' || maternal_surname, '')) STORED`.
- **`user_roles` y el borrado lógico:** como la clave es (`user_id`, `role_code`), volver a asignar un rol quitado limpia su `deleted_at` (upsert), en lugar de crear otra fila.

### Auditoría en la base, no en el ORM

- `created_at` y `modified_at` usan `server_default now()`.
- Una función `cleo.touch_modified_at()` y un trigger `BEFORE UPDATE` por tabla ponen `modified_at = now()`.

Así se cumple también en los `UPDATE` escritos a mano, como la toma atómica de un caso. *Alternativa:* `onupdate` de SQLAlchemy, que no cubre esas consultas.

### Unicidad entre activos

Las claves únicas de negocio son índices parciales `WHERE deleted_at IS NULL`. Esto cumple «un registro borrado no cuenta para la unicidad» sin lógica en la aplicación.

### Modelos SQLAlchemy

- Un mixin `Audited` en `infrastructure/models.py` declara las tres columnas una sola vez.
- Todas las tablas viven en ese mismo archivo, que queda por debajo de 300 líneas.
- `vault_entries` no usa el mixin (ver specs `data-governance`, Excepciones por privacidad).

### Semilla de "Cobranzas Demo"

- `uv run python -m cleo.infrastructure.seed` lee el YAML y el `.md` con el cargador actual (`read_tenant_file`, sin resolver secretos). Cada `## Pregunta` del `.md` es una fila de `faq_entries`.
- Crea la empresa solo si no existe un registro activo con ese `slug`; si existe, no la toca. Se puede repetir sin duplicar nada y nunca pisa lo que la empresa editó desde la plataforma. *Alternativa:* upsert y reemplazo, que borraría esas ediciones.
- El YAML gana dos campos, `description` y `chat_color` (por defecto `#1D4ED8`, el `primary` de `docs/diseno.md`), que se agregan también al modelo del archivo para no romper `extra="forbid"`.
- Los catálogos van en la migración, porque sin ellos la plataforma no funciona. Los usuarios de prueba van en `platform-auth`, porque necesitan el hash de contraseña.

### Secretos

`secret_ciphertext` se cifra con Fernet y la misma `VAULT_KEY` de la bóveda. Una segunda clave sería configuración que hoy no aporta nada (`stack_tecnologico.md` §7.3, regla 8). Este cambio solo crea la columna; cifrar y descifrar lo hace `tenant-integrations`.

## Risks / Trade-offs

- [El código olvida filtrar `deleted_at IS NULL` y muestra registros borrados] → cada cambio que lea estas tablas debe incluir un test con una fila borrada. Lo pide la spec de cada pantalla.
- [Conservar mensajes con borrado lógico choca con la retención de 90 días (duda L1)] → el borrado lógico es para errores de operación. El plazo legal lo cumplirá una tarea de purga física (fuera de alcance), y los mensajes ya se guardan enmascarados.
- [El esquema completo por adelantado puede no calzar con lo que necesite una pantalla] → los cambios posteriores pueden agregar una migración propia después de unirse, en orden, nunca en paralelo.
- [Documento de identidad de los usuarios de la plataforma: dato personal] → lo pidió el owner. Vive solo en Postgres, nunca llega al LLM ni a LangSmith.

## Migration Plan

- `alembic upgrade head` aplica `0003` sobre `0002`.
- `downgrade` elimina las tablas en orden inverso, la función del trigger y los catálogos.
- La API sigue leyendo el YAML, así que aplicar este cambio no altera el comportamiento de Cléo.
