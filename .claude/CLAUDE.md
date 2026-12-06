# Cléo — Proyecto integrador M2

> Este archivo es un resumen. El detalle está en `docs/` (ver la última sección).

## 1. Reglas de trabajo (obligatorias)

1. **No hacer commits por tu cuenta.** Nunca ejecutes `git commit`, `git push` ni nada que reescriba el historial sin que el usuario lo pida explícitamente en ese momento.
2. **Desarrollo con OpenSpec:**
   - Cuando el usuario pida una funcionalidad o un cambio, **no lo implementes directamente**: responde con una propuesta usando `/opsx:propose`.
   - Implementa solo cuando el usuario diga explícitamente que se aplique (por ejemplo, "aplícalo"). Entonces ejecuta `/opsx:apply`.
   - Las preguntas, explicaciones, revisiones y la documentación no necesitan propuesta.
3. **Sin sobreingeniería ni complicaciones.** Elige siempre la solución más simple que resuelva el problema de hoy:
   - Casos de uso como funciones. Una clase solo si guarda estado.
   - `Protocol` solo para los repositorios y los puertos de conectores (en ambos casos hay dos implementaciones reales).
   - Sin clases base genéricas, sin patrones "por si acaso", sin carpetas vacías y sin configuración que hoy nadie usa.
   - Regla de tres: se abstrae a la tercera repetición, no antes.
   - Si dudas entre dos diseños, propón el más corto y menciona el otro en una línea.
   - Lista completa: `docs/arquitectura/stack_tecnologico.md` §7.3.
4. **Un solo agente a la vez.** Antes de editar, lee `.claude/coordinacion.md`: si otro agente tiene el turno, no toques nada y avisa al usuario. Al empezar y al terminar, actualiza ese archivo.
5. **Este repo es solo Cléo.** Ninguna empresa cliente (ni su portal, ni sus datos, ni su documentación) vive aquí. Lo propio de una empresa es configuración en la base de datos (`tenants/` solo guarda la semilla de la empresa de demostración).

## 2. El producto

**Cléo** (del francés *clé*, llave) es un **asistente de atención al cliente para empresas de cobranza**. Cada empresa lo inserta en su web como widget, lo conecta a sus APIs y atiende los casos derivados desde la plataforma de Cléo.

**Caso de referencia:** una financiera de cartera castigada (deudas de más de 120 días con un banco) con ≈ 100 consultas al mes por teléfono y redes, picos a las 8–9 h y 18–19 h, y ≈ 17 h al mes de asesores respondiendo cómo registrarse, iniciar sesión o pagar.

**Valor:** el deudor se resuelve solo y **negocia más rápido**, a cualquier hora; la empresa libera a sus asesores para los casos difíciles.

**Métricas:** acuerdos registrados y monto comprometido; consultas resueltas sin un humano; bloqueos de los guardrails.

| Actor | Dónde | Qué hace |
|---|---|---|
| Deudor sin sesión (nivel PÚBLICO) | Widget | FAQ de la empresa, pedir una persona |
| Deudor con sesión (nivel CLIENTE) | Widget | Lo público + deudas, campañas, constancia de no adeudo, **registrar un acuerdo** |
| Asesor de la empresa | Plataforma de Cléo (PWA, mobile first, escritorio completo) | Toma los casos derivados y continúa el mismo chat |

**Empresa de demostración:** "Cobranzas Demo", en `sandbox/` y `tenants/`, para desarrollar, probar y presentar.

**Hoja de ruta:** **M2 (entrega lunes 2026-12-07) = núcleo de IA + plataforma de la empresa.**
- IA: guardrail de entrada + privacidad (Presidio), dispatcher, workflow PÚBLICO, agente CLIENTE con tools que consultan la API de la empresa por HTTP, checkpointer en Postgres + resumen, guardrail de salida, fallback y LangSmith.
- Plataforma: acceso por roles (`OWNER`, `ADMIN`, `SUPERVISOR`, `ADVISOR`), «Mi empresa» (presentación, color del chat, horario, contactos, FAQ, medios de pago), «Integraciones» (APIs públicas o privadas subidas por JSON), «Bandeja» del asesor, «Dashboard», «Usuarios» y «Empresas».
- Widget `<cleo-chat>` y web de demostración con token de identidad.
- Todo multiempresa en Postgres, con `created_at`, `modified_at`, `deleted_at` y borrado lógico.

Detalle: `docs/producto.md` §6.

