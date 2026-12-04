# tenant-dashboard-screen Specification

## Purpose
Muestra a la empresa, al entrar a la plataforma, cómo le va a Cléo este mes y en los meses anteriores: conversaciones, derivaciones a un asesor y contención.

## Requirements

### Requirement: Indicadores del mes
La pantalla «Dashboard» SHALL mostrar, para el mes actual, las conversaciones, las derivadas a un asesor, las resueltas por Cléo y el porcentaje resuelto sin humano, cada uno con su variación frente al mes anterior.

#### Scenario: Mes con conversaciones
- **WHEN** este mes hubo 10 conversaciones con 2 derivadas y el mes anterior 8 con 4 derivadas
- **THEN** se ve «10» conversaciones (+2), «2» derivadas (−2), «8» resueltas por Cléo (+4) y «80 %» resuelto sin humano (+30 pts)

#### Scenario: Mes anterior sin conversaciones
- **WHEN** el mes anterior no tuvo conversaciones
- **THEN** el porcentaje no muestra variación en lugar de dividir por cero

### Requirement: Gráfico mensual accesible
La pantalla SHALL mostrar un gráfico de barras por mes que distinga las resueltas por Cléo de las derivadas, con leyenda en texto, y MUST ofrecer los mismos datos en una tabla para lectores de pantalla y para quien prefiera leerlos.

#### Scenario: Datos en tabla
- **WHEN** el usuario abre «Ver datos en tabla»
- **THEN** ve una fila por mes con conversaciones, derivadas y resueltas por Cléo

### Requirement: Estado vacío
Cuando la empresa aún no tiene conversaciones en el periodo, la pantalla SHALL explicar qué verá ahí en lugar de mostrar indicadores en cero.

#### Scenario: Empresa nueva
- **WHEN** la empresa no tiene conversaciones
- **THEN** se ve «Cuando tus clientes conversen con Cléo, verás aquí…»

### Requirement: Empresa elegida por el owner
Para el owner, la pantalla SHALL mostrar las métricas de la empresa elegida en el selector del shell y MUST actualizarse cuando la cambia.

#### Scenario: Cambio de empresa
- **WHEN** el owner elige otra empresa en el selector
- **THEN** la pantalla vuelve a pedir las métricas con el `tenant_id` de esa empresa

### Requirement: Acceso por rol
La sección «Dashboard» SHALL estar disponible solo para `OWNER`, `ADMIN` y `SUPERVISOR`.

#### Scenario: Asesor
- **WHEN** entra un usuario con solo el rol `ADVISOR`
- **THEN** no ve «Dashboard» en el menú y la ruta lo lleva a inicio
