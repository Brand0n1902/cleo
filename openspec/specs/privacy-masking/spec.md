# privacy-masking Specification

## Purpose
Garantiza que ningún dato que identifique a una persona salga del servidor hacia el LLM o las trazas: se reemplaza por etiquetas, el valor real se guarda cifrado y se restituye solo en lo que ve el cliente.

## Requirements

### Requirement: Detección y enmascarado
La capa de privacidad SHALL reemplazar por una etiqueta los nombres de personas, DNI (8 dígitos), carné de extranjería, RUC (11 dígitos que empiezan con 10, 15, 17 o 20), pasaportes, celulares peruanos (9 dígitos que empiezan con 9, con o sin +51), números de tarjeta válidos según Luhn y correos electrónicos.

#### Scenario: Mensaje con varios datos
- **WHEN** se enmascara «Soy Carlos Ramírez, DNI 45879632, cel 987654321, correo carlos@correo.example»
- **THEN** el texto resultante no contiene ninguno de esos valores y contiene etiquetas de persona, DNI, teléfono y correo

#### Scenario: Tarjeta inválida
- **WHEN** el texto contiene un número de 16 dígitos que no cumple Luhn
- **THEN** no se enmascara como tarjeta

### Requirement: No enmascarar datos de cobranza
La capa de privacidad MUST NOT enmascarar montos con decimales, códigos de operación con prefijo (por ejemplo `OP-100234`) ni fechas.

#### Scenario: Monto y operación
- **WHEN** se enmascara «Quiero pagar S/ 1455.23 de la operación OP-100234 el 15/12/2026»
- **THEN** el texto queda igual

### Requirement: Etiquetas consistentes por conversación
Dentro de una misma conversación, el mismo valor SHALL recibir siempre la misma etiqueta y valores distintos del mismo tipo SHALL recibir etiquetas numeradas distintas.

#### Scenario: El mismo DNI en dos mensajes
- **WHEN** el DNI 45879632 aparece en el primer y en el tercer mensaje de una conversación
- **THEN** ambas veces se reemplaza por `[DNI_1]`

#### Scenario: Dos DNI distintos
- **WHEN** aparecen los DNI 45879632 y 70123456 en la misma conversación
- **THEN** se reemplazan por `[DNI_1]` y `[DNI_2]`

### Requirement: Respaldo sin Presidio
Si el motor de Presidio falla, la capa de privacidad MUST seguir enmascarando con reglas los documentos, celulares, tarjetas y correos, en lugar de dejar pasar el texto.

#### Scenario: Presidio no disponible
- **WHEN** el analizador de Presidio lanza un error al enmascarar «DNI 45879632»
- **THEN** el resultado contiene `[DNI_1]` y no el número

### Requirement: Rehidratación
La capa de privacidad SHALL reemplazar las etiquetas de una respuesta por los valores reales de esa conversación, y MUST dejar intacta cualquier etiqueta que no pertenezca a la conversación.

#### Scenario: Respuesta con etiqueta
- **WHEN** se rehidrata «[PERSONA_1], tu deuda actual es S/ 2812.50» en la conversación donde `[PERSONA_1]` es «Carlos Ramírez»
- **THEN** el resultado es «Carlos Ramírez, tu deuda actual es S/ 2812.50»

### Requirement: Bóveda cifrada con vencimiento
Los valores reales SHALL guardarse cifrados por conversación, con una fecha de vencimiento de 30 días; MUST NOT poder leerse sin la clave configurada y MUST NOT devolverse una vez vencidos.

#### Scenario: Valor guardado
- **WHEN** se guarda `[DNI_1]` = 45879632 para una conversación
- **THEN** la base contiene un texto cifrado distinto del número, y la lectura con la clave devuelve 45879632

#### Scenario: Valor vencido
- **WHEN** se lee la bóveda de una conversación cuyas entradas vencieron
- **THEN** no se devuelve ninguna entrada

### Requirement: Anonimizador para trazas
La capa de privacidad SHALL ofrecer un anonimizador rápido, solo con reglas, que reemplaza documentos, celulares, tarjetas y correos por su tipo, para usarlo como segunda red en las trazas.

#### Scenario: Traza con un correo
- **WHEN** se anonimiza «escríbeme a carlos@correo.example»
- **THEN** el correo no aparece en el resultado
