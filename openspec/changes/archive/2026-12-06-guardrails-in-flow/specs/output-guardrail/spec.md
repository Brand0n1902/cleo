# Spec Delta

## ADDED Requirements

### Requirement: Promesas sin respaldo
La respuesta MUST NOT prometer envíos, llamadas o entregas que ninguna tool respalda: frases de la lista base como «te enviaremos», «te llamaremos», «te llegará», «recibirás un correo», sin distinguir mayúsculas ni tildes. La violación es `unbacked_promise`.

#### Scenario: Promesa de correo
- **WHEN** la respuesta dice «te llegará un correo con el detalle de tu acuerdo»
- **THEN** hay una violación `unbacked_promise`

#### Scenario: Pregunta sobre un correo
- **WHEN** la respuesta dice «¿quieres que revisemos tu correo registrado?»
- **THEN** no hay violación `unbacked_promise`

### Requirement: Verificación de las respuestas del agente
Toda respuesta escrita por el modelo del agente CLIENTE SHALL verificarse antes de mostrarse, con los montos, descuentos y entidades devueltos por las tools en esa conversación. Si hay violaciones, el modelo MUST recibir los motivos y SHALL intentarlo una sola vez más; si la nueva respuesta también tiene violaciones, el cliente MUST recibir la respuesta fija de seguridad. Ninguna respuesta bloqueada MUST llegar al cliente ni quedar en la memoria del agente. Los textos que escribe el código (resumen del acuerdo, derivación, fallback) MUST NOT verificarse. Cada bloqueo SHALL quedar trazado en LangSmith, cuando el trazado está activo, con las etiquetas de la empresa y `guardrail` y los códigos de las violaciones, solo con texto enmascarado.

#### Scenario: Corrige en el reintento
- **WHEN** el modelo responde «tu deuda es S/ 1,500.00» y las tools solo devolvieron S/ 2,812.50, y en el reintento responde «tu deuda es S/ 2,812.50»
- **THEN** el cliente recibe solo «tu deuda es S/ 2,812.50»

#### Scenario: Falla dos veces
- **WHEN** el modelo vuelve a responder con un monto que ninguna tool devolvió
- **THEN** el cliente recibe «Disculpa, no pude darte una respuesta confiable. Si quieres, te comunico con un asesor de Cobranzas Demo.» y la traza muestra los dos bloqueos con `unbacked_amount`

#### Scenario: Monto de un turno anterior
- **WHEN** en el primer mensaje `get_debts` devolvió S/ 2,812.50 y en el segundo el modelo repite ese monto sin volver a consultar
- **THEN** el monto se considera respaldado y la respuesta se muestra

#### Scenario: Resumen del acuerdo
- **WHEN** el agente pide registrar un acuerdo y el código arma el resumen para confirmar
- **THEN** el resumen se muestra sin pasar por la verificación
