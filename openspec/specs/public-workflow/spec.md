# public-workflow Specification

## Purpose
Responde a quien escribe sin iniciar sesión con pasos fijos: el LLM solo clasifica el mensaje y el código responde con un texto fijo o con la FAQ de la empresa tal cual, o deriva a una persona, sin que ningún texto del modelo llegue al visitante.

## Requirements

### Requirement: Clasificación del mensaje sin sesión
Cada mensaje sin sesión que pase el guardrail de entrada en un hilo en modo bot SHALL clasificarse con una sola llamada al LLM en una de cinco intenciones: saludo, pregunta de la FAQ (con el número de la pregunta), consulta personal, fuera de dominio o pedir una persona. El LLM MUST recibir solo el texto enmascarado y las preguntas de la FAQ de la empresa, y MUST NOT escribir el texto que lee el visitante. Cada mensaje se clasifica solo, sin los anteriores.

#### Scenario: Pregunta de la FAQ
- **WHEN** un visitante sin sesión de "Cobranzas Demo" escribe «¿cómo puedo pagar?»
- **THEN** el bot responde con la respuesta de la FAQ de la empresa sobre los medios de pago, tal como está guardada

#### Scenario: Mensaje con sesión
- **WHEN** un cliente con un token de identidad válido escribe «hola»
- **THEN** responde el agente CLIENTE, no el workflow PÚBLICO

### Requirement: Respuestas fijas por intención
Según la intención, el visitante MUST recibir: ante un saludo, una presentación fija con el nombre del asistente y la empresa y lo que puede hacer sin sesión; ante una pregunta de la FAQ, la respuesta de esa pregunta tal como la guardó la empresa; si ninguna pregunta de la FAQ coincide, un texto fijo que ofrece «Hablar con una persona»; ante una consulta personal, el texto fijo que pide iniciar sesión; ante un tema ajeno, el texto fijo de fuera de dominio. Ninguna respuesta MUST incluir montos ni datos de un cliente.

#### Scenario: Saludo
- **WHEN** un visitante sin sesión escribe «hola»
- **THEN** el bot se presenta con el nombre de asistente de la empresa y dice que puede responder dudas generales y que, para ver su deuda, debe iniciar sesión

#### Scenario: Consulta personal sin sesión
- **WHEN** un visitante sin sesión escribe «¿cuánto debo?»
- **THEN** el bot responde «Para ver la información de tu deuda, inicia sesión en la web de Cobranzas Demo. Por seguridad, sin iniciar sesión no puedo darte esos datos.»

#### Scenario: Pregunta general sin respuesta en la FAQ
- **WHEN** un visitante sin sesión hace una pregunta sobre la empresa que ninguna pregunta de la FAQ responde
- **THEN** el bot responde un texto fijo que dice que no tiene esa información y ofrece «Hablar con una persona», sin crear una derivación

#### Scenario: Tema ajeno
- **WHEN** un visitante sin sesión escribe «¿quién ganó el partido?»
- **THEN** el bot responde «Solo puedo ayudarte con tu deuda, tu constancia de no adeudo y el uso de la plataforma de Cobranzas Demo.»

### Requirement: Derivación desde el nivel PÚBLICO
Si el visitante pide hablar con una persona, reclama o insulta, el hilo SHALL derivarse igual que con el botón «Hablar con una persona»: primero la frase fija de Cléo, luego el aviso `LIVE` o `CALLBACK` y el hilo en modo asesor, con un motivo fijo para el asesor.

#### Scenario: Pide una persona sin sesión
- **WHEN** un visitante sin sesión escribe «quiero hablar con alguien de la empresa»
- **THEN** recibe «Entiendo. Para ayudarte mejor, te paso con una persona del equipo de Cobranzas Demo.» y luego el aviso de la derivación, y el caso aparece en la bandeja

### Requirement: Errores y trazas del workflow
Si la clasificación falla (LLM caído o salida inválida), el visitante MUST recibir la respuesta segura fija. Cada turno del workflow SHALL quedar trazado en LangSmith, cuando el trazado está activo, con las etiquetas de la empresa y `publico`, solo con texto enmascarado.

#### Scenario: LLM caído
- **WHEN** el LLM no responde al clasificar
- **THEN** el visitante recibe «Disculpa, no pude darte una respuesta confiable. Si quieres, te comunico con un asesor de Cobranzas Demo.»
