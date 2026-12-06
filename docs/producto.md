# Cléo — Producto

> Qué es Cléo, para quién es, qué hace y hacia dónde va.
> Reglas de negocio: `reglas_negocio.md`. Arquitectura: `arquitectura/propuesta_arquitectura.md`. Dudas abiertas: `dudas_pendientes.md`.

## 1. El problema (caso de referencia)

El producto nace de un caso real, anonimizado: una financiera que compra **cartera castigada** (deudas de más de 120 días con un banco) y gestiona su cobranza.

| Dato | Valor |
|---|---|
| Consultas al mes | ≈ 100, sobre todo por teléfono y redes sociales |
| Horas pico | 8–9 h y 18–19 h (la segunda, justo cuando los asesores terminan su turno) |
| Tiempo de los asesores | ≈ 17 h al mes respondiendo cómo crear la cuenta, iniciar sesión o pagar |
| Quién escribe | Deudores con score bajo que quieren pagar para volver al sistema financiero |

**Dolor:** los asesores gastan su tiempo en preguntas repetitivas, el cliente espera en las horas pico y fuera de horario no hay nadie que lo atienda.

El detalle del caso está en `preguntas_negocio.md`.

## 2. Qué es Cléo

**Cléo** (del francés *clé*, llave) es un **asistente de atención al cliente para empresas de cobranza**. Cada empresa lo instala en su web y lo conecta a sus propias APIs.

- **Para el deudor:** un chat en la web de su empresa que responde dudas, muestra sus deudas y campañas, y le permite **registrar un acuerdo de pago** a cualquier hora.
- **Para la empresa:** menos consultas repetitivas, negociaciones más rápidas y una plataforma donde sus asesores atienden los casos que Cléo no resuelve.

**Por qué vertical (solo cobranza):** un asistente genérico necesitaría tools configurables y un motor de integraciones sin límite. En cobranza, Cléo conoce el negocio: deudas, campañas, acuerdos, constancias de no adeudo, cobranza ética y protección de datos. Eso lo diferencia de un chatbot genérico.

**Cada empresa es un cliente de Cléo** (*tenant*). Ninguna empresa, ni siquiera la del caso de referencia, está escrita en el código: todo lo propio de una empresa es configuración.

## 3. Actores

| Actor | Quién es | Dónde usa Cléo |
|---|---|---|
| **Deudor sin sesión** (nivel PÚBLICO) | Visita la web de la empresa sin iniciar sesión | Widget |
| **Deudor con sesión** (nivel CLIENTE) | Inició sesión en la web de la empresa | Widget |
| **Asesor** | Personal de la empresa | Plataforma de Cléo |
| **Supervisor** | Jefe de los asesores: ve los casos de todo su equipo | Plataforma de Cléo |
| **Administrador de la empresa** | Configura la integración, la FAQ y los usuarios | Plataforma de Cléo |
| **Equipo de Cléo** (owner) | Da de alta empresas y gestiona sus accesos | Plataforma de Cléo |

## 4. Funcionalidades

### 4.1 Widget: lo que ve el deudor

| Nivel | Puede |
|---|---|
| **PÚBLICO** | Preguntar dudas generales (registro, acceso, cómo pagar, horarios) desde la FAQ de la empresa. Pedir hablar con una persona. |
| **CLIENTE** | Todo lo público, más: ver sus deudas, sus campañas de descuento vigentes, el estado de su constancia de no adeudo y **registrar un acuerdo de pago** (con confirmación explícita). |

- El nivel se decide en **cada mensaje**: si el deudor inicia sesión a mitad del chat, su siguiente mensaje ya entra al nivel CLIENTE.
- Si el caso lo requiere (pide una persona, disputa la deuda, salud o fallecimiento, pide más descuento…), Cléo lo deriva. Si hay un asesor libre en horario, **continúa el mismo chat**; si no, se registra un pedido de contacto.
- Si Cléo no está disponible, el widget muestra los canales de contacto de la empresa.

Funcionamiento y limitaciones del widget: `arquitectura/widget.md`.

### 4.2 Plataforma de Cléo: lo que ve la empresa

