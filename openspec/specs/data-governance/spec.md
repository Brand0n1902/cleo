# data-governance Specification

## Purpose
Asegura que Cléo maneje responsablemente los datos de cada empresa: cada registro sabe cuándo se creó, cambió o borró, nada se pierde por un borrado accidental y los datos de una empresa nunca se mezclan con los de otra.

## Requirements

### Requirement: Columnas de auditoría
Toda tabla de negocio de Cléo SHALL tener `created_at`, `modified_at` y `deleted_at`. `created_at` y `modified_at` MUST llenarse en la base al insertar, y `modified_at` MUST actualizarse en cada modificación de la fila, aunque la haga una consulta escrita a mano.

#### Scenario: Registro nuevo
- **WHEN** se inserta una fila sin indicar fechas
- **THEN** `created_at` y `modified_at` tienen la hora de la inserción y `deleted_at` está vacío

#### Scenario: Modificación directa
- **WHEN** una consulta `UPDATE` cambia una columna sin tocar `modified_at`
- **THEN** `modified_at` queda con la hora de esa modificación y `created_at` no cambia

### Requirement: Borrado lógico
Borrar un registro de negocio MUST significar llenar su `deleted_at`, nunca eliminar la fila. Un registro borrado MUST dejar de contar para las reglas de unicidad, de modo que se pueda volver a crear uno equivalente.

#### Scenario: Correo reutilizable tras borrar
- **WHEN** se borra lógicamente un usuario con el correo `ana@cobranzasdemo.example` y luego se crea otro con el mismo correo
- **THEN** la creación funciona y ambos registros quedan en la tabla, solo uno sin `deleted_at`

#### Scenario: Correo duplicado activo
- **WHEN** se intenta crear un usuario con el correo de otro usuario no borrado
- **THEN** la base rechaza la inserción

### Requirement: Aislamiento por empresa
Toda tabla con datos propios de una empresa SHALL tener `tenant_id` obligatorio que referencie a la empresa. Las conversaciones de todas las empresas MUST vivir en las mismas tablas, separadas por `tenant_id`, nunca en una tabla por empresa.

#### Scenario: Registro sin empresa
- **WHEN** se intenta insertar una pregunta frecuente, una API, una conversación o una derivación sin `tenant_id`
- **THEN** la base rechaza la inserción

#### Scenario: Empresa inexistente
- **WHEN** se intenta insertar una conversación con un `tenant_id` que no existe
- **THEN** la base rechaza la inserción

### Requirement: Excepciones por privacidad
Las entradas de la bóveda de privacidad y las tablas internas del checkpointer de LangGraph MUST quedar fuera del borrado lógico: la bóveda se elimina físicamente al vencer, porque conservar los datos reales borrados contradiría la Ley 29733.

#### Scenario: Bóveda vencida
- **WHEN** vence una entrada de la bóveda
- **THEN** deja de devolverse y puede eliminarse físicamente, sin `deleted_at`

### Requirement: Secretos cifrados
Los secretos de las APIs de una empresa MUST guardarse cifrados en la base, con una clave que viene de una variable de entorno, y nunca en claro.

#### Scenario: Lectura directa de la tabla
- **WHEN** alguien consulta directamente la tabla de APIs de una empresa
- **THEN** ve el secreto solo como texto cifrado
