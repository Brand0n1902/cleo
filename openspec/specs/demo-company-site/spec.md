# demo-company-site Specification

## Purpose
Simula la web y el backend de una empresa de cobranza real ("Cobranzas Demo", ficticia) para desarrollar, probar y presentar el widget de Cléo tal como lo instalaría una empresa.

## Requirements

### Requirement: Token de identidad de la empresa de demostración
La API de la empresa de demostración SHALL emitir con `POST /cleo/token` `{customer_ref}` un JWT HS256 `{tenant: "cobranzas-demo", customer_ref, exp}` con 15 minutos de vigencia, firmado con el secreto `COBRANZAS_DEMO_IDENTITY_SECRET`. MUST responder 404 si el cliente no existe.

#### Scenario: Cliente de prueba
- **WHEN** la web de demostración pide un token para `3f2a6c1e-0001-4a8b-9c10-000000000001`
- **THEN** recibe un JWT con ese `customer_ref`, `tenant` `cobranzas-demo` y vencimiento a los 15 minutos, verificable con el secreto compartido

#### Scenario: Cliente inexistente
- **WHEN** se pide un token para un `customer_ref` que no existe
- **THEN** la API responde 404 y no emite token

### Requirement: CORS para la web de demostración
La API de la empresa de demostración SHALL permitir peticiones del navegador solo desde el origen de su web (por defecto `http://localhost:8090`).

#### Scenario: Petición desde la web de demostración
- **WHEN** la página en `http://localhost:8090` pide un token
- **THEN** el navegador recibe la respuesta con el encabezado CORS de ese origen

### Requirement: Web de la empresa de demostración
La web de demostración SHALL ser una página en español de la marca ficticia "Cobranzas Demo" con un login simulado que permite elegir uno de los clientes de prueba, cerrar sesión e instalar el widget con `loader.js`. MUST NOT importar nada de las apps de Cléo.

#### Scenario: Visitante sin sesión
- **WHEN** alguien abre `http://localhost:8090` sin iniciar sesión
- **THEN** ve la página de la empresa con el chat de Cléo en el nivel público

#### Scenario: Login simulado
- **WHEN** el visitante elige un cliente de prueba e inicia sesión
- **THEN** el widget envía el token de ese cliente con cada mensaje

#### Scenario: Cerrar sesión
- **WHEN** el visitante cierra sesión
- **THEN** la página llama a `Cleo.reset()` y el chat vuelve al nivel público con una conversación nueva
