# chat-widget Specification

## Purpose
Permite que el deudor converse con Cléo desde la web de su empresa de cobranza, en nombre de esa empresa y con su color, y que siga en el mismo chat cuando lo atiende un asesor.

## Requirements

### Requirement: Instalación con un script
La empresa SHALL instalar el widget pegando un único `<script>` con el atributo `data-tenant`. El script MUST insertar el chat sin bloquear la carga de la página y MUST NOT insertarlo dos veces si se pega dos veces.

#### Scenario: Script pegado en la web de la empresa
- **WHEN** una página incluye `<script src=".../widget/loader.js" data-tenant="cobranzas-demo" async>`
- **THEN** aparece la burbuja del chat abajo a la derecha y el chat usa la empresa `cobranzas-demo`

#### Scenario: Script pegado dos veces
- **WHEN** la página incluye el script dos veces
- **THEN** solo aparece una burbuja

### Requirement: Apariencia de la empresa
El widget SHALL mostrar el nombre de la empresa y del asistente que devuelve la API de apariencia, y MUST usar el color del chat de la empresa en la burbuja de apertura y en las burbujas del cliente. Si el color falta, no es un hexadecimal válido o el texto blanco sobre él no llega a 4.5:1, MUST usar el azul de Cléo.

#### Scenario: Color de la empresa
- **WHEN** la API de apariencia devuelve `chat_color` `#0F766E`
- **THEN** la burbuja de apertura y las burbujas del cliente usan ese color con texto blanco

#### Scenario: Color ilegible
- **WHEN** la API de apariencia devuelve un color claro como `#FDE68A`
- **THEN** el widget usa el azul de Cléo

#### Scenario: Responde a nombre de la empresa
- **WHEN** el deudor abre el chat de "Cobranzas Demo" cuyo asistente se llama "Clara"
- **THEN** el encabezado muestra "Clara" y "Cobranzas Demo", y el saludo inicial se presenta como el asistente de "Cobranzas Demo"

### Requirement: Panel del chat
La burbuja SHALL abrir un panel con encabezado, aviso de privacidad, mensajes, campo de texto y el pie «con Cléo». En pantallas angostas el panel MUST ocupar toda la pantalla; en el escritorio MUST flotar con 380 × 600 px. El panel MUST seguir el modo claro u oscuro del sistema.

#### Scenario: Abrir en el celular
- **WHEN** el deudor toca la burbuja en una pantalla de menos de 640 px
- **THEN** el panel ocupa toda la pantalla y el foco queda en el campo de texto

#### Scenario: Cerrar con Escape
- **WHEN** el panel está abierto y el deudor presiona `Esc`
- **THEN** el panel se cierra y el foco vuelve a la burbuja

### Requirement: Conversación
El widget SHALL enviar el mensaje con Enter o con el botón de enviar, mostrar el mensaje del cliente en cuanto lo envía, mostrar «escribiendo» mientras espera la respuesta y bloquear el envío hasta recibirla. La conversación MUST crearse con el primer mensaje, no al abrir el panel.

#### Scenario: Primer mensaje
- **WHEN** el deudor escribe «¿Cómo pago?» y presiona Enter
- **THEN** el widget crea la conversación, muestra su mensaje a la derecha y luego la respuesta de Cléo a la izquierda

#### Scenario: Mensaje visible antes de la respuesta
- **WHEN** el deudor envía un mensaje y Cléo tarda en responder
- **THEN** su mensaje aparece a la derecha de inmediato, con «{asistente} está escribiendo…» debajo, y queda una sola vez cuando llega la respuesta

#### Scenario: Envío bloqueado
- **WHEN** Cléo aún no respondió el mensaje anterior
- **THEN** el botón de enviar está deshabilitado y Enter no envía otro mensaje

### Requirement: Autor visible en cada burbuja
Cada mensaje SHALL mostrarse según su autor: el cliente a la derecha con el color de la empresa; Cléo a la izquierda sobre `surface`; el asesor a la izquierda sobre `accent-soft` con la etiqueta «Asesor · {nombre}»; los mensajes del sistema centrados y en texto secundario. Un mensaje de Cléo con varios párrafos (separados por una línea en blanco) MUST mostrarse en una burbuja por párrafo.

