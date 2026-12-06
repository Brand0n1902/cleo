# Cléo — Integraciones: empresas, identidad y conectores

> Cómo una empresa se convierte en cliente de Cléo sin que su nombre aparezca en el código.
> Vista general: `propuesta_arquitectura.md`. Modelo de cobranza: `../reglas_negocio.md` §4.

## 1. Idea central

Cléo tiene **su propio modelo de cobranza** (`Debt`, `Campaign`, `Agreement`, `CnaStatus`). Cada empresa:
1. registra sus APIs **por tipo**;
2. dice qué campo de su respuesta corresponde a cada campo de Cléo;
3. y Cléo traduce todo internamente.

El agente, los guardrails y la plataforma siempre trabajan con el modelo de Cléo, venga de la empresa que venga.

## 2. Configuración de una empresa

> **Implementado en el M2:** la empresa vive en Postgres y se edita desde la plataforma. **Mi empresa** (`/empresa`) gestiona el perfil (nombre, descripción, nombre del asistente, color del chat, zona horaria, días y horario, teléfono, WhatsApp, correo, contacto judicial), las preguntas frecuentes y los medios de pago. **Integraciones** (`/integraciones`) gestiona las APIs que usan las tools, con el formato JSON de §8. `tenants/cobranzas-demo.yaml` y su `faq.md` quedan solo como semilla de la empresa de demostración, y la semilla crea sus APIs desde `COBRANZAS_DEMO_API_URL` y `COBRANZAS_DEMO_API_KEY`. El color del chat se rechaza si el texto blanco sobre él no llega a 4.5:1. El resto del formato de abajo (`widget`, `identity`, `limits`, `capabilities` con mapeo) llega en el proyecto final.

Formato completo previsto para el proyecto final (referencia; en el M2 sus datos viven en las tablas de `propuesta_arquitectura.md` §5):

```yaml
# tenants/cobranzas-demo.yaml
id: cobranzas-demo
display_name: Cobranzas Demo
assistant_name: Cléo
timezone: America/Lima

widget:
  allowed_origins: [ "http://localhost:4300" ]
  theme: { primary: "#1D4ED8" }   # opcional; si no da 4.5:1 con texto blanco, se usa el azul de Cléo

identity:
  token_secret_env: COBRANZAS_DEMO_TOKEN_SECRET   # el secreto vive en una variable de entorno

support:
  business_hours:   # un horario por día; un día que no aparece no tiene atención
    days:
      - { day: MON, opens: "09:00", closes: "18:30" }   # … igual de martes a viernes
      - { day: SAT, opens: "09:00", closes: "13:00" }
  live_handoff_max_wait_minutes: 5
  phone: "01 555 0100"
  whatsapp: "900 000 100"
  judicial_contact: "01 555 0100, opción 3"

payment_methods:
  - { name: "Banco Cóndor", how: "App y agencias, Pago de servicios" }
  - { name: "Billetera Kusi", how: "Pago de servicios" }

conduct:
  extra_forbidden_phrases: []

limits:
  public_messages_per_minute_per_ip: 10

faq_file: cobranzas-demo.faq.md

capabilities:
  debts:      { ... }   # ver §4
  campaigns:  { ... }
  agreements: { ... }
  cna:        disabled
```

- Los **secretos** (firma de tokens, API keys) nunca van en el YAML ni en el repo: el YAML solo nombra la variable de entorno.
- Si un tipo está `disabled` o no aparece, su tool no se le ofrece al agente.

## 3. Identidad del cliente (token de la empresa)

```
Navegador                Backend de la empresa                  Cléo
   │  getToken()  ──────►  POST /cleo/token (con SU cookie)
   │  ◄────────────────── JWT {tenant, customer_ref, exp: +15 min}
   │  mensaje + token ────────────────────────────────────────►  verifica firma, tenant y exp
   │                                                              → nivel CLIENTE con customer_ref
```

