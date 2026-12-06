# Tasks

## 1. Modelos y migración

- [x] 1.1 Agregar a `infrastructure/models.py` el mixin `Audited` (`created_at`, `modified_at` con `server_default now()`, `deleted_at` nulo) y los modelos de las doce tablas de design.md (estados como `text` con `CHECK`, índices parciales `WHERE deleted_at IS NULL`, `full_name` generada); dejar `VaultEntry` sin el mixin; verificar con `uv run mypy` y `uv run ruff check`
- [x] 1.2 Escribir a mano `alembic/versions/0003_create_platform_schema.py`: tablas, índices, `CHECK`, la función `cleo.touch_modified_at()` con un trigger `BEFORE UPDATE` por tabla auditada, y los catálogos de roles y tipos de documento (nombre y descripción en español); `downgrade` en orden inverso; verificar `alembic upgrade head`, `downgrade 0002` y otra vez `upgrade head` contra el Postgres de Docker Compose
- [x] 1.3 Crear `tests/integration/test_platform_schema.py` (se omite sin `TEST_DATABASE_URL`, como `test_vault.py`) con los escenarios de `specs/data-governance` y `specs/platform-accounts`: fechas al insertar, `modified_at` con un `UPDATE` a mano, correo reutilizable tras borrar y duplicado activo rechazado, filas sin `tenant_id` o con empresa inexistente rechazadas, nombre completo con y sin apellido materno y tras corregir un apellido, documento repetido y tipo desconocido rechazados, segunda credencial activa rechazada, rol repetido sin duplicar, usuario nuevo no disponible y catálogos presentes; verificar que pasan con `TEST_DATABASE_URL` y se omiten sin ella

## 2. Semilla de "Cobranzas Demo"

- [x] 2.1 Agregar `description` y `chat_color` (`#1D4ED8`) a `tenants/cobranzas-demo.yaml` y al modelo del archivo en `infrastructure/tenants.py` (sin pasarlos a `Tenant` todavía); verificar que los tests de `test_tenants.py` siguen pasando y que la API arranca
- [x] 2.2 Implementar `infrastructure/seed.py` (`python -m cleo.infrastructure.seed`): crea la empresa si no existe (si existe no la toca, para no pisar lo editado desde la plataforma), con sus medios de pago y su FAQ (una fila por cada `## Pregunta`, en orden); verificar con un test de integración los escenarios de `specs/demo-data` (primera carga con 15 preguntas en orden y carga repetida sin duplicar)

## 3. Documentación

- [x] 3.1 Actualizar `docs/arquitectura/propuesta_arquitectura.md` §5 con las tablas reales, las columnas de auditoría, el borrado lógico y sus excepciones; agregar al glosario de `docs/arquitectura/stack_tecnologico.md` §7.5 `credentials`, `user_roles`, los códigos de rol, `document_type`, `tenant_api`, `PUBLIC`/`PRIVATE`, `faq_entry`, `payment_method` y las columnas de auditoría; agregar al README el comando de la semilla en «Modo desarrollo»; verificar que el comando documentado funciona contra Docker Compose
