# Tasks

## 1. Línea base

- [x] 1.1 Compilar la web como está (`pnpm build` en `apps/web`) y guardar en el scratchpad la lista de archivos de marca de `dist/platform/browser` y `dist/widget/browser` (favicons, manifiesto, íconos, `brand/`, `fonts/`). Verificación: la lista tiene los 11 archivos de la plataforma y la fuente del widget.

## 2. Archivos de marca dentro de la plataforma

- [x] 2.1 Crear `apps/web/projects/platform/public/` y copiar desde `identidad/` con la estructura que se publica: en la raíz `favicon.ico`, `favicon.svg`, `favicon-32x32.png`, `apple-touch-icon.png`, `site.webmanifest`, `icon-192.png`, `icon-512.png` e `icon-maskable-512.png`; en `brand/` los dos logos; en `fonts/` `Inter-Variable.ttf` y `OFL.txt`. Verificación: `cmp` de cada archivo contra su original en `identidad/` sin diferencias.
- [x] 2.2 En `apps/web/angular.json`, reemplazar los cuatro bloques `.brand/*` de la plataforma por `{ "glob": "**/*", "input": "projects/platform/public" }`, y el bloque de la fuente del widget por `{ "glob": "*.ttf", "input": "projects/platform/public/fonts", "output": "/fonts" }`. Verificación: `grep -n "\.brand" apps/web/angular.json` no devuelve nada.

## 3. Quitar la copia desde `identidad/`

- [x] 3.1 Borrar `apps/web/scripts/sync-brand.mjs` (y la carpeta `scripts/` si queda vacía) y el script `brand:sync`; `start` y `build` quedan sin `pnpm brand:sync &&`. Verificación: `grep -rn "brand:sync\|sync-brand" apps/web --exclude-dir=node_modules` no devuelve nada.
- [x] 3.2 Borrar `apps/web/.brand/` y sus entradas en `apps/web/.gitignore`, `apps/web/.prettierignore` y `.dockerignore`. Verificación: `grep -rn "\.brand" apps/web/.gitignore apps/web/.prettierignore .dockerignore` no devuelve nada.
- [x] 3.3 En `apps/web/Dockerfile`, quitar `COPY identidad identidad` y `pnpm brand:sync`, y actualizar el comentario de la primera línea. En `.github/workflows/web.yml`, quitar `identidad/**` de los dos filtros de rutas. En `.gitignore` y `.dockerignore`, quitar las líneas del ZIP de `identidad/`. Verificación: `grep -rn "identidad" apps/web/Dockerfile .github .gitignore .dockerignore` no devuelve nada.

## 4. Documentación

- [x] 4.1 `docs/diseno.md`: en §3, la fuente se sirve desde `apps/web/projects/platform/public/fonts/`; en §8, la tabla lista solo los recursos que están en `public/` con su ruta, se conservan las reglas de uso del logo y se quitan las menciones al manual, a `identidad/web/tokens.css` y a la inclusión desde `identidad/` en `angular.json`. Verificación: `grep -n "identidad/" docs/diseno.md` no devuelve nada.
- [x] 4.2 `docs/arquitectura/stack_tecnologico.md` (árbol de carpetas: sin `scripts/sync-brand.mjs` ni `identidad/`, con `projects/platform/public/`) y `.claude/CLAUDE.md` (estructura planificada sin `identidad/`, fila de `diseno.md` sin «recursos de `identidad/`» y sin la fila de `identidad/README.md`). Verificación: `grep -rn "identidad/" docs .claude/CLAUDE.md README.md` no devuelve nada fuera de `openspec/changes/archive/`.

## 5. Verificación sin `identidad/`

- [x] 5.1 Renombrar temporalmente `identidad/` (por ejemplo, a `../identidad.bak`), ejecutar `pnpm lint`, `pnpm test` y `pnpm build` en `apps/web`, y comparar los archivos de marca de `dist/` con la línea base de 1.1. Verificación: todo pasa y los archivos están en las mismas rutas, más `fonts/OFL.txt` en la plataforma.
- [x] 5.2 Con `identidad/` todavía renombrada, `docker compose up -d --build web` y comprobar con `curl` que `http://localhost:8080/favicon.svg`, `/site.webmanifest`, `/brand/cleo-logo-principal.svg`, `/fonts/Inter-Variable.ttf` y `/widget/fonts/Inter-Variable.ttf` responden 200. Después, devolver `identidad/` a su lugar: borrarla le corresponde al usuario. Verificación: los cinco `curl` devuelven 200.
- [x] 5.3 Marcar en `docs/plan_m2.md` §7 la fila «Recursos de marca dentro de la web (`brand-assets-in-web`)» como ✅. Verificación: la fila existe y está marcada.
