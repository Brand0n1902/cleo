# platform-auth Specification

## Purpose
Controla quién entra a la plataforma de Cléo y qué puede hacer: login con correo y contraseña, sesión segura y permisos según el rol y la empresa del usuario.

## Requirements

### Requirement: Login con correo y contraseña
La plataforma SHALL permitir entrar con correo y contraseña. Con credenciales correctas MUST crear la sesión y devolver el nombre completo, la empresa y los roles del usuario; con credenciales incorrectas MUST responder lo mismo exista o no el correo.

#### Scenario: Credenciales correctas
- **WHEN** el asesor de "Cobranzas Demo" entra con su correo y su contraseña
- **THEN** recibe la sesión y ve su nombre, "Cobranzas Demo" y el rol `ADVISOR`

#### Scenario: Contraseña incorrecta o correo inexistente
- **WHEN** alguien entra con una contraseña incorrecta o con un correo que no existe
- **THEN** recibe el mismo error «Correo o contraseña incorrectos» y no se crea sesión

#### Scenario: Usuario borrado
- **WHEN** un usuario borrado lógicamente intenta entrar
- **THEN** recibe el mismo error de credenciales

### Requirement: Sesión en cookie firmada
La sesión MUST viajar en una cookie `httpOnly`, `SameSite=Lax`, firmada y con vencimiento de 12 horas, nunca en `localStorage`. En cada petición la API MUST verificar que el usuario y su empresa sigan activos.

#### Scenario: Sesión vencida o alterada
- **WHEN** llega una petición con una cookie vencida o con la firma alterada
- **THEN** la API responde 401

#### Scenario: Usuario borrado con sesión abierta
- **WHEN** un usuario con sesión abierta es borrado lógicamente
- **THEN** su siguiente petición recibe 401

### Requirement: Cerrar sesión
El usuario SHALL poder cerrar sesión; la cookie MUST quedar eliminada.

#### Scenario: Cerrar sesión
- **WHEN** el usuario cierra sesión
- **THEN** la siguiente petición sin volver a entrar recibe 401

### Requirement: Permisos por rol
Cada endpoint de la plataforma MUST declarar los roles que lo pueden usar y responder 403 a cualquier otro rol.

#### Scenario: Rol sin permiso
- **WHEN** un asesor llama a un endpoint reservado a administradores
- **THEN** recibe 403

### Requirement: Datos solo de la propia empresa
Un usuario con empresa MUST operar siempre sobre su empresa, aunque pida otra. El `OWNER` MUST indicar la empresa con la que trabaja en los endpoints que dependen de una empresa.

#### Scenario: Asesor pide otra empresa
- **WHEN** un usuario de "Cobranzas Demo" pide datos indicando el id de otra empresa
- **THEN** recibe 403

#### Scenario: Owner sin empresa elegida
- **WHEN** el owner llama a un endpoint de empresa sin indicar cuál
- **THEN** recibe 400 con el mensaje «Elige una empresa»