PWA **pensada primero para el celular, completa en el escritorio**, minimalista, con modo claro y oscuro (`diseno.md`).

**Criterio:** el **celular** sirve para **seguir los casos y responder**; el **escritorio** es el **puesto de trabajo completo**.

Secciones del M2 (cada usuario ve solo las de su rol):

| Sección | Roles | Qué hace |
|---|---|---|
| **Inicio** | Todos | Saludo y accesos a las secciones del rol |
| **Dashboard** | Owner, administrador, supervisor | Conversaciones por mes, derivadas a un asesor y resueltas por Cléo; comparación con el mes anterior |
| **Bandeja** | Administrador, supervisor, asesor | Casos por estado (en espera · por contactar · míos · cerrados hoy) con motivo y tiempo de espera; tomar un caso (atómico); conversación completa y responder; devolver a Cléo o cerrar con un resultado; ficha del cliente desde la API de la empresa; estado disponible / no disponible |
| **Mi empresa** | Owner, administrador | Perfil, nombre del asistente, color del chat con vista previa, horario, contactos, FAQ y medios de pago |
| **Integraciones** | Owner, administrador | APIs que usan las tools, públicas o privadas, subidas por JSON |
| **Usuarios** | Owner, administrador | Altas, roles, cambio de contraseña y desactivación; el owner gestiona también al equipo de Cléo |
| **Empresas** | Owner | Altas, edición y desactivación de empresas |

En el celular se ve una sección a la vez, con navegación inferior. En la bandeja, se pasa de la lista a la conversación y de ahí a la ficha. En el escritorio, la bandeja muestra tres columnas a la vez. Modo claro u oscuro según el sistema.

**Resultados al cerrar un caso:** Resuelto · Acuerdo registrado · Sin respuesta del cliente · Derivado a otro canal.

**Disposición de pantallas:**

| | Celular | Escritorio |
|---|---|---|
| Navegación | Una vista a la vez: bandeja → conversación → ficha, con "volver" | Tres columnas: bandeja (320 px) · conversación · ficha (360 px) |
| Conversación y ficha | La ficha es una pestaña dentro de la conversación | Siempre visibles a la vez |

- El asesor ve los datos reales del cliente. El LLM nunca los ve.
- **Instalable como app** (PWA): hoy tiene manifiesto e íconos; el service worker para instalarla y usarla sin conexión llega en el proyecto final.

**Para el proyecto final:** aviso sonoro de caso nuevo, filtros y búsqueda en la bandeja, respuestas predefinidas, atajos de teclado, línea de tiempo del caso, notas internas, historial y búsqueda de casos cerrados, selector manual de modo claro u oscuro, resumen del día (derivaciones, tiempo de espera promedio, casos cerrados, acuerdos de Cléo), monitor de las conversaciones que Cléo atiende sin derivar, registrar acuerdos desde la plataforma, reasignación de casos entre asesores, notificaciones push y tiempo real.

### 4.3 Integración: cómo se conecta una empresa

La empresa registra sus APIs **por tipo** (deudas, campañas, acuerdos, constancia de no adeudo), cómo se autentican y qué campo de su respuesta corresponde a cada campo de Cléo. Cléo traduce todo a su propio modelo sin cambiar el código. Si una empresa no tiene un tipo (por ejemplo, no emite constancias), esa función no se ofrece.

En el M2 la empresa sube sus APIs a la plataforma con un JSON y marca cuáles son públicas o privadas. Detalle: `arquitectura/integraciones.md`.

## 5. Empresa de demostración: "Cobranzas Demo"

Un cliente ficticio de Cléo que vive en este repo, para desarrollar, probar y presentar sin depender de ninguna empresa real.

| Pieza | Qué es |
|---|---|
| Configuración | En la base de datos, editable desde la plataforma. `tenants/cobranzas-demo.yaml` y su `.faq.md` son solo los datos iniciales que carga la semilla. |
| API simulada | Un FastAPI de un archivo con clientes ficticios. **Su API tiene otra forma** (campos en español, otros nombres) para demostrar que el mapeo funciona. |
| Web de demostración | Una página simple con un login falso que emite el token del cliente e inserta el widget (`sandbox/demo-web`) |

