# platform-shell Specification

## Purpose
Da a la plataforma de Cléo una estructura común e intuitiva: entrar, ver solo lo que corresponde a tu rol, cambiar de empresa si eres owner y salir, igual de cómodo en el celular que en el escritorio.

## Requirements

### Requirement: Pantalla de login
La plataforma SHALL mostrar una pantalla de login con correo, contraseña y el botón «Entrar». Mientras se valida MUST indicar que está cargando, y si falla MUST mostrar el mensaje de error sin borrar el correo.

#### Scenario: Login fallido
- **WHEN** el usuario escribe una contraseña incorrecta y presiona «Entrar»
- **THEN** ve «Correo o contraseña incorrectos», su correo sigue escrito y la contraseña queda vacía

#### Scenario: Ruta protegida sin sesión
- **WHEN** alguien abre una ruta de la plataforma sin sesión
- **THEN** ve el login y, al entrar, vuelve a la ruta que había pedido

### Requirement: Navegación según el rol
La plataforma SHALL mostrar solo las secciones que el rol del usuario puede usar: menú lateral en pantallas anchas y barra inferior en el celular.

#### Scenario: Asesor
- **WHEN** entra un usuario con solo el rol `ADVISOR`
- **THEN** su menú no muestra Integraciones, Usuarios ni Empresas

### Requirement: Selector de empresa del owner
El owner SHALL elegir la empresa con la que trabaja desde la estructura de la plataforma, y su elección MUST mantenerse al recargar.

#### Scenario: Owner cambia de empresa
- **WHEN** el owner elige "Cobranzas Demo"
- **THEN** las pantallas de empresa muestran los datos de "Cobranzas Demo" y la elección sigue tras recargar

### Requirement: Usuario y cierre de sesión visibles
La plataforma SHALL mostrar el nombre del usuario y su empresa, y permitir cerrar sesión desde cualquier pantalla.

#### Scenario: Cerrar sesión
- **WHEN** el usuario elige «Cerrar sesión»
- **THEN** vuelve al login y el botón «atrás» no muestra datos de la sesión anterior
