# Spec Delta

## MODIFIED Requirements

### Requirement: Pedir una persona
La API pública SHALL derivar el hilo a una persona y devolver `kind` y el mensaje para el cliente. MUST ser en vivo (`LIVE`) si algún usuario de la empresa está disponible y la hora actual, en la zona horaria de la empresa, está dentro del horario de atención de ese día; si no, pedido de contacto (`CALLBACK`). El mensaje de pedido de contacto MUST describir el horario por días, agrupando los días seguidos con el mismo horario. El hilo MUST pasar a modo asesor con un mensaje de sistema.

#### Scenario: Asesor disponible en horario
- **WHEN** el cliente pide una persona un martes a las 10:00 (hora de la empresa) y hay un asesor disponible
- **THEN** recibe `kind` `LIVE` y el mensaje «Un asesor continuará este chat en unos minutos.»

#### Scenario: Sábado dentro del medio día
- **WHEN** la empresa atiende el sábado de 09:00 a 13:00 y el cliente pide una persona un sábado a las 11:00 con un asesor disponible
- **THEN** recibe `kind` `LIVE`

#### Scenario: Sábado después del cierre
- **WHEN** la empresa atiende de lunes a viernes de 09:00 a 18:30 y el sábado de 09:00 a 13:00, y el cliente pide una persona un sábado a las 15:00 con un asesor disponible
- **THEN** recibe `kind` `CALLBACK` y el mensaje «Te contactaremos por WhatsApp de lunes a viernes, de 9:00 a 18:30, y el sábado, de 9:00 a 13:00.»

#### Scenario: Fuera de horario o sin asesores disponibles
- **WHEN** el cliente pide una persona un domingo o sin asesores disponibles
- **THEN** recibe `kind` `CALLBACK` y el mensaje «Te contactaremos por {canal} {horario}.»

#### Scenario: Pedir de nuevo mientras espera
- **WHEN** el cliente vuelve a pedir una persona con una derivación aún abierta
- **THEN** recibe la misma derivación, sin crear otra
