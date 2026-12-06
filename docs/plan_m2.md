# Cléo — Plan de la entrega M2

> Orden de trabajo para la entrega del **lunes 2026-12-07**. Acordado el 2026-12-04 y ampliado ese mismo día con la plataforma de la empresa.
> Qué es el M2: `producto.md` §6. Cómo funciona cada pieza: `arquitectura/propuesta_arquitectura.md`.
> Cada pieza es un cambio de OpenSpec (`openspec/changes/<nombre>/`) con su propuesta, specs, diseño y tareas. Al terminarla se archiva en `openspec/changes/archive/` y sus specs pasan a `openspec/specs/`, que describe el sistema tal como está hoy.

## 1. Estrategia

El M2 avanza por **dos carriles en paralelo**:

| Carril | Qué | Quién |
|---|---|---|
| **IA** | Agente CLIENTE, memoria, guardrails en el flujo, dispatcher y workflow PÚBLICO, derivación | El asistente escribe el código; el usuario decide el diseño y revisa las piezas clave (método *predecir → leer → explicar*) |
| **Plataforma** | Modelo de datos, acceso y roles, configuración de la empresa, integraciones, bandeja del asesor, dashboard, usuarios y empresas, widget | El asistente, con varios agentes en paralelo |

- La IA es lo que más pesa en la rúbrica y es donde están las incógnitas.
- La plataforma hace que el producto sea **intuitivo para la empresa**, que gestiona su información sin tocar archivos.
- Los dos carriles se encuentran en un punto: la respuesta del bot en el chat (`application/chat.py: bot_reply`). Hoy es un texto fijo; el agente y el workflow lo reemplazan.

## 2. Punto de partida (2026-12-04)

Ya construido y probado en los cambios `bootstrap-repo`, `collections-core`, `guardrails-and-privacy` y `negotiation-quote`:
- Fundaciones del repo.
- Modelo de cobranza y casos de uso.
- Conectores y API de "Cobranzas Demo".
- Guardrail de entrada, privacidad, bóveda, guardrail de salida y respuestas fijas, como funciones sueltas.

## 3. Carril de plataforma

| # | Cambio de OpenSpec | Qué entrega | Depende de |
|---|---|---|---|
| P1 | `platform-data-model` | Todas las tablas en una migración, con `created_at`, `modified_at`, `deleted_at` y borrado lógico: empresas, usuarios, tipos de documento, credenciales, roles, rol por usuario, FAQ, medios de pago, APIs, conversaciones, mensajes, derivaciones. Semilla de "Cobranzas Demo". | — |
| P2 | `platform-foundation` | Login con cookie firmada, roles (`OWNER`, `ADMIN`, `SUPERVISOR`, `ADVISOR`), datos solo de la propia empresa, estructura de la plataforma (menú por rol, selector de empresa del owner), empresa leída desde la base, usuarios de prueba | P1 |
| P3 | `tenant-settings` | «Mi empresa»: presentación, nombre del asistente, color del chat con vista previa, horario, contactos, FAQ y medios de pago | P2 |
| P4 | `tenant-integrations` | «Integraciones»: APIs que usan las tools, públicas o privadas, subidas por JSON; el conector las usa | P2 |
| P5 | `advisor-inbox` | «Bandeja»: casos derivados, contexto de la conversación y datos del cliente, tomar, responder, devolver a Cléo, cerrar. API pública del chat. | P2 |
| P6 | `chat-widget` | Widget `<cleo-chat>` con el nombre y el color de la empresa, `loader.js`, web de demostración con login falso y token de identidad | P5 (contrato) |
| P7 | `tenant-dashboard` | «Dashboard»: conversaciones por mes, derivadas a un asesor y resueltas por Cléo | P2 |
| P8 | `platform-admin` | «Usuarios» y «Empresas»: altas, roles, desactivar | P2 |

P1 y P2 van en serie. De P3 a P8 se construyen en paralelo con contratos fijados en el diseño de P2.

## 4. Carril de IA (con el usuario)

**Ya preparado (2026-12-04):** las dependencias (`langchain`, `langchain-openai`, `langgraph`, `langgraph-checkpoint-postgres`) y las claves de OpenAI y LangSmith en el único `.env` de la raíz, que también llegan al contenedor `api`. Pendiente para el paso 1: en modo desarrollo, `Settings` lee el `.env` pero no exporta las claves al entorno del proceso, de donde las leen LangChain y LangSmith.

