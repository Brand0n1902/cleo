# Proposal

## Why

La carpeta `identidad/` se va a eliminar del repo, pero hoy la web la necesita para compilar: `scripts/sync-brand.mjs` copia de ahí los logos, los favicons, los íconos de la PWA y la fuente Inter cada vez que se ejecuta `pnpm start` o `pnpm build`, y la imagen de Docker copia la carpeta completa. Si se borra sin este cambio, la plataforma y el widget dejan de compilar.

## What Changes

- Los 11 archivos de marca que usan las apps, más la licencia de la fuente (`OFL.txt`, obligatoria al redistribuir Inter), pasan a `apps/web/projects/platform/public/`, la carpeta de archivos públicos de Angular, y quedan versionados en git.
- El widget toma la fuente Inter de esa misma carpeta: queda una sola copia.
- Las URL publicadas no cambian (`/favicon.ico`, `/site.webmanifest`, `/brand/cleo-logo-principal.svg`, `/fonts/Inter-Variable.ttf`, `/widget/fonts/Inter-Variable.ttf`…), así que no se toca ningún componente.
- Se elimina el mecanismo de copia: `scripts/sync-brand.mjs`, el script `brand:sync` y la carpeta temporal `.brand/` (y sus entradas en `.gitignore`, `.prettierignore` y `.dockerignore`).
- La imagen de la web deja de copiar `identidad/`, y el CI de la web deja de dispararse por cambios en `identidad/**`.
- La documentación deja de citar `identidad/` como fuente de los recursos: `docs/diseno.md` §3 y §8, `docs/arquitectura/stack_tecnologico.md`, `.claude/CLAUDE.md`, `.gitignore` y `.dockerignore` (líneas del ZIP). Las reglas de uso del logo que resume `diseno.md` §8 se conservan.

## Fuera de alcance

- **Borrar la carpeta `identidad/`.** Lo hace el usuario; este cambio solo comprueba que todo compila sin ella.
- Lo que hay en `identidad/` y ninguna app usa: el manual en PDF, `README.md` (voz de marca, cómo regenerar), `src/generar.py`, `iconos/`, `redes/` (incluida la portada de la presentación del integrador), `correo/`, `paleta.json` y `tokens.css`. Se pierden del repo al borrar la carpeta, salvo que el usuario los guarde en otro lugar.
- Unificar los colores: siguen en `apps/web/styles/tokens.css`, como hasta hoy.
- Cambiar el estilo o los recursos de la web de demostración (`sandbox/demo-web`), que no usa la marca de Cléo.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

Ninguna. Es una reorganización de archivos y del build: la plataforma y el widget sirven los mismos recursos en las mismas URL (`skip_specs: true`).

## Impact

- `apps/web/angular.json`: los assets de la plataforma pasan a un solo bloque (`projects/platform/public`); el widget apunta su fuente a `projects/platform/public/fonts`.
- `apps/web/package.json`: `start` y `build` sin `brand:sync`.
- `apps/web/Dockerfile`: sin `COPY identidad` ni `brand:sync`.
- `.github/workflows/web.yml`: filtro de rutas sin `identidad/**`.
- Archivos nuevos en git: unos 950 KB (casi todo es la fuente Inter, 860 KB).
- Documentación: `docs/diseno.md`, `docs/arquitectura/stack_tecnologico.md`, `.claude/CLAUDE.md`.
