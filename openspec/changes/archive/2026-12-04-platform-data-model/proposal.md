# Proposal

## Why

El M2 ahora incluye la plataforma de la empresa: configurar lo que Cléo informa, registrar sus APIs, que sus asesores respondan, ver un dashboard y controlar quién entra. Todo eso necesita que los datos de cada empresa vivan en Postgres, no en archivos. Además, los cambios de la plataforma se van a construir en paralelo con varios agentes: si cada uno escribe su propia migración de Alembic, chocan al unirse. Este cambio crea **todo el esquema de una vez**, con las reglas de manejo responsable de datos que pidió el owner, para que los cambios siguientes solo agreguen comportamiento.

## What Changes

- **Columnas de auditoría en todas las tablas de negocio:** `created_at`, `modified_at` y `deleted_at`. `modified_at` lo mantiene la base con un trigger, no la aplicación. Borrar es marcar `deleted_at`; las filas borradas no cuentan para las claves únicas.
- **Empresas** (`tenants`): nombre, descripción, identificador corto, nombre del asistente, zona horaria, color del chat, horario de atención y contactos (lo que Cléo informa en nombre de la empresa).
- **Información estática que usa el workflow:** `faq_entries` (pregunta y respuesta, con orden) y `payment_methods` (nombre e instrucciones, con orden).
- **Cuentas de la plataforma:** `document_types` (tipo y nombre), `users` (nombre, apellido paterno, apellido materno, nombre completo generado, documento, tipo de documento, correo, empresa, disponible), `credentials` (usuario y hash de contraseña), `roles` (nombre y descripción) y `user_roles` (clave primaria usuario + rol). Un usuario sin empresa es del equipo de Cléo.
- **Catálogos iniciales en la migración:** roles `OWNER`, `ADMIN`, `SUPERVISOR`, `ADVISOR` y tipos de documento `DNI`, `FOREIGN_ID`, `RUC`, `PASSPORT`.
- **Integraciones:** `tenant_apis`, una fila por API que usa una tool de Cléo, con su visibilidad (`PUBLIC` o `PRIVATE`), su definición en JSON y su secreto cifrado.
- **Conversaciones** (una sola tabla para todas las empresas, con `tenant_id`): `threads`, `messages` (con `seq` único por conversación) y `handoffs` (derivaciones a un asesor). Con estas tablas se arman la bandeja del asesor y el dashboard.
- **Datos de "Cobranzas Demo":** un comando carga la empresa, su FAQ y sus medios de pago desde `tenants/` a la base. El YAML y el `.md` pasan a ser solo esa semilla.

**Fuera de alcance** (cada uno es un cambio propio, que puede avanzar en paralelo una vez aplicado este):
- Login, sesiones, permisos por rol y usuarios de prueba (`platform-auth`).
- Pantallas y endpoints de configuración, y que Cléo lea la empresa desde la base en lugar del YAML (`tenant-settings`).
- Formato del JSON de APIs, su carga y el uso de `tenant_apis` por los conectores (`tenant-integrations`).
- Bandeja del asesor (`advisor-inbox`), dashboard (`tenant-dashboard`) y widget (`chat-widget`).
- Notas internas, respuestas predefinidas y claves de idempotencia propias: se agregan cuando una pantalla o un flujo las use.
- La tarea que borra las conversaciones y la bóveda al vencer su plazo (duda L1).

## Capabilities

### New Capabilities
- `data-governance`: reglas que cumplen todas las tablas de Cléo: auditoría, borrado lógico, aislamiento por empresa y excepciones por privacidad.
- `platform-accounts`: estructura de usuarios, tipos de documento, credenciales, roles y su asignación.
- `demo-data`: carga de la empresa de demostración y de los catálogos iniciales en la base.

### Modified Capabilities
<!-- Ninguna: openspec/specs/ todavía está vacío (los cambios anteriores no se han archivado). -->

## Impact

- `apps/api/src/cleo/infrastructure/models.py`: todas las tablas nuevas, con una base común para las columnas de auditoría.
- `apps/api/alembic/versions/0003_create_platform_schema.py`: tablas, índices, trigger de `modified_at` y catálogos.
- `apps/api/src/cleo/infrastructure/seed.py`: carga de "Cobranzas Demo" desde `tenants/`.
- Tests de integración con Postgres (se omiten sin `TEST_DATABASE_URL`, como los de la bóveda).
- Documentación: `docs/arquitectura/propuesta_arquitectura.md` §5 (tablas) y el glosario de `docs/arquitectura/stack_tecnologico.md` §7.5.
- Sin cambios en el comportamiento actual de Cléo: sigue leyendo el YAML hasta que se aplique `tenant-settings`.
