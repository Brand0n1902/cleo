# service-health Specification

## Purpose
Permite que Docker Compose, la CI y el monitoreo sepan si `cleo-api` está en pie y si puede llegar a su base de datos, sin exponer información interna.

## Requirements

### Requirement: Estado saludable
La API SHALL responder `GET /api/health` con HTTP 200 y el cuerpo `{"status": "ok", "database": "ok"}` cuando la API está en funcionamiento y la base de datos responde a una consulta.

#### Scenario: API y base de datos disponibles
- **WHEN** un cliente llama a `GET /api/health` y la base de datos responde
- **THEN** la respuesta es HTTP 200 con `{"status": "ok", "database": "ok"}`

### Requirement: Estado degradado sin base de datos
La API SHALL responder `GET /api/health` con HTTP 503 y el cuerpo `{"status": "degraded", "database": "unavailable"}` cuando la base de datos no responde, y MUST hacerlo en un máximo de 3 segundos en lugar de quedarse esperando.

#### Scenario: Base de datos caída
- **WHEN** un cliente llama a `GET /api/health` y la base de datos no acepta conexiones
- **THEN** la respuesta es HTTP 503 con `{"status": "degraded", "database": "unavailable"}`

#### Scenario: Base de datos que no contesta
- **WHEN** un cliente llama a `GET /api/health` y la base de datos acepta la conexión pero no contesta
- **THEN** la API responde HTTP 503 en 3 segundos o menos

### Requirement: Sin datos internos ni autenticación
`GET /api/health` MUST funcionar sin autenticación y MUST NOT incluir en la respuesta cadenas de conexión, nombres de servidores, versiones ni mensajes de error internos.

#### Scenario: Respuesta mínima ante un error
- **WHEN** la base de datos falla con un error que incluye el nombre del servidor o credenciales
- **THEN** la respuesta solo contiene los campos `status` y `database`

#### Scenario: Llamada sin credenciales
- **WHEN** un cliente sin sesión ni token llama a `GET /api/health`
- **THEN** recibe el estado (200 o 503), nunca 401 ni 403
