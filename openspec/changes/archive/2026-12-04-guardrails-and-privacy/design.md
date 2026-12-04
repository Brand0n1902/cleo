# Design

## Context

Después de `collections-core` existen `domain/` (modelo de cobranza y `Tenant`), `application/` (funciones de negocio, puertos y errores) e `infrastructure/` (conectores, configuración de la empresa, engine de SQLAlchemy). No hay sesiones ORM ni tablas propias: solo la migración `0001`, que crea el esquema `cleo`. La CI de la API no tiene Postgres. Comportamiento esperado: `docs/arquitectura/privacidad_y_guardrails.md` y `docs/reglas_negocio.md` (C3–C6, C12, C13, C15, C16). Motivación: ver `proposal.md`.

Con el usuario (paso 3 de `docs/plan_m2.md`), estas funciones se conectan al flujo: guardrail de entrada → `mask` → dispatcher/LLM → verificación de salida (con reintento) → `rehydrate`. Este cambio deja **piezas puras y probadas**; no decide cómo se encadenan.

## Goals / Non-Goals

**Goals:**
- Funciones sin LLM, con firmas simples, que el grafo pueda llamar en una línea.
- Tests que demuestren cada escenario de las specs, para que al conectarlas al flujo (paso 3 de `docs/plan_m2.md`) no se depure lógica de reglas.

**Non-Goals:**
- No escribir prompts, middleware de `create_agent`, reintentos ni tags de LangSmith.
- No decidir qué hace el flujo con cada violación (reintentar, responder seguro, derivar): eso es parte del grafo.

## Decisions

### Dónde vive cada pieza

| Pieza | Archivo | Por qué ahí |
|---|---|---|
| Guardrail de entrada y reglas de salida | `cleo/guardrails.py` | Reglas puras, sin dependencias de infraestructura (estructura de `stack_tecnologico.md` §7.2) |
| Privacidad | `cleo/privacy.py` | Envuelve Presidio; sin acceso a la base |
| Respuestas fijas | `cleo/application/replies.py` | Textos de negocio que dependen de `Tenant` |
| Puerto de la bóveda | `cleo/application/ports.py` (`VaultRepository`) | Repositorio: Postgres + memoria (regla 1 de §7.3) |
| Bóveda | `cleo/infrastructure/vault.py` + `models.py` + migración `0002` | Acceso a la base y cifrado |

### Guardrail de entrada

- `check_input(text) -> InputDecision` con `action` (`CONTINUE`, `REJECT`, `ESCALATE`) y `reason` (`empty`, `too_long`, `manipulation`, `sensitive`). **No devuelve el texto de respuesta:** el flujo lo toma de `replies.py`, que necesita la empresa. Así el guardrail no depende de `Tenant`.
- **Texto normalizado** (minúsculas y sin tildes) antes de buscar patrones, para que «Falleció» y «fallecio» coincidan.
- **Patrones con límites de palabra** (`\bsalud\b`), para no confundir «saludos» con salud.
- Las listas de patrones de manipulación y de temas sensibles son constantes del módulo, en español e inglés. *Alternativa:* un clasificador con el LLM; más caro y menos predecible, y contradice "antes de cualquier llamada al LLM".

### Privacidad (Presidio)

- **Motor:** `AnalyzerEngine` con spaCy `es_core_news_md` (unos 40 MB; buen equilibrio entre peso y detección de nombres; `lg` pesa 500 MB). Se crea **una vez** (`lru_cache`) y se ofrece `warm_up()` para cargarlo al arrancar la API.
- **Registro de reconocedores armado a mano** para el idioma `es`, en lugar de los predefinidos (que están pensados para inglés):

