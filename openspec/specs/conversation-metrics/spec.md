# conversation-metrics Specification

## Purpose
Calcula, para una empresa, cuántas conversaciones tuvo Cléo cada mes, cuántas se derivaron a un asesor y cuántas se resolvieron sin una persona, para medir la contención.

## Requirements

### Requirement: Conteo mensual de conversaciones
El sistema SHALL devolver, para los últimos N meses (6 por defecto, entre 2 y 24), del más antiguo al actual, el número de conversaciones de la empresa iniciadas en cada mes. Los meses MUST calcularse en la zona horaria de la empresa, y los meses sin conversaciones MUST aparecer con cero.

#### Scenario: Meses sin conversaciones
- **WHEN** la empresa tuvo 3 conversaciones este mes y ninguna en los 5 anteriores
- **THEN** la respuesta tiene 6 meses, el último con 3 conversaciones y los demás con 0

#### Scenario: Zona horaria de la empresa
- **WHEN** una conversación empezó el 1 de diciembre a las 02:00 UTC y la empresa está en `America/Lima`
- **THEN** cuenta en noviembre, porque en Lima aún era 30 de noviembre

#### Scenario: Número de meses fuera de rango
- **WHEN** se piden 30 meses
- **THEN** la API responde 422

### Requirement: Derivadas y resueltas sin una persona
Para cada mes, el sistema SHALL contar como derivadas a un asesor las conversaciones con al menos una derivación (en vivo o pedido de contacto), y como resueltas por Cléo la diferencia entre conversaciones y derivadas. Una conversación con varias derivaciones MUST contar una sola vez.

#### Scenario: Conversación con dos derivaciones
- **WHEN** una conversación de este mes se derivó dos veces y otra no se derivó
- **THEN** el mes tiene 2 conversaciones, 1 derivada y 1 resuelta por Cléo

### Requirement: Solo datos vigentes de la empresa
El conteo MUST considerar solo las conversaciones y derivaciones no borradas de la empresa con la que opera la petición. Los roles permitidos son `OWNER`, `ADMIN` y `SUPERVISOR`.

#### Scenario: Conversación borrada
- **WHEN** una conversación fue borrada lógicamente
- **THEN** no cuenta en ningún mes

#### Scenario: Derivación borrada
- **WHEN** la única derivación de una conversación fue borrada lógicamente
- **THEN** la conversación cuenta como resuelta por Cléo

#### Scenario: Otra empresa
- **WHEN** otra empresa tuvo conversaciones este mes
- **THEN** no aparecen en el conteo de la empresa consultada

#### Scenario: Asesor
- **WHEN** un usuario con solo el rol `ADVISOR` pide las métricas
- **THEN** la API responde 403
