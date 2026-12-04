# platform-accounts Specification

## Purpose
Define quiénes pueden entrar a la plataforma de Cléo y con qué rol: usuarios de cada empresa y del equipo de Cléo, su documento de identidad, su contraseña protegida y sus roles.

## Requirements

### Requirement: Datos del usuario
Un usuario SHALL tener nombre, apellido paterno, apellido materno opcional, tipo y número de documento, correo y, si pertenece a una empresa, su `tenant_id`. Un usuario sin empresa MUST considerarse del equipo de Cléo.

#### Scenario: Asesor de una empresa
- **WHEN** se crea un usuario con `tenant_id` de "Cobranzas Demo"
- **THEN** queda asociado a esa empresa

#### Scenario: Usuario del equipo de Cléo
- **WHEN** se crea un usuario sin `tenant_id`
- **THEN** queda como usuario del equipo de Cléo

### Requirement: Nombre completo generado
El nombre completo MUST calcularlo la base a partir del nombre y los apellidos, y MUST NOT poder escribirse directamente, para que nunca quede desfasado.

#### Scenario: Cambio de apellido
- **WHEN** se corrige el apellido paterno de un usuario
- **THEN** su nombre completo refleja el apellido nuevo sin otra operación

#### Scenario: Sin apellido materno
- **WHEN** un usuario no tiene apellido materno
- **THEN** su nombre completo es el nombre y el apellido paterno, sin espacios sobrantes

### Requirement: Documento único por empresa
Dentro de una empresa MUST NOT existir dos usuarios activos con el mismo tipo y número de documento. El tipo de documento MUST ser uno del catálogo de tipos de documento.

#### Scenario: Documento repetido
- **WHEN** se crea un usuario con un DNI que ya tiene otro usuario activo de la misma empresa
- **THEN** la base rechaza la inserción

#### Scenario: Tipo de documento desconocido
- **WHEN** se crea un usuario con un tipo de documento que no está en el catálogo
- **THEN** la base rechaza la inserción

### Requirement: Credenciales separadas
La contraseña de un usuario SHALL guardarse en una tabla de credenciales aparte, una por usuario, y MUST almacenarse solo como hash, nunca en claro.

#### Scenario: Consulta de usuarios
- **WHEN** se consultan los datos de un usuario
- **THEN** la contraseña no forma parte de esos datos

#### Scenario: Segunda credencial
- **WHEN** se intenta crear una segunda credencial activa para el mismo usuario
- **THEN** la base rechaza la inserción

### Requirement: Roles y asignación
Los roles SHALL tener nombre y descripción. La asignación de roles MUST identificarse por el par usuario y rol, y un usuario SHALL poder tener varios roles.

#### Scenario: Dos roles
- **WHEN** a un usuario se le asignan los roles de supervisor y asesor
- **THEN** quedan dos asignaciones, una por rol

#### Scenario: Rol repetido
- **WHEN** se intenta asignar dos veces el mismo rol al mismo usuario
- **THEN** existe una sola asignación

### Requirement: Disponibilidad del asesor
Cada usuario SHALL tener un indicador de disponibilidad, apagado por defecto, que decide si una derivación es en vivo o un pedido de contacto.

#### Scenario: Usuario nuevo
- **WHEN** se crea un usuario sin indicar su disponibilidad
- **THEN** queda como no disponible
