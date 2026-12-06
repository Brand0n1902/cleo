# Proposal — `per-day-business-hours`

## Why

Hoy el horario de atención es uno solo para todos los días: una lista de días con una única hora de apertura y una de cierre (`domain/tenant.py: BusinessHours`). Lo usual en una empresa de cobranza es atender de lunes a sábado con el sábado a medio día (por ejemplo, de lunes a viernes de 9:00 a 18:30 y el sábado de 9:00 a 13:00), y eso hoy no se puede configurar. Pasa lo siguiente:

- Si la empresa marca el sábado, Cléo ofrece una derivación en vivo (`LIVE`) a las 17:00 de un sábado, cuando ya no hay nadie.
- Si no lo marca, nunca deriva en vivo el sábado y el aviso de pedido de contacto informa mal el horario.

## What Changes

- Cada día de atención tiene su propia hora de apertura y de cierre. Un día sin horario es un día sin atención.
- **BREAKING (contrato interno):** el perfil de «Mi empresa» deja de usar `business_days`, `opens_at` y `closes_at` y pasa a un solo campo `business_hours`, una lista de `{day, opens, closes}`. Solo lo usa la plataforma, que se actualiza en este mismo cambio.
- Migración de la base: la columna `business_hours` (JSONB) reemplaza a las tres actuales. Los datos existentes se copian: cada día marcado recibe la apertura y el cierre que tenía.
- Formulario «Mi empresa», sección «Horario de atención»: una fila por día con su interruptor, la hora de apertura y la de cierre.
- Validación: al menos un día; días válidos y sin repetir; en cada día, la apertura antes del cierre. El mensaje de error nombra el día.
- Derivación: `LIVE` o `CALLBACK` según el horario **del día** en la zona horaria de la empresa.
- El aviso de pedido de contacto agrupa los días con el mismo horario: «Te contactaremos por WhatsApp de lunes a viernes, de 9:00 a 18:30, y el sábado, de 9:00 a 13:00.».
- Empresa de demostración: pasa a atender de lunes a viernes de 9:00 a 18:30 y el sábado de 9:00 a 13:00 (`tenants/cobranzas-demo.yaml`), y su FAQ dice ese horario.

**Fuera de alcance:**
- El tiempo máximo de espera de la derivación en vivo (5 minutos y luego pedido de contacto). Queda como limitación documentada del M2 en `docs/dudas_pendientes.md` (H1).
- Feriados, horarios partidos (dos turnos en un día) y horarios distintos por asesor.
- Cambiar el horario por defecto de una empresa nueva (sigue siendo de lunes a viernes de 9:00 a 18:00).

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `tenant-settings`: el perfil guarda un horario por día y la validación revisa cada día.
- `chat-conversation`: «Pedir una persona» usa el horario del día de hoy; el aviso de pedido de contacto describe los horarios por día.

## Impact

- **Backend:** `domain/tenant.py` (`BusinessHours`), `infrastructure/models.py` y la migración `0004`, `infrastructure/tenants.py`, `infrastructure/seed.py`, `infrastructure/companies.py` y `application/companies.py` (horario por defecto), `application/tenant_settings.py` (`ProfileIn`, `check_profile`), `api/routers/tenant_settings.py`, `application/chat.py` (`is_business_time`) y `application/replies.py` (`business_hours_text`).
- **Plataforma:** `features/tenant-settings/` (servicio, `profile-form.ts`, `.html` y `.spec.ts`).
- **Datos:** `tenants/cobranzas-demo.yaml` y `tenants/cobranzas-demo.faq.md`. La semilla no toca una empresa que ya existe, así que en una base ya creada el sábado de la demo se configura desde «Mi empresa». Eso sirve también de prueba manual.
- **Tests:** los que arman empresas con horario (unitarios e integración) cambian de forma, no de intención.
- Sin dependencias nuevas.
