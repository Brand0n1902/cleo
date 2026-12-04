# advisor-inbox Specification

## Purpose
Permite que los asesores de una empresa atiendan en la plataforma los casos que Cléo derivó: ver la consulta y el contexto, conocer los datos del cliente y responder en la misma conversación hasta devolverla a Cléo o cerrarla.

## Requirements

### Requirement: Acceso a la bandeja
La bandeja SHALL estar disponible para los roles `ADMIN`, `SUPERVISOR` y `ADVISOR`, y cada usuario MUST ver solo los casos de su empresa. Otros roles MUST recibir 403.

#### Scenario: Asesor de otra empresa
- **WHEN** un asesor pide un caso de otra empresa
- **THEN** la API responde 404 y no revela nada del caso

#### Scenario: Rol sin permiso
- **WHEN** un `OWNER` sin rol de empresa pide la bandeja
- **THEN** la API responde 403

### Requirement: Pestañas de la bandeja con contadores
La bandeja SHALL agrupar los casos en cuatro pestañas con su contador: «En espera» (en vivo sin tomar), «Pedidos de contacto» (sin tomar), «Míos» (tomados por el usuario y abiertos) y «Cerrados hoy» (devueltos o cerrados hoy en la zona horaria de la empresa). Cada fila MUST mostrar el cliente, el motivo, la última consulta del cliente y desde cuándo espera.

#### Scenario: Caso nuevo en espera
- **WHEN** un cliente pide una persona con un asesor disponible en horario
- **THEN** el caso aparece en «En espera» con su motivo y el contador sube en uno

#### Scenario: Cliente sin sesión
- **WHEN** el caso viene de un visitante sin sesión
- **THEN** la fila lo muestra como «Visitante sin sesión»

#### Scenario: Cliente con sesión
- **WHEN** el caso viene de un cliente con sesión
- **THEN** la fila muestra una referencia corta del cliente, nunca su documento

### Requirement: Tomar un caso de forma atómica
Un asesor SHALL poder tomar un caso en espera. Si dos asesores lo toman a la vez, exactamente uno MUST quedarse con él y el otro MUST recibir 409 «Otro asesor ya tomó este caso». Al tomarlo, el cliente MUST ver un mensaje de sistema con el nombre del asesor.

#### Scenario: Toma simultánea
- **WHEN** dos asesores toman el mismo caso al mismo tiempo
- **THEN** uno lo recibe en «Míos» y el otro recibe 409 «Otro asesor ya tomó este caso»

### Requirement: Contexto de la conversación
Al abrir un caso, la plataforma SHALL mostrar el motivo, el resumen (vacío hasta que la IA lo genere) y el historial completo del hilo rehidratado, con la burbuja del asesor distinta de la de Cléo y la etiqueta «Asesor · {nombre}». SHALL aceptar `after_seq` para traer solo lo nuevo.

#### Scenario: Abrir un caso
- **WHEN** el asesor abre un caso
- **THEN** ve el motivo y todos los mensajes del cliente, de Cléo, del sistema y de asesores, en orden

#### Scenario: Llega un mensaje del cliente
- **WHEN** el cliente escribe mientras el asesor tiene el caso abierto
- **THEN** el mensaje aparece en la conversación en la siguiente consulta (≈ 5 s)

### Requirement: Ficha del cliente
Para un hilo con cliente, la plataforma SHALL mostrar sus deudas, las campañas vigentes de cada deuda y el estado de su constancia de no adeudo, leídos en ese momento de la API de la empresa. Sin cliente MUST indicar que el visitante no inició sesión. Si la API de la empresa falla, MUST mostrar un aviso sin romper la pantalla.

#### Scenario: Cliente con deudas
- **WHEN** el asesor abre la ficha de un cliente con sesión
- **THEN** ve cada deuda con su monto y moneda, sus campañas vigentes y el estado de la constancia

#### Scenario: API de la empresa caída
- **WHEN** la API de la empresa no responde
- **THEN** la ficha muestra «No pudimos consultar los datos del cliente. Inténtalo en unos minutos.» y la conversación sigue funcionando

### Requirement: Responder al cliente
Solo el asesor que tomó el caso SHALL poder responder; su mensaje MUST llegar al mismo hilo como autor `ADVISOR` con su nombre. Un caso que no está a su cargo MUST responder 409.

#### Scenario: Respuesta del asesor
- **WHEN** el asesor que tomó el caso escribe «Hola, te ayudo con tu pago»
- **THEN** el cliente lo recibe en el widget como mensaje del asesor con su nombre

#### Scenario: Caso de otro asesor
- **WHEN** un asesor intenta responder un caso tomado por otro
- **THEN** la API responde 409 «Este caso no está a tu cargo.»

### Requirement: Devolver a Cléo
El asesor que tomó el caso SHALL poder devolverlo a Cléo: el hilo MUST volver a modo bot, la derivación MUST quedar devuelta y el cliente MUST ver un mensaje de sistema.

#### Scenario: Devolver
- **WHEN** el asesor toca «Devolver a Cléo»
- **THEN** el siguiente mensaje del cliente lo responde el bot y el caso pasa a «Cerrados hoy»

### Requirement: Cerrar con resultado
El asesor que tomó el caso SHALL poder cerrarlo con un resultado: `RESOLVED`, `AGREEMENT_REGISTERED`, `NO_RESPONSE` u `OTHER_CHANNEL`. Otro valor MUST responder 400. El hilo MUST quedar cerrado y el cliente MUST ver un mensaje de sistema.

#### Scenario: Cerrar resuelto
- **WHEN** el asesor cierra el caso como «Resuelto»
- **THEN** la derivación queda cerrada con ese resultado y su hora de fin, y el caso pasa a «Cerrados hoy»

### Requirement: Disponibilidad del asesor
Cada usuario de la bandeja SHALL poder marcarse «Disponible» o «No disponible». Solo los disponibles cuentan para que una derivación sea en vivo.

#### Scenario: Nadie disponible
- **WHEN** todos los asesores de la empresa están «No disponible» y un cliente pide una persona en horario
- **THEN** la derivación es un pedido de contacto
