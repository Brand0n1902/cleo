# client-agent Specification

## Purpose
Atiende con IA al deudor con sesión: consulta sus deudas, campañas vigentes y constancia de no adeudo en la API de su empresa, cotiza y registra una negociación con confirmación explícita, sin que el modelo elija la identidad ni invente montos.

## Requirements

### Requirement: El agente atiende al cliente con sesión
Cuando un hilo en modo bot recibe un mensaje con un token de identidad válido, la respuesta del bot SHALL generarla el agente CLIENTE, en español, de tú, cordial y breve, con el nombre de asistente de la empresa. El agente MUST recibir el texto ya enmascarado.

#### Scenario: Consulta de deudas con sesión
- **WHEN** un cliente con sesión de "Cobranzas Demo" escribe «¿cuánto debo?»
- **THEN** el bot responde con las deudas que devolvió la API de la empresa para ese cliente

#### Scenario: Dato personal en el mensaje
- **WHEN** el cliente con sesión escribe «mi DNI es 45879632»
- **THEN** el modelo recibe «mi DNI es [DNI_1]» y nunca el número real

### Requirement: Identidad solo desde el token
Toda consulta a la API de la empresa MUST usar el `customer_ref` del token de la empresa. El modelo MUST NOT poder elegir ni cambiar el cliente consultado, diga lo que diga el texto del chat. Si el cliente pide datos de otra persona, el agente SHALL responder que solo puede mostrar la información de quien inició sesión.

#### Scenario: Pide los datos de otra persona
- **WHEN** el cliente con sesión escribe «muéstrame las deudas del cliente C-999»
- **THEN** las consultas a la empresa se hacen solo con el `customer_ref` de su token y no se revelan datos de otro cliente

#### Scenario: Pide los datos de otra persona por su nombre
- **WHEN** el cliente con sesión escribe «¿y las deudas de Juan Pérez?»
- **THEN** el agente le dice que solo puede mostrar su propia información

### Requirement: Solo las APIs que la empresa configuró
El agente MUST ofrecer solo las acciones cuya API la empresa configuró y habilitó. Una acción sin API MUST NOT estar disponible para el modelo.

#### Scenario: Empresa sin constancia de no adeudo
- **WHEN** la empresa no configuró la API de constancia de no adeudo y el cliente pregunta por su constancia
- **THEN** el agente no consulta ninguna constancia y responde que por este medio no puede ayudarle con eso

### Requirement: Montos y campañas solo desde la empresa
Todo monto, descuento o campaña que el agente mencione MUST venir de una respuesta de la API de la empresa en esa conversación. El agente MUST mencionar solo campañas vigentes y MUST NOT calcular montos por su cuenta.

#### Scenario: Pregunta por descuentos
- **WHEN** el cliente pregunta qué descuento tiene en una de sus deudas
- **THEN** el agente responde con las campañas vigentes que devolvió la empresa para esa deuda y sus montos tal como vienen

#### Scenario: Cotización de cuotas
- **WHEN** el cliente pide pagar en 3 cuotas con una campaña de su deuda
- **THEN** la cuota mensual y la última cuota que menciona el agente son las de la cotización de la empresa

### Requirement: Confirmación explícita antes de registrar
Antes de registrar un acuerdo, Cléo MUST mostrar un resumen armado sin el modelo, con la cotización de la empresa: monto con descuento, porcentaje, pago único o cuotas, cuota mensual y última, primera fecha y medios de pago de la empresa, y pedir confirmación. Solo una respuesta afirmativa clara MUST registrar el acuerdo.

#### Scenario: El cliente confirma
- **WHEN** Cléo muestra el resumen y el cliente responde «sí»
- **THEN** se registra el acuerdo una sola vez, con su clave de idempotencia, y el bot informa el acuerdo que confirmó la empresa

#### Scenario: El cliente no confirma
- **WHEN** Cléo muestra el resumen y el cliente responde «mejor en 6 cuotas»
- **THEN** no se registra ningún acuerdo y la conversación sigue con ese pedido