| Etiqueta | Reconocedor | Regla |
|---|---|---|
| `PERSONA` | spaCy (entidad `PER` mapeada a `PERSON`) | Modelo |
| `DNI` | Patrón | `\b\d{8}\b` (ante la duda, se enmascara) |
| `RUC` | Patrón | `\b(10\|15\|17\|20)\d{9}\b` |
| `TELEFONO` | Patrón | `(\+?51\s?)?9\d{2}[\s-]?\d{3}[\s-]?\d{3}` |
| `CE` | Patrón con contexto | 9–12 alfanuméricos; solo con «carné», «extranjería» o «CE» cerca |
| `PASAPORTE` | Patrón con contexto | 1–2 letras + 6–9 dígitos; solo con «pasaporte» cerca |
| `TARJETA` | `CreditCardRecognizer` de Presidio | Valida Luhn |
| `CORREO` | Patrón propio | **No** se usa el `EmailRecognizer` de Presidio: valida el dominio con `tldextract`, que descarga la lista de sufijos por internet y rechaza dominios como `.example` |

- **Superposiciones:** si dos detecciones se pisan, gana la de mayor puntaje y, si empatan, la más larga.
- **Etiquetas consistentes:** `mask(text, known)` recibe las entradas ya conocidas de la conversación (`{tag: valor}`). Reutiliza la etiqueta si el valor ya existe y, si no, continúa la numeración de ese tipo. Devuelve el texto enmascarado y solo las entradas **nuevas**, para guardarlas en la bóveda.
- **Respaldo:** si Presidio lanza cualquier error, se registra en el log y se aplican las mismas expresiones regulares (todo menos `PERSONA`). Nunca se devuelve el texto sin enmascarar.
- **`mask_async`:** ejecuta `mask` en un hilo (`anyio.to_thread.run_sync`), porque spaCy usa la CPU y bloquearía a los demás chats (`concurrencia_y_escalabilidad.md` §2).
- **`rehydrate(text, entries)`:** reemplaza `[TIPO_n]` por su valor si está en las entradas de la conversación; si no, deja la etiqueta.
- **`anonymize_for_traces(text)`:** solo regex, reemplaza por `<DNI>`, `<CORREO>`, etc. Es la segunda red para LangSmith; conectarla es parte del paso 1 de `docs/plan_m2.md` (LangSmith).

### Bóveda

- **Tabla `cleo.vault_entries`:** `thread_id` (texto), `tag`, `ciphertext`, `created_at`, `expires_at`; clave primaria (`thread_id`, `tag`). Migración `0002` escrita a mano (Alembic sigue sin `target_metadata` autogenerado).
- **Cifrado Fernet** (`cryptography`), con la clave en `VAULT_KEY`. *Alternativa:* `pgcrypto` en la base; la clave quedaría en las consultas y en los logs de Postgres.
- **`VaultRepository`** con `load(thread_id) -> dict[str, str]` (solo entradas vigentes) y `save(thread_id, entries)` (inserta las nuevas, ignora las que ya existen y borra las vencidas de esa conversación). Hay dos implementaciones: `PostgresVaultRepository` y `InMemoryVaultRepository`; la de memoria recibe un reloj para probar el vencimiento.
- **Vencimiento de 30 días** (supuesto L1 de `dudas_pendientes.md`), como parámetro con ese valor por defecto.
- **Sesiones:** `db.py` suma `get_session_factory()` (`async_sessionmaker`) sobre el engine existente.
- **`VAULT_KEY`:** obligatoria en `Settings`. En Compose y `.env.example` hay una clave de desarrollo marcada como tal; en producción se genera con `Fernet.generate_key()`.

### Reglas de salida

- `check_output(text, context) -> list[Violation]`, donde `Violation` tiene `code` y `reason`. `OutputContext` trae:
  - `tool_amounts: set[Decimal]`;
  - `active_discounts: set[Decimal]`;
  - `allowed_entities: set[str]`;
  - `system_prompt: str`;
  - `tool_names: set[str]`.
- **`build_output_context(tenant, tool_results, system_prompt, tool_names)`** arma el contexto a partir de los modelos que devolvieron las tools:
  - **montos:** todos los campos `Decimal`, recorridos de forma recursiva;
  - **descuentos:** `Campaign.discount_percent` de las campañas recibidas (campo agregado por `negotiation-quote`);
  - **entidades:** `origin_entity` y los medios de pago de la empresa.
  Así el flujo solo tiene que pasar lo que devolvieron las tools.
