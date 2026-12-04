# tenant-integrations Specification

## Purpose
Permite que cada empresa declare, con un JSON, las APIs que usarán las tools de Cléo, decida cuáles están activas y guarde sus secretos de forma segura, y que Cléo las llame con esa configuración sin que el código conozca a ninguna empresa.

## Requirements

### Requirement: Acceso por rol y empresa
Solo los roles `OWNER` y `ADMIN` SHALL ver o cambiar las integraciones de una empresa. Un `ADMIN` MUST trabajar únicamente sobre su empresa; el `OWNER`, sobre la empresa que eligió.

#### Scenario: Rol sin permiso
- **WHEN** un `ADVISOR` pide las integraciones de su empresa
- **THEN** la API responde 403

### Requirement: Formato JSON de las APIs
La empresa SHALL declarar sus APIs en un objeto `{"apis": [...]}`. Cada elemento MUST tener `tool` (`get_debts`, `get_campaigns`, `quote_agreement`, `register_agreement` o `get_cna_status`), `visibility` (`PUBLIC` o `PRIVATE`), `url` y `auth`; y MAY tener `method` y `timeout_seconds` (por defecto 5, entre 1 y 30). Un campo desconocido MUST rechazarse.

#### Scenario: Elemento válido
- **WHEN** se sube `{"apis": [{"tool": "get_debts", "visibility": "PRIVATE", "method": "GET", "url": "https://api.empresa.example/customers/{customer_ref}/debts", "auth": {"type": "api_key", "header": "X-Api-Key", "secret": "…"}}]}`
- **THEN** la API la guarda para `get_debts` con 5 segundos de espera

#### Scenario: Tool desconocida
- **WHEN** un elemento tiene `"tool": "get_payments"`
- **THEN** la subida se rechaza y el error de ese elemento lista las tools válidas

### Requirement: URL, método y autenticación por tool
La URL MUST usar `https` y no apuntar a `localhost` ni a una IP privada (salvo en el entorno local de demostración), y MUST incluir los marcadores que la tool necesita y ningún otro: `{customer_ref}` en todas y además `{debt_id}` en `get_campaigns`. Las lecturas usan `GET`; `quote_agreement` y `register_agreement`, `POST` o `PUT`. `auth.type` MUST ser `api_key` (con `header`) o `bearer`.

#### Scenario: Falta un marcador
- **WHEN** la URL de `get_campaigns` no incluye `{debt_id}`
- **THEN** la subida se rechaza con un error de ese elemento que nombra `{debt_id}`

#### Scenario: URL insegura
- **WHEN** la URL es `http://10.0.0.5/debts/{customer_ref}`
- **THEN** la subida se rechaza con un error que pide `https` y una dirección pública

### Requirement: APIs privadas y públicas
Una API que recibe `customer_ref` MUST ser `PRIVATE`: solo se usa en el nivel CLIENTE, con el `customer_ref` del token firmado por la empresa. Solo una API que no recibe `customer_ref` MAY ser `PUBLIC`, y entonces también puede usarse en el nivel PÚBLICO. Hoy las cinco tools reciben `customer_ref`, así que todas son `PRIVATE`.

#### Scenario: Deudas marcadas como públicas
- **WHEN** se sube `get_debts` con `"visibility": "PUBLIC"`
- **THEN** la subida se rechaza con «Esta API recibe customer_ref: debe ser PRIVATE. Sin sesión, Cléo nunca revela deudas ni confirma que alguien es deudor.»

### Requirement: Subida todo o nada
La subida MUST validar todos los elementos antes de guardar. Si alguno tiene errores, la API MUST responder 422 con un `detail` en español y la lista de errores por elemento (posición, tool y mensajes), sin guardar nada. Una tool repetida en el mismo JSON es un error.

#### Scenario: Un elemento inválido entre válidos
- **WHEN** se suben tres APIs y la segunda tiene la URL sin `https`
- **THEN** la API responde 422 con el error de la segunda y ninguna de las tres queda guardada