| Tema | Decisión |
|---|---|
| Quién emite | El backend de la empresa, que ya sabe quién inició sesión |
| Firma | HS256 con el secreto de la empresa. Cléo lo lee de la variable `IDENTITY_SECRET__<SLUG en mayúsculas con _>` (demo: `IDENTITY_SECRET__COBRANZAS_DEMO`), nunca de `tenants/` ni del repo. Más adelante, RS256 con JWKS (Cléo solo tiene la clave pública y no podría fabricar tokens). |
| Dónde viaja | Opcional al abrir la conversación (`POST /api/chat/{slug}/threads`) y en cada mensaje. Un hilo sin cliente queda asociado al primer token válido; el token de otro cliente en ese hilo → 403. |
| Token inválido | Vencido, alterado, de otra empresa o sin `customer_ref` → se trata como **sin sesión** (nivel PÚBLICO), nunca como error. |
| Contenido | `tenant`, `customer_ref`, `exp`. Nada más. |
| `customer_ref` | Identificador **opaco** del cliente en la empresa (por ejemplo, un UUID). Nunca el documento de identidad. |
| Vigencia | 15 minutos. El widget pide otro cuando vence. |
| Uso | Cléo pasa `customer_ref` a los conectores. El texto del chat nunca cambia la identidad. |

**CORS:** solo `/api/chat` acepta otros orígenes, los de `CHAT_ALLOWED_ORIGINS` (separados por coma; en desarrollo, la web de demostración `http://localhost:8090`). La plataforma sigue en el mismo origen que la API.

## 4. Conectores por tipo

### 4.1 Tipos (capacidades)

| Tipo | Puerto en Cléo | Operación | Tool que lo usa |
|---|---|---|---|
| `debts` | `DebtSource` | Lista las deudas de un `customer_ref` | `get_debts` |
| `campaigns` | `CampaignSource` | Campañas vigentes de una deuda | `get_campaigns` |
| `agreements` | `AgreementGateway` | Registra un acuerdo (escritura) | `register_agreement` |
| `cna` | `CnaSource` | Estado de la constancia de no adeudo | `get_cna_status` |

### 4.2 Implementaciones (adaptadores)

| Adaptador | Para qué |
|---|---|
| `http_mapped` | **Genérico:** lee la configuración de la empresa, llama a su API y traduce la respuesta al modelo de Cléo |
| `in_memory` | Tests y demos sin red |

Los puertos (`Protocol`) se justifican porque hay implementaciones reales distintas. Más adelante podrían sumarse un adaptador a medida para un cliente complejo o uno para servidores MCP.

### 4.3 Mapeo declarativo

Ejemplo con la API de la empresa de demostración, que a propósito tiene otra forma:

```yaml
capabilities:
  debts:
    request:
      method: GET
      url: http://demo-api:8100/clientes/{customer_ref}/obligaciones
      auth: { type: api_key, header: X-Api-Key, secret_env: COBRANZAS_DEMO_API_KEY }
      timeout_seconds: 5
    response:
      items: "resultado"
      fields:
        id: "nro_obligacion"
        origin_entity: "banco_origen"
        current_amount: "saldo_total"
        currency: { path: "moneda", map: { SOLES: PEN, DOLARES: USD } }
        status: { path: "estado", map: { MOROSO: OVERDUE, CONVENIO: IN_AGREEMENT, CANCELADO: PAID, JUDICIAL: JUDICIAL } }
        negotiation: { path: "canal_negociacion", map: { WEB: ONLINE, ASESOR: ADVISOR, NINGUNO: NONE } }

  agreements:
    request:
      method: POST
      url: http://demo-api:8100/convenios
      auth: { type: api_key, header: X-Api-Key, secret_env: COBRANZAS_DEMO_API_KEY }
      headers: { Idempotency-Key: "{idempotency_key}" }
      body:
        cliente: "{customer_ref}"
        obligacion: "{debt_id}"
        cuotas: "{installments}"
        fecha_inicio: "{first_payment_date}"
    response:
      fields:
        id: "nro_convenio"
        amount: "monto"
        monthly_amount: "cuota"
      error_message: "mensaje"     # si la empresa rechaza, Cléo muestra este texto
```

**Qué cubre:** rutas con punto (`resultado.items`), listas, renombrar campos, convertir valores con una tabla (`map`), fechas y montos.

**Qué no cubre:** lógica (combinar varias llamadas, calcular campos). Para eso hay tres caminos, del más simple al más costoso:

1. **Mapeo configurable:** la empresa registra su API tal como es.
2. **Contrato estándar de Cléo:** la empresa expone APIs con la forma exacta del modelo de Cléo; el mapeo queda vacío.
3. **Adaptador a medida:** código para un cliente complejo (servicio de implementación).

