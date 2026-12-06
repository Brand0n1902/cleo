# tenant-management Specification

## Purpose
Permite al equipo de Cléo dar de alta, editar y dar de baja a las empresas que usan Cléo, con valores por defecto que dejan a la empresa lista para configurarse.

## Requirements

### Requirement: Solo el owner gestiona empresas
Listar, crear, editar y desactivar empresas MUST estar permitido solo al rol `OWNER`.

#### Scenario: Administrador
- **WHEN** un administrador pide la lista de empresas
- **THEN** la API responde 403

### Requirement: Lista de empresas
El sistema SHALL listar las empresas activas con nombre, dirección (`slug`), descripción, nombre del asistente, zona horaria y número de usuarios activos.

#### Scenario: Empresa desactivada
- **WHEN** una empresa fue desactivada
- **THEN** no aparece en la lista ni en el selector de empresa del owner

### Requirement: Alta de empresa con valores por defecto
El sistema SHALL crear una empresa con nombre, descripción opcional y dirección; si no se envía la dirección, MUST derivarse del nombre (minúsculas, sin tildes, palabras unidas por guiones). Sin otros datos, el asistente SHALL llamarse «Cléo», la zona horaria SHALL ser `America/Lima` y el horario de lunes a viernes de 09:00 a 18:00.

#### Scenario: Alta con lo mínimo
- **WHEN** el owner crea «Recuperos Andinos S.A.C.» sin dirección
- **THEN** la empresa queda con la dirección `recuperos-andinos-s-a-c`, el asistente «Cléo», zona `America/Lima` y horario de lunes a viernes de 09:00 a 18:00

#### Scenario: Zona horaria inválida
- **WHEN** la zona horaria no es una zona IANA válida
- **THEN** la API responde 422 con un mensaje en español

### Requirement: Dirección única y válida
La dirección MUST tener solo minúsculas, números y guiones simples (hasta 64 caracteres) y MUST ser única entre las empresas activas; si se repite, el sistema SHALL responder 409 con un mensaje en español.

#### Scenario: Dirección repetida
- **WHEN** se crea una empresa con la dirección de otra empresa activa
- **THEN** la API responde 409 con «Ya existe una empresa con esa dirección.»

#### Scenario: Dirección con espacios
- **WHEN** la dirección es «mi empresa»
- **THEN** la API responde 422

### Requirement: Edición de datos básicos
El sistema SHALL permitir al owner editar el nombre, la dirección y la descripción de una empresa activa.

#### Scenario: Cambio de nombre
- **WHEN** el owner cambia el nombre de una empresa
- **THEN** la lista y el selector muestran el nombre nuevo

### Requirement: Desactivación de empresa
Desactivar una empresa SHALL borrarla lógicamente; desde entonces sus usuarios MUST NOT poder entrar y sus datos MUST NOT aparecer en la plataforma.

#### Scenario: Usuarios de una empresa desactivada
- **WHEN** el owner desactiva una empresa
- **THEN** su administrador ya no puede entrar

### Requirement: Primer administrador
Después de crear una empresa, la pantalla «Empresas» SHALL ofrecer crear su primer administrador, llevando al owner a «Usuarios» con esa empresa elegida.

#### Scenario: Crear administrador
- **WHEN** el owner pulsa «Crear administrador» tras crear una empresa
- **THEN** llega a «Usuarios» con la empresa nueva elegida en el selector y el panel de alta abierto