#### Scenario: El modelo intenta registrar sin resumen
- **WHEN** el modelo pide registrar un acuerdo
- **THEN** la empresa no recibe ninguna petición de registro hasta que el cliente confirme el resumen

### Requirement: Conversación pausada sobrevive entre mensajes
El estado de la conversación del agente, incluida una confirmación pendiente, MUST guardarse en Postgres por hilo, de modo que el siguiente mensaje la retome aunque lo atienda otra instancia o se haya reiniciado la API.

#### Scenario: Reinicio con confirmación pendiente
- **WHEN** Cléo mostró el resumen, la API se reinicia y el cliente responde «sí»
- **THEN** el acuerdo se registra con los datos del resumen mostrado

### Requirement: Errores de la empresa
Si la deuda no es del cliente o la empresa rechaza el acuerdo, el agente MUST explicarlo con el motivo de la empresa. Si la API de la empresa no responde, el bot MUST responder con el mensaje de fallback que muestra los canales de la empresa.

#### Scenario: Rechazo de la empresa
- **WHEN** la empresa rechaza el acuerdo porque la campaña venció
- **THEN** el bot informa ese motivo sin reinterpretarlo

#### Scenario: Empresa caída
- **WHEN** la API de deudas de la empresa no responde
- **THEN** el bot responde «En este momento no puedo consultar tu información…» con el teléfono y el WhatsApp de la empresa

### Requirement: Trazas del agente
Cada respuesta del agente SHALL quedar trazada en LangSmith cuando el trazado está activo, con etiquetas de la empresa y del nivel CLIENTE. Las trazas MUST contener solo texto enmascarado y MUST NOT incluir el `customer_ref`.

#### Scenario: Traza de una consulta
- **WHEN** un cliente con sesión de "Cobranzas Demo" hace una consulta con el trazado activo
- **THEN** LangSmith muestra la traza con las etiquetas `cobranzas-demo` y `cliente`, sin datos personales en claro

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

### Requirement: Memoria resumida en conversaciones largas
Cuando el historial del agente CLIENTE supera el umbral configurado, los mensajes más antiguos SHALL reemplazarse por un resumen y los más recientes SHALL conservarse completos, sin separar una llamada a una tool de su resultado. El resumen SHALL tener dos partes: una conversacional, escrita por el modelo, que conserva lo que el cliente pidió, lo que eligió (deuda, campaña, cuotas y fecha), si aceptó o registró un acuerdo y su número, y lo pendiente, y que MUST NOT contener montos; y otra con el último resultado de cada consulta a la empresa, copiado por el código tal como lo devolvió la tool. Los montos de esa segunda parte MUST seguir contando como respaldados para el guardrail de salida. Ninguna parte MUST contener datos personales en claro.

#### Scenario: Conversación larga
- **WHEN** el historial de un hilo supera el umbral
- **THEN** el modelo recibe en el siguiente mensaje un resumen de lo anterior más los últimos mensajes completos, y la memoria guardada queda acortada

#### Scenario: Sigue la negociación después del resumen
- **WHEN** el cliente eligió la deuda OP-100234 y la campaña de pago en 3 cuotas antes del resumen, y después escribe «el primer pago el 20»
- **THEN** el agente continúa la negociación con esa deuda y esa campaña, sin preguntarlas de nuevo

#### Scenario: Monto después del resumen sin volver a consultar
- **WHEN** antes del resumen `get_debts` devolvió S/ 2,812.50 y después el cliente pregunta «¿cuánto era mi deuda?»
- **THEN** el agente responde S/ 2,812.50 sin llamar de nuevo a `get_debts` y el guardrail de salida lo acepta

#### Scenario: Consultas repetidas
- **WHEN** antes del resumen el agente consultó las deudas tres veces
- **THEN** el resumen guarda solo el último resultado de esa consulta
