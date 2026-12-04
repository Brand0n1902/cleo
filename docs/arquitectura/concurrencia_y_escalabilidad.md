# Cléo — Concurrencia y escalabilidad

> Qué pasa cuando muchas cosas ocurren a la vez y cómo crece Cléo.
> Principio: **todo se resuelve con PostgreSQL** hasta que una métrica pida otra pieza.

## 1. Dónde está la carga real

El widget es un archivo estático servido desde un CDN: que lo carguen mil o un millón de páginas casi no cuesta. La carga real es **cada mensaje**:

```
mensaje → cleo-api → privacidad (CPU) → LLM (2–5 s, externo) → API de la empresa (HTTP) → Postgres
```

Esto vale para cualquier canal: widget, página alojada o WhatsApp.

## 2. Cuellos de botella

| Punto | Por qué limita | Cómo se maneja |
|---|---|---|
| **LLM** | Cada mensaje espera 2–5 s; el proveedor limita las llamadas por minuto de toda la cuenta | FastAPI async: mientras espera, el proceso atiende otros mensajes. El límite real es la cuota del proveedor y el costo. |
| **Presidio + spaCy** | Trabajo de CPU: **bloquea el event loop** y frena a todos los chats | Se ejecuta en un hilo aparte (`anyio.to_thread`). El modelo se carga una vez por proceso. |
| **API de la empresa** | Una empresa lenta no debe frenar a las demás | Timeout por tipo (5 s) y fallback. Con async, una espera no bloquea a otros. |
| **Una empresa que consume de más** | Podría agotar la cuota del LLM de todas | Límite de mensajes por IP y por empresa en el nivel PÚBLICO |

## 3. Choques de concurrencia y su solución

| # | Choque | Qué saldría mal | Solución |
|---|---|---|---|
| 1 | **Dos mensajes del mismo chat a la vez** (doble clic, dos pestañas) | Dos ejecuciones del agente sobre la misma conversación: respuestas duplicadas y memoria corrupta | **Un mensaje a la vez por conversación:** `pg_try_advisory_xact_lock(hash(thread_id))`. Si está ocupado: `409` y el widget espera. Funciona con varias copias de la API. |
| 2 | **Registrar el mismo acuerdo dos veces** (doble "sí" o reintento de red) | Dos acuerdos para una deuda | **Clave de idempotencia** por confirmación: Cléo guarda clave y resultado (`idempotency_keys`) y la reenvía a la empresa. La última barrera es de la empresa (por ejemplo, un índice único de "un acuerdo vigente por deuda"). |
| 3 | **Dos asesores toman el mismo caso** | Dos personas responden al mismo cliente | **Toma atómica:** `UPDATE handoffs SET advisor_id = :me, status = 'TAKEN' WHERE id = :id AND status = 'WAITING'`. Si afecta 0 filas, otro lo tomó. |
| 4 | **El caso pasa a un asesor mientras el bot responde** | El bot contesta cuando ya atiende una persona | El modo (`BOT` / `ADVISOR`) se lee **dentro del candado** del punto 1 |
| 5 | **Mensajes desordenados** (cliente, bot y asesor escribiendo cerca) | El widget o la plataforma muestran otro orden | `seq` por conversación, asignado por la base (`UPDATE threads SET last_seq = last_seq + 1 … RETURNING`). Se piden "los mensajes después de `seq` N", lo que también evita duplicados al reconectar. |
| 6 | **La campaña cambia entre la oferta y la confirmación** | Se registra un descuento vencido | La API de la empresa revalida al registrar; Cléo informa el rechazo |

## 4. Escalar: sin estado en memoria

Para crecer se levantan varias copias de `cleo-api` detrás de un balanceador. Eso exige que **ninguna copia guarde nada importante en memoria**. Correr Uvicorn con varios workers ya equivale a "varias copias", así que se diseña así desde el día 1.

| Estado | Dónde vive |
|---|---|
| Conversaciones, mensajes, derivaciones | Postgres |
| Memoria del agente | Checkpointer de LangGraph en Postgres |
| **Bóveda de privacidad** | Postgres, **cifrada y con vencimiento**. En memoria se perdería al reiniciar y otra copia no la vería. |
| Claves de idempotencia | Postgres |
| Configuración de empresas | Archivos YAML, iguales en todas las copias |
| Límites de mensajes | En memoria en el M2 si sobra tiempo (una sola copia; `../plan_m2.md` §4). Redis cuando haya varias. |

## 5. Qué se construye ahora y qué después

| Ahora (M2) | Después (cuando las métricas lo pidan) |
|---|---|
| FastAPI async, sin estado en memoria | Varias copias detrás de un balanceador |
| Todo el estado en Postgres, incluida la bóveda cifrada | Redis para límites compartidos y tiempo real |
| Candado por conversación, idempotencia, toma atómica, `seq` | WebSocket para el widget y la plataforma (con pub/sub entre copias: Redis o `LISTEN/NOTIFY`) |
| Presidio en un hilo aparte; timeouts a cada empresa | Colas con workers para tareas lentas |
| Consulta periódica de mensajes nuevos (widget y bandeja) | Cuotas mensuales por empresa |
| Prueba de carga corta con k6 o Locust, si sobra tiempo | |

**Para la sustentación:** la prueba de carga da un número concreto («Cléo atiende N conversaciones simultáneas en una sola copia») y muestra que el límite es la cuota del LLM, no el código.
