# Cléo — Dudas pendientes

> Decisiones abiertas del producto. Responde en la columna **Respuesta**; si te sirve el supuesto, escribe "ok".
> Prioridad: 🔴 bloquea el desarrollo · 🟡 cambia el diseño · 🟢 se puede asumir.
> Mientras no haya respuesta, se usa el supuesto.

## 1. Entrega

| # | P | Duda | Supuesto | Respuesta |
|---|---|---|---|---|
| E1 | 🔴 | ¿Fecha real de entrega del integrador? ¿Individual o grupal? | — | ✅ Lunes 2026-12-07. El M2 es el núcleo híbrido (`producto.md` §6); orden de trabajo en `plan_m2.md`. |
| E2 | 🟡 | ¿Qué se muestra en la sustentación? | Con la empresa de demostración: widget sin y con sesión, cotización y registro de una negociación, derivación atendida desde la bandeja, un bloqueo del guardrail en LangSmith, el dashboard y un cambio de color reflejado en el widget (`plan_m2.md` §6) | |

## 2. Conversación

| # | P | Duda | Supuesto | Respuesta |
|---|---|---|---|---|
| D1 | 🟡 | Sin sesión, ¿Cléo puede responder "¿tengo una campaña?" con un dato de verificación? Con solo el documento permitiría averiguar si un tercero es deudor (regla C3). | **No** por ahora: sin sesión solo FAQ. Si una empresa lo pide, sería un tipo de API opcional que exige documento + apellido, con 3 intentos y respuesta sí/no. | |
| D2 | 🟢 | ¿Cuántos intentos fallidos antes de derivar? | 3 | |
| D3 | 🟢 | ¿Solo español? | Sí | |
| D4 | 🟢 | Modelo del LLM | `gpt-4o-mini` (configurable por variable de entorno) | |
| D5 | 🟡 | ¿Qué ve el cliente al recargar la página: su historial completo o desde cero? | Historial completo de la conversación abierta, rehidratado | |

## 3. Derivación y plataforma

| # | P | Duda | Supuesto | Respuesta |
|---|---|---|---|---|
| H1 | 🟢 | Tiempo máximo de espera para la derivación en vivo | 5 minutos (configurable por empresa) | **Limitación del M2 (2026-12-06):** no está implementado. Una derivación `LIVE` espera hasta que un asesor la tome, aunque el asesor marcado «disponible» no esté atendiendo. Pendiente: pasarla a pedido de contacto si nadie la toma en N minutos. |
| H2 | 🟡 | Roles en el M2 | Owner (equipo de Cléo), administrador, supervisor y asesor | ✅ Los cuatro (2026-12-04) |
| H3 | 🟡 | ¿Notificaciones push en el M2? | No: aviso dentro de la plataforma (contador de la bandeja). Push en el proyecto final. | ✅ Proyecto final |
| H6 | 🟡 | Funciones de la plataforma en el M2 | Tabla de `producto.md` §4.2 | ✅ Aprobada. Resumen del día y monitor de Cléo, para el proyecto final. Resultados al cerrar: los cuatro propuestos. |
| H4 | 🟢 | ¿Quién da de alta a los asesores en el M2? | El administrador de la empresa desde «Usuarios»; el owner da de alta empresas. La semilla crea usuarios de prueba. | ✅ |
| H5 | 🟡 | ¿El asesor puede registrar un acuerdo desde la plataforma? | No en el M2; solo conversa. Después, con la misma función que el agente. | |

## 4. Integraciones

| # | P | Duda | Supuesto | Respuesta |
|---|---|---|---|---|
| I1 | 🟢 | Vigencia del token de identidad | 15 minutos | |
| I2 | 🟢 | Firma del token | HS256 con un secreto por empresa en variable de entorno (M2, web de demostración); RS256 con JWKS después | |
| I3 | 🟡 | ¿Qué hace Cléo con una deuda judicial? | Lo que diga la configuración de la empresa (`judicial_contact`): informa y deriva a ese canal | |

## 5. Datos y cumplimiento

| # | P | Duda | Supuesto | Respuesta |
|---|---|---|---|---|
| L1 | 🔴 | ¿Cuánto tiempo se guardan las conversaciones y la bóveda? (Ley 29733: conservar solo lo necesario) | Conversaciones: 90 días. Bóveda: 30 días. Luego se borran. | |
| L2 | 🟡 | ¿El cliente debe aceptar un aviso de privacidad antes de chatear? | Sí: aviso breve al abrir el widget, con el enlace a la política de la empresa (configurable) | |
| L3 | 🟢 | ¿Las trazas de LangSmith se borran con el mismo plazo? | Sí, según la retención del proyecto en LangSmith | |

## 6. Empresa de demostración

| # | P | Duda | Supuesto | Respuesta |
|---|---|---|---|---|
| S1 | 🟢 | Contenido de la FAQ de "Cobranzas Demo" | La redacta el asistente (10–15 preguntas ficticias) y la validas | |
| S2 | 🟢 | Datos de contacto y medios de pago de "Cobranzas Demo" | Ficticios, con dominios `.example` | |
| S3 | 🟢 | ¿La demo debería mostrar descuentos distintos según el tipo de cliente (segmento)? Hoy las campañas van por deuda y el contrato no tiene segmentos. | No en el M2. Si se hace, solo cambian los datos de `sandbox/demo-api` (la empresa decide por dentro qué campañas da a cada deuda); el contrato y la IA no cambian. Pendiente de revisar (2026-12-05). | |

## 7. Higiene del repo

- [x] `.gitignore` con `.env`, `__pycache__/`, `.venv/`, `*.ipynb_checkpoints`.
- [x] `.env.example` sin valores reales (un solo `.env` en la raíz, fuera de git).
- [ ] Ningún dato real en el historial de git.
- [x] Rehacer el diagrama `arquitectura/cleo_arquitectura.excalidraw` con la arquitectura de producto (2026-12-06; también en `.svg`, en el README).