#### Scenario: Responde un asesor
- **WHEN** llega un mensaje con autor `ADVISOR` y `advisor_name` "Lucía"
- **THEN** la burbuja tiene otro color que la de Cléo y la etiqueta «Asesor · Lucía»

#### Scenario: Respuesta de Cléo en varios párrafos
- **WHEN** llega un mensaje de Cléo con tres párrafos
- **THEN** el widget muestra tres burbujas seguidas a la izquierda, en el mismo orden, y el lector de pantalla las anuncia como respuesta de Cléo

#### Scenario: Resumen del acuerdo
- **WHEN** Cléo pide confirmar un acuerdo
- **THEN** el resumen llega en tres burbujas: monto, cuotas y primer pago; dónde pagar; y la pregunta «¿Confirmas la negociación?»

### Requirement: Mensajes nuevos mientras el panel está abierto
Con el panel abierto y una conversación existente, el widget SHALL consultar cada 3 s los mensajes con `seq` mayor al último que tiene, sin duplicarlos, y MUST anunciarlos a los lectores de pantalla.

#### Scenario: Mensaje del asesor
- **WHEN** un asesor escribe en la conversación mientras el panel está abierto
- **THEN** el mensaje aparece en el widget en pocos segundos, una sola vez

#### Scenario: Panel cerrado
- **WHEN** el panel está cerrado
- **THEN** el widget no consulta mensajes nuevos

### Requirement: Hablar con una persona
El widget SHALL ofrecer «Hablar con una persona» y MUST mostrar el mensaje que devuelve la derivación (asesor en vivo o devolución de llamada). Mientras atiende un asesor, la opción MUST ocultarse.

#### Scenario: Pide una persona
- **WHEN** el deudor elige «Hablar con una persona»
- **THEN** ve el mensaje de la derivación como mensaje del sistema y la opción deja de mostrarse

### Requirement: Continuidad de la conversación
El widget SHALL guardar el `thread_id` por empresa en el navegador y, al recargar, MUST mostrar los mensajes de esa conversación. Si el navegador no permite guardar, el chat MUST funcionar igual sin continuidad. Si la conversación terminó, el siguiente mensaje MUST iniciar una nueva.

#### Scenario: Recarga de la página
- **WHEN** el deudor conversó, recarga la página y abre el chat
- **THEN** ve los mensajes anteriores y sigue en la misma conversación

#### Scenario: Conversación cerrada
- **WHEN** la API informa el modo `CLOSED` y el deudor escribe otro mensaje
- **THEN** el widget crea una conversación nueva para ese mensaje

### Requirement: Sesión del deudor
Si la web de la empresa define `window.cleoGetToken`, el widget SHALL pedir el token de identidad y enviarlo al crear la conversación y con cada mensaje; MUST pedir otro cuando falte menos de un minuto para que venza. Sin esa función o sin sesión, el chat MUST funcionar en el nivel público. `Cleo.reset()` MUST borrar la conversación guardada y el token.

#### Scenario: Deudor con sesión
- **WHEN** la web define `window.cleoGetToken` y el deudor inició sesión
- **THEN** cada mensaje va con un token vigente de su sesión

#### Scenario: Cierre de sesión
- **WHEN** la web llama a `Cleo.reset()`
- **THEN** el widget olvida la conversación y el token, y el siguiente mensaje inicia una conversación nueva

### Requirement: Cléo no disponible
Si la API no responde o falla, el widget SHALL mostrar un mensaje amable que invite a reintentar o a usar los otros canales de atención de la empresa, sin detalles técnicos, y MUST conservar el texto que el deudor no pudo enviar.

#### Scenario: API caída al enviar
- **WHEN** el deudor envía un mensaje y la API responde con error
- **THEN** ve «No pudimos enviar tu mensaje» con la invitación a reintentar o usar los otros canales, su mensaje ya no aparece en la conversación y su texto sigue en el campo

### Requirement: Accesibilidad del widget
Los botones del widget SHALL medir al menos 44 × 44 px y tener nombre accesible; el foco MUST quedar dentro del panel abierto mientras se navega con Tab; los mensajes nuevos MUST anunciarse con `aria-live`.

#### Scenario: Navegación con teclado
- **WHEN** el deudor recorre el panel abierto con Tab
- **THEN** el foco pasa por los controles del panel y no sale a la página de la empresa
