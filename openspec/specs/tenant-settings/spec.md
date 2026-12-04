# tenant-settings Specification

## Purpose
Permite que cada empresa gestione desde la plataforma lo que Cléo informa en su nombre (perfil, horario, contactos, preguntas frecuentes y medios de pago) y la apariencia de su chat, sin depender del equipo de Cléo.

## Requirements

### Requirement: Acceso por rol y empresa
Solo los roles `OWNER` y `ADMIN` SHALL leer o cambiar la configuración de una empresa. Un `ADMIN` MUST trabajar únicamente sobre su empresa; el `OWNER`, sobre la empresa que eligió.

#### Scenario: Rol sin permiso
- **WHEN** un `ADVISOR` o un `SUPERVISOR` pide el perfil de su empresa
- **THEN** la API responde 403

#### Scenario: Owner con empresa elegida
- **WHEN** el `OWNER` pide el perfil indicando una empresa activa
- **THEN** recibe el perfil de esa empresa

### Requirement: Perfil de la empresa
La plataforma SHALL mostrar y guardar el nombre, la descripción, el nombre del asistente, la zona horaria, los días y el horario de atención, el teléfono, el WhatsApp, el correo y el contacto judicial. Lo guardado MUST ser lo que Cléo usa desde el siguiente mensaje.

#### Scenario: Guardar el perfil
- **WHEN** un `ADMIN` cambia el nombre del asistente y guarda
- **THEN** la API devuelve el perfil actualizado y la empresa leída por Cléo tiene el nuevo nombre del asistente

### Requirement: Validación del perfil
El perfil MUST rechazarse con un mensaje en español, sin guardar nada, si falta el nombre, el nombre del asistente o algún día de atención, si la zona horaria no existe, si la apertura no es anterior al cierre o si el correo no tiene forma de correo.

#### Scenario: Horario invertido
- **WHEN** se guarda el perfil con apertura 18:00 y cierre 09:00
- **THEN** la API responde 422 con `{"detail": "La hora de apertura debe ser anterior a la de cierre."}` y el perfil no cambia

#### Scenario: Nombre vacío
- **WHEN** se guarda el perfil con el nombre en blanco
- **THEN** la API responde 422 con un mensaje que nombra el campo

### Requirement: Color del chat accesible
El color del chat MUST ser un hex `#RRGGBB` sobre el que el texto blanco tenga un contraste de al menos 4.5:1. La pantalla SHALL mostrar una vista previa del chat con ese color y avisar antes de guardar si no cumple.

#### Scenario: Color con poco contraste
- **WHEN** se guarda el color `#38BDF8`
- **THEN** la API responde 422 con un mensaje que explica que el texto blanco no se leería bien, y el color no cambia

#### Scenario: Vista previa
- **WHEN** el usuario elige un color en «Perfil y chat»
- **THEN** la burbuja del cliente de la vista previa usa ese color al instante y, si el contraste es menor a 4.5:1, aparece un aviso y no se puede guardar

### Requirement: Preguntas frecuentes
La empresa SHALL listar, agregar, editar, borrar y reordenar sus preguntas frecuentes. La pregunta y la respuesta son obligatorias. Una pregunta nueva va al final.

#### Scenario: Agregar y editar
- **WHEN** un `ADMIN` agrega una pregunta y luego cambia su respuesta
- **THEN** la pregunta aparece al final de la lista con la nueva respuesta, y la FAQ que usa Cléo la incluye

#### Scenario: Pregunta sin respuesta
- **WHEN** se guarda una pregunta con la respuesta vacía
- **THEN** la API responde 422 y no se guarda

### Requirement: Medios de pago
La empresa SHALL listar, agregar, editar, borrar y reordenar sus medios de pago. El nombre y las instrucciones son obligatorios. Cléo MUST ofrecer solo los medios de pago activos, en ese orden.

#### Scenario: Reordenar
- **WHEN** un `ADMIN` sube el tercer medio de pago al primer lugar
- **THEN** la lista y los medios de pago que usa Cléo quedan en el nuevo orden

### Requirement: Borrado lógico
Borrar una pregunta o un medio de pago MUST marcarlo como borrado sin eliminar la fila. Lo borrado MUST NOT aparecer en la plataforma ni en lo que usa Cléo, y no se puede editar. La pantalla SHALL pedir confirmación en línea, sin diálogos del navegador.

#### Scenario: Borrar un medio de pago
- **WHEN** un `ADMIN` confirma el borrado de un medio de pago
- **THEN** desaparece de la lista y de la empresa que lee Cléo, y su fila sigue en la base con `deleted_at`

#### Scenario: Editar algo borrado o de otra empresa
- **WHEN** se intenta editar una pregunta borrada o de otra empresa
- **THEN** la API responde 404

### Requirement: Orden con la lista vigente
Reordenar MUST recibir todos los elementos activos de la lista. Si la lista enviada no coincide con la vigente (alguien la cambió), la API MUST responder 409 sin cambiar el orden.

#### Scenario: Lista desactualizada
- **WHEN** se envía un orden que no incluye una pregunta agregada después por otro usuario
- **THEN** la API responde 409 con «La lista cambió mientras la editabas. Recarga e inténtalo de nuevo.»

### Requirement: Pantalla Mi empresa
La sección «Mi empresa» SHALL tener las pestañas «Perfil y chat», «Preguntas frecuentes» y «Medios de pago», usable en el celular, con estados de carga, de lista vacía, de guardado y de error.

#### Scenario: Lista vacía
- **WHEN** la empresa no tiene medios de pago
- **THEN** la pestaña explica que Cléo no ofrecerá medios de pago hasta que agregue uno, con el botón para agregarlo

#### Scenario: Guardado
- **WHEN** se guarda un cambio con éxito
- **THEN** la pantalla lo confirma con un mensaje breve; si falla, muestra el mensaje de la API y conserva lo escrito
