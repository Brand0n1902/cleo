# Tasks

## 1. API

- [x] 1.1 Implementar `application/tenant_settings.py` (modelos de entrada, `contrast_with_white`, `check_profile`, `check_item`, `InvalidSettings`) y verificarlo con tests unitarios (contraste de `#1D4ED8` ≈ 6.7 y de `#38BDF8` < 4.5, horario invertido, nombre vacío, zona horaria inexistente, día repetido, correo inválido)
- [x] 1.2 Implementar `infrastructure/tenant_settings.py` (perfil; listar, crear al final, editar, borrar lógico y reordenar elementos de una lista, siempre por empresa y solo activos) y `api/routers/tenant_settings.py` con la línea en `api/app.py`; verificar con tests de integración los escenarios de `specs/tenant-settings` (403 por rol, owner con empresa, guardar perfil y leerlo con `get_tenant_by_id`, 422 con mensaje, color sin contraste, agregar al final y verlo en `get_faq`, reordenar medios de pago, borrado lógico con `deleted_at`, 404 sobre borrado o de otra empresa, 409 por lista desactualizada), `ruff` y `mypy`

## 2. Pantalla «Mi empresa»

- [x] 2.1 Crear `features/tenant-settings/` (servicio con `withTenant()`, `contrast.ts`, página con pestañas, `profile-form.ts` con vista previa y aviso de contraste, `ordered-list.ts` para FAQ y medios de pago con edición en línea, agregar, borrar con confirmación en línea, subir/bajar, carga, vacío, guardado y error) y agregar la entrada en `NAV_ITEMS` (`/empresa`, `building`, `OWNER`/`ADMIN`) y la ruta hija; verificar con tests de Vitest (contraste, vista previa que bloquea guardar, lista vacía, borrado con confirmación, reordenar envía los ids) y con `ng lint`, `ng test` y `ng build`

## 3. Integración

- [x] 3.1 Verificar de punta a punta con la API levantada y la base sembrada (por HTTP; la pantalla queda cubierta por sus tests y el build): entrar como `admin@cobranzasdemo.example`, cambiar el color y el nombre del asistente, agregar, ordenar y borrar una pregunta, y comprobar en la base que la FAQ activa y el perfil cambiaron
