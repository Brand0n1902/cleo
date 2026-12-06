# company-data-access Specification

## Purpose
Permite que Cléo consulte en vivo, en la API de la empresa, las deudas, campañas y constancia de no adeudo de un cliente, aplicando sus propias reglas de seguridad y fallando de forma segura cuando la empresa no responde.

## Requirements

### Requirement: Deudas del cliente
Cléo SHALL obtener las deudas de un cliente desde la API de la empresa usando solo su `customer_ref`, y MUST devolverlas en el modelo de Cléo con cada monto acompañado de su moneda.

#### Scenario: Cliente con deudas
- **WHEN** se piden las deudas de un `customer_ref` que tiene dos deudas en la empresa
- **THEN** se obtienen dos deudas con id, entidad de origen, moneda, estado, montos y disponibilidad de negociación

#### Scenario: Cliente sin deudas
- **WHEN** se piden las deudas de un `customer_ref` que no tiene deudas
- **THEN** se obtiene una lista vacía, sin error

### Requirement: Propiedad de la deuda
Toda consulta sobre una deuda concreta MUST comprobar que la deuda está entre las que la empresa devolvió para ese `customer_ref`; si no lo está, MUST responder "deuda no encontrada" sin revelar si existe para otro cliente.

#### Scenario: Deuda de otro cliente
- **WHEN** se piden las campañas de una deuda que pertenece a otro cliente
- **THEN** el resultado es "deuda no encontrada" y no se consulta ni se devuelve información de esa deuda

### Requirement: Solo campañas vigentes
Cléo SHALL devolver únicamente las campañas cuya vigencia (`valid_until`) es igual o posterior a la fecha actual, aunque la empresa envíe otras.

#### Scenario: La empresa envía una campaña vencida
- **WHEN** la empresa devuelve una campaña vigente y otra que venció ayer
- **THEN** Cléo devuelve solo la campaña vigente

### Requirement: Constancia de no adeudo
Cléo SHALL obtener el estado de la constancia de no adeudo de un cliente: tipo (original o duplicado, o ninguno), etapas con su fecha, canal de entrega y, si falta pagar, monto y código de pago.

#### Scenario: Duplicado pendiente de pago
- **WHEN** se pide la constancia de un cliente con un duplicado en la etapa de pago pendiente
- **THEN** se obtiene el tipo duplicado, sus etapas y el monto con el código de pago

#### Scenario: Sin constancia
- **WHEN** se pide la constancia de un cliente sin deudas pagadas
- **THEN** se obtiene un estado sin tipo y sin etapas, sin error

### Requirement: Empresa no disponible
Si la API de la empresa no responde dentro del plazo configurado, responde con error de servidor o devuelve datos que no cumplen el modelo de Cléo, Cléo MUST informar "empresa no disponible" en lugar de devolver datos parciales o inventados.

#### Scenario: Timeout
- **WHEN** la API de la empresa tarda más que el plazo configurado
- **THEN** el resultado es "empresa no disponible"

#### Scenario: Respuesta mal formada
- **WHEN** la API de la empresa devuelve una deuda sin moneda
- **THEN** el resultado es "empresa no disponible" y no se devuelve ninguna deuda

### Requirement: Autenticación ante la empresa
Cléo MUST enviar en cada llamada a la API de la empresa la API key configurada para esa empresa.

#### Scenario: Llamada autenticada
- **WHEN** Cléo consulta las deudas de un cliente
- **THEN** la petición a la empresa incluye la API key de esa empresa
