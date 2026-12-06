# Tasks

## 1. Modelo y funciones de negocio

- [x] 1.1 Agregar `discount_percent` a `Campaign`, el modelo `AgreementQuote` y `last_installment_amount` a `Agreement`; agregar `quote_agreement` a `AgreementGateway` y a `InMemoryCompany`; verificar con mypy estricto y con los tests existentes actualizados
- [x] 1.2 Implementar `quote_agreement` en `application/agreements.py` (propiedad de la deuda antes de llamar); verificar con tests: cotización correcta, deuda ajena sin llamar a la empresa, rechazo propagado

## 2. Conector y empresa de demostración

- [x] 2.1 Implementar `quote_agreement` en `CompanyApiClient` (409/422 → `AgreementRejected`, 404 → `DebtNotFound`, fallas → `CompanyUnavailable`); verificar con tests sobre `httpx.MockTransport`
- [x] 2.2 En la API de demostración: `discount_percent` en las campañas, la ruta de cotización con las mismas validaciones y la regla de cálculo compartida con el registro (con `last_installment_amount`), y los mensajes al cliente con "negociación"; verificar con tests: 6 cuotas → 242.54 y última 242.53, pago único, 8 cuotas rechazadas, la cotización no cambia la deuda y el registro coincide con la cotización

## 3. Integración y documentación

- [x] 3.1 Extender el test de contrato de punta a punta con una cotización y su coincidencia con el registro; actualizar el contrato estándar en `docs/arquitectura/integraciones.md`, el glosario (negociación → `agreement`) y la FAQ de "Cobranzas Demo" para decir "negociación"; verificar el contrato contra Compose
