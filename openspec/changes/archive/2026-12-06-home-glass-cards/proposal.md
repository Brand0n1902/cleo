# Proposal

## Why

`/inicio` es la primera pantalla después de entrar, y sus tarjetas de acceso (Dashboard, Bandeja, Mi empresa…) son simples recuadros con borde. El usuario pidió que esas tarjetas tengan el mismo estilo de vidrio que el formulario del login (`login-glass-style`).

Una primera versión puso halos de luz detrás de la grilla. El usuario la descartó porque esas luces aparecían en una pantalla y en las demás no: el fondo debe ser sólido y el efecto debe estar en la propia tarjeta.

## What Changes

- **Fondo sólido:** `/inicio` no tiene halos ni luces de fondo; queda con el fondo `bg` del shell, como el resto de la plataforma.
- **Tarjetas "vidrio con reflejo"**, con la misma receta que el formulario del login:
  - relleno celeste translúcido;
  - borde celeste suave;
  - un filo de luz de 1 px en el borde superior interno, como el canto de un vidrio;
  - la sombra de elemento flotante en la vista clara (en la oscura, solo el borde).
- **Al pasar el mouse**, la tarjeta brilla un poco más: el relleno y el borde se intensifican.
- **El recuadro del ícono pasa a fondo sólido `bg`:** el `accent-soft` de hoy se perdería sobre la tarjeta teñida. El ícono mantiene su color `on-accent-soft`.
- **Documentación:** `docs/diseno.md` §5.4 («Superficies de vidrio (login e inicio)») incluye las tarjetas del inicio y su estado hover.

## Fuera de alcance

- Cambios de comportamiento: las secciones visibles según el rol, los enlaces, el saludo y el mensaje cuando no hay secciones siguen igual.
- Halos o luces en el fondo de cualquier pantalla.
- Llevar el vidrio al shell (menú lateral, barra superior, navegación móvil) o a otras pantallas.
- Crear un componente compartido de "superficie de vidrio" para el login y el inicio: con dos usos todavía no se abstrae (regla de tres).
- Animaciones más allá de la transición de color al pasar el mouse.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

Ninguna. Es un cambio solo visual: `/inicio` muestra las mismas secciones y enlaces (`skip_specs: true`).

## Impact

- `apps/web/projects/platform/src/app/features/home/home.ts`: plantilla sin halos y tarjetas con la receta de vidrio (solo clases de Tailwind con los tokens existentes).
- `docs/diseno.md` §5.4. La receta y el texto de §1.3 los deja `login-glass-style`; este cambio solo agrega las tarjetas.
- Sin dependencias nuevas, sin tokens nuevos y sin cambios en la API.
