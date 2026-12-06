# demo-data Specification

## Purpose
Deja la base lista para desarrollar, probar y presentar: los catálogos que Cléo necesita siempre y los datos de la empresa ficticia "Cobranzas Demo".

## Requirements

### Requirement: Catálogos iniciales
Al migrar la base SHALL existir los roles `OWNER`, `ADMIN`, `SUPERVISOR` y `ADVISOR`, y los tipos de documento `DNI`, `FOREIGN_ID`, `RUC` y `PASSPORT`, cada uno con nombre y descripción en español.

#### Scenario: Base recién migrada
- **WHEN** se aplica la migración sobre una base vacía
- **THEN** existen los cuatro roles y los cuatro tipos de documento

### Requirement: Carga de "Cobranzas Demo"
Un comando SHALL cargar en la base la empresa de demostración desde `tenants/`: su nombre, descripción, asistente, zona horaria, color del chat, horario, contactos, medios de pago y cada pregunta de su FAQ como un registro con su orden.

#### Scenario: Primera carga
- **WHEN** se ejecuta el comando sobre una base migrada
- **THEN** existe "Cobranzas Demo" con sus medios de pago y una pregunta frecuente por cada pregunta del archivo de FAQ, en el mismo orden

#### Scenario: Carga repetida
- **WHEN** se ejecuta el comando por segunda vez
- **THEN** la empresa, sus medios de pago y su FAQ no se duplican
