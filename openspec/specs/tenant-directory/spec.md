# tenant-directory Specification

## Purpose
Permite que Cléo obtenga de la base de datos, en cada mensaje, a la empresa y lo que dice en su nombre (presentación, horario, contactos, medios de pago y FAQ), para atender a varias empresas con una sola API.

## Requirements

### Requirement: Empresa por identificador
Cléo SHALL obtener una empresa activa por su `slug` o por su id, con su nombre, descripción, nombre del asistente, zona horaria, color del chat, horario, contactos y medios de pago en orden. Una empresa inexistente o borrada MUST tratarse como no encontrada.

#### Scenario: Empresa activa
- **WHEN** se pide la empresa `cobranzas-demo`
- **THEN** se obtiene "Cobranzas Demo" con sus tres medios de pago en el orden configurado

#### Scenario: Empresa borrada
- **WHEN** se pide una empresa borrada lógicamente
- **THEN** el resultado es «no encontrada»

### Requirement: FAQ de la empresa
Cléo SHALL obtener las preguntas frecuentes activas de una empresa en el orden configurado.

#### Scenario: Pregunta borrada
- **WHEN** una pregunta de la FAQ fue borrada lógicamente
- **THEN** no aparece en la FAQ de la empresa

### Requirement: Arranque sin archivo de empresa
La API MUST arrancar sin leer ningún archivo de empresa: las empresas se leen de la base cuando se necesitan.

#### Scenario: Arranque
- **WHEN** la API arranca con la base migrada
- **THEN** responde `/api/health` sin haber leído `tenants/`
