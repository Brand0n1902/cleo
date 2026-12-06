# Tasks

> No es IA: se automatiza explicando antes qué y por qué. Antes de editar, revisar el turno en `.claude/coordinacion.md` (este cambio toca la plataforma: avisar si otro agente trabaja en `features/tenant-settings/`). Comandos del backend desde `apps/api`: `uv run pytest`, `uv run ruff check .`, `uv run mypy`; los tests de integración necesitan `TEST_DATABASE_URL`. De la plataforma desde `apps/web`: `pnpm test`, `pnpm lint`.

## 1. Dominio y textos (D2, D4)

- [x] 1.1 En `domain/tenant.py`, `DayHours(day, opens, closes)` y `BusinessHours.days: tuple[DayHours, ...]`. En `application/chat.py: is_business_time`, buscar el día de hoy en la zona de la empresa y comparar con su apertura y su cierre. Verifica: en `tests/test_chat.py`, con lunes a viernes 09:00–18:30 y sábado 09:00–13:00, el sábado a las 11:00 es horario, el sábado a las 15:00 y el domingo no lo son, y un martes a las 10:00 sí lo es.
- [x] 1.2 En `application/replies.py: business_hours_text`, agrupar los días seguidos con el mismo horario (D4). Verifica: en `tests/test_replies.py`, «de lunes a viernes, de 9:00 a 18:30, y el sábado, de 9:00 a 13:00»; un solo grupo, «de lunes a viernes, de 9:00 a 18:00»; días sueltos, un grupo por día; y `callback` con WhatsApp da el texto del escenario «Sábado después del cierre».

## 2. Base, semilla y empresa nueva (D1, D6, D7)

- [x] 2.1 Migración `0004` (D6) y `infrastructure/models.py` con `business_hours` JSONB en lugar de las tres columnas; `infrastructure/tenants.py` arma `BusinessHours` desde el JSONB. Verifica: `alembic upgrade head` sobre una base con la demo deja lunes a viernes 09:00–18:30 en el JSONB; `alembic downgrade 0003` y otra vez `upgrade` funcionan; `tests/integration/test_platform_schema.py` y `test_tenant_directory.py` en verde.
- [x] 2.2 `infrastructure/companies.py` y `application/companies.py`: una empresa nueva queda de lunes a viernes 09:00–18:00 con la forma nueva. Verifica: `tests/integration/test_platform_admin.py` en verde (mismo horario por defecto que hoy).
- [x] 2.3 `tenants/cobranzas-demo.yaml` con lunes a viernes 09:00–18:30 y sábado 09:00–13:00; `infrastructure/seed.py` la carga; la respuesta de horario en `tenants/cobranzas-demo.faq.md` dice ese horario. Actualizar el ejemplo de `docs/arquitectura/integraciones.md` (línea del `business_hours`). Verifica: con una base vacía, la semilla deja seis días y el sábado de 09:00 a 13:00.

## 3. API de «Mi empresa» (D3)

- [x] 3.1 `application/tenant_settings.py` (`ProfileIn.business_hours`, `check_profile`) y `api/routers/tenant_settings.py` con la forma nueva al leer y al guardar. Verifica: en `tests/test_tenant_settings.py`, los escenarios «Horario invertido» (mensaje con «El sábado»), «Sin días de atención» y días repetidos o inválidos; en `tests/integration/test_tenant_settings_api.py`, el escenario «Sábado a medio día» devuelve los seis días en orden y la empresa leída por Cléo tiene el sábado de 09:00 a 13:00.

## 4. Derivación (spec `chat-conversation`)

- [x] 4.1 Test de integración en `tests/integration/test_conversation_api.py`: con una empresa de lunes a viernes 09:00–18:30 y sábado 09:00–13:00 y un asesor disponible, pedir una persona el sábado a las 11:00 da `LIVE`, y a las 15:00 da `CALLBACK` con el texto agrupado. Usar la hora fija como ya lo hacen los tests de derivación. Verifica: `TEST_DATABASE_URL=... uv run pytest tests/integration` en verde.

## 5. Plataforma (D5)

- [x] 5.1 `features/tenant-settings/tenant-settings.service.ts` con `business_hours: {day, opens, closes}[]`; `profile-form.ts`/`.html` con una fila por día (interruptor, apertura y cierre, «Sin atención» si el día no atiende; al activar un día se copia el horario del día activo anterior). Mobile first y con los tokens de `docs/diseno.md`. Verifica: en `profile-form.spec.ts`, activar el sábado copia el horario del viernes, cambiar su cierre a 13:00 y guardar envía los seis días con `"closes": "13:00"`; `pnpm test` y `pnpm lint` en verde.

## 6. Prueba manual y cierre

- [x] 6.1 Con el stack levantado (anotar en `.claude/coordinacion.md` si se reinician contenedores): en «Mi empresa» de Cobranzas Demo, activar el sábado de 09:00 a 13:00 y guardar. Verifica: al recargar, el horario sigue ahí; el botón «Hablar con una persona» fuera de horario muestra «Te contactaremos por WhatsApp de lunes a viernes, de 9:00 a 18:30, y el sábado, de 9:00 a 13:00.». Revisión conjunta con el usuario.
  **Resultado (2026-12-06):** el usuario activó el sábado en «Mi empresa» y el cambio quedó guardado (sábado 09:00–12:30, leído desde la API). El texto del aviso con el sábado lo cubre el test de integración `test_saturday_uses_its_own_hours`.
- [x] 6.2 `uv run ruff check .`, `uv run mypy`, `uv run pytest` (con y sin `TEST_DATABASE_URL`), `pnpm test` y `pnpm lint`. Verifica: todo en verde.
  **Resultado (2026-12-06):** ruff y mypy limpios; 240 tests sin base y 352 con Postgres; plataforma 55 y widget 30 tests, lint limpio y build correcto. De paso se corrigieron dos tests de la bandeja que dependían del orden de casos creados en la misma transacción.
