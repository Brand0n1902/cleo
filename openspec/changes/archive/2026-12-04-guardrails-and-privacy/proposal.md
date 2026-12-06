# Proposal

## Why

El diagrama que se entrega el lunes tiene bloques de control que no usan el LLM: guardrail de entrada, privacidad con Presidio y bóveda, reglas del guardrail de salida y respuestas fijas. Si llegan hechos y probados al domingo, la sesión con el usuario solo tiene que conectarlos al grafo, y el escalón 3 de la red de seguridad cabe en su hora y media.

## What Changes

- **Guardrail de entrada** (`cleo/guardrails.py`): una función pura que decide si un mensaje sigue, se rechaza con una respuesta fija (vacío, más de 1000 caracteres, intento de prompt injection) o se deriva a una persona (salud o fallecimiento, Ley 29733).
- **Capa de privacidad** (`cleo/privacy.py`): Presidio + spaCy en español, con reconocedores propios para DNI, carné de extranjería, RUC, pasaporte y celular peruano, además de tarjeta (Luhn), correo y nombres.
  - Enmascara con etiquetas consistentes por conversación (`[DNI_1]`, `[PERSONA_1]`).
  - Si Presidio falla, enmascara solo con reglas (regex).
  - Rehidrata las respuestas con los valores reales.
  - Incluye un anonimizador rápido para las trazas.
- **Bóveda** (`vault_entries` en Postgres): valores reales cifrados con Fernet y con vencimiento (30 días, supuesto L1). Repositorio Postgres y versión en memoria; migración Alembic `0002`.
- **Reglas del guardrail de salida** (`cleo/guardrails.py`): funciones puras que devuelven violaciones con código y motivo:
  - montos sin respaldo de una tool;
  - descuentos que no son de campañas vigentes;
  - datos personales en claro;
  - frases de amenaza o presión;
  - fuga del prompt o de nombres internos de tools;
  - medios de pago no permitidos.
- **Respuestas fijas de tú** (`application/replies.py`): rechazos de entrada, fuera de dominio (C15), respuesta segura tras un bloqueo, fallback con los canales de la empresa y aviso de derivación.
- **CI de la API con Postgres**, para probar la bóveda contra una base real.

**Fuera de alcance** (con el usuario, pasos 3 y 4 de `docs/plan_m2.md`):
- conectar estas funciones al dispatcher, al workflow y al agente;
- el middleware de `create_agent`;
- el reintento con el LLM cuando el guardrail de salida bloquea;
- los tags de LangSmith.

Quedan para después: LLM-juez de salida, frases prohibidas por empresa y un modelo especializado de nombres (GLiNER).

## Capabilities

### New Capabilities
- `input-guardrail`: Cléo filtra cada mensaje entrante antes del LLM: rechaza los vacíos, demasiado largos o con intento de manipulación, y deriva a una persona los que hablan de salud o fallecimiento.
- `privacy-masking`: Cléo reemplaza los datos personales por etiquetas antes de que el texto salga del servidor, guarda los valores reales cifrados y con vencimiento, y los restituye solo en lo que ve el cliente.
- `output-guardrail`: Cléo verifica en código cada respuesta del LLM antes de mostrarla y explica por qué la bloquea.
- `fixed-replies`: Cléo usa respuestas fijas, de tú y con los datos de la empresa, en los caminos que no deben depender del LLM.

### Modified Capabilities
<!-- Ninguna. -->

## Impact

- **Código nuevo:** `cleo/guardrails.py`, `cleo/privacy.py`, `cleo/application/replies.py`, `cleo/application/ports.py` (puerto `VaultRepository`), `cleo/infrastructure/vault.py`, `cleo/infrastructure/models.py`, migración `0002`.
- **Dependencias:** `presidio-analyzer`, el modelo `es_core_news_md` de spaCy y `cryptography`. La imagen de la API crece unos 200 MB.
- **Configuración:** nueva variable `VAULT_KEY` (clave Fernet) en `.env.example` y en Compose.
- **CI:** servicio Postgres en `.github/workflows/api.yml`.
- **Documentos:** `docs/arquitectura/privacidad_y_guardrails.md` (§5, "En el código").
