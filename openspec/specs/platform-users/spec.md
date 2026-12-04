# platform-users Specification

## Purpose
Permite al owner y al administrador de cada empresa decidir quién entra a la plataforma de Cléo y con qué rol, protegiendo los datos de cada empresa.

## Requirements

### Requirement: Lista de usuarios de la empresa
El sistema SHALL listar los usuarios activos de la empresa con la que opera la petición, con nombre completo, correo, tipo y número de documento, roles activos, disponibilidad y último ingreso. Solo `OWNER` y `ADMIN` MUST poder hacerlo, y un `ADMIN` MUST ver solo su empresa.

#### Scenario: Administrador
- **WHEN** el administrador de "Cobranzas Demo" pide la lista
- **THEN** ve los usuarios activos de "Cobranzas Demo" y ninguno de otra empresa

#### Scenario: Usuario desactivado
- **WHEN** un usuario fue desactivado
- **THEN** no aparece en la lista

#### Scenario: Supervisor
- **WHEN** un supervisor pide la lista
- **THEN** la API responde 403

### Requirement: Alta de usuario
El sistema SHALL crear un usuario en la empresa con la que opera la petición, con nombre, apellido paterno, apellido materno opcional, tipo de documento del catálogo, número de documento, correo, contraseña inicial de al menos 10 caracteres y al menos un rol. La contraseña MUST guardarse solo como hash.

#### Scenario: Alta correcta
- **WHEN** el administrador crea a una asesora con datos válidos
- **THEN** la API responde 201 y la asesora puede entrar con esa contraseña

#### Scenario: Contraseña corta
- **WHEN** la contraseña inicial tiene 9 caracteres
- **THEN** la API responde 422 con «La contraseña debe tener al menos 10 caracteres.»

#### Scenario: Tipo de documento desconocido
- **WHEN** el tipo de documento no está en el catálogo
- **THEN** la API responde 422 con un mensaje en español

### Requirement: Correo y documento únicos
El sistema MUST responder 409 con un mensaje en español cuando el correo ya lo usa otro usuario activo, o cuando el documento ya lo usa otro usuario activo de la misma empresa. Un usuario desactivado MUST NOT bloquear su correo ni su documento.

#### Scenario: Correo repetido
- **WHEN** se crea un usuario con el correo de otro usuario activo
- **THEN** la API responde 409 con «Ya existe un usuario con ese correo.»

#### Scenario: Documento repetido
- **WHEN** se crea un usuario con el DNI de otro usuario activo de la misma empresa
- **THEN** la API responde 409 con «Ya existe un usuario de esta empresa con ese documento.»

#### Scenario: Correo de un usuario desactivado
- **WHEN** se crea un usuario con el correo de un usuario desactivado
- **THEN** el alta es correcta

### Requirement: Roles según el tipo de usuario
Los usuarios de una empresa SHALL tener solo roles `ADMIN`, `SUPERVISOR` o `ADVISOR`. El rol `OWNER` MUST darlo solo un owner, y solo a usuarios del equipo de Cléo (sin empresa), que tienen únicamente ese rol.

#### Scenario: Administrador intenta dar owner
- **WHEN** un administrador crea o edita un usuario con el rol `OWNER`
- **THEN** la API lo rechaza y el usuario no queda con ese rol

#### Scenario: Owner agrega a alguien del equipo de Cléo
- **WHEN** un owner crea un usuario del equipo de Cléo
- **THEN** el usuario queda sin empresa y con el rol `OWNER`

#### Scenario: Administrador pide el equipo de Cléo
- **WHEN** un administrador pide la lista del equipo de Cléo
- **THEN** la API responde 403

### Requirement: Edición de usuario
El sistema SHALL permitir editar nombre, apellidos, documento, correo y roles de un usuario activo al que se tiene acceso. Quitar un rol MUST borrarlo lógicamente, y volver a darlo MUST reactivar la misma asignación. Nadie MUST poder cambiar sus propios roles.

#### Scenario: Cambio de roles
- **WHEN** a un asesor se le cambian los roles a supervisor
- **THEN** su rol de asesor queda borrado lógicamente y tiene el de supervisor

#### Scenario: Usuario de otra empresa
- **WHEN** un administrador edita un usuario de otra empresa
- **THEN** la API responde 404

#### Scenario: Propios roles
- **WHEN** un administrador se quita su propio rol de administrador
- **THEN** la API responde 403 con «No puedes cambiar tus propios roles.»

### Requirement: Cambio de contraseña por un administrador
El sistema SHALL permitir a `OWNER` y `ADMIN` poner una contraseña nueva de al menos 10 caracteres a un usuario al que tienen acceso; la anterior MUST dejar de servir.

#### Scenario: Contraseña nueva
- **WHEN** el administrador cambia la contraseña de un asesor
- **THEN** el asesor entra con la nueva y no con la anterior

### Requirement: Desactivación de usuario
Desactivar un usuario SHALL borrar lógicamente al usuario, su credencial y sus roles, y su sesión abierta MUST dejar de valer. Nadie MUST poder desactivarse a sí mismo.

#### Scenario: Desactivar a un asesor
- **WHEN** el administrador desactiva a un asesor
- **THEN** el asesor no puede entrar y su credencial y sus roles quedan con `deleted_at`

#### Scenario: Desactivarse a sí mismo
- **WHEN** un usuario intenta desactivarse
- **THEN** la API responde 403 con «No puedes desactivar tu propio usuario.»

### Requirement: Catálogo de tipos de documento
El sistema SHALL devolver los tipos de documento del catálogo con su código y nombre para elegirlos en el formulario.

#### Scenario: Catálogo
- **WHEN** el administrador abre el formulario de usuario
- **THEN** puede elegir DNI, Carné de extranjería, RUC o Pasaporte

### Requirement: Pantalla de usuarios
La pantalla «Usuarios» SHALL mostrar los usuarios en tabla en escritorio y en tarjetas en el celular, con búsqueda por nombre, correo o documento, chips de rol, creación y edición en un panel lateral, confirmación en línea antes de desactivar y avisos de éxito o error. El owner MUST poder alternar entre la empresa elegida y el equipo de Cléo.

#### Scenario: Confirmación en línea
- **WHEN** el administrador pulsa «Desactivar» en un usuario
- **THEN** la misma fila pide confirmar, sin una ventana del navegador

#### Scenario: Empresa sin usuarios
- **WHEN** la empresa no tiene usuarios
- **THEN** la pantalla invita a crear su primer administrador

#### Scenario: Viene de crear una empresa
- **WHEN** el owner llega desde «Crear administrador» de una empresa nueva
- **THEN** se abre el panel de alta con el rol `ADMIN` marcado
