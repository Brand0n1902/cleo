# finantIA — Arquitectura mejorada (Proyecto integrador M2)

> Fuente única del diagrama: `finantIA_arquitectura.excalidraw` (editable) y `finantIA_arquitectura_preview.png` (vista previa) se derivan de este documento.
> Privacidad y guardrail de salida en detalle: `privacidad_y_guardrails.md`.
> **Alcance:** integrador M2. El RAG queda fuera y pasa al proyecto final.

## 1. Tipo de arquitectura

**Híbrida** (§5 del PDF): un **dispatcher determinista** no separa usuarios: **habilita niveles de permiso anidados**.

```
Nivel PÚBLICO = { FAQ, escalar a humano }
Nivel CLIENTE = PÚBLICO ∪ { estado de deuda, estado CNA, oferta, registrar acuerdo }
```

- Sin sesión → solo PÚBLICO, resuelto por un **workflow** (preguntas predecibles).
- Con sesión → PÚBLICO + CLIENTE, resuelto por un **agente ReAct con `create_agent`**. El agente **hereda** las capacidades públicas: sus tools incluyen `responder_faq` y `escalar_a_humano`.
- Ambos niveles leen la misma `faq.md` a través de una sola función, `buscar_en_faq()`. El workflow la llama directamente y el agente vía la tool `responder_faq`. No hay información duplicada.
- El dispatcher se evalúa **en cada mensaje**. Si el usuario inicia sesión a mitad del chat, su siguiente mensaje ya entra al agente con los últimos mensajes como historial.

## 2. Flujo

```
Usuario (chat)
  │
  ▼
① Guardrail de entrada · código
   - mensaje vacío o > 1000 caracteres → pedir reformular
   - patrones de prompt injection → respuesta fija
   - capa de privacidad: detector local (Presidio + spaCy) enmascara DNI, celular,
     nombre, correo y tarjeta ANTES de invoke; valores reales en bóveda por thread_id
   - salud o fallecimiento → intervención humana
  │
  ▼
② Dispatcher · código (no LLM): ¿qué nivel habilito?
   cliente_id sale del login, nunca del texto del chat
   se evalúa en cada mensaje
  │
  ├── sin sesión ─► ③A Workflow · Nivel PÚBLICO
  │          Clasificar intención (LLM barato, salida estructurada Pydantic)
  │            ├─ info_general → Responder desde FAQ (faq.md versionado)
  │            │    (registro, logueo, cómo operar, ofertas vigentes, cómo consultar deuda)
  │            ├─ consulta_personal (mi deuda, mi CNA, negociar) → "Inicia sesión" (respuesta fija)
  │            ├─ fuera_de_dominio → respuesta fija
  │            └─ sin_coincidencia / pide humano → ⑥ Intervención humana
  │
  └── con sesión ─► ③B Agente · Nivel CLIENTE (hereda PÚBLICO) · create_agent (ReAct)
             contexto: cliente_id inyectado (ToolRuntime)
             tools nivel PÚBLICO (heredadas):
               responder_faq(pregunta)                 ← misma faq.md que el workflow
               escalar_a_humano(motivo)
             tools nivel CLIENTE (reglas de negocio en código, Decimal, @traceable):
               consultar_estado_deuda()
               consultar_estado_cna()
               siguiente_oferta(monto_disponible?, opciones_rechazadas[])
               registrar_acuerdo(opcion, fecha_pago)   ← ④ requiere confirmación
             ⑤ memoria: checkpointer Postgres por thread_id + resumen (middleware)
                (fallback: InMemorySaver si no hay Postgres)
             límites: recursion_limit, temperature=0
  │
  ▼
Guardrail de salida · código (sin LLM)
   agente: montos respaldados por tools · solo descuentos activos · sin datos de otros
           · sin amenazas · sin fuga del prompt · medios de pago permitidos · rehidratación
   workflow FAQ: fuga del prompt + medios de pago
   falla → 1 reintento con el motivo → si persiste, respuesta segura + fallback/humano
  │
  ▼
Respuesta al usuario

⑦ Fallback (solo ruta de error): tool con error / GraphRecursionError / API caída
   → mensaje fijo + ticket → Respuesta al usuario

Transversal: ⑧ LangSmith (trazas, tags por ruta, metadata, anonimizador PII)
Datos simulados: deudores.csv (core), acuerdos.csv, tickets.csv · faq.md compartido (fuente única de la FAQ)
```

## 2b. Atención humana (handoff)

Cuando el workflow no encuentra respuesta o el agente llama a `escalar_a_humano`:

