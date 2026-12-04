# demo-company-api Specification

## Purpose
Simula a una empresa de cobranza externa ("Cobranzas Demo") con datos ficticios, para desarrollar, probar y presentar Cléo sin depender de ninguna empresa real.

## Requirements

### Requirement: Contrato estándar de Cléo
La API de demostración SHALL exponer las deudas, las campañas vigentes de una deuda y la constancia de un cliente con los nombres de campos del modelo de Cléo, identificando al cliente por su `customer_ref`.

#### Scenario: Deudas de un cliente de prueba
- **WHEN** se piden las deudas de un cliente de prueba existente
- **THEN** la respuesta lista sus deudas con los campos del modelo de Cléo

#### Scenario: Cliente desconocido
- **WHEN** se piden las deudas de un `customer_ref` que no existe
- **THEN** la respuesta es HTTP 404

### Requirement: API key obligatoria
Toda petición MUST incluir la API key configurada; sin ella, o con una distinta, la respuesta MUST ser HTTP 401.

#### Scenario: Sin API key
- **WHEN** se llama sin API key
- **THEN** la respuesta es HTTP 401

### Requirement: Validación de acuerdos por la empresa
Al registrar un acuerdo, la API de demostración MUST rechazar con un código y un mensaje en español: deuda judicial, pagada o con acuerdo vigente; deuda que requiere asesor; campaña vencida o ajena a la deuda; cuotas fuera del máximo de la campaña; primera fecha de pago pasada o a más de 30 días.

#### Scenario: Cuotas por encima del máximo
- **WHEN** se registra un acuerdo con 8 cuotas sobre una campaña de máximo 6
- **THEN** la respuesta es HTTP 422 con un mensaje que indica el máximo permitido

#### Scenario: Deuda con acuerdo vigente
- **WHEN** se registra un acuerdo sobre una deuda que ya tiene uno vigente
- **THEN** la respuesta es HTTP 409 con un mensaje que lo explica

#### Scenario: Acuerdo válido
- **WHEN** se registra un acuerdo válido
- **THEN** la respuesta es HTTP 201 con el acuerdo, su cuota mensual calculada por la empresa, y la deuda pasa a "con acuerdo"

### Requirement: Idempotencia en el registro
El registro MUST exigir el encabezado `Idempotency-Key` y, ante una clave ya usada, MUST devolver el mismo acuerdo sin crear otro.

#### Scenario: Misma clave dos veces
- **WHEN** se envía dos veces el mismo registro con la misma clave
- **THEN** ambas respuestas contienen el mismo acuerdo y existe un solo acuerdo

### Requirement: Casos de prueba
Los datos ficticios SHALL cubrir al menos: deuda en soles con campaña vigente; cliente con dos deudas (una con acuerdo vigente y otra en dólares con campaña); deuda judicial; deuda pagada con constancia duplicada pendiente de pago; deuda que requiere asesor; deuda con campaña vencida. Las fechas MUST calcularse respecto del día en que arranca la API, para que la demo funcione cualquier día.

#### Scenario: Campañas vigentes cualquier día
- **WHEN** la API de demostración arranca en cualquier fecha
- **THEN** las campañas marcadas como vigentes vencen en el futuro y la marcada como vencida ya venció
