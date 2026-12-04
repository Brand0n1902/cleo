# Design

## Context

- `tenant_apis` ya existe (`platform-data-model`): `tenant_id`, `tool`, `visibility`, `definition` (`jsonb`), `secret_ciphertext`, `is_enabled`, y un índice único (`tenant_id`, `tool`) entre activos.
- `CompanyApiClient` habla el contrato estándar de Cléo (`integraciones.md` §6) contra una `base_url` con una `X-Api-Key`. `build_company_client(session, tenant)` lo arma hoy desde variables de entorno y su firma no cambia (la usa `advisor-inbox`/el agente).
- `VAULT_KEY` (Fernet) ya cifra la bóveda; `platform-data-model` decidió reutilizarla para `secret_ciphertext`.

## Goals / Non-Goals

**Goals:**
- Un formato JSON corto que un desarrollador entienda con la plantilla.
- La regla «sin sesión no hay deudas» aplicada al configurar, no solo en el prompt.
- La demo sigue funcionando sin pasos manuales.

**Non-Goals:**
- Mapeo de campos, otros tipos de autenticación, botón «probar conexión».

## Decisions

### Formato

```json
{
  "apis": [
    {
      "tool": "get_debts",
      "visibility": "PRIVATE",
      "method": "GET",
      "url": "https://api.tuempresa.example/customers/{customer_ref}/debts",
      "auth": { "type": "api_key", "header": "X-Api-Key", "secret": "…" },
      "timeout_seconds": 5
    }
  ]
}
```

| Tool | Método (por defecto) | Marcadores obligatorios |
|---|---|---|
| `get_debts` | `GET` | `{customer_ref}` |
| `get_campaigns` | `GET` | `{customer_ref}`, `{debt_id}` |
| `get_cna_status` | `GET` | `{customer_ref}` |
| `quote_agreement` | `POST` (o `PUT`) | `{customer_ref}` |
| `register_agreement` | `POST` (o `PUT`) | `{customer_ref}` |

- Los cuerpos y las respuestas siguen el contrato estándar (§6 de `integraciones.md`); `register_agreement` siempre envía `Idempotency-Key`.
- `auth`: `{"type": "api_key", "header": "X-Api-Key", "secret"}` (`header` por defecto `X-Api-Key`) o `{"type": "bearer", "secret"}`. *Alternativa:* `none`, descartado porque una API privada sin autenticación expondría deudas.
- `visibility`: una API cuyos marcadores incluyen `{customer_ref}` debe ser `PRIVATE`. La regla se escribe sobre los marcadores, así que una tool futura sin `customer_ref` (por ejemplo, un horario de agencias) podrá ser `PUBLIC` sin cambiar el código. PRIVATE = solo nivel CLIENTE; PUBLIC = también nivel PÚBLICO.
- Se guarda en `definition` `{method, url, auth: {type, header}, timeout_seconds}`, sin el secreto; el secreto va cifrado en `secret_ciphertext`.

### Validación (`application/integrations.py`, sin FastAPI ni SQLAlchemy)

- `TOOLS`: la tabla de arriba (método por defecto, métodos permitidos, ruta estándar, etiqueta en español). Es la fuente única para validar, para la plantilla y para la semilla.
- `parse_upload(raw, existing_secret_tools, allow_http) -> (apis, errors)`: valida a mano para devolver mensajes en español por elemento (Pydantic los daría en inglés y por campo técnico). `errors = [{index, tool, messages}]`.
- URL: `https`, sin usuario/contraseña, y el host no puede ser `localhost` ni una IP literal privada, de loopback o link-local. `COMPANY_API_ALLOW_HTTP=true` (solo desarrollo y Compose) permite `http` y hosts locales, para subir la configuración de la API de demostración.
- Marcadores: los de la URL deben ser exactamente los de la tool.

### Guardado (`infrastructure/integrations.py`)

- `save_upload`: en una transacción, por cada API, actualiza la fila activa de esa tool o inserta una nueva. Si llega `secret`, lo cifra; si no, conserva el guardado. El borrado es `deleted_at = now()`.
- `load_endpoints(session, tenant_id)`: las APIs activas y no borradas, con el secreto descifrado, para el conector.

### API (`/api/platform/integrations`, `OWNER` y `ADMIN`, con `TenantScope`)

| Endpoint | Respuesta |
|---|---|
| `GET /integrations` | `[{tool, label, api: {visibility, method, url, auth_type, auth_header, timeout_seconds, is_enabled, has_secret, modified_at} \| null}]`, las cinco tools en orden |
| `POST /integrations/upload` `{apis: [...]}` | `{saved: [tool…]}`, o 422 `{detail, errors: [{index, tool, messages}]}` |
| `PATCH /integrations/{tool}` `{is_enabled}` | la API |
| `DELETE /integrations/{tool}` | 204 |
| `GET /integrations/template` | la plantilla JSON |

Por tool y no por id: hay una sola API activa por tool, y la URL se lee mejor.

### Conector

- `CompanyApiClient(endpoints: Mapping[str, Endpoint], transport=None)`, con `Endpoint(method, url, headers, timeout)`. Cada operación busca el `Endpoint` de su tool; si no está, `CompanyUnavailable`. Los marcadores se reemplazan con `quote(value, safe="")`.
- `CompanyApiClient.standard(base_url, api_key, ...)` arma las cinco con las rutas estándar; lo usan los tests y el test de contrato.
- `available_tools` dice qué tools tiene la empresa, para cuando conectemos el agente.
- `build_company_client(session, tenant)` conserva la firma y lee `load_endpoints`. Ya no hay respaldo en variables de entorno: `COBRANZAS_DEMO_API_URL/KEY` solo los usa la semilla.

### Pantalla `features/tenant-integrations/`

- `tenant-integrations.ts` (página), `integrations.service.ts`, `upload-panel.ts` (archivo o pegar, valida el JSON en el navegador y muestra los errores por elemento).
- El interruptor usa `role="switch"`. Borrar pide confirmación en línea, como en «Mi empresa».

## Risks / Trade-offs

- [Una URL pública que resuelve a una IP privada (DNS) evita el control] → el control solo mira el texto de la URL; la resolución al llamar queda para el proyecto final (`integraciones.md` §5).
- [Rotar `VAULT_KEY` deja ilegibles los secretos] → igual que la bóveda; la empresa vuelve a subir sus secretos.
- [Hoy `PUBLIC` siempre se rechaza] → es la regla de negocio; el product owner debe confirmar si espera alguna API pública en el M2.

## Migration Plan

- Sin migración. Ejecutar la semilla crea las APIs de "Cobranzas Demo" (el contenedor ya la ejecuta al arrancar).
- Rollback: volver a `company.py` con variables de entorno.
