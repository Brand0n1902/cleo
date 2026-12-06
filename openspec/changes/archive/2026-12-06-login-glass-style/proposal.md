# Proposal

## Why

El login es lo primero que ve cada empresa y cada asesor al entrar a Cléo, y hoy es una tarjeta blanca con borde sobre un fondo gris plano: correcto, pero sin presencia de marca. El usuario pidió un formulario con estilo de vidrio y un logo con relieve de iluminación, para que la entrada se sienta más cuidada.

Una primera versión puso halos de luz en el fondo detrás de un formulario translúcido. El usuario la descartó porque esas luces aparecían en el login y no en el resto de la plataforma: el fondo debe ser sólido y el efecto debe estar en el propio formulario.

## What Changes

- **Fondo sólido:** el login usa el fondo `bg`, igual que el resto de la plataforma. Sin halos ni luces de fondo.
- **Formulario "vidrio con reflejo"**, con la misma receta que las tarjetas de `/inicio` (`home-glass-cards`):
  - relleno celeste translúcido;
  - borde celeste suave;
  - un filo de luz de 1 px en el borde superior interno, como el canto de un vidrio;
  - la sombra de elemento flotante de `diseno.md` §4 en la vista clara (en la oscura, solo el borde).
  - Los campos mantienen fondo sólido para que su borde conserve el contraste.
  - Se mejoran la jerarquía y el aire: título de pantalla con la tipografía de §3 y espaciado en la escala de §4.
- **Luz detrás del logo:** un resplandor celeste difuso detrás del logo, como una luz trasera. Es parte del logo, no del fondo. El SVG no se modifica (sin sombra, sin recolor), así que se cumple la regla de marca de §8.
- **Vista clara y oscura:** el efecto funciona en ambas, solo con los tokens de color (con opacidad) y las utilidades de Tailwind, nunca con colores sueltos ni degradados.
- **Documentación:** en `docs/diseno.md`, §1.3 vuelve a "fondos planos" sin excepciones. §5.4 describe la receta de las superficies de vidrio (login e inicio). §8 aclara que una luz detrás del logo, sin tocar el archivo, no cuenta como "agregar sombras" y solo se usa en el login.

## Fuera de alcance

- Cualquier cambio de comportamiento del login: campos, validación, mensajes de error, carga y redirección quedan igual (el `platform-shell` no cambia).
- Halos o luces en el fondo de cualquier pantalla.
- Llevar el vidrio a otras pantallas o al widget, más allá del login y de las tarjetas de `/inicio`.
- Animar el formulario, el filo de luz o el brillo del logo.
- Modificar los archivos del logo (`brand/cleo-logo-principal.svg`, `brand/cleo-logo-inverso.svg`) o agregarles sombras o degradados.
- Corregir el cambio de logo claro/oscuro, que hoy sigue a `prefers-color-scheme` y no al selector manual de tema. Si molesta, va en otro cambio.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

Ninguna. Es un cambio solo visual: el login conserva los mismos requisitos y escenarios de `platform-shell` (`skip_specs: true`).

## Impact

- `apps/web/projects/platform/src/app/features/auth/login/login.html`: fondo sólido sin halos, formulario con la receta de vidrio y luz detrás del logo (solo clases de Tailwind con los tokens existentes).
- `docs/diseno.md`: §1.3, §5.4 y §8.
- Sin dependencias nuevas, sin tokens nuevos y sin cambios en la API.
- `login.spec.ts` no cambia: prueba el comportamiento, que no se toca.
