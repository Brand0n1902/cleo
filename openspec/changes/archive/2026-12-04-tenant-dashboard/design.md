# Design

## Context

- `threads` (una fila por conversación, con `tenant_id` y `created_at`) y `handoffs` (con `thread_id`) ya existen, con el índice `ix_threads_tenant_created` pensado para este conteo (`platform-data-model`).
- `api/deps.py` da `TenantScope` y `require_roles`; `core/tenant-context.ts` da `tenantId` y `withTenant()` (`platform-foundation`).
- `tenants.timezone` guarda la zona IANA de cada empresa.

## Goals / Non-Goals

**Goals:**
- Una consulta por petición, agrupada en la base, sin tablas de agregados.
- Un gráfico sin librerías, legible en el celular y accesible.

**Non-Goals:**
- Caché o tablas de resumen: con el volumen del caso de referencia (≈ 100 conversaciones al mes) el `GROUP BY` sobre el índice es instantáneo.

## Decisions

### Contrato

`GET /api/platform/dashboard?months=6[&tenant_id=…]` — roles `OWNER`, `ADMIN`, `SUPERVISOR`; `months` entre 2 y 24.

```json
{
  "timezone": "America/Lima",
  "months": [
    {"month": "2026-07", "conversations": 0, "escalated": 0, "resolved_by_cleo": 0},
    {"month": "2026-12", "conversations": 10, "escalated": 2, "resolved_by_cleo": 8}
  ]
}
```

- Del más antiguo al actual: el último es el mes en curso y el penúltimo el anterior. Por eso `months` empieza en 2: el frontend siempre tiene con qué comparar, sin un objeto `current`/`previous` aparte.
- El porcentaje y las variaciones los calcula el frontend: son presentación, y así la API devuelve solo conteos.

### Consulta

- `application/dashboard.py`: funciones puras. `month_starts(now, tz, n)` da los primeros días de los últimos `n` meses en la zona de la empresa (cubre el cambio de año), y `fill_months(...)` arma la serie completa con ceros donde no hay filas.
- `infrastructure/dashboard.py`: un `SELECT` que agrupa por `to_char(date_trunc('month', created_at AT TIME ZONE :tz), 'YYYY-MM')`. Las derivadas se cuentan con `count(*) FILTER (WHERE EXISTS (handoff no borrado del thread))`, así una conversación con dos derivaciones cuenta una vez. Filtra por `tenant_id`, `deleted_at IS NULL` y `created_at >= inicio del primer mes`.
- *Alternativa:* `generate_series` en SQL para los meses vacíos; se descarta porque la serie en Python es más fácil de probar sin base.

### Qué cuenta como «derivada»

Cualquier derivación no borrada, en vivo o pedido de contacto (`CALLBACK`): en ambos casos la conversación necesitó una persona. «Resuelta por Cléo» es la diferencia.

### Pantalla

- `features/tenant-dashboard/dashboard.ts` + `dashboard.html`: un componente con signals. Un `effect` sobre `TenantContext.tenantId()` vuelve a pedir los datos, así el cambio de empresa del owner se refleja sin recargar. Sin servicio aparte: una sola llamada HTTP.
- Funciones puras exportadas (`summarize`, variación, etiquetas de mes en español) para probarlas sin DOM.
- Cuatro tarjetas (2 columnas en el celular, 4 en escritorio). La variación se muestra en texto neutro (`text-muted`): que suban las conversaciones no es bueno ni malo por sí mismo.
- Gráfico: barras apiladas en HTML/CSS (alturas en %), resueltas por Cléo en `primary` y derivadas en `border-strong` (3.2:1 sobre `bg`), con leyenda en texto. Cada barra lleva un `aria-label` con sus números y el contenedor es `role="img"` con un resumen; debajo, un `<details>` «Ver datos en tabla» con la tabla completa.
- Estados: cargando, error con «Reintentar», owner sin empresa elegida, y vacío cuando todos los meses están en cero.

## Risks / Trade-offs

- [Zona horaria inválida en `tenants.timezone`] → la valida quien la escribe (`tenant-settings`, `platform-admin`); aquí se usa tal cual.
- [El porcentaje con pocas conversaciones varía mucho] → se muestran también los números absolutos al lado.

## Migration Plan

Sin migración. Rollback: quitar el router, la ruta y la entrada del menú.
