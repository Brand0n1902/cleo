# Design

## Context

- Las tablas `tenants`, `faq_entries` y `payment_methods` ya existen (`platform-data-model`) y Cléo las lee en cada mensaje con `infrastructure/tenants.py` (`get_tenant_by_id/slug`, `get_faq`).
- `api/deps.py` ya da `DbSession`, `require_roles` y `TenantScope`. Los errores van como `{"detail": "<mensaje en español>"}`.
- La plataforma Angular cuelga cada sección de `NAV_ITEMS` y de un bloque de rutas hijas del shell; `TenantContext.withTenant()` agrega la empresa elegida por el `OWNER`.

## Goals / Non-Goals

**Goals:**
- Que la empresa edite todo lo que Cléo dice en su nombre, con validaciones en código.
- Una pantalla simple, mobile first, sin diálogos del navegador.

**Non-Goals:**
- Historial de cambios, edición simultánea con bloqueo, logo de la empresa.

## Decisions

### API (`/api/platform/company`, roles `OWNER` y `ADMIN`, siempre con `TenantScope`)

| Endpoint | Respuesta |
|---|---|
| `GET /company` | `Profile` |
| `PUT /company` `ProfileIn` | `Profile` |
| `GET /company/faq` | `[{id, question, answer, position}]` |
| `POST /company/faq` `{question, answer}` | el elemento creado (201), al final |
| `PUT /company/faq/{id}` `{question, answer}` | el elemento |
| `DELETE /company/faq/{id}` | 204 (borrado lógico) |
| `PUT /company/faq/order` `{ids: [...]}` | la lista en el nuevo orden |
| `…/company/payment-methods…` | lo mismo con `{name, instructions}` |

- `Profile = ProfileIn + slug` (solo lectura). `ProfileIn = {name, description, assistant_name, chat_color, timezone, business_days, opens_at: "HH:MM", closes_at: "HH:MM", phone, whatsapp, email, judicial_contact}`.
- `PUT` completo del perfil, no `PATCH`: la pantalla siempre envía el formulario entero, y así no hay casos de campos parciales.
- El orden se guarda enviando la lista completa de ids. La pantalla mueve arriba/abajo y envía la lista; la API reasigna `position = 1..n`. Si los ids no son exactamente los activos, 409. *Alternativa:* `PATCH` de la posición de un elemento, que deja huecos y choques entre dos usuarios.

### Capas

- `application/tenant_settings.py` (sin FastAPI ni SQLAlchemy): los modelos de entrada, `contrast_with_white(hex)` (fórmula WCAG 2.1) y `check_profile` / `check_item`, que lanzan `InvalidSettings(mensaje)`.
- `infrastructure/tenant_settings.py`: las consultas. Las de lista reciben el modelo (`FaqEntry` o `PaymentMethod`) como parámetro, para no escribir dos veces las mismas cinco consultas. Todas filtran por `tenant_id` y `deleted_at IS NULL`.
- `api/routers/tenant_settings.py`: rutas finas; `InvalidSettings` → 422 con `detail` en texto.
- La validación de mensajes se hace en código propio y no con validadores de Pydantic, porque FastAPI devolvería sus errores como lista en inglés y el contrato es un texto en español. Los tipos (por ejemplo, la hora) los sigue validando Pydantic: la pantalla siempre envía horas válidas.

### Reglas de validación

- Obligatorios: `name`, `assistant_name`, `timezone`, al menos un día (`MON`…`SUN`, sin repetir), `opens_at < closes_at`.
- `timezone` debe existir en la base IANA (`zoneinfo`).
- `email`: opcional; si viene, una forma mínima `algo@dominio.tld`.
- Largos máximos según las columnas (nombre 120, asistente 60, teléfono y WhatsApp 40, correo 254, medio de pago 120), para que un texto largo sea un 422 claro y no un error de la base.
- `chat_color`: `#RRGGBB` y contraste con blanco ≥ 4.5:1. Se valida igual en el navegador para el aviso en vivo.

### Pantalla `features/tenant-settings/`

```
tenant-settings.ts          página con las tres pestañas (botones con role="tab")
tenant-settings.service.ts  HTTP con withTenant()
profile-form.ts             perfil + vista previa del chat + aviso de contraste
ordered-list.ts             lista editable reutilizada por FAQ y medios de pago (config por pestaña)
contrast.ts                 misma fórmula que la API
```

- FAQ y medios de pago tienen la misma forma (dos textos y un orden), así que comparten un componente configurado con sus etiquetas. *Alternativa:* dos componentes casi idénticos.
- Confirmación de borrado en línea: el botón «Borrar» se convierte en «¿Borrar? Sí · No» en la misma fila.
- La vista previa usa el color elegido solo en la burbuja del cliente (es dato de la empresa, no un color de la UI); la burbuja de Cléo usa `surface`/`text`.
- Al cambiar de empresa en el selector del `OWNER`, la página vuelve a cargar los datos.

## Risks / Trade-offs

- [Dos usuarios editan el perfil a la vez: gana el último] → aceptable con pocos administradores por empresa; el orden de listas sí detecta el choque (409).
- [El `ADMIN` puede cambiar el nombre de la empresa que también gestiona el `OWNER` en Empresas] → es el mismo campo; el último que guarda gana.

## Migration Plan

Sin migraciones. Rollback: quitar el router y la ruta.
