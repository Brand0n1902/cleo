# Cléo — Widget

> El canal del deudor: un chat que la empresa inserta en su web.
> Vista general: `propuesta_arquitectura.md`. Identidad: `integraciones.md` §3.

## 1. Instalación

La empresa pega un solo script en su web:

```html
<script src="https://cleo.example/widget/loader.js" data-tenant="cobranzas-demo" async></script>
```

- `data-tenant`: el `slug` de la empresa en Cléo.
- `data-api-base` (opcional): la URL de `cleo-api`. Por defecto, el mismo origen del script.

Aparece una burbuja abajo a la derecha. Al hacer clic se abre el panel de chat. En local, la web de demostración (`sandbox/demo-web/`, http://localhost:8090) lo instala con `http://localhost:8080/widget/loader.js`.

Si la web de la empresa tiene sesión de usuario, define una función que devuelva el token de identidad (`integraciones.md` §3) o `null` si no hay sesión. Puede definirla antes o después del script:

```js
window.cleoGetToken = () =>
  fetch('/cleo/token', { method: 'POST' })   // su backend firma el token con su cookie de sesión
    .then((r) => (r.ok ? r.json() : null))
    .then((body) => body?.token ?? null);

Cleo.reset();   // el usuario cerró sesión: el widget olvida la conversación y el token
```

## 2. Cómo funciona

| # | Pieza | Detalle |
|---|---|---|
| 1 | **Carga** | `loader.js` espera al evento `load` de la página, declara la fuente Inter, inserta `<cleo-chat>` y carga el widget (Angular Elements, `main.js` como módulo). La web de la empresa no se vuelve más lenta. *Proyecto final:* carga en dos tiempos (el loader dibuja la burbuja y el panel se descarga al hacer clic). |
| 2 | **Shadow DOM** | Los estilos de la empresa no rompen el widget y los del widget no se filtran a la página. Usa el sistema de diseño de Cléo (`../diseno.md`); la empresa solo cambia el color del chat, el nombre visible y el del asistente (`GET /api/chat/{slug}/appearance`). Si el blanco sobre su color no llega a 4.5:1, usa el azul de Cléo. Sigue el modo claro u oscuro del sistema del visitante. |
| 3 | **Nivel PÚBLICO** | Sin token: FAQ y derivar a humano |
| 4 | **Nivel CLIENTE** | El widget llama a `window.cleoGetToken()`, que pide el token al backend de la empresa. Lo envía al crear la conversación y con cada mensaje, y pide otro cuando falta menos de un minuto para que venza. Nunca ve la contraseña ni la cookie de la empresa. |
| 5 | **Login a mitad del chat** | Sin token vigente, el widget vuelve a llamar a `cleoGetToken()` antes de cada mensaje: el siguiente mensaje después del login ya entra al agente |
| 6 | **Logout** | `Cleo.reset()`: borra la conversación local y el token. Clave en computadoras compartidas. |
| 7 | **Continuidad** | El `thread_id` se guarda en el navegador por empresa: al recargar, sigue la misma conversación. La conversación se crea con el primer mensaje. Si terminó (`CLOSED`), el siguiente mensaje abre otra. |
| 8 | **Respuestas** | El mensaje del cliente aparece en cuanto lo envía, con «{asistente} está escribiendo…» debajo; si el envío falla, desaparece y el texto vuelve al campo. `POST` del mensaje; la respuesta trae el mensaje guardado del cliente, que reemplaza al provisional, y el de Cléo, ya validado por el guardrail de salida. Cada párrafo de Cléo (separado por una línea en blanco) se ve en su propia burbuja, aunque se guarda como un solo mensaje. *Proyecto final:* SSE con eventos de progreso («Consultando tus deudas…»). |
| 9 | **Un mensaje a la vez** | Mientras Cléo responde, el envío se bloquea (la API también lo exige: `concurrencia_y_escalabilidad.md`) |
| 10 | **Mensajes nuevos** | Con el panel abierto, el widget consulta cada 3 s los mensajes con `seq` mayor al último que tiene (así llegan las respuestas del asesor). Con el panel cerrado no consulta. |
| 11 | **Cléo no disponible** | Mensaje amable que invita a reintentar o a usar los otros canales de atención de la empresa, y conserva el texto que no se pudo enviar. *Pendiente:* listar los canales de la empresa (la apariencia aún no los trae). |
| 12 | **Versionado** | Hoy en `/widget/`. *Proyecto final:* URL con versión mayor (`/widget/v1/`); los cambios incompatibles van en `/v2/`. |
| 13 | **Servido** | El contenedor `web` sirve `/widget/` con CORS abierto (los módulos y las fuentes de otro origen lo exigen) y `Cache-Control: no-cache`, porque los nombres de archivo no llevan hash. |

## 3. Limitaciones

| Limitación | Detalle | Cómo se maneja |
|---|---|---|
| **Solo web** | No funciona en apps nativas ni en WhatsApp | WhatsApp será otro canal sobre el mismo `cleo-api` (etapa de producto) |
| **CSP de la empresa** | Bancos y financieras suelen bloquear scripts y conexiones externas | La guía de integración indica qué agregar en `script-src` y `connect-src` |
| **Aislamiento parcial** | El Shadow DOM aísla estilos, pero corre en el mismo JavaScript que la página: una XSS en la web de la empresa podría leer el chat | Aceptable: esa página ya muestra las deudas del cliente. El iframe aislaría más, pero choca con el bloqueo de cookies de terceros y complica tamaño y comunicación. |
| **Herencia de estilos** | Fuente, color y tamaño base de la página atraviesan el Shadow DOM | Reinicio de estilos en `:host` y tamaños en px |
| **Superposición** | Ventanas modales de la empresa encima o debajo del chat | `z-index` alto y configurable |
| **Abuso del nivel PÚBLICO** | El `tenant` del HTML es público | Solo los orígenes registrados por la empresa (CORS), límite por IP y por empresa, largo máximo del mensaje. El nivel CLIENTE exige el token firmado. |
| **Móvil** | Pantalla pequeña y teclado virtual (sobre todo iOS) | Panel a pantalla completa en el celular |
| **Actualización para todos** | Una corrección llega a todas las empresas, pero un error también | Versión mayor en la URL y pruebas E2E antes de publicar |
| **Varias pestañas** | El mismo chat abierto dos veces | Comparten `thread_id`; el candado de la API evita respuestas cruzadas |
| **Accesibilidad** | Foco, teclado y lectores de pantalla | Foco atrapado en el panel, `Esc` para cerrar, `aria-live` en los mensajes nuevos, botones de 44 px |

## 4. Tecnología

**Angular Elements** con el `loader.js` liviano: una sola tecnología para el widget y la plataforma, y el equipo ya conoce Angular. **Lit** pesa mucho menos y es lo habitual en widgets; se evalúa si el tamaño del panel llega a ser un problema.

## 5. Alternativa descartada por ahora: página de chat alojada

Una página de Cléo (`chat.cleo.example/<empresa>`) a la que la empresa enlaza. No tiene problemas de CSP ni de estilos, pero saca al cliente de la web de la empresa. Puede sumarse después sobre el mismo `cleo-api`, sin cambios en el backend.
