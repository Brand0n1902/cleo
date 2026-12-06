# Tasks

## 1. Fondo sólido y formulario "vidrio con reflejo"

- [x] 1.1 En `login.html`, quitar los dos halos del fondo y dejar `main` con fondo plano `bg-bg` (sin `overflow-hidden`; `isolate` solo si la luz del logo lo necesita). Verificación: `grep -n "blur-3xl" login.html` no devuelve nada, y en http://localhost:4200/login el fondo es sólido en claro y en oscuro.
- [x] 1.2 Aplicar la receta al formulario: `bg-accent-soft/40`, `border-accent/25`, `inset-shadow-2xs inset-shadow-white/70 dark:inset-shadow-white/10`, sombra flotante de §4 en claro y `dark:shadow-none`, sin `backdrop-blur`. Campos y mensaje de error con `bg-bg` sólido. Título `text-2xl font-semibold`. Verificación: `grep -nE "#[0-9a-fA-F]{3,6}|rgb\(" login.html` solo encuentra el valor de sombra de §4, y el formulario muestra el tinte, el filo de luz arriba y la sombra (en oscuro, el borde) en las dos vistas.
- [x] 1.3 Medir el contraste sobre el relleno del formulario, en claro y en oscuro: `text` y `text-muted` ≥ 4.5:1, y `border-strong` de los campos (contra su fondo `bg`) y anillo de foco ≥ 3:1. Verificación: anotar los valores por vista en el resumen de la implementación.

## 2. Luz detrás del logo

- [x] 2.1 Envolver el `<picture>` en un contenedor `relative` y agregar detrás un `span` `aria-hidden="true"` (`absolute -z-10 rounded-full bg-accent/… blur-xl`), más pequeño que el logo, sin tocar el `img` ni los SVG y conservando el espacio libre del 25 % de la altura del logo. Verificación: `git diff --stat` no muestra cambios en `public/brand/`, y el logo se ve iluminado desde atrás en las dos vistas.

## 3. Documentación y comprobaciones

- [x] 3.1 `docs/diseno.md`: §1.3 vuelve a "fondos planos" sin excepciones; §5.4 pasa a «Superficies de vidrio (login e inicio)» con la receta (relleno `accent-soft` al 40 %, borde `accent` al 25 %, filo de luz, sombra solo en claro, campos sólidos); §8 conserva la aclaración de la luz detrás del logo, solo en el login. Verificación: `grep -n "halo" docs/diseno.md` no devuelve nada y §9 no tiene tokens nuevos.
- [x] 3.2 Ejecutar `pnpm lint`, `pnpm test` y `pnpm format:check` en `apps/web`. Verificación: los tres pasan y `login.spec.ts` sigue verde sin cambios.
- [x] 3.3 `docker compose up -d --build web` y revisar http://localhost:8080/login en claro, oscuro y a 360 px. Probar un login fallido y uno correcto con `admin@cobranzasdemo.example`. Verificación: el login funciona igual que antes (error visible, correo conservado, redirección a `/inicio`).
