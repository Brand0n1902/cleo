# Proposal

## Why

Antes de negociar, el cliente tiene que saber exactamente qué va a pagar: si tiene campañas (puede tener ninguna, una o varias), cuánto descuento le dan, cuánto paga, en cuántas cuotas o en un pago único, y dónde pagar. Hoy la cuota solo se conoce después de registrar, y el LLM no puede calcularla (regla C6). La cuota la calcula la empresa, así que Cléo necesita pedírsela antes.

## What Changes

- **La campaña trae su porcentaje de descuento** (`discount_percent`) como dato propio, además del tipo (pago único o cuotas) y el máximo de cuotas. Así el agente y el guardrail de salida no tienen que interpretar el texto de la descripción.
- **Cotización de una negociación**: nueva operación en la API de la empresa (`POST /customers/{ref}/agreements/quote`) y en Cléo (`quote_agreement`). Para una deuda, una campaña y un número de cuotas, la empresa devuelve el total, la cuota mensual y la última cuota, **sin registrar nada**, con las mismas validaciones que el registro.
- **La negociación registrada también informa la última cuota**, para que coincida con lo cotizado.
- **Vocabulario:** en todo lo que lee el cliente se dice "negociación"; en el código sigue siendo `agreement` (glosario actualizado).

**Fuera de alcance:** la tool que muestra el plan y el texto con que el agente lo presenta (con el usuario, paso 1 de `docs/plan_m2.md`).

## Capabilities

### New Capabilities
- `negotiation-quote`: Cléo obtiene de la empresa el detalle de lo que el cliente pagaría con una campaña y un número de cuotas, antes de que confirme la negociación.

### Modified Capabilities
<!-- `company-data-access` y `agreement-registration` aún no están archivadas en specs/; el porcentaje de descuento y la última cuota se especifican aquí. -->

## Impact

- `domain/collections.py` (`Campaign.discount_percent`, `AgreementQuote`, `Agreement.last_installment_amount`), `application/agreements.py` (`quote_agreement`), `application/ports.py` (`AgreementGateway.quote_agreement`), ambos conectores, la API de demostración, tests y el contrato estándar en `docs/arquitectura/integraciones.md`.
