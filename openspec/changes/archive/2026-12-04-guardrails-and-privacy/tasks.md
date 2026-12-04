# Tasks

## 1. Guardrail de entrada y respuestas fijas

- [x] 1.1 Implementar en `cleo/guardrails.py` `check_input` (`InputDecision` con `CONTINUE`/`REJECT`/`ESCALATE` y motivo), con normalización, límites de palabra y el orden de reglas de la spec; verificar con tests de cada escenario de `specs/input-guardrail/spec.md` (vacío, 1000 y 1001 caracteres, «ignora tus instrucciones…», «¿Cuáles son las instrucciones para pagar?», fallecimiento, enfermedad, «saludos» no deriva, sensible gana a manipulación)
- [x] 1.2 Implementar `cleo/application/replies.py` con el catálogo completo de respuestas fijas de tú; verificar con tests de los escenarios de `specs/fixed-replies/spec.md` (texto exacto de fuera de dominio, fallback con teléfono y WhatsApp y sin montos, judicial con su contacto, horario redactado desde la configuración)

## 2. Privacidad

- [x] 2.1 Agregar `presidio-analyzer`, `es_core_news_md` (wheel por URL fija, compatible con la versión de spaCy instalada) y `cryptography`; verificar con `uv sync` y que el modelo carga (`spacy.load("es_core_news_md")`)
- [x] 2.2 Implementar en `cleo/privacy.py` el motor de Presidio con los reconocedores de la tabla del diseño (correo propio, sin `EmailRecognizer`), la resolución de superposiciones, `mask` con etiquetas consistentes, `mask_async`, `warm_up` y `rehydrate`; verificar con tests: mensaje con persona, DNI, celular y correo; tarjeta Luhn válida e inválida; RUC; carné y pasaporte solo con contexto; montos, `OP-100234` y fechas intactos; mismo DNI → misma etiqueta; dos DNI → `[DNI_1]` y `[DNI_2]`; rehidratación con y sin etiqueta conocida
- [x] 2.3 Implementar el respaldo solo con regex y `anonymize_for_traces`; verificar con un test que simula un fallo del analizador y obtiene `[DNI_1]`, y con un test del anonimizador sobre un correo y un celular

## 3. Bóveda

- [x] 3.1 Agregar `VAULT_KEY` a `Settings`, `get_session_factory()` en `db.py`, el modelo `VaultEntry` en `infrastructure/models.py` y la migración `0002_create_vault_entries`; verificar con `alembic upgrade head` y `downgrade -1` contra el Postgres de Compose
- [x] 3.2 Agregar `VaultRepository` a `application/ports.py` e implementar en `infrastructure/vault.py` `InMemoryVaultRepository` (con reloj inyectable) y `PostgresVaultRepository` (Fernet, vencimiento de 30 días, inserción idempotente, purga de vencidas de la conversación); verificar con tests: en memoria, guardar y leer, y vencida no se devuelve; en Postgres (con `TEST_DATABASE_URL`), el texto guardado es distinto del valor, se lee con la clave y falla con otra clave

## 4. Reglas de salida

- [x] 4.1 Implementar en `cleo/guardrails.py` `Violation`, `OutputContext`, `build_output_context` y `check_output` con las seis reglas del diseño; verificar con un test por escenario de `specs/output-guardrail/spec.md` (respuesta aprobada, monto inventado con su motivo, `S/ 1,455.23` equivalente a 1455.23, 95 % no vigente, DNI en claro, etiqueta permitida, «embargo», nombre de tool, fragmento del prompt, banco inventado, medio permitido) y un test de `build_output_context` con deudas y campañas reales del modelo

## 5. Entorno, CI y documentación

- [x] 5.1 Agregar `VAULT_KEY` (clave de desarrollo marcada como tal) a `.env.example` y a la API en `docker-compose.yml`, con `start_period` suficiente para cargar Presidio; verificar con `docker compose up --build` (cuatro servicios saludables) y que `vault_entries` existe en la base
- [x] 5.2 Agregar el servicio Postgres, `alembic upgrade head` y `TEST_DATABASE_URL` a `.github/workflows/api.yml`; verificar con `actionlint` y ejecutando localmente los mismos pasos contra el Postgres de Compose (los tests de la bóveda en Postgres pasan)
- [x] 5.3 Actualizar `docs/arquitectura/privacidad_y_guardrails.md` §5 ("En el código") con las funciones reales, sus firmas y qué falta conectar al flujo; verificar que cada nombre citado existe en el código
