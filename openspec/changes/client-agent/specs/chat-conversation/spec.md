# Spec Delta

## MODIFIED Requirements

### Requirement: Respuesta provisional del bot
Mientras el workflow PÚBLICO no esté conectado, la respuesta del bot a un mensaje **sin sesión** SHALL ser un texto fijo que presente al asistente con el nombre configurado por la empresa, diga que todavía está aprendiendo a responder y ofrezca «Hablar con una persona». MUST NOT incluir montos ni datos del cliente. Un mensaje con sesión lo responde el agente CLIENTE (capacidad `client-agent`).

#### Scenario: Primer mensaje
- **WHEN** un visitante sin sesión de "Cobranzas Demo" escribe «hola»
- **THEN** el bot responde presentándose con el nombre de asistente de la empresa y ofreciendo «Hablar con una persona»

#### Scenario: Mensaje con sesión
- **WHEN** un cliente con un token de identidad válido escribe «hola»
- **THEN** responde el agente CLIENTE, no el texto fijo
