# Tasks

## 1. Formato y validación

- [x] 1.1 Implementar `application/integrations.py` (`TOOLS`, `parse_upload`, plantilla) y verificar con tests unitarios: elemento válido con valores por defecto, tool desconocida, campo desconocido, marcador faltante o sobrante, método no permitido, URL `http` o IP privada (y permitida con `allow_http`), `PUBLIC` con `customer_ref` rechazado con el mensaje de la regla, tool repetida, tool nueva sin secreto, reemplazo sin secreto aceptado, y la plantilla pasa `parse_upload`

## 2. Guardado, API y conector

- [x] 2.1 Adaptar `CompanyApiClient` a `Endpoint` por tool (`standard()` para los tests, `available_tools`, marcadores codificados, `CompanyUnavailable` si falta la tool, `bearer`) y ajustar `test_company_api.py`, `test_ports_conformance.py` y `test_company_contract.py`; verificar con tests (URL y encabezados configurados, `cust%201`, tool sin configurar)
- [x] 2.2 Implementar `infrastructure/integrations.py` (guardar todo o nada con secreto cifrado o conservado, listar, activar, borrar lógico, `load_endpoints`), `api/routers/integrations.py` con su línea en `api/app.py`, `COMPANY_API_ALLOW_HTTP` en `Settings`, y reescribir `build_company_client`; verificar con tests de integración (403 por rol, subida válida y lista sin secretos, secreto cifrado en la base, 422 todo o nada con errores por elemento, reemplazo que deja una fila activa y no toca otras tools, reemplazo sin secreto, desactivar y borrar que excluyen la API del conector, plantilla) más `ruff` y `mypy`
- [x] 2.3 Extender la semilla con las APIs de "Cobranzas Demo" (idempotente), quitar el respaldo de entorno de `company.py`, y agregar `COMPANY_API_ALLOW_HTTP` a `.env.example` y `docker-compose.yml`; verificar con un test de la semilla (dos ejecuciones → cinco APIs activas) y ejecutando la semilla sobre la base local

## 3. Pantalla «Integraciones»

- [x] 3.1 Crear `features/tenant-integrations/` (servicio con `withTenant()`, página con las cinco tools, insignias, interruptor, «Secreto configurado», borrar con confirmación en línea, estado vacío para el desarrollador, «Descargar plantilla», panel de subida por archivo o pegado con errores por elemento) y agregar la entrada en `NAV_ITEMS` (`/integraciones`, `plug`) y la ruta; verificar con tests de Vitest (estado vacío, JSON inválido sin llamar a la API, errores por elemento de un 422, interruptor) y con `ng lint`, `ng test` y `ng build`

## 4. Documentación e integración

- [x] 4.1 Documentar el formato JSON, la regla PUBLIC/PRIVATE y los secretos en `docs/arquitectura/integraciones.md` (§2, §5 y una sección nueva); verificar que el ejemplo del documento pasa la validación
- [x] 4.2 Verificar de punta a punta con la API levantada y la base sembrada: listar las APIs de "Cobranzas Demo", subir un JSON con un error (nada cambia) y uno válido, desactivar y volver a activar, y que `build_company_client` arma el cliente con las APIs activas
