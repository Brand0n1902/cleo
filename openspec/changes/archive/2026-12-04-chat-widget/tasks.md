# Tasks

## 1. Token de la empresa de demostración

- [x] 1.1 Agregar `pyjwt` a `sandbox/demo-api` (`uv add`), `POST /cleo/token` (`create_app` recibe el secreto; 404 si el cliente no existe; JWT HS256 `{tenant, customer_ref, exp +15 min}`) y `CORSMiddleware` para `DEMO_WEB_ORIGIN`; verificar con tests de los escenarios de `specs/demo-company-site` (token válido y verificable, vencimiento, 404, encabezado CORS) y `uv run ruff check && uv run ruff format --check && uv run mypy && uv run pytest -q`

## 2. Widget

- [x] 2.1 Agregar `@angular/elements` (misma versión que `@angular/core`), definir `cleo-chat` en `main.ts` con `createApplication` + `createCustomElement`, `provideHttpClient(withFetch())`, `outputHashing: none`, assets (`public/` y la fuente) y presupuesto de estilos del proyecto `widget`; verificar con `pnpm ng build widget` que `dist/widget/browser` tiene `main.js`, `loader.js` y `fonts/`
- [x] 2.2 Implementar `ChatService` (apariencia y color seguro, crear conversación con el primer mensaje, enviar, combinar por `seq`, polling de 3 s solo con el panel abierto, derivación, `CLOSED` → conversación nueva, `thread_id` en `localStorage` con `try/catch`, token con `window.cleoGetToken` y renovación, evento `cleo:reset`, errores); verificar con specs de Vitest con `HttpTestingController` y temporizadores falsos
- [x] 2.3 Implementar el componente `ChatWidget` (Shadow DOM, burbuja, panel responsivo, encabezado, aviso de privacidad, burbujas por autor, «escribiendo», Enter envía, «Hablar con una persona», error con reintento, modo oscuro, `Esc`, foco atrapado, `aria-live`, 44 px, «con Cléo»); verificar con specs de componente (abrir/cerrar, burbuja del asesor con etiqueta, envío bloqueado, error conserva el texto) y `pnpm ng lint widget`
- [x] 2.4 Escribir `projects/widget/public/loader.js` (lee `data-tenant`/`data-api-base`, no duplica, declara Inter, inserta `<cleo-chat>`, define `Cleo.reset()`, carga `main.js` como módulo después de `load`); servir `/widget/` desde el contenedor `web` (`Dockerfile` compila el widget; `nginx.conf` con `Cache-Control: no-cache`); verificar con `pnpm ng build widget`, `pnpm ng build platform` y `docker compose build web`

## 3. Web de la empresa de demostración

- [x] 3.1 Crear `sandbox/demo-web/` (`index.html`, `site.css`, `site.js`: marca ficticia, login simulado con los clientes de prueba, `window.cleoGetToken` contra `demo-api`, cerrar sesión con `Cleo.reset()`, instala el widget con `loader.js`) y el servicio `demo-web` en `docker-compose.yml` (nginx en el puerto 8090, montaje de solo lectura) con `COBRANZAS_DEMO_IDENTITY_SECRET` en `demo-api`; verificar con `docker compose config` y abriendo http://localhost:8090 con la pila levantada

## 4. Documentación

- [x] 4.1 Actualizar `docs/arquitectura/widget.md` (instalación real, `cleoGetToken`, `Cleo.reset()`, qué queda para el proyecto final), README (abrir la demo en http://localhost:8090) y `.env.example` (`COBRANZAS_DEMO_IDENTITY_SECRET`); verificar que el fragmento de instalación coincide con `sandbox/demo-web/site.js`

## 5. Integración

- [x] 5.1 Verificar de punta a punta: `pnpm ng lint widget`, `pnpm ng test widget --watch=false`, `pnpm ng build widget` y `pnpm ng build platform`; `docker compose build web demo-api`; y, si la API del chat está disponible, conversar desde http://localhost:8090 con y sin sesión
