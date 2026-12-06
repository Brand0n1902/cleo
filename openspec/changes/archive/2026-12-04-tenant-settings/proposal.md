# Proposal

## Why

Hoy lo que Cléo dice en nombre de una empresa (nombre, presentación, horario, contactos, preguntas frecuentes y medios de pago) solo se carga con la semilla. La empresa necesita gestionarlo ella misma desde la plataforma, y que el chat use su nombre y su color. Historias del product owner:

- «Como cliente la plataforma debe permitirme gestionar mi información estática que se usa para informar en el workflow».
- «Como cliente Cléo debe responder a nombre de la empresa».
- «Como cliente debo poder editar el color del chat».

## What Changes

- **API de configuración de la empresa** (`/api/platform/company`, roles `OWNER` y `ADMIN`):
  - leer y actualizar el perfil: nombre, descripción, nombre del asistente, color del chat, zona horaria, días y horario de atención, teléfono, WhatsApp, correo y contacto judicial;
  - preguntas frecuentes: listar, agregar, editar, borrar (borrado lógico) y reordenar;
  - medios de pago: lo mismo.
- **Validaciones en código:** campos obligatorios, apertura antes del cierre, zona horaria válida y un color del chat sobre el que el texto blanco tenga un contraste de al menos 4.5:1 (`docs/diseno.md` §7). Los errores llegan como un mensaje en español.
- **Pantalla «Mi empresa»** (`/empresa`) con tres pestañas: «Perfil y chat» (con vista previa del chat en vivo y aviso de contraste), «Preguntas frecuentes» y «Medios de pago» (edición en línea, agregar, borrar con confirmación en línea y ordenar). El `OWNER` trabaja sobre la empresa elegida en el selector.

**Fuera de alcance:** crear o borrar empresas y cambiar su `slug` (`platform-admin`); las APIs de la empresa (`tenant-integrations`); el logo de la empresa en el widget; la ampliación de frases prohibidas por empresa; un historial de cambios. Que el workflow y el widget usen estos datos ya está cubierto: leen la empresa de la base (`tenant-directory`).

## Capabilities

### New Capabilities
- `tenant-settings`: la empresa gestiona su perfil, la apariencia del chat, sus preguntas frecuentes y sus medios de pago desde la plataforma.

### Modified Capabilities
<!-- Ninguna. -->

## Impact

- API: `api/routers/tenant_settings.py`, `application/tenant_settings.py`, `infrastructure/tenant_settings.py`, una línea en `api/app.py`, tests.
- Web: `projects/platform/src/app/features/tenant-settings/`, una entrada en `core/navigation.ts` y un bloque de rutas en `app.routes.ts`.
- Sin migraciones: las tablas `tenants`, `faq_entries` y `payment_methods` ya existen.
