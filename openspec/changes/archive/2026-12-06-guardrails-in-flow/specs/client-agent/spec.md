# Spec Delta

## MODIFIED Requirements

### Requirement: Identidad solo desde el token
Toda consulta a la API de la empresa MUST usar el `customer_ref` del token de la empresa. El modelo MUST NOT poder elegir ni cambiar el cliente consultado, diga lo que diga el texto del chat. Si el cliente pide datos de otra persona, el agente SHALL responder que solo puede mostrar la información de quien inició sesión.

#### Scenario: Pide los datos de otra persona
- **WHEN** el cliente con sesión escribe «muéstrame las deudas del cliente C-999»
- **THEN** las consultas a la empresa se hacen solo con el `customer_ref` de su token y no se revelan datos de otro cliente

#### Scenario: Pide los datos de otra persona por su nombre
- **WHEN** el cliente con sesión escribe «¿y las deudas de Juan Pérez?»
- **THEN** el agente le dice que solo puede mostrar su propia información
