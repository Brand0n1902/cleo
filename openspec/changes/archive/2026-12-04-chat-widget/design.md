# Design

## Context

- `apps/web/projects/widget/` es un esqueleto vacío; `angular.json` ya tiene el proyecto `widget` y `pnpm build` ya lo compila. Tailwind v4 se procesa con `.postcssrc.json` y los tokens están en `apps/web/styles/tokens.css`.
- La API pública del chat está fijada en `platform-foundation/design.md` y la implementa `advisor-inbox` en paralelo. Este cambio la consume sin modificarla:
  `GET /api/chat/{slug}/appearance`, `POST /api/chat/{slug}/threads`, `POST|GET /api/chat/threads/{id}/messages`, `POST /api/chat/threads/{id}/handoff`; `Message = {seq, author, text, created_at, advisor_name?}`; CORS de `/api/chat` para `http://localhost:8090`.
- El contenedor `web` (nginx, puerto 8080) sirve la plataforma y hace de proxy de `/api/` hacia la API.
- `sandbox/demo-api` es un proyecto uv propio y no importa nada de `apps/`.

## Goals / Non-Goals

**Goals:**
- Un widget instalable con una línea, aislado de los estilos de la empresa, que cumpla `diseno.md` §5.1 y §7.
- Una demo de punta a punta en Docker: web de la empresa → widget → API de Cléo → asesor.

**Non-Goals:**
- SSE, carga en dos tiempos, aviso de no leídos con el panel cerrado, versionado `/v1/` (ver proposal, fuera de alcance).
- Cambiar la API del chat.

## Decisions

### Elemento personalizado con Angular Elements

- `main.ts` crea la aplicación con `createApplication` (zoneless, `provideHttpClient(withFetch())`) y define `cleo-chat` con `createCustomElement` si aún no existe.
- Un componente `ChatWidget` con `ViewEncapsulation.ShadowDom` y entradas `tenant` y `apiBase` (atributo `api-base`).
- Un servicio `ChatService`, provisto en el componente, guarda el estado con signals (apariencia, mensajes, modo, enviando, error, abierto) y hace las llamadas HTTP y el polling. Es una clase porque guarda estado; no hay capa aparte de cliente HTTP.
- *Alternativa:* Lit, más liviano; se descarta para mantener una sola tecnología (`widget.md` §4).

### Estilos dentro del Shadow DOM

- La hoja del componente importa `tokens.css` (Tailwind + tokens) y excluye con `@source not` la carpeta de la plataforma. Tailwind v4 declara sus variables en `:root, :host`, así que funcionan dentro de la sombra. `:host` reinicia la herencia (fuente, tamaño y color) con tamaños en px.
- Se sube el presupuesto `anyComponentStyle` solo del proyecto `widget`, porque toda su hoja vive en un componente.
- **Modo oscuro:** un `matchMedia('(prefers-color-scheme: dark)')` pone la clase `dark` en el contenedor del panel, y así aplican los tokens oscuros de `tokens.css`.
- **Color de la empresa:** se asigna `--color-primary` y `--color-primary-hover` (con `color-mix`) en el contenedor. Antes, una función pura valida que sea `#rrggbb` y que el blanco sobre él tenga ≥ 4.5:1; si no, no se asigna y queda el azul de Cléo.
- **Fuente:** los `@font-face` no funcionan dentro del Shadow DOM, así que `loader.js` declara Inter en el documento con la URL absoluta de `/widget/fonts/`.

### `loader.js` y servido en `/widget/`

- Archivo JavaScript plano en `projects/widget/public/` (se copia tal cual). Lee `data-tenant` y `data-api-base` (por defecto, el origen del propio script) de `document.currentScript`, declara la fuente, inserta `<cleo-chat>`, define `window.Cleo.reset()` y agrega `main.js` como `type="module"`. Si `cleo-chat` ya existe en la página, no hace nada.
- El widget se compila con `outputHashing: none` para que `loader.js` conozca el nombre `main.js`; nginx sirve `/widget/` con `Cache-Control: no-cache` (el navegador revalida con ETag).
- `apps/web/Dockerfile` compila también el widget y copia `dist/widget/browser` a `/usr/share/nginx/html/widget/`. Con `api-base` = origen del script (`http://localhost:8080`), el widget llama a `/api/chat` a través del mismo proxy de nginx.
- *Alternativa:* un `manifest.json` con nombres con hash; innecesario hoy.

