# Design

## Context

- El login (`features/auth/login/login.html`) es una sola plantilla con clases de Tailwind. La primera versión de este cambio quedó implementada con halos en el fondo, un formulario `bg-bg/60 backdrop-blur-xl` y una luz detrás del logo. Esta revisión quita los halos y cambia la receta del formulario. La luz del logo se queda.
- Los colores salen de los tokens de `apps/web/styles/tokens.css` (`docs/diseno.md` §9), y en modo oscuro los redefine la clase `.dark`. Tailwind v4.3 admite opacidad sobre esos tokens (`bg-accent-soft/40`) y tiene `inset-shadow-*` con color propio (`inset-shadow-2xs` = `inset 0 1px`). Así, el filo de luz sale sin colores sueltos ni degradados.
- La misma receta se usa en las tarjetas de `/inicio` (`home-glass-cards`), y las dos deben verse iguales.

## Goals / Non-Goals

**Goals:**
- Que sobre un fondo sólido el formulario se lea como vidrio, por el tinte, el filo de luz y la sombra, en claro y en oscuro.
- Contraste de §1.8: texto ≥ 4.5:1 sobre el relleno, borde de los campos y foco ≥ 3:1.
- Todo dentro de `login.html`, sin CSS propio del componente.

**Non-Goals:**
- Un componente o una clase compartida de "superficie de vidrio" para el login y el inicio: con dos usos se copian las clases (regla de tres).
- Desenfoque del fondo (`backdrop-blur`): sobre un fondo sólido no se ve, así que no se usa.

## Decisions

1. **Fondo sólido.** `main` vuelve a un fondo plano `bg-bg`, como el contenido del resto de la plataforma, y se quitan los halos y `overflow-hidden`. Se mantiene `isolate`: la luz del logo usa `-z-10` y sin él quedaría detrás del fondo de `main`.
2. **Receta "vidrio con reflejo".** En el formulario:
   - relleno `bg-accent-soft/40` (celeste muy suave en claro, azul noche en oscuro);
   - borde `border-accent/25`;
   - filo de luz `inset-shadow-2xs inset-shadow-white/70` en claro y `dark:inset-shadow-white/10` en oscuro, en blanco para las dos vistas: `on-primary` no existe en `tokens.css` y el botón ya usa el `white` de Tailwind (`text-white`);
   - sombra flotante de §4 en claro (`shadow-[0_8px_24px_rgb(11_18_32/0.08)]`, el valor documentado) y `dark:shadow-none`.

   El formulario no tiene estado hover: no es un botón. Alternativa descartada: halos de fondo con `backdrop-blur` (primera versión), que el usuario rechazó.
3. **Campos sólidos.** Los campos usan `bg-bg`: su borde `border-strong` da 3.2:1 en claro y 3.3:1 en oscuro contra su propio fondo. Contra el relleno teñido bajaría a 3.0:1. El mensaje de error usa `bg-bg` para leerse sobre el tinte.
4. **Luz del logo, sin cambios respecto de la primera versión.** Un contenedor `relative` con el `<picture>` y un `span` `aria-hidden` detrás (`absolute -z-10 rounded-full bg-accent/60 blur-xl`), más angosto que el logo. El `img` y los SVG no se tocan, y se respeta el espacio libre del 25 % (§8).
5. **Jerarquía.** Título con la tipografía de pantalla de §3 (`text-2xl font-semibold`) y espaciado en la escala de §4. Los textos, los campos y el botón no cambian.

## Risks / Trade-offs

- [En la vista clara, el tinte al 40 % puede ser casi imperceptible sobre blanco] → El filo de luz y la sombra hacen que se note el relieve. Si aun así no se distingue, se sube el relleno hasta el 60 %; el texto sigue por encima de 15:1.
- [Sin la sombra, en oscuro el vidrio depende del borde y del tinte] → Es la regla de §1.3 (en oscuro, bordes en lugar de sombras). El borde `accent/25` da el contorno.
- [La luz del logo es la única luz que queda] → Es deliberado: es parte del logo, no del fondo, y el usuario la pidió. Queda documentada en §8 como exclusiva del login.
