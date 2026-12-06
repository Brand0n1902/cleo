# Proposal

## Why

Al probar el agente CLIENTE desde el widget (pieza 8 de `client-agent`), el usuario vio dos problemas de experiencia:

- **Su mensaje no aparece hasta que responde Cléo.** Hoy el widget pinta el mensaje del cliente recién cuando la API devuelve el mensaje y la respuesta juntos. Con el agente, eso puede tardar varios segundos, y el cliente cree que no se envió.
- **Las respuestas largas llegan en una sola burbuja.** El caso más visible es el resumen del acuerdo: monto, cuotas, fecha, medios de pago y la pregunta de confirmación, todo en un bloque difícil de leer en el celular.

## What Changes

- **Mensaje al instante:** el widget muestra el mensaje del cliente apenas lo envía, con «{asistente} está escribiendo…» debajo. Cuando llega la respuesta, la burbuja provisional se reemplaza por el mensaje guardado. Si el envío falla, la burbuja provisional desaparece y el texto vuelve al campo, con el aviso que ya existe («No pudimos enviar tu mensaje»).
- **Burbujas por párrafo:** cada mensaje de Cléo se muestra en una burbuja por párrafo; un párrafo es el texto entre líneas en blanco. Se sigue guardando como un solo mensaje, así que la API, la bandeja del asesor y el `seq` no cambian.
- **Resumen del acuerdo en tres bloques:** `application/replies.agreement_summary` separa con una línea en blanco el resumen (monto, cuotas, primer pago), los medios de pago y la pregunta de confirmación. En el widget se ve en tres burbujas.

## Fuera de alcance

- **El prompt del agente** (que escriba en texto plano, sin Markdown, y en párrafos cortos). Es IA y se ajusta con el usuario en la pieza 8 de `client-agent`.
- Interpretar Markdown en el widget.
- Partir en burbujas los mensajes del asesor o del sistema: la petición fue para las respuestas de Cléo.
- Guardar cada párrafo como un mensaje aparte en la base (alternativa descartada por el usuario).
- Reintentar automáticamente un mensaje que falló o dejar una burbuja «no enviado» en la conversación: el texto vuelve al campo y el cliente lo reenvía.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `chat-widget`: el requisito «Conversación» muestra el mensaje del cliente antes de la respuesta. «Autor visible en cada burbuja» parte los mensajes de Cléo por párrafo. «Cléo no disponible» quita la burbuja provisional cuando el envío falla.

## Impact

- `apps/web/projects/widget/src/app/chat.service.ts`: una entrada local provisional para el mensaje del cliente durante el envío.
- `apps/web/projects/widget/src/app/chat-widget.html` (y `chat-widget.ts`): burbujas por párrafo para Cléo.
- `apps/web/projects/widget/src/app/*.spec.ts`: tests del envío y de las burbujas.
- `apps/api/src/cleo/application/replies.py` y `apps/api/tests/test_replies.py`: el resumen en tres bloques.
- `docs/arquitectura/widget.md` y `docs/diseno.md` §5.1: el mensaje al instante y las burbujas por párrafo.
- Sin cambios en la API pública, en la base ni en la plataforma.