1. **Handoff (código):** crea un registro en la cola (`handoffs` en Postgres: `thread_id`, `cliente_id`, motivo, **resumen de la memoria**, estado, canal) y marca el hilo en **modo asesor**.
2. **¿Asesor libre en ≤ 5 min y en horario?**
   - **Sí → Opción 1 (principal): el asesor responde en el mismo chat.** Aviso inmediato: «Un asesor continuará este chat en unos minutos». Desde la **consola del asesor** ve el resumen y el historial (no vuelve a preguntar nada), toma el ticket y escribe en el **mismo `thread_id`**.
   - **No → Opción 2 (respaldo): contacto por otro medio** (llamada, WhatsApp o correo). Aviso: «Le contactaremos por {canal} en {horario}». Se registra un ticket de callback.
3. **Mientras el hilo está en modo asesor**, el dispatcher envía los mensajes del usuario a la consola, no al bot.
4. **Cierre:** el asesor devuelve el chat al bot (modo bot) o finaliza la atención. Como sus mensajes quedan en el mismo hilo, el bot retoma sabiendo lo que se acordó.

**Alcance M2:** la consola del asesor es un script o notebook que lee la cola en Postgres y escribe en el hilo. En la demo se ven dos terminales lado a lado, cliente y asesor. Un panel web en tiempo real (websockets) y notificaciones quedan para el proyecto final.

## 3. Qué cambió respecto al diagrama original y por qué

| # | Original | Mejorado | Por qué |
|---|---|---|---|
| 1 | `finantIA` sin regla definida | **Dispatcher en código que habilita niveles** (PÚBLICO / PÚBLICO + CLIENTE) | Determinista, gratis y no se equivoca. El LLM no decide quién eres. |
| 1b | Con registro y sin registro como mundos separados | **El nivel CLIENTE hereda el PÚBLICO.** El agente tiene `responder_faq` y `escalar_a_humano`. | Un cliente con sesión puede hacer todo lo que hace un anónimo, y más. Una sola FAQ compartida. |
| 2 | "Sin registro" con tools y RAG | **Workflow**: clasificar → FAQ o "inicia sesión" | Preguntas predecibles. No necesitan un agente (mínima complejidad). |
| 3 | "Consultar deuda" sin registro | Se vuelve un **instructivo en la FAQ**. La consulta real solo con login. | Evita fuga de datos personales sin autenticación. |
| 4 | RAG de documentación | **FAQ en `faq.md`** | El documento es corto y el RAG pasa al proyecto final. |
| 5 | "BD – Cachear información" | **Postgres como memoria conversacional** (checkpointer + resumen) | La memoria es obligatoria (10 pts). Caché de datos financieros = riesgo de mostrar estados viejos. |
| 6 | "Sin conocimiento o mala calidad" (sin criterio) | **Reglas deterministas** → `escalar_a_humano` | Medible y auditable, sin LLM-juez extra. |
| 7 | Dos cajas de intervención humana, sin continuidad | **Un handoff compartido**: cola + consola del asesor en el mismo chat, o contacto por otro medio como respaldo | El cliente recibe aviso inmediato y el asesor continúa con el contexto, sin repetir preguntas. |
| 8 | Sin confirmación | **Confirmación antes de `registrar_acuerdo`** | Control mínimo de §7. Validado en código, no en el prompt. |
| 9 | `cliente_id` implícito | **Inyectado desde la sesión** (`ToolRuntime`) | El usuario no puede pedir datos de otro cliente. |
| 10 | Sin guardrail ni fallback | **Guardrail de entrada y de salida + fallback** | Controles de §7. Ningún monto llega al cliente sin respaldo de una tool. |
| 11 | Sin tratamiento de datos personales | **Capa de privacidad**: detector local + enmascarado + bóveda + rehidratación | La nube nunca ve datos que identifiquen a alguien (Ley 29733). Detalle en `privacidad_y_guardrails.md`. |

## 4. Componentes que se deciden NO usar (y cuándo entrarían)

| Componente | Por qué no ahora | Cuándo entra |
|---|---|---|
| RAG | La FAQ es corta y se cubre con un `.md` | Proyecto final, cuando la documentación crezca |
| Caché | No hay métrica de costo ni latencia que lo pida | Si LangSmith muestra consultas repetidas costosas |
| LLM-juez de calidad | Las reglas deterministas cubren los casos | Proyecto final, con evals en LangSmith |
| Segundo agente para "sin registro" | Su flujo es predecible | Si aparecen tareas multipaso sin login |
| Clasificar intención antes del permiso (FAQ de clientes por el workflow) | Obliga a recordar si hay una negociación en curso y a separar mensajes mixtos | Si LangSmith muestra que las FAQ de clientes encarecen el agente |
| LLM local para datos sensibles (routing) | El historial compartido igual filtra datos; un 7B en CPU degrada el agente | Si la empresa exige que nada salga de su red (servidor con GPU) |
| LLM-juez de salida | Costo y latencia en cada mensaje; los controles en código cubren lo medible | Proyecto final, con evals |
| API, frontend o cloud | Opcional en M2 | Proyecto final |