**Orden de trabajo del M2 (`docs/plan_m2.md`):** dos carriles en paralelo.
- **Plataforma** (cambios de OpenSpec P1–P8, con agentes en paralelo).
- **IA con el usuario:**
  1. Agente CLIENTE + tools + LangSmith
  2. Memoria
  3. Guardrails y privacidad en el flujo
  4. Dispatcher + workflow PÚBLICO
  5. `escalate_to_human`
  6. Conectar `application/chat.py: bot_reply`, el punto donde la IA reemplaza al texto fijo

Marca el avance en `docs/plan_m2.md` §7.

**La IA (dispatcher, workflow, agente, tools de LangChain, prompts, memoria) se construye con el usuario:** tú escribes el código; el usuario toma las decisiones de diseño y aprende con el método *predecir → leer → explicar* (unos 10 minutos por pieza):
1. **Predecir:** antes de cada pieza, una sola pregunta corta («¿cómo lo resolverías?»).
2. **Leer:** al terminarla, muéstrale solo las 10–20 líneas clave, comentadas. No le muestres el diff entero.
3. **Explicar:** 2–3 preguntas tipo jurado o entrevista. Si algo no queda claro, se repasa antes de seguir.

Lo que no es IA (modelo de cobranza, funciones de negocio, conectores, API de la empresa de demostración, documentación) se automatiza, siempre explicando antes qué y por qué.

## 3. Reglas de negocio (resumen)

Las reglas van **en código**, nunca solo en el prompt. **El LLM nunca calcula ni inventa montos.**

**De Cléo (todas las empresas):**
- La identidad sale **solo del token firmado por la empresa** (`customer_ref`), nunca del chat. Toda deuda se valida contra la lista de ese cliente.
- **Nunca confirmar a un tercero que alguien es deudor.** Sin sesión no se revelan deudas ni datos personales.
- Ningún monto sin venir de una tool; solo campañas vigentes; medios de pago solo de la configuración de la empresa.
- **Registrar un acuerdo exige confirmación explícita** y lleva clave de idempotencia.
- Cobranza ética: sin amenazas, presión, terceros ni promesas fuera de política.
- Tono **de tú**, cordial y breve.
- Salud o fallecimiento → humano (Ley 29733). Derivar también si pide una persona, disputa, reclama, insulta, pide más descuento, deuda judicial o 3 intentos fallidos.

**De cada empresa (su API o su configuración):** deudas, campañas, elegibilidad para negociar, validaciones del acuerdo, constancia de no adeudo, medios de pago, FAQ, horarios, contacto judicial, presentación.

Detalle: `docs/reglas_negocio.md`. **Revisa `docs/dudas_pendientes.md` antes de asumir una regla** y, si falta, pregunta al usuario.

## 4. Arquitectura

```
Web de la empresa                                      Cléo
  <cleo-chat> ─────── ① widget ──────────────►  cleo-widget (Angular Elements)
  backend ─────────── ② token {tenant, customer_ref} ─►  cleo-api (FastAPI + LangGraph)
  sus APIs ◄───────── ③ conectores por tipo ──────────   │
                                                        ├─ candado por conversación
Asesores ────────────────────────────────────────►  cleo-platform (Angular PWA)
                                                        └─ PostgreSQL
```

Flujo de cada mensaje en `cleo-api`:

```
Candado (thread_id) → Guardrail de entrada + privacidad (Presidio + spaCy, enmascara ANTES del LLM)
  → Dispatcher (código): ¿modo asesor? → plataforma · ¿token válido? → CLIENTE · si no → PÚBLICO
      PÚBLICO → Workflow: clasificar → FAQ / "inicia sesión" / fuera de dominio / derivar
      CLIENTE → Agente ReAct (create_agent): search_faq · escalate_to_human · get_debts
                · get_campaigns · get_cna_status · register_agreement (confirmación)
                (solo las tools de los tipos que la empresa configuró) · memoria en Postgres
  → Guardrail de salida (código): montos respaldados, campañas vigentes, sin datos en claro,
    sin frases prohibidas, sin fuga del prompt, medios de pago de la empresa, rehidratación
  → SSE: progreso + mensaje final · fallback o derivación si algo falla
```

**Principios:**
- El LLM **nunca ve un dato que identifique a una persona**.
- **Ningún monto llega al cliente sin venir de una tool.**
- Ninguna empresa está en el código: cada una se configura desde la plataforma (datos en Postgres) y sube sus APIs por JSON. `tenants/` solo tiene los datos iniciales de la empresa de demostración.
- `cleo-api` no guarda estado en memoria: todo en Postgres (incluida la bóveda cifrada), para poder escalar.
- Concurrencia con Postgres: candado por conversación, idempotencia, toma atómica de casos, `seq` por conversación.

