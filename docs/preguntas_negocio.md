# Cléo — Caso de referencia: preguntas de negocio

> **Registro histórico.** Son las respuestas sobre la empresa del caso de referencia (anonimizada), con las que se diseñó Cléo.
> Lo que vale para todas las empresas pasó a `reglas_negocio.md`; lo específico de esta empresa sería la configuración de un cliente de Cléo. **No se usa como fuente de reglas:** para eso están `reglas_negocio.md` y `dudas_pendientes.md`.
>
> Responde en la columna **Respuesta**. Si te sirve el supuesto propuesto, escribe "ok".
> Prioridad: 🔴 bloquea el desarrollo · 🟡 cambia el diseño · 🟢 se puede asumir.
> **Datos:** todo lo que pongas aquí debe ser ficticio o anonimizado, porque irá a GitHub y a LangSmith.

## A. Problema y valor (alimenta la sección "dolor de negocio", 10 pts)


| #   | P   | Pregunta                                                                                                                               | Para qué                                            | Supuesto si no sabes                                              | Respuesta                                                                                                                                                                                                                                                                                                                                           |
| --- | --- | -------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------- | ----------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| A1  | 🔴  | ¿La empresa del caso es ficticia ("finantIA") o se inspira en una real? ¿Qué cartera atiende (préstamos, tarjetas, cartera comprada)?  | Contexto de la presentación                         | Financiera ficticia que gestiona cartera vencida                  | Esta inspirado en un caso real; cartera castigada (deuda mayor a 120 días con un banco)                                                                                                                                                                                                                                                             |
| A2  | 🟡  | ¿Cuántas consultas llegan al mes por call center o WhatsApp? ¿Qué % son dudas generales y qué % operaciones (deuda, negociación, CNA)? | Cuantificar el dolor y justificar workflow + agente | 10 000/mes · 60 % FAQ · 40 % operaciones                          | 100 aproximadamente mensualmente;Los clientes son deudores, con la clasificación y score bajo, así que ellos buscan poder pagar para poder volver al sistema financiero                                                                                                                                                                             |
| A3  | 🟡  | ¿Cuánto cuesta y cuánto tarda hoy una atención humana? ¿Cuánto espera el cliente?                                                      | Mostrar el impacto                                  | S/ 4 por atención · 8 min · 15 min de espera                      | Impacta entre unas 17 horas de trabajo mensual en resolver un promedio de 100 consultas relacionadas directamente con la creacion de cuentas o incio de sesión.                                                                                                                                                                                     |
| A4  | 🟡  | ¿Qué falla hoy? (montos mal calculados, información inconsistente entre asesores, sin atención fuera de horario)                       | Dolor concreto                                      | Las tres                                                          | Primero que la gran mayoría de clientes se comunican por el canal telefonico o redes, o en el primer horario de 8 -9 am o en la tarde de 6 - 7pm, En la tarde justo es el horario ya por terminar de los asesores. Después varios asesores se toman su tiempo solo respondiendo consultas de como ingresar a la plataforma o como hacer para pagar. |
| A5  | 🔴  | ¿Con qué métricas medirías el éxito?                                                                                                   | Cierre de la presentación y feedback en LangSmith   | % resuelto sin humano, acuerdos registrados, 0 montos incorrectos | 1er .- Negociaciones realizadas, y monto pagados; <br>2do .- Consultas resueltas                                                                                                                                                                                                                                                                    |


## B. Usuarios, sesión y canal


| #   | P   | Pregunta                                                                                      | Para qué                                        | Supuesto si no sabes                                         | Respuesta                                                                                                                                                                                                                                                        |
| --- | --- | --------------------------------------------------------------------------------------------- | ----------------------------------------------- | ------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| B1  | 🔴  | ¿Quién es el usuario sin sesión? ¿Un deudor que aún no se registra, un prospecto, un tercero? | Alcance del nivel PÚBLICO                       | Deudor no registrado                                         | un usuario que aún no se registra, usuario que sabe que tiene una deuda con nosotros pero quiere consultar sobre su deuda.                                                                                                                                       |
| B2  | 🔴  | ¿Cómo inicia sesión? (DNI + clave, OTP por SMS…) ¿Dentro del chat o en la plataforma?         | Cómo simular el login en la demo                | Fuera del chat; en la demo se simula con DNI + PIN de un CSV | Para el inicio de sesión es con el DNI y contraseña, para el registro con una validación con correo (donde, tiene que colocar sus datos personales). Dentro del chat podemos guiar como crear una cuenta y informar sobre si el cliente aún no valido su cuenta. |
| B3  | 🟡  | ¿Por qué canal se usa? (web, app, WhatsApp)                                                   | Formato de las respuestas: largo, emojis, links | Chat web; demo por consola o notebook                        | Web                                                                                                                                                                                                                                                              |
| B4  | 🟢  | ¿Tú o usted? ¿Qué tono?                                                                       | System prompt                                   | Usted, cordial y breve                                       | Cordial y breve                                                                                                                                                                                                                                                  |


