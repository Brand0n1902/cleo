# chat-conversation Specification

## Purpose
Permite que el deudor converse con Cléo desde el widget de su empresa por una API pública: hilos, mensajes ordenados, identidad dada solo por el token de la empresa, privacidad del texto y pedido de una persona.

## Requirements

### Requirement: Apariencia del chat por empresa
La API pública SHALL devolver, por el `slug` de una empresa activa, su nombre, el nombre de su asistente, su color de chat y sus canales de contacto (teléfono, WhatsApp, correo; vacíos si no los configuró). Para un `slug` inexistente o borrado MUST responder 404.

#### Scenario: Empresa activa
- **WHEN** el widget pide la apariencia de `cobranzas-demo`
- **THEN** recibe `company_name` "Cobranzas Demo", su `assistant_name`, su `chat_color` y sus `phone`, `whatsapp` y `email`

#### Scenario: Empresa inexistente
- **WHEN** el widget pide la apariencia de un `slug` que no existe o está borrado
- **THEN** recibe 404 con `{"detail": "No encontramos esa empresa."}`

### Requirement: Abrir una conversación
La API pública SHALL crear un hilo para una empresa activa y devolver su `thread_id`. El hilo MUST empezar en modo bot y sin mensajes.

#### Scenario: Visitante sin sesión
- **WHEN** el widget abre una conversación sin token de identidad
- **THEN** recibe un `thread_id` nuevo y el hilo no tiene cliente asociado (nivel PÚBLICO)

### Requirement: Identidad solo por el token de la empresa
La identidad del deudor MUST salir solo de un token JWT HS256 `{tenant, customer_ref, exp}` firmado con el secreto de esa empresa. Un token válido asocia su `customer_ref` al hilo; uno inválido, vencido o de otra empresa MUST tratarse como sin sesión. El texto del chat nunca cambia la identidad.

#### Scenario: Token válido
- **WHEN** el widget abre una conversación con un token vigente firmado por "Cobranzas Demo"
- **THEN** el hilo queda asociado a ese `customer_ref` (nivel CLIENTE)

#### Scenario: Token vencido, alterado o de otra empresa
- **WHEN** el token está vencido, tiene la firma alterada o su `tenant` no es la empresa del hilo
- **THEN** la conversación sigue sin cliente asociado y no hay error

#### Scenario: Iniciar sesión a mitad de la conversación
- **WHEN** un hilo sin cliente recibe un mensaje con un token válido
- **THEN** el hilo queda asociado a ese `customer_ref`

#### Scenario: Token de otro cliente en un hilo ya asociado
- **WHEN** un hilo asociado a un cliente recibe un mensaje con un token válido de otro cliente
- **THEN** la API responde 403 y no guarda el mensaje

### Requirement: Enviar un mensaje
La API pública SHALL guardar el mensaje del cliente y devolver los mensajes creados por esa petición, cada uno con `seq`, `author`, `text`, `created_at` (y `advisor_name` si el autor es un asesor). En modo bot MUST agregar la respuesta del bot; en modo asesor el mensaje MUST quedar para el asesor y el bot MUST NOT responder.

#### Scenario: Modo bot
- **WHEN** el cliente escribe en un hilo en modo bot
- **THEN** recibe su mensaje (`CUSTOMER`) y la respuesta del bot (`BOT`), con `seq` consecutivos

#### Scenario: Modo asesor
- **WHEN** el cliente escribe en un hilo derivado a un asesor
- **THEN** recibe solo su mensaje, y el asesor lo ve en la bandeja

#### Scenario: Mensaje vacío o demasiado largo
- **WHEN** el texto está vacío o supera 1000 caracteres
- **THEN** la API responde 400 con un `detail` en español y no guarda nada

#### Scenario: Hilo cerrado
- **WHEN** el cliente escribe en un hilo que un asesor cerró
- **THEN** la API responde 409 `{"detail": "Esta conversación terminó."}`, no guarda el mensaje y el widget abre una conversación nueva

### Requirement: Respuesta provisional del bot
Mientras el workflow PÚBLICO no esté conectado, la respuesta del bot a un mensaje **sin sesión** SHALL ser un texto fijo que presente al asistente con el nombre configurado por la empresa, diga que todavía está aprendiendo a responder y ofrezca «Hablar con una persona». MUST NOT incluir montos ni datos del cliente. Un mensaje con sesión lo responde el agente CLIENTE (capacidad `client-agent`).