Las rutas se resuelven con una función propia de pocas líneas. Si algún día no alcanza, se evalúa `jsonpath-ng`.

## 5. Riesgos y controles

| Riesgo | Control |
|---|---|
| La empresa registra una URL interna y Cléo termina llamando a su propia red (SSRF) | Al subir: solo `https`, sin usuario ni contraseña en la URL, y se rechazan `localhost`, `*.local`, `*.internal` y las IP literales privadas, de loopback o link-local (incluidos los metadatos de la nube). `COMPANY_API_ALLOW_HTTP=true` lo relaja solo en desarrollo y Compose. Pendiente para el proyecto final: resolver el DNS al llamar, porque un dominio público puede apuntar a una IP privada. |
| Secretos de cada empresa | Se suben con el JSON de §8 y se guardan cifrados con Fernet (`VAULT_KEY`) en `tenant_apis.secret_ciphertext`. La API de la plataforma nunca los devuelve: solo dice `has_secret`. |
| La API responde algo mal formado | Pydantic valida contra el modelo de Cléo. Si falla, fallback: Cléo nunca inventa el dato. |
| API lenta o caída | Timeout por tipo (5 s por defecto), sin reintentos en escrituras, fallback con los canales de la empresa |
| Escrituras duplicadas | Clave de idempotencia por confirmación, enviada a la empresa (`Idempotency-Key`) |
| Deuda de otro cliente | El `debt_id` debe estar en la lista que la empresa devolvió para ese `customer_ref` (regla C2) |
| La empresa cambia su API sin avisar | La validación falla y entra el fallback; la traza en LangSmith muestra qué campo faltó |

## 6. Contrato estándar de Cléo (M2)

Es la forma exacta en que Cléo espera los datos: si una empresa expone estas rutas, no necesita mapeo (camino 2 de §4.3). La API de demostración lo implementa.

| Método y ruta | Devuelve | Errores |
|---|---|---|
| `GET /customers/{customer_ref}/debts` | Lista de `Debt` | 404 cliente desconocido |
| `GET /customers/{customer_ref}/debts/{debt_id}/campaigns` | Lista de `Campaign` vigentes | 404 deuda que no es del cliente |
| `GET /customers/{customer_ref}/cna` | `CnaStatus` (`kind: null` si no aplica) | 404 cliente desconocido |
| `POST /customers/{customer_ref}/agreements/quote` | `AgreementQuote`: total, cuotas, cuota mensual y última cuota, **sin registrar** | 409 o 422 con `{"detail": {"code", "message"}}` |
| `POST /customers/{customer_ref}/agreements` | `Agreement`, la negociación registrada (201; 200 si la clave ya se usó) | 409 o 422 con `{"detail": {"code", "message"}}` |

- Todas las rutas exigen el encabezado `X-Api-Key`.
- El registro exige `Idempotency-Key`. Cléo la calcula a partir del cliente y de los datos del acuerdo, así que un reintento nunca crea dos acuerdos.
- Montos como string decimal (`"1455.23"`), siempre con `currency`.
- Cada `Campaign` trae `kind` (pago único o cuotas), `discount_percent`, `discounted_amount`, `max_installments` (1 en pago único) y `valid_until`.
- La empresa valida y calcula la negociación (deuda negociable, campaña vigente, cuotas, primera fecha a 30 días como máximo, cuota mensual y última cuota). La cotización usa las mismas reglas y el mismo cálculo, así que el cliente paga lo que se le mostró. Cléo comprueba antes que la deuda sea del cliente.
- **Flujo previsto para el agente:** campañas de la deuda (ninguna, una o varias) → cotización con las cuotas que elija el cliente → resumen con lo que pagará, en cuántas cuotas o pago único, y dónde pagar (medios de pago de la empresa) → confirmación explícita → registro de la negociación.

En el código: `apps/api/src/cleo/infrastructure/connectors/company_api.py` (cliente) y `apps/api/src/cleo/application/` (reglas de Cléo).

## 7. Empresa de demostración

"Cobranzas Demo" (`../producto.md` §5) es la integración de referencia. Su API simulada usa campos en español y otros nombres a propósito, para demostrar que el mismo Cléo atiende a empresas con APIs distintas sin cambiar el código.

