# negotiation-quote Specification

## Purpose
Permite que el cliente conozca, antes de confirmar una negociación, cuánto pagaría, en cuántas cuotas y con qué descuento, con montos calculados por la empresa y nunca por el LLM.

## Requirements

### Requirement: Datos de cada campaña
Cada campaña que Cléo obtiene de la empresa SHALL incluir su tipo (pago único o en cuotas), el porcentaje de descuento, el monto con descuento y su moneda, el máximo de cuotas (1 para pago único) y la fecha de vencimiento.

#### Scenario: Deuda con dos campañas
- **WHEN** se piden las campañas de una deuda con una campaña de pago único y otra en cuotas
- **THEN** cada una trae su tipo, su porcentaje de descuento, su monto con descuento, su máximo de cuotas y su vencimiento

#### Scenario: Deuda sin campañas
- **WHEN** se piden las campañas de una deuda que no tiene ninguna vigente
- **THEN** el resultado es una lista vacía, sin error

### Requirement: Cotización sin registrar
Cléo SHALL obtener de la empresa, para una deuda del cliente, una campaña y un número de cuotas, el monto total, la moneda, el número de cuotas, la cuota mensual y la última cuota, y la cotización MUST NOT registrar una negociación ni cambiar el estado de la deuda.

#### Scenario: Cotización en 6 cuotas
- **WHEN** se cotiza la campaña de S/ 1455.23 en 6 cuotas
- **THEN** el resultado es 6 cuotas de S/ 242.54 con una última cuota de S/ 242.53, y la deuda sigue sin negociación

#### Scenario: Pago único
- **WHEN** se cotiza una campaña de pago único en 1 cuota
- **THEN** el resultado es una cuota igual al monto con descuento

### Requirement: Validación al cotizar
La cotización SHALL aplicar las mismas reglas de la empresa que el registro (deuda negociable, campaña vigente y de esa deuda, cuotas dentro del máximo) y MUST devolver el rechazo con el código y el mensaje de la empresa.

#### Scenario: Más cuotas que el máximo
- **WHEN** se cotiza en 8 cuotas una campaña de máximo 6
- **THEN** el resultado es un rechazo con el mensaje de la empresa que indica el máximo

### Requirement: Propiedad de la deuda al cotizar
Antes de pedir la cotización, Cléo MUST comprobar que la deuda pertenece al cliente; si no, MUST responder "deuda no encontrada" sin llamar a la empresa.

#### Scenario: Deuda ajena
- **WHEN** se cotiza sobre una deuda de otro cliente
- **THEN** el resultado es "deuda no encontrada" y la empresa no recibe la cotización

### Requirement: Coherencia entre cotización y negociación
La negociación registrada SHALL informar la cuota mensual y la última cuota calculadas con la misma regla que la cotización, de modo que el cliente pague lo que se le mostró.

#### Scenario: Registrar lo cotizado
- **WHEN** se registra la negociación con la misma campaña y las mismas cuotas que una cotización
- **THEN** la cuota mensual y la última cuota coinciden con las de la cotización