#### Scenario: Primer mensaje
- **WHEN** un visitante sin sesión de "Cobranzas Demo" escribe «hola»
- **THEN** el bot responde presentándose con el nombre de asistente de la empresa y ofreciendo «Hablar con una persona»

#### Scenario: Mensaje con sesión
- **WHEN** un cliente con un token de identidad válido escribe «hola»
- **THEN** responde el agente CLIENTE, no el texto fijo

### Requirement: Mensajes ordenados y sin duplicados
Cada mensaje MUST tener un `seq` único y consecutivo dentro de su hilo, asignado por la base aunque escriban a la vez el cliente, el bot y el asesor. La lectura SHALL aceptar `after_seq` y devolver el modo del hilo y solo los mensajes posteriores, en orden.

#### Scenario: Consulta periódica
- **WHEN** el widget pide los mensajes con `after_seq=3`
- **THEN** recibe el modo actual y solo los mensajes con `seq` mayor que 3, ordenados

#### Scenario: Escrituras simultáneas
- **WHEN** dos escritores agregan mensajes al mismo hilo al mismo tiempo
- **THEN** todos los mensajes quedan guardados con `seq` distintos y sin huecos

#### Scenario: Hilo inexistente
- **WHEN** se envía o se lee un mensaje de un `thread_id` que no existe
- **THEN** la API responde 404 con `{"detail": "No encontramos esta conversación."}`

### Requirement: Un mensaje a la vez por conversación
Los mensajes de un mismo hilo MUST procesarse de uno en uno, y el modo (bot o asesor) MUST leerse dentro de ese turno exclusivo, para que el bot nunca responda en un hilo que ya pasó a un asesor.

#### Scenario: Derivación mientras llega un mensaje
- **WHEN** el hilo pasa a modo asesor mientras se procesa un mensaje del cliente
- **THEN** el mensaje se procesa entero con el modo anterior o entero con el nuevo, nunca mezclado

### Requirement: Privacidad del texto guardado
Todo texto escrito por el cliente o por el asesor MUST guardarse enmascarado, con los valores reales cifrados en la bóveda del hilo. El cliente y los asesores de la empresa MUST recibir el texto rehidratado.

#### Scenario: El cliente escribe su DNI
- **WHEN** el cliente escribe «mi DNI es 45879632»
- **THEN** la base guarda «mi DNI es [DNI_1]» y el cliente y el asesor ven «mi DNI es 45879632»

### Requirement: Pedir una persona
La API pública SHALL derivar el hilo a una persona y devolver `kind` y el mensaje para el cliente. MUST ser en vivo (`LIVE`) si algún usuario de la empresa está disponible y la hora actual, en la zona horaria de la empresa, está dentro del horario de atención de ese día; si no, pedido de contacto (`CALLBACK`). El mensaje de pedido de contacto MUST describir el horario por días, agrupando los días seguidos con el mismo horario. El hilo MUST pasar a modo asesor con un mensaje de sistema.

#### Scenario: Asesor disponible en horario
- **WHEN** el cliente pide una persona un martes a las 10:00 (hora de la empresa) y hay un asesor disponible
- **THEN** recibe `kind` `LIVE` y el mensaje «Un asesor continuará este chat en unos minutos.»

#### Scenario: Sábado dentro del medio día
- **WHEN** la empresa atiende el sábado de 09:00 a 13:00 y el cliente pide una persona un sábado a las 11:00 con un asesor disponible
- **THEN** recibe `kind` `LIVE`

#### Scenario: Sábado después del cierre
- **WHEN** la empresa atiende de lunes a viernes de 09:00 a 18:30 y el sábado de 09:00 a 13:00, y el cliente pide una persona un sábado a las 15:00 con un asesor disponible
- **THEN** recibe `kind` `CALLBACK` y el mensaje «Te contactaremos por WhatsApp de lunes a viernes, de 9:00 a 18:30, y el sábado, de 9:00 a 13:00.»

#### Scenario: Fuera de horario o sin asesores disponibles
- **WHEN** el cliente pide una persona un domingo o sin asesores disponibles
- **THEN** recibe `kind` `CALLBACK` y el mensaje «Te contactaremos por {canal} {horario}.»

#### Scenario: Pedir de nuevo mientras espera
- **WHEN** el cliente vuelve a pedir una persona con una derivación aún abierta
- **THEN** recibe la misma derivación, sin crear otra
