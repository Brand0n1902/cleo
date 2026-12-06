# Spec Delta

## MODIFIED Requirements

### Requirement: Perfil de la empresa
La plataforma SHALL mostrar y guardar el nombre, la descripción, el nombre del asistente, la zona horaria, el horario de atención, el teléfono, el WhatsApp, el correo y el contacto judicial. El horario de atención MUST guardarse por día: cada día de atención con su propia hora de apertura y de cierre; un día sin horario es un día sin atención. Los días MUST devolverse en el orden de la semana. Lo guardado MUST ser lo que Cléo usa desde el siguiente mensaje.

#### Scenario: Guardar el perfil
- **WHEN** un `ADMIN` cambia el nombre del asistente y guarda
- **THEN** la API devuelve el perfil actualizado y la empresa leída por Cléo tiene el nuevo nombre del asistente

#### Scenario: Sábado a medio día
- **WHEN** un `ADMIN` guarda de lunes a viernes de 09:00 a 18:30 y el sábado de 09:00 a 13:00
- **THEN** la API devuelve esos seis días con sus horarios, en orden de lunes a sábado, y la empresa leída por Cléo tiene el sábado de 09:00 a 13:00

### Requirement: Validación del perfil
El perfil MUST rechazarse con un mensaje en español, sin guardar nada, si falta el nombre, el nombre del asistente o algún día de atención, si un día no existe o se repite, si la zona horaria no existe, si en algún día la apertura no es anterior al cierre o si el correo no tiene forma de correo. El mensaje de un horario inválido MUST nombrar el día.

#### Scenario: Horario invertido
- **WHEN** se guarda el perfil con el sábado de 18:00 a 09:00
- **THEN** la API responde 422 con `{"detail": "El sábado, la hora de apertura debe ser anterior a la de cierre."}` y el perfil no cambia

#### Scenario: Sin días de atención
- **WHEN** se guarda el perfil sin ningún día de atención
- **THEN** la API responde 422 con `{"detail": "Elige al menos un día de atención."}` y el perfil no cambia

#### Scenario: Nombre vacío
- **WHEN** se guarda el perfil con el nombre en blanco
- **THEN** la API responde 422 con un mensaje que nombra el campo