### Requirement: Una API activa por tool
Una subida válida MUST reemplazar la API de cada tool incluida y dejar intactas las demás tools. Una tool nueva queda activa; una reemplazada conserva si estaba activa o no.

#### Scenario: Reemplazar una tool
- **WHEN** la empresa ya tiene `get_debts` y `get_cna_status`, y sube un JSON solo con `get_debts` y otra URL
- **THEN** `get_debts` usa la nueva URL, sigue habiendo una sola API activa para `get_debts`, y `get_cna_status` no cambia

### Requirement: Secretos cifrados que nunca se devuelven
El secreto de cada API MUST guardarse cifrado y nunca devolverse por la API ni mostrarse en la pantalla, que solo indica si hay un secreto configurado. Al reemplazar una tool sin enviar `secret`, MUST conservarse el secreto guardado; una tool nueva sin secreto se rechaza.

#### Scenario: Listar sin secretos
- **WHEN** se listan las integraciones después de subir una API con secreto
- **THEN** la respuesta tiene `has_secret: true` y no contiene el secreto ni su texto cifrado, y en la base el secreto no está en claro

#### Scenario: Reemplazo sin secreto
- **WHEN** se vuelve a subir `get_debts` sin `secret` para cambiar el tiempo de espera
- **THEN** Cléo sigue llamando a la API con el secreto anterior

### Requirement: Activar, desactivar y borrar
La empresa SHALL activar o desactivar la API de una tool y borrarla (borrado lógico). Cléo MUST usar solo las APIs activas y no borradas.

#### Scenario: API desactivada
- **WHEN** la empresa desactiva `get_cna_status` y el agente pide el estado de la constancia
- **THEN** Cléo no llama a la empresa y la operación responde «empresa no disponible», que lleva al fallback

#### Scenario: Borrar
- **WHEN** la empresa borra `get_debts`
- **THEN** deja de aparecer como configurada, la fila sigue en la base con `deleted_at`, y puede volver a subirse

### Requirement: Cléo llama con la configuración de la empresa
Cada operación de Cléo SHALL llamar a la URL, con el método, la autenticación y el tiempo de espera configurados para su tool, reemplazando los marcadores con valores codificados para URL. Las respuestas MUST seguir el contrato estándar de Cléo. Una operación sin API activa MUST responder «empresa no disponible».

#### Scenario: Llamada configurada
- **WHEN** `get_debts` está configurada con `auth.type = bearer` y el agente pide las deudas de `cust 1`
- **THEN** Cléo llama a la URL con `cust%201` en lugar de `{customer_ref}` y el encabezado `Authorization: Bearer <secreto>`

### Requirement: Plantilla descargable
La plataforma SHALL ofrecer una plantilla JSON con las cinco tools, URLs de ejemplo con el contrato estándar de Cléo y un texto en lugar del secreto.

#### Scenario: Descargar plantilla
- **WHEN** el usuario pulsa «Descargar plantilla»
- **THEN** recibe un archivo JSON que, cambiando las URLs y los secretos, se puede subir tal cual

### Requirement: Empresa de demostración configurada
La semilla MUST crear las APIs de "Cobranzas Demo" desde su URL y su API key de entorno, sin duplicarlas ni pisar las que ya existan.

#### Scenario: Semilla repetida
- **WHEN** la semilla se ejecuta dos veces
- **THEN** "Cobranzas Demo" tiene una API activa por cada una de las cinco tools

### Requirement: Pantalla Integraciones
La sección «Integraciones» SHALL listar las cinco tools con su API (o «Sin configurar»), insignia PÚBLICA o PRIVADA, interruptor de activación, «Secreto configurado», borrar con confirmación en línea, subida por archivo o pegando el JSON con los errores por elemento, y «Descargar plantilla».

#### Scenario: Sin APIs
- **WHEN** la empresa no tiene ninguna API configurada
- **THEN** la pantalla explica los pasos al desarrollador: descargar la plantilla, completar URLs y secretos, y subirla

#### Scenario: JSON mal escrito
- **WHEN** el usuario pega un texto que no es JSON
- **THEN** la pantalla avisa que el JSON no es válido sin llamar a la API
