# Design

## Context

- `ChatService.send` (`widget/src/app/chat.service.ts`) hace el `POST` y recién después `merge(reply.messages)`. Por eso el mensaje del cliente aparece junto con la respuesta. Mientras tanto, `sending()` muestra «está escribiendo…» sin el mensaje encima.
- `entries` ya admite entradas locales sin `seq` (`seq: null`), que usa el aviso de derivación. `merge` reemplaza un aviso local del sistema por el del servidor con el mismo texto. La plantilla las identifica con `entry.seq ?? 'local:' + entry.text`.
- Las burbujas de Cléo usan `whitespace-pre-line` en un solo `<p>`.
- `agreement_summary` (`application/replies.py`) arma el resumen con `"\n".join(lines)`, en un solo bloque.

## Goals / Non-Goals

**Goals:**
- El cliente ve su mensaje en cuanto lo envía, y nunca duplicado.
- Las respuestas largas de Cléo se leen en burbujas cortas, sin cambiar la API ni la bandeja.

**Non-Goals:**
- Markdown o formato enriquecido.
- Cambiar el prompt del agente (pieza 8 de `client-agent`).

## Decisions

1. **Entrada provisional en `send`.** Antes del `POST`, `send` agrega `{ seq: null, author: 'CUSTOMER', text, pending: true }` a `entries`. Cuando el `POST` responde, se quita la entrada provisional y se hace `merge` de los mensajes guardados, en un solo `update`, para que no se vea un parpadeo. Si falla, se quita y `send` devuelve `false`, como hoy, y el componente devuelve el texto al campo. Alternativa: dejar la burbuja con la marca «no enviado» y un botón de reintentar; duplica el texto que ya vuelve al campo y suma estados.
2. **Quitar la provisional sin depender del texto.** `ChatEntry` gana un campo opcional `pending?: boolean` y la entrada provisional se quita con `!entry.pending`. Comparar por texto fallaría si el servidor guarda el mensaje enmascarado o recortado (`clean_text`).
3. **Párrafos en la vista, no en los datos.** Un `computed`, o una función pura en `chat-widget.ts`, parte el texto de Cléo con `/\n\s*\n/`, descarta los vacíos y la plantilla dibuja un `<p>` por párrafo. El prefijo para lectores de pantalla («{asistente}: ») va solo en el primero. El contenedor `role="log"` ya anuncia lo que se agrega. Solo se parten los mensajes de autor `BOT`. Alternativa descartada por el usuario: guardar cada párrafo como un mensaje aparte.
4. **Resumen en tres bloques.** `agreement_summary` arma tres listas de líneas: el resumen (título, monto, cuotas, primer pago), «Dónde pagar:» con los medios, y la pregunta. Las une con `"\n\n"`. El contenido y el orden no cambian, así que el requisito del resumen de `client-agent` se sigue cumpliendo.

## Risks / Trade-offs

- [Una respuesta del modelo sin líneas en blanco sigue en una sola burbuja] → Se ajusta en el prompt (pieza 8 de `client-agent`), fuera de este cambio.
- [El sondeo cada 3 s podría traer el mensaje del cliente antes que el `POST`] → No pasa: la API guarda el mensaje y la respuesta en la misma transacción y la confirma al final del `POST`. Si pasara, `merge` evita duplicados por `seq` y la provisional se quita igual al terminar el `POST`.
- [La bandeja del asesor muestra el resumen en un solo bloque] → Es aceptable: el asesor lee la transcripción en escritorio, y las líneas en blanco ya separan los bloques con `whitespace-pre-line`.
