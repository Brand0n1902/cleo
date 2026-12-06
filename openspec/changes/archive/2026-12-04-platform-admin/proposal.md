# Proposal

## Why

El owner del proyecto pidió que Cléo maneje responsablemente los datos de las empresas en la base y que se puedan **gestionar sus accesos**. Hoy los usuarios y las empresas solo existen por la semilla: no hay forma de dar de alta una empresa nueva, crear a su administrador, ni quitarle el acceso a alguien que se fue.

## What Changes

- **Usuarios** (`/usuarios`, roles `OWNER` y `ADMIN`): listar los usuarios de la empresa (nombre, correo, documento, roles, disponibilidad y último ingreso), crearlos con contraseña inicial, editarlos, cambiarles la contraseña y desactivarlos (borrado lógico del usuario, su credencial y sus roles). Catálogo de tipos de documento.
- **Reglas de acceso en código:** el `ADMIN` gestiona solo su empresa; los usuarios de empresa solo tienen roles `ADMIN`, `SUPERVISOR` o `ADVISOR`; el rol `OWNER` solo lo da un owner, creando a otra persona del **equipo de Cléo**; nadie se desactiva ni cambia sus propios roles; correo y documento repetidos responden 409 con un mensaje claro.
- **Empresas** (`/empresas`, rol `OWNER`): listar, crear (nombre, descripción, dirección `slug` derivada del nombre y editable, asistente «Cléo», zona `America/Lima` y horario lunes a viernes de 09:00 a 18:00 por defecto), editar sus datos básicos y desactivarla. Al crearla, la pantalla lleva al owner a crear su primer administrador.
- **Pantallas** con tabla en escritorio y tarjetas en el celular, búsqueda, panel lateral para crear y editar, confirmaciones en línea, chips de rol, avisos de éxito y error, y estados vacíos.

**Fuera de alcance:** invitación por correo y recuperación de contraseña, que el usuario cambie su propia contraseña, bloqueo por intentos, historial de auditoría visible, reactivar lo desactivado desde la pantalla, borrado físico, y la configuración de la empresa (asistente, horario, contactos, FAQ, medios de pago), que es de `tenant-settings`.

## Capabilities

### New Capabilities
- `platform-users`: alta, edición, cambio de contraseña y baja de los usuarios de la plataforma, con sus reglas de roles y de empresa.
- `tenant-management`: alta, edición y baja de las empresas que usan Cléo, por el equipo de Cléo.

### Modified Capabilities
<!-- Ninguna en openspec/specs/. -->

## Impact

- API: `application/users.py`, `application/companies.py`, `infrastructure/users.py`, `infrastructure/companies.py`, `api/routers/users.py`, `api/routers/companies.py` y dos líneas en `api/app.py`. Sin migraciones.
- Web: `features/platform-admin/`, dos entradas en `core/navigation.ts`, dos rutas en `app.routes.ts`, íconos nuevos en `shared/ui/icon.ts`, y una señal en `core/tenant-context.ts` para que el selector del shell recargue las empresas después de crear o desactivar una.
- Documentación: `docs/plan_m2.md`.
