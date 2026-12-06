# Spec Delta

## MODIFIED Requirements

### Requirement: Conversación
El widget SHALL enviar el mensaje con Enter o con el botón de enviar, mostrar el mensaje del cliente en cuanto lo envía, mostrar «escribiendo» mientras espera la respuesta y bloquear el envío hasta recibirla. La conversación MUST crearse con el primer mensaje, no al abrir el panel.

#### Scenario: Primer mensaje
- **WHEN** el deudor escribe «¿Cómo pago?» y presiona Enter
- **THEN** el widget crea la conversación, muestra su mensaje a la derecha y luego la respuesta de Cléo a la izquierda

#### Scenario: Mensaje visible antes de la respuesta
- **WHEN** el deudor envía un mensaje y Cléo tarda en responder
- **THEN** su mensaje aparece a la derecha de inmediato, con «{asistente} está escribiendo…» debajo, y queda una sola vez cuando llega la respuesta

#### Scenario: Envío bloqueado
- **WHEN** Cléo aún no respondió el mensaje anterior
- **THEN** el botón de enviar está deshabilitado y Enter no envía otro mensaje

### Requirement: Autor visible en cada burbuja
Cada mensaje SHALL mostrarse según su autor: el cliente a la derecha con el color de la empresa; Cléo a la izquierda sobre `surface`; el asesor a la izquierda sobre `accent-soft` con la etiqueta «Asesor · {nombre}»; los mensajes del sistema centrados y en texto secundario. Un mensaje de Cléo con varios párrafos (separados por una línea en blanco) MUST mostrarse en una burbuja por párrafo.

#### Scenario: Responde un asesor
- **WHEN** llega un mensaje con autor `ADVISOR` y `advisor_name` "Lucía"
- **THEN** la burbuja tiene otro color que la de Cléo y la etiqueta «Asesor · Lucía»

#### Scenario: Respuesta de Cléo en varios párrafos
- **WHEN** llega un mensaje de Cléo con tres párrafos
- **THEN** el widget muestra tres burbujas seguidas a la izquierda, en el mismo orden, y el lector de pantalla las anuncia como respuesta de Cléo

#### Scenario: Resumen del acuerdo
- **WHEN** Cléo pide confirmar un acuerdo
- **THEN** el resumen llega en tres burbujas: monto, cuotas y primer pago; dónde pagar; y la pregunta «¿Confirmas la negociación?»

### Requirement: Cléo no disponible
Si la API no responde o falla, el widget SHALL mostrar un mensaje amable que invite a reintentar o a usar los otros canales de atención de la empresa, sin detalles técnicos, y MUST conservar el texto que el deudor no pudo enviar.

#### Scenario: API caída al enviar
- **WHEN** el deudor envía un mensaje y la API responde con error
- **THEN** ve «No pudimos enviar tu mensaje» con la invitación a reintentar o usar los otros canales, su mensaje ya no aparece en la conversación y su texto sigue en el campo
