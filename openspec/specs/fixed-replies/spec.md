# fixed-replies Specification

## Purpose
Da a Cléo respuestas fijas, de tú y con los datos de la empresa, para los caminos que no deben depender del LLM: rechazos, fuera de dominio, bloqueos, fallos y derivaciones.

## Requirements

### Requirement: Respuestas con los datos de la empresa
Las respuestas fijas SHALL usar el nombre de la empresa y sus canales de contacto tomados de su configuración, y MUST estar en español, de tú y sin montos.

#### Scenario: Fuera de dominio
- **WHEN** se pide la respuesta de fuera de dominio para "Cobranzas Demo"
- **THEN** el texto es «Solo puedo ayudarte con tu deuda, tu constancia de no adeudo y el uso de la plataforma de Cobranzas Demo.»

#### Scenario: Empresa no disponible
- **WHEN** se pide la respuesta de fallback para "Cobranzas Demo"
- **THEN** el texto incluye su teléfono y su WhatsApp y no incluye ningún monto

### Requirement: Catálogo completo
El catálogo SHALL incluir respuestas para: mensaje vacío, mensaje demasiado largo, intento de manipulación, fuera de dominio, iniciar sesión, respuesta segura tras un bloqueo, fallback, derivación en vivo, pedido de contacto (con canal y horario), dato sensible y deuda judicial (con su contacto).

#### Scenario: Deuda judicial
- **WHEN** se pide la respuesta de deuda judicial para "Cobranzas Demo"
- **THEN** el texto incluye el contacto judicial de su configuración
