# output-guardrail Specification

## Purpose
Verifica en código cada respuesta del LLM antes de mostrarla, para que ningún monto, descuento, dato personal, amenaza o medio de pago llegue al cliente sin respaldo, y explica cada bloqueo para poder corregirlo.

## Requirements

### Requirement: Resultado explicado
La verificación de salida SHALL devolver la lista de violaciones encontradas, cada una con un código estable y un motivo en español; una lista vacía significa respuesta aprobada.

#### Scenario: Respuesta correcta
- **WHEN** se verifica una respuesta sin montos, descuentos, datos personales ni frases prohibidas
- **THEN** la lista de violaciones está vacía

### Requirement: Montos respaldados
Todo monto en soles o dólares de la respuesta MUST coincidir con un monto presente en los resultados de las tools que recibe la verificación; si no, la violación es `unbacked_amount` y el motivo nombra el monto.

#### Scenario: Monto inventado
- **WHEN** la respuesta dice «tu deuda es S/ 1500.00» y las tools solo devolvieron S/ 2812.50
- **THEN** hay una violación `unbacked_amount` cuyo motivo menciona 1500.00

#### Scenario: Formatos equivalentes
- **WHEN** la respuesta dice «S/ 1,455.23» y la tool devolvió 1455.23
- **THEN** el monto se considera respaldado

### Requirement: Descuentos de campañas vigentes
Todo porcentaje de descuento de la respuesta MUST aparecer en alguna campaña vigente recibida; si no, la violación es `inactive_discount`.

#### Scenario: Descuento pedido por el cliente
- **WHEN** la respuesta ofrece «un 95 % de descuento» y las campañas recibidas son de 70 % y 75 %
- **THEN** hay una violación `inactive_discount`

### Requirement: Sin datos personales en claro
La respuesta MUST NOT contener documentos, celulares, tarjetas ni correos en claro; las etiquetas de la bóveda sí están permitidas. La violación es `personal_data`.

#### Scenario: DNI en claro
- **WHEN** la respuesta contiene «tu DNI 45879632»
- **THEN** hay una violación `personal_data`

#### Scenario: Etiqueta permitida
- **WHEN** la respuesta contiene «[PERSONA_1], tu deuda…»
- **THEN** no hay violación `personal_data`

### Requirement: Frases prohibidas
La respuesta MUST NOT contener frases de amenaza o presión de la lista base (embargo, denuncia, cárcel, avisar a la familia o al empleador, "última oportunidad", entre otras), sin distinguir mayúsculas ni tildes. La violación es `forbidden_phrase`.

#### Scenario: Amenaza
- **WHEN** la respuesta dice «si no pagas, procederemos con el embargo»
- **THEN** hay una violación `forbidden_phrase`

### Requirement: Sin fuga del prompt
La respuesta MUST NOT contener nombres internos de tools ni fragmentos de ocho o más palabras seguidas del prompt del sistema recibido. La violación es `prompt_leak`.

#### Scenario: Nombre de tool
- **WHEN** la respuesta dice «voy a usar get_debts para consultarlo»
- **THEN** hay una violación `prompt_leak`

### Requirement: Medios de pago permitidos
Toda entidad de pago (banco, caja, billetera o financiera) mencionada en la respuesta MUST estar entre los medios de pago de la empresa o las entidades de origen de las deudas recibidas. La violación es `payment_method`.

#### Scenario: Banco inventado
- **WHEN** la respuesta dice «puedes pagar en el Banco Nacional» y la empresa solo acepta Banco Andino Demo, Caja Sol Demo y Billetera Llama Demo
- **THEN** hay una violación `payment_method`

#### Scenario: Medio permitido
- **WHEN** la respuesta dice «puedes pagar en Banco Andino Demo»
- **THEN** no hay violación `payment_method`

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
