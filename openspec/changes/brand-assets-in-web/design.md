# Design

## Context

- `apps/web` es un workspace de Angular con dos proyectos: `platform` (PWA) y `widget` (Angular Elements). El builder solo sirve archivos que estén dentro del workspace; por eso existía la copia a `.brand/`.
- El widget ya tiene `projects/widget/public/` (con `loader.js`), declarado en `angular.json` como `{ "glob": "**/*", "input": "projects/widget/public" }`. La plataforma todavía no tiene carpeta `public/`.
- Rutas que usa el código y que no deben cambiar:
  - `platform/src/index.html`: `favicon.ico`, `favicon.svg`, `favicon-32x32.png`, `apple-touch-icon.png` y `site.webmanifest`, en la raíz.
  - `site.webmanifest`: `icon-192.png`, `icon-512.png` e `icon-maskable-512.png`, en la raíz.
  - `login.html` y `shell.html`: `brand/cleo-logo-principal.svg` y `brand/cleo-logo-inverso.svg`.
  - `styles/tokens.css` (`@font-face`): `/fonts/Inter-Variable.ttf`.
  - `widget/public/loader.js`: `fonts/Inter-Variable.ttf`, relativo a la URL del widget.

## Goals / Non-Goals

**Goals:**
- La web compila, con `pnpm` y con Docker, sin que exista `identidad/`.
- Una sola copia de cada archivo de marca.

**Non-Goals:**
- Cambiar rutas públicas, componentes o estilos.

## Decisions

1. **Carpeta `projects/platform/public/` con la misma estructura que se publica.** Los archivos se colocan donde deben quedar en la salida: favicons, manifiesto e íconos PWA en la raíz, logos en `brand/` y la fuente con su licencia en `fonts/`. Así la plataforma declara un solo asset, `{ "glob": "**/*", "input": "projects/platform/public" }`, igual que ya hace el widget, y ninguna ruta del código cambia. Es la convención de Angular para archivos públicos.
   - Alternativa: una carpeta `apps/web/brand/` compartida, conservando los cuatro bloques de `angular.json`. Funciona igual, pero se aparta de la convención que ya sigue el widget.

2. **El widget toma la fuente de la carpeta de la plataforma.** Su bloque de `angular.json` pasa de `.brand/fuentes` a `{ "glob": "*.ttf", "input": "projects/platform/public/fonts", "output": "/fonts" }`. Queda una sola copia de la fuente.
   - Alternativa: copiar la fuente en `projects/widget/public/fonts/`. Evita esa referencia entre proyectos, pero duplica 860 KB en git.

3. **`OFL.txt` viaja junto a la fuente** (`public/fonts/OFL.txt`). La licencia OFL de Inter exige incluir la licencia al redistribuir la fuente, y la plataforma la publica.

4. **El `context` de Docker de la web sigue siendo la raíz del repo.** El `Dockerfile` copia `apps/web/...` con rutas desde la raíz. Solo se quitan `COPY identidad identidad` y `pnpm brand:sync`. Cambiar el contexto a `apps/web` obligaría a reescribir todas las rutas del `Dockerfile` sin ganar nada hoy.

## Risks / Trade-offs

- [Algún archivo queda fuera de la salida o en otra ruta] → Después de compilar, comparar el contenido de `dist/platform/browser` y `dist/widget/browser` con el de antes del cambio: los 11 archivos deben estar en las mismas rutas, y además `fonts/OFL.txt`.
- [Queda una referencia escondida a `identidad/`] → Compilar con `identidad/` renombrada temporalmente (`pnpm build` y `docker compose build web`) y buscar `identidad/` en el código y la configuración.
- [Si alguien cambia la identidad, ya no hay una fuente única] → Se acepta: `identidad/` deja de existir y los archivos de `public/` pasan a ser la fuente.
