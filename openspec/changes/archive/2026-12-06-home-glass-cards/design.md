# Design

## Context

- `Home` (`features/home/home.ts`) tiene la plantilla en línea. La primera versión de este cambio quedó implementada con un contenedor `relative isolate`, dos halos detrás de la grilla y tarjetas `bg-bg/60 backdrop-blur-xl`. Esta revisión quita los halos y cambia la receta.
- La pantalla se dibuja dentro del `main` del shell, con fondo `bg`.
- La receta "vidrio con reflejo" está en `login-glass-style` (design.md, decisión 2): `bg-accent-soft/40`, `border-accent/25`, `inset-shadow-2xs inset-shadow-white/70` (`/10` en oscuro), sombra flotante de §4 en claro y `dark:shadow-none`. Aquí se repite y se le suma el estado hover.

## Goals / Non-Goals

**Goals:**
- Que las tarjetas se lean como vidrio sobre un fondo sólido, en claro y en oscuro, y que se vean iguales al formulario del login.
- Que al pasar el mouse la tarjeta se note más luminosa, sin movimiento.
- Texto de la tarjeta ≥ 4.5:1 y el ícono contra su recuadro ≥ 3:1.

**Non-Goals:**
- Compartir clases o componentes con el login (regla de tres).
- `backdrop-blur`: sobre un fondo sólido no aporta nada.

## Decisions

1. **Plantilla como antes de los halos.** Se quitan el contenedor `relative isolate`, el envoltorio de la grilla y los dos halos. Queda saludo, subtítulo y grilla, como la plantilla original.
2. **Tarjeta con la receta del login + hover.** `border-accent/25 bg-accent-soft/40 inset-shadow-2xs inset-shadow-white/70 dark:inset-shadow-white/10`, sombra flotante de §4 en claro y `dark:shadow-none`. Al pasar el mouse: `hover:bg-accent-soft/70 hover:border-accent/40 transition-colors`. Alternativa descartada: halos de fondo (primera versión), que el usuario rechazó.
3. **Recuadro del ícono con fondo `bg`.** `bg-bg text-on-accent-soft`: el ícono queda sobre blanco (claro) o negro (oscuro), con 7.6:1 y más de 10:1. Si el recuadro siguiera en `accent-soft`, contra la tarjeta teñida daría 1.09:1 y casi no se vería. Alternativa: dejarlo transparente; pierde la forma de "botón dentro del vidrio".

## Risks / Trade-offs

- [En claro, el tinte al 40 % puede notarse poco sobre blanco] → El filo de luz y la sombra dan el relieve. Si no alcanza, se sube a 60 % en las dos pantallas a la vez, para que el login y el inicio sigan iguales.
- [El hover depende del mouse; en el celular no existe] → La tarjeta ya se ve de vidrio en reposo. El hover es un plus, no la señal de que se puede tocar.