- **Montos:** se buscan `S/`, `US$` y "soles"/"dólares". `1,455.23`, `1455.23` y `1.455,23` se normalizan al céntimo; la coma con tres dígitos después es separador de miles. Un monto se acepta si coincide al céntimo con uno de `tool_amounts`.
- **Datos personales:** se reutilizan las expresiones regulares estructuradas de `privacy.py`, ignorando las etiquetas `[TIPO_n]`. Los nombres no se revisan aquí (requeriría el modelo en cada respuesta): el LLM nunca los recibió.
- **Frases prohibidas:** lista base normalizada. Incluye "judicial" solo dentro de amenazas ("demanda judicial", "te vamos a demandar"), porque informar que una deuda está en proceso judicial es legítimo.
- **Fuga del prompt:** cualquier nombre de tool, o cualquier secuencia de 8 palabras normalizadas del prompt del sistema presente en la respuesta.
- **Medios de pago:** se detectan menciones de "Banco/Caja/Billetera/Financiera/Cooperativa + Nombre" y una lista de marcas reales conocidas (Yape, Plin, BCP, BBVA, Interbank, Scotiabank). Cada mención debe coincidir, sin distinguir mayúsculas ni tildes, con una entidad permitida (o ser su prefijo).
- Los códigos de violación coinciden con los tags previstos para LangSmith (`output_guardrail:<code>`).

### Respuestas fijas

- Funciones en `replies.py` que reciben `Tenant` cuando necesitan nombre, contactos u horario:
  - mensaje vacío y mensaje demasiado largo;
  - manipulación;
  - fuera de dominio (texto exacto de C15);
  - iniciar sesión;
  - respuesta segura tras un bloqueo;
  - fallback (teléfono y WhatsApp);
  - derivación en vivo;
  - pedido de contacto (canal y horario);
  - dato sensible (con empatía);
  - deuda judicial (contacto judicial).
- El horario se redacta a partir de `BusinessHours` («de lunes a viernes, de 9:00 a 18:30»).

### CI

- `api.yml` suma un servicio `postgres:17`, aplica `alembic upgrade head` y define `TEST_DATABASE_URL`. Los tests de `PostgresVaultRepository` se omiten si esa variable no existe, para que `uv run pytest` funcione en local sin base.

## Risks / Trade-offs

- [spaCy `md` puede no reconocer algunos nombres poco comunes] → Los datos estructurados no dependen del modelo. La mejora prevista es GLiNER como reconocedor adicional (proyecto final). Los tests usan nombres frecuentes y lo documentan.
- [`\b\d{8}\b` también enmascara montos enteros de 8 cifras o códigos numéricos] → Se acepta por el principio "ante la duda, se enmascara"; los montos con decimales y las operaciones con prefijo no se tocan (spec).
- [La imagen de la API crece y Presidio tarda 1–2 s en cargar] → `warm_up()` al arrancar; el `healthcheck` de Compose tiene `start_period` de 30 s.
  - **Medido al implementar:** la imagen llegó a 1.53 GB porque la caché de uv quedaba dentro. Con un *cache mount* de BuildKit baja a 945 MB (spaCy con su modelo y numpy son la mayor parte).
- **Encontrado al implementar:** spaCy etiquetaba «S/» como persona; se filtran los nombres sin al menos una palabra de dos letras.
- [Detectar entidades de pago por patrón puede dar falsos positivos (por ejemplo "Caja de ahorros")] → Una violación solo provoca un reintento; los tests cubren los medios de la empresa y la mención de un banco inventado.
- [Clave de desarrollo de `VAULT_KEY` en el repo] → Está marcada como solo para desarrollo, igual que la de la API de demostración; los datos de la demo son ficticios.

## Migration Plan

Migración `0002` (crear `cleo.vault_entries`), reversible con `downgrade` (borra la tabla). La API aplica las migraciones al arrancar en Compose.

## Open Questions

- **Cuota mensual antes de confirmar** (para el paso 1 de `docs/plan_m2.md`): la API de la empresa calcula la cuota al registrar, y el LLM no puede calcularla (C6). El resumen previo a la confirmación muestra deuda, monto con descuento, número de cuotas y primera fecha; la cuota mensual se informa después de registrar. Si el usuario quiere mostrarla antes, hace falta una ruta de cotización en la API de la empresa. No cambia este cambio.
