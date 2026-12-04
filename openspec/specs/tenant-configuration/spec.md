# tenant-configuration Specification

## Purpose
Permite describir a una empresa cliente de Cléo con un archivo de configuración validado, de modo que ningún dato de la empresa quede escrito en el código y sus secretos vivan fuera del archivo.

## Requirements

### Requirement: Carga y validación al arrancar
La API SHALL cargar la configuración de la empresa indicada al arrancar y MUST negarse a arrancar, con un mensaje que nombre el campo, si el archivo no existe o no cumple el formato.

#### Scenario: Configuración válida
- **WHEN** la API arranca con la configuración de "Cobranzas Demo"
- **THEN** quedan disponibles su nombre, asistente, horario, contactos, contacto judicial, medios de pago, FAQ y datos del conector

#### Scenario: Campo obligatorio ausente
- **WHEN** la configuración no tiene medios de pago
- **THEN** la API no arranca y el error menciona `payment_methods`

### Requirement: Secretos fuera del archivo
La configuración MUST nombrar las variables de entorno de la URL y la API key del conector, nunca sus valores; si una variable nombrada no está definida, la API MUST negarse a arrancar indicando cuál falta.

#### Scenario: API key sin definir
- **WHEN** la variable de entorno de la API key no está definida
- **THEN** la API no arranca y el error nombra esa variable, sin mostrar ningún secreto

### Requirement: FAQ de la empresa
La configuración SHALL apuntar a un archivo de FAQ de la empresa que exista y no esté vacío.

#### Scenario: FAQ inexistente
- **WHEN** el archivo de FAQ indicado no existe
- **THEN** la API no arranca y el error nombra el archivo