## 5. Stack

| Capa | Tecnología |
|---|---|
| Backend | **Un backend**: FastAPI · Python 3.13 · uv · Pydantic v2 · httpx |
| IA | LangChain `create_agent` + LangGraph + LangSmith · Presidio + spaCy |
| Widget | Angular Elements + `loader.js` liviano · Shadow DOM |
| Plataforma | Angular 22 PWA · Tailwind CSS v4 · Angular CDK · pnpm · Node 26 LTS |
| Base de datos | PostgreSQL 17 + SQLAlchemy 2 (async) + Alembic |
| Contrato front ↔ back | OpenAPI generado por FastAPI → cliente TypeScript generado (no se edita a mano) |
| Calidad | ruff · mypy · pytest · ESLint · Prettier · Vitest · Playwright · k6 |
| Entorno | Docker Compose · GitHub Actions · pre-commit (con gitleaks) |

**Estructura planificada:**

```
apps/api/src/cleo/     domain/ → application/ → agent/, api/ ; infrastructure/ (connectors/)
apps/web/projects/     widget/ · platform/   (core/ · shared/ui/ Atomic Design · features/)
sandbox/               demo-api/ · demo-web/   (empresa de demostración; no importa nada de apps/)
tenants/               semilla de la empresa de demostración (<empresa>.yaml + <empresa>.faq.md)
docs/                  documentación
```

**Convenciones:**
- Dependencias hacia dentro: `api/` y `agent/` → `application/` → `domain/`. `domain/` no importa FastAPI, SQLAlchemy, LangChain ni httpx.
- Montos con `Decimal`, nunca `float`, siempre con su moneda.
- Código, comentarios, docstrings y commits en **inglés** (Conventional Commits). Documentación y textos al cliente o al asesor en **español**.
- UI minimalista con los tokens de `docs/diseno.md` (nunca colores sueltos). El celeste nunca es color de texto en la vista clara. La burbuja del asesor siempre se distingue de la de Cléo.
- Términos del dominio según el glosario (`stack_tecnologico.md` §7.5): `tenant`, `customer_ref`, `debt`, `campaign`, `agreement`, `advisor` (no `agent`, que es el agente de IA)…

## 6. Datos

- El repo es público. Todo lo que vaya a GitHub o LangSmith (nombres, documentos, montos, teléfonos, URLs) debe ser **ficticio**. Dominios de ejemplo con `.example`.
- Los secretos van en variables de entorno (firma de sesión y de tokens) o cifrados en la base (API keys de cada empresa), nunca en `tenants/*.yaml` ni en el repo.
- Cléo no depende de información interna de ninguna empresa real: su modelo y su contrato de conectores son propios.

## 7. Documentación (`docs/`)

| Archivo | Contenido |
|---|---|
| `docs/producto.md` | Problema, qué es Cléo, actores, funcionalidades, empresa de demostración, hoja de ruta, métricas, visión |
| `docs/plan_m2.md` | Orden de trabajo (carriles de IA y plataforma) y avance de la entrega M2 |
| `docs/reglas_negocio.md` | Reglas de Cléo vs. reglas de cada empresa, derivación y modelo de cobranza |
| `docs/diseno.md` | Sistema de diseño: principios minimalistas, paleta azul/celeste/blanco (negro en oscuro), tipografía, componentes, recursos de marca (`apps/web/projects/platform/public/`) y tokens de Tailwind |
| `docs/dudas_pendientes.md` | Decisiones abiertas con su supuesto |
| `docs/preguntas_negocio.md` | Registro histórico del caso de referencia (no es fuente de reglas) |
| `docs/arquitectura/propuesta_arquitectura.md` | Componentes, contratos, flujo híbrido, derivación, datos y decisiones |
| `docs/arquitectura/integraciones.md` | Configuración por empresa, token de identidad, conectores por tipo y mapeo |
| `docs/arquitectura/widget.md` | Instalación, funcionamiento y limitaciones del widget |
| `docs/arquitectura/concurrencia_y_escalabilidad.md` | Cuellos de botella, choques de concurrencia y cómo escalar |
| `docs/arquitectura/privacidad_y_guardrails.md` | Enmascarado, bóveda, rehidratación y guardrails |
| `docs/arquitectura/stack_tecnologico.md` | Stack, estructura, capas, reglas contra la sobreingeniería y glosario |
| `docs/arquitectura/cleo_arquitectura.excalidraw` | Diagrama editable de la arquitectura del M2 (también `.svg`, que muestra el README, y `_preview.png`) |

Si la arquitectura cambia, se actualiza primero el `.md` y después el diagrama.
