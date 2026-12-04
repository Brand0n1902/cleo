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