| Paso | Qué se construye | Estimación |
|---|---|---|
| 1 | **Agente CLIENTE** con `create_agent` (`gpt-4o-mini` vía `init_chat_model`) y sus tools sobre las funciones de `application/`: `get_debts`, `get_campaigns`, `get_cna_status`, `quote_agreement`, `register_agreement` (con confirmación explícita). **Checkpointer de LangGraph en Postgres** por `thread_id`, adelantado del paso 2 porque la pausa de la confirmación lo necesita. **LangSmith** desde el inicio. Se prueba desde el widget. | 3–4 h |
| 2 | **Memoria:** resumen de la conversación (middleware). El checkpointer ya llega con el paso 1. | 1–1,5 h |
| 3 | **Rodear el agente:** guardrail de entrada → enmascarado con la bóveda → agente → guardrail de salida → un reintento → fallback → rehidratación. | 2–3 h |
| 4 | **Dispatcher + workflow PÚBLICO:** clasificar → FAQ (desde la base) / «inicia sesión» / fuera de dominio / derivar. | 2,5–3,5 h |
| 5 | **`escalate_to_human`** como tool. Antes, sacar a una función la derivación que hoy vive dentro del router (`api/routers/chat.py: request_person`), para que la usen el botón «Hablar con una persona» y la tool. | 1–1,5 h |
| 6 | **Conectar `bot_reply`** al dispatcher y probar de punta a punta: widget → agente → derivación → bandeja. | 2–3 h |

**Total:** 15–20 h de trabajo en pareja (unos dos días), incluidas 2–3 h de margen para errores, ajustes del prompt y preparar en LangSmith el bloqueo del guardrail que se muestra en la demo. Estimación del 2026-12-04: depende de cuánto se explore en cada paso.

**Riesgos abiertos:**
- **Confirmación de `register_agreement`:** cómo pide el agente el «sí» explícito antes de registrar. Es la decisión de diseño más delicada del paso 1.
- **Tests sin OpenAI:** los tests usan un modelo falso para no depender de la red ni gastar; si se complica, consume tiempo.
- **Candado durante la llamada al LLM:** la conversación queda bloqueada mientras se genera la respuesta (unos segundos). Aceptable en el M2; se confirma en la prueba de punta a punta (paso 6).
- Ya decidido, no es riesgo: en el M2 no hay SSE. El widget recibe la respuesta en el POST y consulta los mensajes nuevos cada pocos segundos (`propuesta_arquitectura.md`).

**Si falta tiempo, se recorta en este orden** sin romper la demo (§6):
1. Memoria sin resumen (solo el checkpointer del paso 1).
2. Workflow PÚBLICO con dos ramas: FAQ y derivar.
3. Se mantienen siempre los pasos 1, 3, 5 y 6.

## 5. Al final

- ~~Rehacer el diagrama `arquitectura/cleo_arquitectura.excalidraw` desde `propuesta_arquitectura.md`.~~ Hecho el 2026-12-06 (también en `.svg`, en el README).
- Archivar los cambios de OpenSpec de la IA. Los de la base y del carril de plataforma ya están archivados (2026-12-04).
- **Si sobra tiempo:** límite de mensajes en el nivel PÚBLICO y una prueba de carga corta con k6.

## 6. Cómo se ve el M2

- **El deudor** abre la web de demostración (`sandbox/demo-web`), con o sin sesión, y conversa con el widget, que usa el nombre y el color de "Cobranzas Demo". Con sesión, la web le entrega un token de identidad firmado.
- **La empresa** entra a la plataforma:
  - el administrador configura «Mi empresa» e «Integraciones» y gestiona «Usuarios»;
  - el asesor atiende la «Bandeja»;
  - todos ven el «Dashboard».
- **El equipo de Cléo** (owner) da de alta empresas y elige con cuál trabaja.
- **Demo de la sustentación:**
  1. Una pregunta sin sesión.
  2. Con sesión: consultar deudas y campañas, cotizar y registrar una negociación.
  3. Una derivación atendida desde la bandeja.
  4. Un bloqueo del guardrail en LangSmith.
  5. El dashboard y un cambio de color reflejado en el widget.

**Queda para el proyecto final** (`producto.md` §6): mapeo declarativo de campos de las APIs, tiempo real (WebSocket), notificaciones push, notas internas y respuestas predefinidas, evaluaciones en LangSmith y despliegue en la nube.

## 7. Avance

| Pieza | Estado |
|---|---|
| P1 `platform-data-model` | ✅ |
| P2 `platform-foundation` | ✅ |
| P3 `tenant-settings` | ✅ |
| P4 `tenant-integrations` | ✅ |
| P5 `advisor-inbox` | ✅ |
| P6 `chat-widget` | ✅ |
| P7 `tenant-dashboard` | ✅ |
| P8 `platform-admin` | ✅ |
| OpenSpec de la base y la plataforma archivado | ✅ |
| Preparación de la IA (dependencias y `.env` único) | ✅ |
| Recursos de marca dentro de la web (`brand-assets-in-web`) | ✅ |
| IA 1. Agente CLIENTE + tools + LangSmith | ✅ |
| IA 2. Memoria | ✅ |
| IA 3. Guardrails y privacidad en el flujo | ✅ |
| IA 4. Dispatcher + workflow PÚBLICO | ✅ |
| IA 5. `escalate_to_human` | ✅ |
| IA 6. `bot_reply` conectado | ✅ |
| OpenSpec de la IA archivado | ✅ |
| Diagrama | ✅ |