## 8. Formato JSON de las APIs (M2)

El desarrollador de la empresa declara en un JSON las APIs que usarán las tools de Cléo y lo sube en **Integraciones** (archivo o pegado). La pantalla ofrece **«Descargar plantilla»** con las cinco tools listas para completar.

```json
{
  "apis": [
    {
      "tool": "get_debts",
      "visibility": "PRIVATE",
      "method": "GET",
      "url": "https://api.tuempresa.example/customers/{customer_ref}/debts",
      "auth": { "type": "api_key", "header": "X-Api-Key", "secret": "REEMPLAZA_CON_TU_API_KEY" },
      "timeout_seconds": 5
    }
  ]
}
```

| Campo | Obligatorio | Valores |
|---|---|---|
| `tool` | Sí | `get_debts`, `get_campaigns`, `quote_agreement`, `register_agreement`, `get_cna_status` |
| `visibility` | Sí | `PRIVATE` o `PUBLIC` (ver la regla de abajo) |
| `method` | No | Lecturas: `GET`. `quote_agreement` y `register_agreement`: `POST` (por defecto) o `PUT` |
| `url` | Sí | `https`, con los marcadores de la tool y ningún otro |
| `auth` | Sí | `{"type": "api_key", "header": "X-Api-Key", "secret"}` (`header` por defecto `X-Api-Key`) o `{"type": "bearer", "secret"}` (envía `Authorization: Bearer <secret>`) |
| `auth.secret` | Solo la primera vez | Si se vuelve a subir una tool sin `secret`, se conserva el guardado |
| `timeout_seconds` | No | Entre 1 y 30; por defecto 5 |

| Tool | Marcadores en la URL | Ruta del contrato estándar (§6) |
|---|---|---|
| `get_debts` | `{customer_ref}` | `/customers/{customer_ref}/debts` |
| `get_campaigns` | `{customer_ref}`, `{debt_id}` | `/customers/{customer_ref}/debts/{debt_id}/campaigns` |
| `get_cna_status` | `{customer_ref}` | `/customers/{customer_ref}/cna` |
| `quote_agreement` | `{customer_ref}` | `/customers/{customer_ref}/agreements/quote` |
| `register_agreement` | `{customer_ref}` | `/customers/{customer_ref}/agreements` |

- **Cuerpos y respuestas:** los del contrato estándar de Cléo (§6). `register_agreement` siempre recibe `Idempotency-Key`. El mapeo declarativo de campos (§4.3) llega en el proyecto final.
- Cléo reemplaza los marcadores con valores codificados para URL, así que un valor nunca cambia la ruta ni el dominio.

**Regla PRIVATE / PUBLIC (regla C3, de Cléo, no negociable).** Una API que recibe `customer_ref` revela quién es deudor, así que **debe ser `PRIVATE`**: Cléo solo la usa en el nivel **CLIENTE**, con el `customer_ref` del token firmado por la empresa. Solo una API que no recibe `customer_ref` puede ser `PUBLIC`, y entonces Cléo también puede usarla en el nivel **PÚBLICO** (sin sesión). Hoy las cinco tools reciben `customer_ref`, así que todas son `PRIVATE`; subir una marcada `PUBLIC` se rechaza con «Esta API recibe customer_ref: debe ser PRIVATE…». La regla mira los marcadores, así que una tool futura sin `customer_ref` (por ejemplo, un horario de agencias) podrá ser pública sin cambiar el código.

**Cómo se guarda.**
- La subida es **todo o nada**: si algún elemento tiene errores, la API responde 422 con un `detail` en español y `errors: [{index, tool, messages}]`, y no guarda nada.
- Hay **una API activa por tool**. Subir una tool reemplaza su API (y conserva si estaba activa o desactivada); las tools que no vienen en el JSON no cambian.
- Desde la pantalla se puede **desactivar** o **borrar** (borrado lógico) la API de una tool. Cléo usa solo las activas: si una operación no tiene API, responde «empresa no disponible» y entra el fallback.

En el código: `apps/api/src/cleo/application/integrations.py` (formato y reglas), `infrastructure/integrations.py` (guardado y secretos) e `infrastructure/company.py` (`build_company_client`).