## C. Datos de la deuda


| #   | P   | Pregunta                                                                                                         | Para qué                                              | Supuesto si no sabes                                       | Respuesta                                                                                                                                                                                                                                                    |
| --- | --- | ---------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------- | ---------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| C1  | 🔴  | ¿Un cliente puede tener **varias deudas** (varios productos)?                                                    | Cambia el modelo de datos y las tools                 | Una deuda por cliente, como en `deudores.csv`              | Si                                                                                                                                                                                                                                                           |
| C2  | 🔴  | ¿Qué estados puede tener una deuda? (vigente, vencida, en negociación, con acuerdo, pagada, judicial, castigada) | Tool `consultar_estado_deuda` y qué se puede negociar | vencida · con\_acuerdo · pagada · judicial (no negociable) | Son los supuestos mencionados (vencida · con\_acuerdo · pagada · judicial (no negociable)), y como colocas judicial no permite negociar y debemos derivar a que se contacto con un asesor por un número.                                                     |
| C3  | 🟡  | ¿Qué datos se muestran al cliente? (capital, intereses, mora, gastos, fecha de vencimiento)                      | Respuesta de la tool                                  | Capital + intereses = deuda actual, y fecha                | Dependiendo de la pregunta, pero el cliente debde de ver cuanto le falta para completar su deuda, si tiene campañas activas (descuento para su pago) pueden ser de un pago o en cuotas, deuda a pagar (es contando con los intereses), cuantas deudas tiene. |
| C4  | 🟢  | ¿Solo soles?                                                                                                     | Formato de montos                                     | Solo S/                                                    | También hay deudas en dolares.                                                                                                                                                                                                                               |


## D. Reglas de negociación (van en código, no en el prompt)


| #   | P   | Pregunta                                                                          | Para qué                          | Supuesto si no sabes                                     | Respuesta                                                                                   |
| --- | --- | --------------------------------------------------------------------------------- | --------------------------------- | -------------------------------------------------------- | ------------------------------------------------------------------------------------------- |
| D1  | 🔴  | ¿Se mantienen los escalones pago total → 20 % → 50 % → 90 %, activos por cliente? | `siguiente_oferta`                | Sí, como en S13/S14                                      | No, eso eran de practica. Ahora viene un caso real.                                         |
| D2  | 🔴  | ¿Se permiten **cuotas o fraccionamiento**?                                        | Cambia la tool y la conversación  | No, solo pago único                                      | Se permite pagar en cuotas si su campaña se lo permite y la cantidad de cuotas es dinamico. |
| D3  | 🔴  | ¿Plazo máximo para la fecha de pago?                                              | Validación en `registrar_acuerdo` | Máximo 30 días calendario                                | Si, igual se te brindará mas información.                                                   |
| D4  | 🟡  | Si no le alcanza ni con el mayor descuento, ¿qué pasa? ¿Otra fecha, humano, nada? | Rama "insuficiente"               | Informar el mínimo y ofrecer otra fecha                  | Si no le alacanza, se le avisa que necesite si o si esa cantidad.                           |
| D5  | 🟡  | ¿Puede renegociar alguien que ya tiene un acuerdo? ¿Y si incumplió uno anterior?  | Regla en código                   | Con acuerdo vigente no; si incumplió, se escala a humano | No                                                                                          |
| D6  | 🟡  | ¿La oferta caduca? (vigencia del descuento)                                       | Mensaje y validación              | Válida hasta la fecha de pago acordada                   | Si, las campañas para su negociación puede cambiar.                                         |
| D7  | 🟡  | ¿Qué pasa si el cliente pide **más** descuento del que tiene activo?              | Escalamiento                      | No se ofrece; si insiste, humano                         | No se ofrece y se escala con un humano.                                                     |


## E. CNA (Constancia de No Adeudo)


