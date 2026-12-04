# Design

## Context

`collections-core` ya tiene el modelo, las funciones de negocio, el conector HTTP, el conector en memoria y la API de demostración, con el registro de negociaciones. Motivación: ver `proposal.md`.

## Decisions

- **`discount_percent` como campo de `Campaign`** en el contrato estándar. *Alternativa:* leer el porcentaje de la descripción; frágil, y el guardrail de salida necesita el número exacto.
- **La cotización es parte del puerto `AgreementGateway`** (`quote_agreement`), no un puerto nuevo: es la misma capacidad de la empresa (negociaciones).
- **Ruta `POST /customers/{ref}/agreements/quote`**, sin `Idempotency-Key`: no escribe nada.
- **Regla de cálculo de la empresa de demostración, la misma en ambas rutas:** cuota = monto / cuotas, redondeada al céntimo (mitad hacia arriba); la última cuota absorbe la diferencia, de modo que la suma da el total exacto.
- **`quote_agreement(customer_ref, debt_id, campaign_id, installments, debts, gateway)`** comprueba la propiedad de la deuda igual que `register_agreement`.
- **Vocabulario:** "negociación" en todo lo que lee el cliente; `agreement` en el código (glosario).

## Risks / Trade-offs

- [El contrato estándar cambia: `Campaign` exige `discount_percent`] → No hay empresas reales conectadas; la API de demostración y los tests se actualizan en el mismo cambio.
