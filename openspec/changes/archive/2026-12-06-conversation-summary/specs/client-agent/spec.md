# Spec Delta

## ADDED Requirements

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
