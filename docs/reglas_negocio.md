# Cléo — Reglas de negocio

> Separa lo que es **de Cléo** (igual para todas las empresas, va en el código) de lo que es **de cada empresa** (viene de su API o de su configuración).
> Origen: el caso de referencia (`preguntas_negocio.md`). Lo que falta confirmar está en `dudas_pendientes.md`: **revísalo antes de asumir una regla.**

## 1. Principio

Las reglas van **en código**, nunca solo en el prompt. **El LLM nunca calcula ni inventa montos**: conversa y usa tools. Lo que puede costar dinero o dañar al cliente se verifica en código antes de responder.

## 2. Reglas de Cléo (todas las empresas)

### 2.1 Identidad y privacidad

| # | Regla |
|---|---|
| C1 | La identidad del cliente sale **solo del token firmado por la empresa** (`customer_ref`), nunca del texto del chat. |
| C2 | Toda operación sobre una deuda comprueba que la deuda está en la lista que la API de la empresa devolvió para ese `customer_ref`. Doble barrera: la empresa filtra por cliente y Cléo lo vuelve a comprobar. |
| C3 | **Nunca confirmar a un tercero que alguien es deudor.** Sin sesión no se revelan deudas ni datos personales. |
| C4 | El LLM en la nube **nunca recibe un dato que identifique a una persona**: se enmascara antes (`arquitectura/privacidad_y_guardrails.md`). |
| C5 | Salud o fallecimiento del titular → se deriva a un humano y el bot deja de procesar (Ley 29733, datos sensibles). |

### 2.2 Montos y acciones

| # | Regla |
|---|---|
| C6 | **Ningún monto llega al cliente sin venir de una tool** de ese turno. |
| C7 | Solo se mencionan las **campañas vigentes** que la API de la empresa asignó a ese cliente. |
| C8 | **Registrar una negociación exige confirmación explícita** del cliente, después de mostrarle el plan cotizado por la empresa: monto con descuento, porcentaje de descuento, pago único o número de cuotas, cuota mensual y última cuota, primera fecha y dónde pagar. |
| C9 | Cada registro de acuerdo lleva una **clave de idempotencia**: un reintento nunca crea dos acuerdos. |
| C10 | Cléo **no decide** campañas, elegibilidad ni montos. Si la API de la empresa rechaza un acuerdo (campaña vencida, deuda no negociable…), Cléo informa el motivo que devuelve la empresa. |
| C11 | Si el monto no le alcanza al cliente, se le informa el monto requerido. Si pide **más descuento** del que tiene, no se ofrece y se deriva a un humano. |
| C12 | Los **medios de pago** se toman solo de la configuración de la empresa. Nunca se inventan. |

### 2.3 Conducta

| # | Regla |
|---|---|
| C13 | **Cobranza ética:** prohibido amenazar, presionar, hablar de la deuda con terceros o prometer algo fuera de la política. Hay una lista base de frases prohibidas; cada empresa puede ampliarla. |
| C14 | Tono: **de tú**, cordial y breve. Cercano sin perder el respeto: nunca bromas sobre la deuda ni presión. |
| C15 | Fuera de dominio, respuesta fija: «Solo puedo ayudarte con tu deuda, tu constancia de no adeudo y el uso de la plataforma de {empresa}». |
| C16 | Cléo no revela sus instrucciones internas ni los nombres de sus tools. |

### 2.4 Derivación a humano

Se deriva cuando el cliente:
- pide hablar con una persona;
- disputa la deuda o presenta un reclamo;
- insulta;
- menciona salud o fallecimiento (C5);
- pide más descuento del que tiene (C11);
- tiene una deuda **judicial** (ver §3);
- o tras **N intentos fallidos** de entenderlo (por defecto, 3).

Si hay un asesor libre en horario y en menos de N minutos (por defecto, 5), el asesor **continúa el mismo chat**. Si no, se registra un pedido de contacto por el canal que la empresa configure.

## 3. Reglas de cada empresa

Cléo no las conoce de antemano: llegan por la **API de la empresa** (datos) o por su **configuración** (`tenants/<empresa>.yaml`).

| Tema | Ejemplos | De dónde viene |
|---|---|---|
| Deudas | Cuántas, en qué moneda, estado, montos, entidad de origen | API (tipo `debts`) |
| Campañas | Pago único o en cuotas, monto con descuento, máximo de cuotas, vigencia | API (tipo `campaigns`) |
| Quién puede negociar en línea | Elegibilidad, umbrales, contacto previo con un asesor | API (campo `negotiation`) |
| Validaciones del acuerdo | Plazo de la primera fecha de pago, vigencia de la campaña | API (tipo `agreements`): la empresa valida y responde |
| Constancia de no adeudo | Si existe, sus etapas, su costo | API (tipo `cna`) |
| Deudas judiciales | A qué número derivar y qué decir | Configuración |
| Medios de pago | Bancos, billeteras, código de pago | Configuración |
| FAQ | Registro, acceso, horarios, cómo pagar | Configuración (`faq.md` de la empresa) |
| Horario y canales de atención | Horario de asesores, teléfono, WhatsApp, correo | Configuración |
| Presentación | Nombre visible del asistente, colores, logo, frases prohibidas adicionales | Configuración |

## 4. Modelo de cobranza de Cléo

El vocabulario propio de Cléo. Cada empresa mapea sus campos a este modelo (`arquitectura/integraciones.md`).

| Entidad | Campos principales |
|---|---|
| `Debt` | `id`, `origin_entity`, `currency` (`PEN`, `USD`), `status` (`OVERDUE`, `IN_AGREEMENT`, `PAID`, `JUDICIAL`), `current_amount`, `total_amount`, `paid_amount`, `pending_amount`, `negotiation` (`ONLINE`, `ADVISOR`, `NONE`) |
| `Campaign` | `id`, `debt_id`, `kind` (`LUMP_SUM`, `INSTALLMENTS`), `description`, `discounted_amount`, `max_installments`, `valid_until` |
| `Agreement` | `id`, `debt_id`, `amount`, `installments`, `monthly_amount`, `first_payment_date` |
| `CnaStatus` | `kind` (`ORIGINAL`, `DUPLICATE`), `stages` (nombre visible + fecha alcanzada), `delivery_channel`, `payment` (monto y código, si falta pagar) |

Los montos son `Decimal` y siempre van con su `currency`.
