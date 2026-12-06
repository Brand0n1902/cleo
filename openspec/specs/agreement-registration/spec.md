# agreement-registration Specification

## Purpose
Permite que Cléo registre un acuerdo de pago en la API de la empresa sin crear duplicados, respetando que las validaciones del acuerdo son de la empresa y comunicando su motivo cuando lo rechaza.

## Requirements

### Requirement: Registro de un acuerdo
Cléo SHALL registrar un acuerdo de pago enviando a la API de la empresa la deuda, la campaña, el número de cuotas y la primera fecha de pago, y MUST devolver el acuerdo que confirma la empresa (id, monto, cuotas, cuota mensual, primera fecha y moneda).

#### Scenario: Acuerdo aceptado
- **WHEN** se registra un acuerdo válido para una deuda del cliente con campaña vigente
- **THEN** se obtiene el acuerdo con los montos que calculó la empresa

### Requirement: Propiedad de la deuda al registrar
Antes de llamar a la empresa, Cléo MUST comprobar que la deuda pertenece al `customer_ref`; si no, MUST responder "deuda no encontrada" sin llamar al registro.

#### Scenario: Deuda ajena
- **WHEN** se intenta registrar un acuerdo sobre una deuda de otro cliente
- **THEN** el resultado es "deuda no encontrada" y la empresa no recibe ninguna petición de registro

### Requirement: Sin acuerdos duplicados
Cada registro MUST enviar una clave de idempotencia que sea la misma para los mismos datos del mismo cliente, de modo que un reintento no cree un segundo acuerdo.

#### Scenario: Reintento del mismo acuerdo
- **WHEN** se registra dos veces el mismo acuerdo con los mismos datos
- **THEN** ambas peticiones llevan la misma clave y la empresa devuelve el mismo acuerdo

#### Scenario: Datos distintos
- **WHEN** se registran dos acuerdos con distinto número de cuotas
- **THEN** las claves de idempotencia son distintas

### Requirement: Rechazo de la empresa
Cuando la empresa rechaza el acuerdo por una regla de negocio, Cléo MUST devolver un rechazo con el código y el mensaje que envió la empresa, sin reinterpretarlos.

#### Scenario: Campaña vencida
- **WHEN** la empresa rechaza el acuerdo porque la campaña venció
- **THEN** el resultado es un rechazo con el mensaje de la empresa

### Requirement: Escritura sin reintentos automáticos
Si la empresa no responde al registrar, Cléo MUST informar "empresa no disponible" y MUST NOT reintentar el registro por su cuenta.

#### Scenario: Empresa caída al registrar
- **WHEN** la API de la empresa no responde al registrar un acuerdo
- **THEN** el resultado es "empresa no disponible" y se hizo una sola petición de registro
