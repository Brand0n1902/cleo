# Tasks

## 1. Resumen del acuerdo en tres bloques (API)

- [x] 1.1 En `apps/api/tests/test_replies.py`, agregar al test de `agreement_summary` que el texto tiene tres bloques separados por una línea en blanco (`text.split("\n\n")`): el primero empieza con «Este es el resumen de tu negociación:» y trae monto, cuotas y primer pago; el segundo empieza con «Dónde pagar:» y lista los medios; el tercero es la pregunta de confirmación. Verificación: `uv run pytest tests/test_replies.py` falla antes del cambio.
- [x] 1.2 En `application/replies.py`, armar `agreement_summary` en tres bloques unidos con `"\n\n"`, sin cambiar el contenido ni el orden. Verificación: `uv run pytest tests/test_replies.py tests/test_client_agent.py` en verde, y `uv run ruff check .` y `uv run mypy` sin errores.

## 2. Mensaje del cliente al instante (widget)

- [x] 2.1 En `chat.service.spec.ts`, test: mientras el `POST` está pendiente, `entries()` ya tiene el mensaje del cliente con `pending: true`; al responder queda una sola entrada `CUSTOMER` (la del servidor, con `seq`) y la respuesta de Cléo. Verificación: el test falla antes del cambio.
- [x] 2.2 En `chat.service.spec.ts`, ampliar el test de envío fallido: la entrada provisional desaparece y `send` devuelve `false`. Verificación: el test falla antes del cambio.
- [x] 2.3 Agregar `pending?: boolean` a `ChatEntry` y, en `ChatService.send`, la entrada provisional antes del `POST`. Al responder, quitarla y hacer `merge` en un solo `update`; al fallar, quitarla. Verificación: `pnpm exec ng test widget --watch=false` en verde.
- [x] 2.4 En `chat-widget.spec.ts`, comprobar que tras enviar se ve la burbuja del cliente y «está escribiendo…» antes de que responda la API, y que al fallar el texto vuelve al campo sin burbuja. Verificación: `pnpm exec ng test widget --watch=false` en verde.

## 3. Burbujas por párrafo (widget)

- [x] 3.1 En `chat-widget.spec.ts`, test: un mensaje `BOT` con texto «Uno\n\nDos\n\n\nTres» se dibuja como tres burbujas a la izquierda en ese orden, y solo la primera tiene el prefijo para lectores de pantalla; un mensaje `ADVISOR` con párrafos sigue en una burbuja. Verificación: el test falla antes del cambio.
- [x] 3.2 Escribir la función que parte en párrafos (`/\n\s*\n/`, sin vacíos) y usarla en el `@default` (Cléo) de `chat-widget.html`, con un `<p>` por párrafo y el prefijo solo en el primero. Verificación: `pnpm exec ng test widget --watch=false` y `pnpm lint` en verde.

## 4. Documentación y comprobación de punta a punta

- [x] 4.1 `docs/arquitectura/widget.md` §2, fila 8 «Respuestas»: el mensaje del cliente aparece al enviarlo y la respuesta de Cléo se parte en burbujas por párrafo. `docs/diseno.md` §5.1: una línea con la regla de los párrafos de Cléo. Verificación: los dos docs dicen lo mismo que el código.
- [x] 4.2 `pnpm lint`, `pnpm test` y `pnpm format:check` en `apps/web`. Verificación: los tres pasan.
- [x] 4.3 `docker compose up -d --build api web` y, en http://localhost:8090 con el cliente `…0001`, enviar un mensaje y llegar al resumen del acuerdo. Verificación: el mensaje aparece al instante con «está escribiendo…», el resumen se ve en tres burbujas y en la bandeja del asesor sigue siendo un solo mensaje.
