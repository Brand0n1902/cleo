# Design — `per-day-business-hours`

## Context

Ver `proposal.md` (Why). Dónde vive hoy el horario:

- **Base:** `tenants.business_days` (`ARRAY(String(3))`), `opens_at` y `closes_at` (`Time`) en `infrastructure/models.py`. Migraciones en `apps/api/alembic/versions/` (la última es `0003`).
- **Dominio:** `BusinessHours(days, opens, closes)` dentro de `Support` (`domain/tenant.py`). Lo arma `infrastructure/tenants.py` desde la fila.
- **Lógica:** `application/chat.py: is_business_time` (día y hora en la zona de la empresa) → `handoff_kind`. `application/replies.py: business_hours_text` arma «de lunes a viernes, de 9:00 a 18:30»; supone días seguidos.
- **«Mi empresa»:** `ProfileIn` y `check_profile` (`application/tenant_settings.py`), el router `api/routers/tenant_settings.py` y en la plataforma `features/tenant-settings/` (servicio escrito a mano, `profile-form`).
- **Empresa nueva:** `application/companies.py` define el horario por defecto (lunes a viernes de 9:00 a 18:00) y `infrastructure/companies.py` lo guarda.
- **Semilla:** `infrastructure/seed.py` lee `tenants/cobranzas-demo.yaml` y no toca una empresa que ya existe. Corre en cada arranque del contenedor, después de `alembic upgrade head`.

## Goals / Non-Goals

**Goals:**
- Una sola forma del horario en todas las capas: una lista de `{day, opens, closes}` en el orden de la semana.
- Que la migración conserve el horario de las empresas que ya existen.

**Non-Goals:**
- Una tabla nueva o horarios con historial.
- Cambiar cómo se elige `LIVE` o `CALLBACK` más allá del horario (la disponibilidad de los asesores sigue igual).

## Decisions

### D1. Una columna JSONB `business_hours` en `tenants`

`[{"day": "MON", "opens": "09:00", "closes": "18:30"}, …]` reemplaza a `business_days`, `opens_at` y `closes_at`.

- **Por qué:** el horario siempre se lee y se guarda entero junto con la empresa. Con una columna basta, sin joins ni tabla nueva.
- **Descartado:** una tabla `tenant_business_hours` (una fila por día). Necesitaría sus propias columnas de auditoría y borrado lógico para algo que nunca se consulta por separado.

### D2. Dominio: `DayHours` y `BusinessHours.days`

```python
class DayHours(_Config):
    day: str          # MON … SUN
    opens: time
    closes: time

class BusinessHours(_Config):
    days: tuple[DayHours, ...]   # in week order; a missing day has no service
```

`is_business_time` busca el día de hoy (en la zona de la empresa) y compara con su apertura y su cierre. Si no lo encuentra, es fuera de horario.

### D3. El perfil usa la misma forma

`ProfileIn.business_hours: list[DayHoursIn]`, tanto al leer como al guardar. `check_profile` valida:
- al menos un día;
- días válidos y sin repetir;
- en cada día, la apertura antes del cierre, con un mensaje que nombra el día («El sábado, la hora de apertura debe ser anterior a la de cierre.»).

Devuelve los días en el orden de la semana, como hoy.

### D4. El texto agrupa los días seguidos con el mismo horario

`business_hours_text` recorre los días en orden y junta los seguidos que tienen la misma apertura y el mismo cierre:

- un grupo de varios días: «de lunes a viernes, de 9:00 a 18:30»;
- un grupo de un día: «el sábado, de 9:00 a 13:00»;
- los grupos se unen con «, » y el último con «, y ».

Así, «Te contactaremos por WhatsApp de lunes a viernes, de 9:00 a 18:30, y el sábado, de 9:00 a 13:00.». Con días sueltos (lunes, miércoles, viernes) sale un grupo por día. Es más largo, pero correcto; el texto de hoy se equivocaba en ese caso.

### D5. Formulario: una fila por día

En «Horario de atención», una fila por cada día de la semana con:
- un interruptor (atiende o no);
- la hora de apertura y la de cierre si el día está activo, o «Sin atención» si no lo está.

Al activar un día se copia el horario del día activo anterior (o 09:00–18:00 si no hay ninguno), para no tipear seis veces lo mismo. En el celular, cada fila ocupa el ancho y las horas van debajo del nombre del día.

### D6. Migración `0004` con copia de datos

1. Agrega `business_hours JSONB NOT NULL DEFAULT '[]'`.
2. Copia los datos: por cada empresa, un elemento por día de `business_days`, con `opens_at` y `closes_at`.
3. Quita las tres columnas viejas.

El `downgrade` hace lo inverso, tomando la apertura y el cierre del primer día.

### D7. Semilla de la demo con la misma forma

`tenants/cobranzas-demo.yaml` pasa a una lista por día (lunes a viernes 09:00–18:30, sábado 09:00–13:00), igual que la base: un solo formato, aunque sea un poco más largo. Se actualiza la respuesta de horario de la FAQ.

## Risks / Trade-offs

- **[Riesgo] La base de demostración ya creada no recibe el sábado**, porque la semilla no toca una empresa existente. → Se configura desde «Mi empresa» en la prueba manual, que muestra justo la función nueva. Una base nueva (CI, otra máquina) ya trae el sábado.
- **[Riesgo] La plataforma vieja en caché envía los campos anteriores** tras el despliegue. → La API responde 422 por campo faltante. Al recargar se usa la nueva; son la misma entrega y el mismo despliegue.
- **[Trade-off] JSONB no valida la forma en la base.** → La forma la garantizan `check_profile` (único punto de escritura desde la plataforma), la semilla y la migración.

## Migration Plan

1. `alembic upgrade head` (lo hace el contenedor al arrancar) convierte los datos.
2. Se despliegan juntas la API y la plataforma.
3. **Para volver atrás:** `alembic downgrade 0003` (pierde las horas distintas por día; queda la del primer día) y la versión anterior del código.
