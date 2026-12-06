# Proposal

## Why

Historias: «Como cliente debo poder editar el color del chat» y «Cléo debe responder a nombre de la empresa». Hoy el deudor solo puede conversar por terminal. El product owner decidió que el M2 tenga un **widget básico**, que reemplaza al chat por terminal: el deudor conversa desde la web de la empresa, con el nombre, el asistente y el color que la empresa configuró, y sigue en el mismo chat cuando lo atiende un asesor.

## What Changes

- **Widget `<cleo-chat>` (Angular Elements, Shadow DOM):** burbuja que abre un panel (pantalla completa en el celular, flotante de 380 × 600 en el escritorio). Encabezado con el nombre de la empresa y del asistente, aviso de privacidad, burbujas según `diseno.md` §5.1 (la del cliente con el color de la empresa; la del asesor distinta y con «Asesor · {nombre}»), campo de texto (Enter envía), «Hablar con una persona», estado «escribiendo», consulta de mensajes nuevos cada 3 s mientras está abierto, continuidad del `thread_id` al recargar, mensaje amable si Cléo no está disponible, modo oscuro del sistema, accesible y con el pie «con Cléo».
- **Sesión opcional:** si la web de la empresa define `window.cleoGetToken`, el widget pide el token de identidad y lo envía con cada mensaje; pide otro cuando vence. `Cleo.reset()` borra la conversación local al cerrar sesión.
- **`loader.js`:** el script que pega la empresa. Inserta `<cleo-chat>` y carga el widget sin bloquear la página. Lo sirve el contenedor `web` en `/widget/`.
- **Web de la empresa de demostración (`sandbox/demo-web/`):** página estática ficticia de "Cobranzas Demo" con un login simulado (elige un cliente de prueba) que instala el widget. Contenedor nginx en el puerto 8090.
- **`demo-api`:** `POST /cleo/token` emite el token de identidad (HS256, 15 min) de un cliente existente, con CORS para la web de demostración.
- **Documentación:** instalación real en `widget.md`, cómo abrir la demo en el README y la variable del secreto en `.env.example`.

**Fuera de alcance:** la API pública del chat (la implementa `advisor-inbox`; este cambio la consume tal cual), las respuestas del bot (punto de conexión con el agente), SSE y eventos de progreso (se consulta por polling), carga en dos tiempos (el panel se descarga junto con la burbuja, de forma asíncrona), aviso de mensajes no leídos con el panel cerrado, canales de contacto de la empresa en el error (la apariencia no los trae), versionado `/v1/` de la URL, CSP y orígenes por empresa, y la plataforma del asesor.

## Capabilities

### New Capabilities
- `chat-widget`: chat del deudor que la empresa inserta en su web: apariencia de la empresa, conversación con Cléo y con un asesor, sesión opcional, continuidad, errores y accesibilidad.
- `demo-company-site`: web y token de identidad de la empresa de demostración, para probar y presentar el widget como lo usaría una empresa real.

### Modified Capabilities
<!-- Ninguna en openspec/specs/. -->

## Impact

- Web: `apps/web/projects/widget/` (componente, servicio, `loader.js`, specs), `@angular/elements`, el proyecto `widget` en `angular.json`, `apps/web/Dockerfile` y `nginx.conf` (servir `/widget/`).
- Sandbox: `sandbox/demo-web/` (nuevo), `sandbox/demo-api/main.py` y sus tests, `pyjwt`.
- Docker Compose: servicio `demo-web` y `COBRANZAS_DEMO_IDENTITY_SECRET` en `demo-api`. `.env.example`.
- Documentación: `docs/arquitectura/widget.md`, README.