| #   | P   | Pregunta                                                                       | Para qué                                             | Supuesto si no sabes               | Respuesta                                                                                                                 |
| --- | --- | ------------------------------------------------------------------------------ | ---------------------------------------------------- | ---------------------------------- | ------------------------------------------------------------------------------------------------------------------------- |
| E1  | 🔴  | ¿El chatbot solo **consulta** el estado del CNA o también lo **solicita**?     | Si solicita, es una acción sensible con confirmación | Solo consulta                      | consulta y apoya. No genera.                                                                                              |
| E2  | 🔴  | ¿Qué estados tiene? (no aplica, en trámite, emitida, disponible para descarga) | Tool `consultar_estado_cna`                          | no\_aplica · en\_tramite · emitida | depende si es la primera vez que se tramita tiene 3 estados y es por segunda vez tiene 5. La primera solicitud es gratis. |
| E3  | 🟡  | ¿Requisitos y plazo de emisión? (deuda al 100 %, N días hábiles)               | Respuestas correctas                                 | Deuda pagada; 7 días hábiles       | No info                                                                                                                   |
| E4  | 🟡  | ¿Cómo se entrega? (descarga, correo)                                           | Mensaje final                                        | Correo registrado                  | Donde haya preferido el usuario celular o correo.                                                                         |


## F. FAQ (nivel PÚBLICO)


| #   | P   | Pregunta                                                                                                                            | Para qué                                    | Supuesto si no sabes                                   | Respuesta                 |
| --- | --- | ----------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------- | ------------------------------------------------------ | ------------------------- |
| F1  | 🔴  | ¿Cuáles son las 10–15 preguntas más frecuentes y sus respuestas? (registro, login, recuperar clave, cómo consultar deuda, horarios) | Contenido de `faq.md`                       | Las redacto yo como ficticias y las validas            | no, yo te lo voy a pasar. |
| F2  | 🔴  | ¿Medios de pago? (bancos, códigos de pago, apps)                                                                                    | Dato que el LLM **nunca** debe inventar     | 2 bancos ficticios con código de pago = DNI            |                           |
| F3  | 🟡  | ¿Las "ofertas vigentes" públicas son una campaña general o solo personalizadas?                                                     | Qué puede decir el nivel PÚBLICO sin sesión | Campaña general ("hasta 90 % de descuento") sin montos |                           |


## G. Intervención humana


| #   | P   | Pregunta                                                                                                                      | Para qué                     | Supuesto si no sabes                                             | Respuesta |
| --- | --- | ----------------------------------------------------------------------------------------------------------------------------- | ---------------------------- | ---------------------------------------------------------------- | --------- |
| G1  | 🔴  | ¿Cuándo se deriva a humano? (pide humano, disputa la deuda, reclamo, insulto, fallecimiento del titular, N intentos fallidos) | Reglas de `escalar_a_humano` | Todas; N = 3                                                     |           |
| G2  | 🟡  | ¿Qué datos lleva el ticket y qué plazo de respuesta se promete?                                                               | Tool y mensaje al cliente    | Motivo, cliente\_id, resumen; "le contactaremos en 24 h hábiles" |           |
| G3  | 🟢  | ¿Horario de asesores? ¿Qué se dice fuera de horario?                                                                          | Mensaje                      | L–V 9:00–18:00; fuera de horario solo se registra el ticket      |           |


## H. Controles y cumplimiento


| #   | P   | Pregunta                                                                                                             | Para qué                                                                   | Supuesto si no sabes                                                 | Respuesta |
| --- | --- | -------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------- | -------------------------------------------------------------------- | --------- |
| H1  | 🔴  | ¿Qué acciones exigen confirmación explícita?                                                                         | Control de §7                                                              | Solo `registrar_acuerdo` (y solicitar CNA si E1 = sí)                |           |
| H2  | 🟡  | ¿Qué está prohibido decir? (amenazas, presión, hablar de la deuda con terceros, prometer cosas fuera de la política) | System prompt + guardrail; cobranza ética y protección de datos personales | Todo lo anterior                                                     |           |
| H3  | 🟢  | ¿Qué se responde ante temas fuera del dominio?                                                                       | Respuesta fija                                                             | "Solo puedo ayudarle con su deuda, el CNA y el uso de la plataforma" |           |


## I. Entrega


| #   | P   | Pregunta                                             | Para qué                     | Supuesto si no sabes                          | Respuesta |
| --- | --- | ---------------------------------------------------- | ---------------------------- | --------------------------------------------- | --------- |
| I1  | 🔴  | ¿Fecha real de entrega? ¿Individual o grupal?        | Plan de trabajo              | —                                             |           |
| I2  | 🟡  | ¿Interfaz de la demo? (consola, notebook, Streamlit) | Esfuerzo y calidad del video | Notebook + chat por consola                   |           |
| I3  | 🟢  | ¿Modelo?                                             | Costo                        | `gpt-4o-mini` (ya tienes la key, como en S14) |           |
| I4  | 🟢  | ¿Repo público o privado?                             | `.gitignore` y datos         | Público, solo con datos ficticios             |           |