### Sesión del deudor

- La empresa define `window.cleoGetToken = () => Promise<string | null>`; puede hacerlo antes o después de cargar el script. El widget la llama al crear la conversación y antes de cada mensaje si no tiene un token con más de 60 s de vigencia (lee `exp` del JWT sin verificarlo: solo para saber cuándo renovarlo). Un `null` no se guarda, así que un login a mitad del chat se toma en el siguiente mensaje sin `identify()`.
- `Cleo.reset()` (definido por `loader.js`) emite el evento `cleo:reset` en `window`; el widget borra el `thread_id` guardado, el token y los mensajes.
- *Alternativa:* `Cleo.init({getToken})` + `Cleo.identify()` como decía `widget.md`; el global evita depender del orden de carga y `identify()` sobra con la renovación por mensaje.

### Conversación y polling

- La conversación se crea con el primer mensaje (o al pedir una persona) y su id se guarda en `localStorage` con la clave `cleo:thread:{tenant}` (lecturas y escrituras en `try/catch`).
- Al abrir con un id guardado: `GET messages?after_seq=0`. Si responde 404, se olvida el id.
- Mientras el panel está abierto y hay conversación: `setInterval` de 3 s con `after_seq` = último `seq`. Los mensajes se combinan por `seq` (sin duplicados, en orden), así que el polling y la respuesta del `POST` pueden traer el mismo mensaje sin problema.
- Modo `CLOSED`: el siguiente envío crea otra conversación.
- La respuesta de la derivación se muestra como mensaje del sistema local; si luego llega un mensaje `SYSTEM` del servidor con el mismo texto, el local se descarta.
- El saludo inicial («Hola, soy {assistant_name}, el asistente de {company_name}…») es local y no se guarda en la API.

### Errores

- Si falla la apariencia: burbuja con los valores de Cléo y, al abrir, el aviso de no disponible con «Reintentar».
- Si falla un envío: el texto vuelve al campo y aparece el aviso «No pudimos enviar tu mensaje. Inténtalo de nuevo en unos minutos o usa los otros canales de atención de {empresa}.»
- Los errores del polling se ignoran (se reintenta a los 3 s).

### Empresa de demostración

- `demo-api`: `POST /cleo/token` con `pyjwt`, secreto `COBRANZAS_DEMO_IDENTITY_SECRET` (por defecto el de desarrollo de docker-compose) y `CORSMiddleware` con `DEMO_WEB_ORIGIN` (por defecto `http://localhost:8090`). `create_app` recibe el secreto como parámetro, igual que la API key.
- En una empresa real, `POST /cleo/token` lee el cliente de **su** sesión; en la demo el login es simulado y el `customer_ref` llega en el cuerpo. Es aceptable porque los datos son ficticios.
- `sandbox/demo-web/`: `index.html`, `site.css` y `site.js` estáticos, servidos por la imagen `nginx:1.28-alpine` con la carpeta montada en solo lectura (sin Dockerfile) en el puerto 8090. Las URLs de `demo-api` (`http://localhost:8100`) y del widget (`http://localhost:8080/widget/loader.js`) van fijas en `site.js`: la demo solo corre en local.
- *Alternativa:* generar la configuración desde variables de entorno; hoy nadie la usaría.

## Risks / Trade-offs

- [El panel completo se descarga al cargar la página, no al abrirlo] → script asíncrono e insertado después del evento `load`; la carga en dos tiempos queda para el proyecto final.
- [Una XSS en la web de la empresa puede leer el chat] → aceptado en `widget.md` §3.
- [Polling cada 3 s por panel abierto] → solo con el panel abierto y una conversación; SSE en el proyecto final.
- [El contrato de apariencia no trae los canales de contacto de la empresa] → el error invita a «los otros canales de atención» sin listarlos; se reporta para sumarlos a la apariencia.
- [`outputHashing: none` deja `main.js` en caché] → `Cache-Control: no-cache` en `/widget/`.

## Migration Plan

- Sin migraciones. `docker compose up --build` agrega `demo-web` y reconstruye `web` con el widget.
- Rollback: quitar el servicio `demo-web` y el bloque `/widget/` de nginx.
