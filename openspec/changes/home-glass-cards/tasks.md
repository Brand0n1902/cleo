# Tasks

## 1. Fondo sólido y tarjetas "vidrio con reflejo"

- [x] 1.1 En `features/home/home.ts`, quitar el contenedor `relative isolate`, el envoltorio de la grilla y los dos halos; la plantilla queda con saludo, subtítulo y grilla. Verificación: `grep -n "blur-3xl\|isolate" home.ts` no devuelve nada, y en http://localhost:4200/inicio el fondo es sólido.
- [x] 1.2 Aplicar la receta a cada tarjeta: `border-accent/25 bg-accent-soft/40 inset-shadow-2xs inset-shadow-white/70 dark:inset-shadow-white/10`, sombra flotante de §4 en claro, `dark:shadow-none`, y `hover:bg-accent-soft/70 hover:border-accent/40 transition-colors`. El recuadro del ícono pasa a `bg-bg text-on-accent-soft`. Sin `backdrop-blur` ni colores sueltos. Verificación: `grep -nE "#[0-9a-fA-F]{3,6}|rgb\(" home.ts` solo encuentra el valor de sombra de §4, y con `owner@cleo.example` (5 secciones) y `asesor@cobranzasdemo.example` (1 sección) las tarjetas se ven como el formulario del login, brillan más al pasar el mouse y llevan a su sección.
- [x] 1.3 Medir el contraste en claro y en oscuro: etiqueta (`text`) sobre el relleno en reposo y en hover ≥ 4.5:1, e ícono (`on-accent-soft`) sobre su recuadro `bg` ≥ 3:1. Verificación: anotar los valores por vista en el resumen de la implementación.

## 2. Documentación y comprobaciones

- [x] 2.1 `docs/diseno.md` §5.4 («Superficies de vidrio (login e inicio)», que reescribe `login-glass-style`): una línea para las tarjetas del inicio (misma receta, hover con relleno al 70 % y borde al 40 %, recuadro del ícono con `bg`). Verificación: `grep -n "inicio" docs/diseno.md` muestra §5.4, `grep -n "halo" docs/diseno.md` no devuelve nada y §9 no tiene tokens nuevos.
- [x] 2.2 Ejecutar `pnpm lint`, `pnpm test` y `pnpm format:check` en `apps/web`. Verificación: los tres pasan.
- [x] 2.3 `docker compose up -d --build web` y revisar http://localhost:8080/inicio y http://localhost:8080/login juntos, en claro y en oscuro, y a 360 px. Verificación: las tarjetas y el formulario se ven con la misma receta, sin luces de fondo, sin scroll horizontal, y `/dashboard` no cambia.