Clientes de prueba: con campaña vigente, con acuerdo vigente, con deuda judicial, con deuda pagada y constancia, y con varias deudas en soles y dólares.

Con `docker compose up` se levanta todo: Cléo, su plataforma y la empresa de demostración.

## 6. Hoja de ruta

> **Reorganizada el 2026-12-04** para la entrega del integrador M2 (**lunes 2026-12-07**). La rúbrica evalúa el agente (`create_agent`, tools, memoria) y la justificación de la arquitectura. Además, el producto tiene que ser intuitivo para la empresa: por eso la plataforma, el widget y la multiempresa entran también en el M2.

| Etapa | Qué se construye |
|---|---|
| **M2 (lunes 2026-12-07)** | **Núcleo de IA** (`arquitectura/cleo_arquitectura.excalidraw`): guardrail de entrada + capa de privacidad (Presidio + spaCy, bóveda) → dispatcher (¿asesor activo? ¿qué nivel?) → workflow del nivel PÚBLICO o agente ReAct del nivel CLIENTE con tools que consultan la **API de la empresa** por HTTP → memoria con checkpointer en Postgres + resumen → guardrail de salida en código con un reintento → fallback. LangSmith transversal. **Plataforma de la empresa:** acceso por roles (owner, administrador, supervisor, asesor), configuración de la empresa (presentación, color del chat, horario, contactos, FAQ, medios de pago), integraciones (APIs públicas o privadas subidas por JSON), bandeja del asesor, dashboard, usuarios y empresas. **Widget** con el nombre y el color de la empresa, y una web de demostración con token de identidad. Todo multiempresa en Postgres, con auditoría y borrado lógico. |
| **Proyecto final** | Mapeo declarativo de los campos de cada API, tiempo real (WebSocket), notificaciones push, resumen del día y monitor de Cléo, notas internas y respuestas predefinidas, registrar acuerdos desde la plataforma, evaluaciones en LangSmith, despliegue en la nube. |
| **Producto** | WhatsApp Business, alta autónoma de empresas, facturación. |

**Orden de trabajo del M2:** `plan_m2.md`. Dos carriles en paralelo: la IA con el usuario y la plataforma con varios agentes.

Ya construido: fundaciones del repo, modelo de cobranza y conectores, API de "Cobranzas Demo", guardrails, privacidad y bóveda como funciones probadas, y el modelo de datos de la plataforma. Detalle en `plan_m2.md` §2 y §7.

## 7. Métricas

| Métrica | Para quién |
|---|---|
| Acuerdos registrados y monto comprometido | La empresa (negocio) |
| Consultas resueltas sin un humano (contención) | La empresa (operación) |
| Casos derivados y tiempo hasta que los toma un asesor | La empresa (operación) |
| Bloqueos de los guardrails por tipo | Cléo (calidad y cumplimiento) |
| Costo por conversación | Cléo (operación) |

## 8. Visión de negocio (fuera del M2)

| Fuente de ingreso | Qué es |
|---|---|
| Uso del asistente | Por conversación resuelta o por acuerdo registrado |
| Plataforma | Por usuario asesor |
| Implementación | Conectar el core de cada empresa a Cléo (el trabajo más valioso) |
| Configuración | FAQ, tono, horarios y reglas de derivación |
| Asesores gestionados | Proveer también a las personas que atienden los casos derivados |
| Reportes | Cumplimiento (desde las trazas) y recuperación |

> **Propiedad intelectual:** el caso de referencia viene de una empresa real. Si Cléo se comercializa, no debe contener nada derivado de su información interna. El contrato de conectores es de Cléo, diseñado de forma independiente.

## 9. Fuera de alcance

- Pagar desde Cléo: Cléo informa cómo y dónde pagar; el pago ocurre en los canales de la empresa.
- Generar constancias o documentos: Cléo consulta y orienta.
- Decidir campañas o elegibilidad: lo decide la empresa; Cléo solo lee.
- Canales distintos a la web (WhatsApp, voz) antes de la etapa de producto.
- RAG, caché y LLM-juez (proyecto final, si las métricas lo piden).
