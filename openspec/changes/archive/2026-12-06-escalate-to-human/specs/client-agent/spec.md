# Spec Delta

## ADDED Requirements

### Requirement: El agente deriva a una persona
El agente CLIENTE SHALL derivar la conversación a una persona cuando el cliente pide hablar con una persona por escrito, disputa la deuda, reclama, insulta, pide más descuento del que ofrecen las campañas, menciona una deuda judicial o habla de salud o de un fallecimiento. La derivación MUST ser la misma que la del botón «Hablar con una persona»: en vivo (`LIVE`) o pedido de contacto (`CALLBACK`) según disponibilidad y horario, el hilo pasa a modo asesor. El cliente MUST recibir primero la frase fija de Cléo «Entiendo. Para ayudarte mejor, te paso con una persona del equipo de {empresa}.» y después el mensaje fijo de la derivación; ninguno de los dos lo escribe el modelo. El motivo que ve el asesor MUST NOT tener datos personales en claro. Derivar MUST estar disponible aunque la empresa no haya configurado ninguna API.

#### Scenario: Pide una persona por escrito
- **WHEN** un cliente con sesión escribe «quiero hablar con un asesor» y hay un asesor disponible en horario
- **THEN** el cliente recibe «Entiendo. Para ayudarte mejor, te paso con una persona del equipo de Cobranzas Demo.» y luego «Un asesor continuará este chat en unos minutos.», el hilo pasa a modo asesor y el caso aparece en la bandeja con el motivo

#### Scenario: Disputa fuera de horario
- **WHEN** un cliente con sesión escribe «esa deuda no es mía» un domingo
- **THEN** el cliente recibe la frase fija de Cléo y luego el mensaje de pedido de contacto («Te contactaremos por {canal} {horario}.») y se crea una derivación `CALLBACK`

#### Scenario: Ya hay una derivación abierta
- **WHEN** el agente deriva un hilo que ya tiene una derivación abierta
- **THEN** no se crea otra y el cliente recibe la frase fija de Cléo y el mensaje de la derivación existente

#### Scenario: Sin derivar en una consulta normal
- **WHEN** un cliente con sesión pregunta «¿cuánto debo?»
- **THEN** el agente responde con sus deudas y el hilo sigue en modo bot
