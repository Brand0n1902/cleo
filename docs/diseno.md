# Cléo — Sistema de diseño

> Aplica a la **plataforma** y al **widget**. Minimalista, con paleta azul, celeste y blanco; en la vista oscura, negro en lugar de blanco.
> Contrastes verificados con la fórmula de WCAG 2.1 (2026-12-03). Implementación en Tailwind v4: `arquitectura/stack_tecnologico.md` §2.4.

## 1. Principios

1. **Un solo color de acción.** El azul se usa solo para lo que se puede tocar (botones principales, enlaces) y para el foco. Si todo es azul, nada destaca.
2. **El celeste resalta, no habla.** Fondos de selección, etiquetas informativas, la burbuja del asesor humano. En la vista clara nunca es color de texto.
3. **Fondos planos.** Sin gradientes, texturas ni ilustraciones. Sombras solo en lo que flota (panel del widget, modales, menús); en la vista oscura, bordes en lugar de sombras.
4. **Mucho aire.** Espaciado en múltiplos de 4 px; una idea por bloque.
5. **Una tipografía, dos pesos.** Inter 400 para el texto, 600 para títulos y énfasis.
6. **Íconos de línea**, sin emoji.
7. **Movimiento discreto.** Transiciones de 150–200 ms; nada se mueve si el usuario pidió reducir el movimiento.
8. **Accesible por defecto.** Textos con contraste ≥ 4.5:1, bordes de campos y foco ≥ 3:1, objetivos táctiles de al menos 44 px.

## 2. Paleta

### 2.1 Vista clara

| Token | Valor | Uso | Contraste |
|---|---|---|---|
| `bg` | `#FFFFFF` | Fondo general | — |
| `surface` | `#F4F7FB` | Tarjetas, burbuja de Cléo, paneles secundarios | — |
| `border` | `#E2E8F0` | Divisores decorativos | — |
| `border-strong` | `#8492A6` | Borde de campos de formulario | 3.2:1 sobre `bg` ✔ |
| `text` | `#0B1220` | Texto principal | 18.7:1 ✔ |
| `text-muted` | `#475569` | Texto secundario, metadatos | 7.6:1 sobre `bg`, 7.1:1 sobre `surface` ✔ |
| `primary` | `#1D4ED8` | Botón principal, enlaces, anillo de foco, burbuja del cliente | Blanco sobre él 6.7:1 ✔ · como texto sobre blanco 6.7:1 ✔ |
| `primary-hover` | `#1E40AF` | Hover y presionado | Blanco sobre él 8.7:1 ✔ |
| `on-primary` | `#FFFFFF` | Texto sobre `primary` | — |
| `accent` | `#38BDF8` | **Solo decorativo**: puntos de estado, detalles de marca | 2.1:1 sobre blanco ✘ (nunca como texto) |
| `accent-soft` | `#E0F2FE` | Fondo de selección, etiqueta informativa, burbuja del asesor | — |
| `on-accent-soft` | `#075985` | Texto sobre `accent-soft` | 6.6:1 ✔ |

### 2.2 Vista oscura

| Token | Valor | Uso | Contraste |
|---|---|---|---|
| `bg` | `#000000` | Fondo general (negro, en lugar del blanco) | — |
| `surface` | `#141414` | Tarjetas, burbuja de Cléo | — |
| `border` | `#262626` | Divisores decorativos | — |
| `border-strong` | `#5F5F68` | Borde de campos | 3.3:1 sobre `bg` ✔ |
| `text` | `#F5F7FA` | Texto principal | 19.6:1 sobre `bg`, 17.2:1 sobre `surface` ✔ |
| `text-muted` | `#A1A1AA` | Texto secundario | 8.2:1 sobre `bg`, 7.2:1 sobre `surface` ✔ |
| `primary` | `#2563EB` | Botón principal, burbuja del cliente | Blanco sobre él 5.2:1 ✔ |
| `primary-hover` | `#1D4ED8` | Hover y presionado | Blanco sobre él 6.7:1 ✔ |
| `link` | `#60A5FA` | Enlaces y anillo de foco | 8.3:1 sobre `bg` ✔ |
| `on-primary` | `#FFFFFF` | Texto sobre `primary` | — |
| `accent` | `#38BDF8` | Decorativo; en oscuro también puede ser texto | 9.8:1 sobre `bg` ✔ |
| `accent-soft` | `#082F49` | Fondo de selección, burbuja del asesor | — |
| `on-accent-soft` | `#7DD3FC` | Texto sobre `accent-soft` | 8.3:1 ✔ |

### 2.3 Estados (uso mínimo)

Solo para comunicar estado, nunca como decoración. Siempre acompañados de texto o ícono: el color nunca es la única señal.

| Estado | Clara | Oscura | Ejemplo |
|---|---|---|---|
| Éxito | `#15803D` (5.0:1) | `#4ADE80` (12.1:1) | Acuerdo registrado, deuda pagada |
| Advertencia | `#B45309` (5.0:1) | `#FBBF24` (12.6:1) | Campaña por vencer |
| Error | `#B91C1C` (6.5:1) | `#F87171` (7.6:1) | Fallo al enviar, deuda judicial |

## 3. Tipografía

| Rol | Tamaño / interlineado | Peso |
|---|---|---|
| Título de pantalla | 24 / 32 px | 600 |
| Título de sección | 18 / 28 px | 600 |
| Texto | 16 / 24 px | 400 |
| Texto secundario | 14 / 20 px | 400 |
| Etiqueta / metadato | 12 / 16 px | 600 |
| Monto destacado | 28 / 36 px, cifras tabulares | 600 |

- Familia: **Inter**, servida desde los archivos de Cléo (`apps/web/projects/platform/public/fonts/Inter-Variable.ttf`, licencia OFL), no desde Google Fonts: la CSP de muchas empresas bloquearía la fuente externa en el widget. `font-variant-numeric: tabular-nums` en montos y tablas.
- En el widget, los tamaños van en px (no en rem) para no heredar el tamaño base de la web de la empresa.

## 4. Forma y espacio

| Elemento | Valor |
|---|---|
| Escala de espaciado | 4 · 8 · 12 · 16 · 24 · 32 · 48 px |
| Radio | 10 px en botones y campos · 12 px en tarjetas · 16 px en burbujas y en el panel del widget |
| Borde | 1 px |
| Sombra (solo elementos flotantes, vista clara) | `0 8px 24px rgb(11 18 32 / 0.08)` |
| Objetivo táctil mínimo | 44 × 44 px |
| Íconos | Lucide, trazo de 1.5 px, 20 px |
| Foco | Anillo de 2 px en `primary` (clara) o `link` (oscura), con 2 px de separación |

## 5. Componentes clave

### 5.1 Burbujas del chat (widget y plataforma)

| Autor | Fondo | Texto | Alineación |
|---|---|---|---|
| Cliente | `primary` | `on-primary` | Derecha |
| Cléo | `surface` | `text` | Izquierda |
| Asesor humano | `accent-soft` | `on-accent-soft` | Izquierda, con la etiqueta «Asesor · {nombre}» |
| Sistema («Un asesor continuará este chat…») | Sin fondo | `text-muted`, centrado | Centro |

Un mensaje de Cléo con varios párrafos (separados por una línea en blanco) se muestra en una burbuja por párrafo, para que las respuestas largas, como el resumen de un acuerdo, se lean en el celular. Los mensajes del asesor y del sistema no se parten.

**El cliente siempre sabe si le responde Cléo o una persona**: la burbuja del asesor tiene otro color y una etiqueta. Es una regla de transparencia, no solo estética.

### 5.2 Botones

| Tipo | Clara | Oscura |
|---|---|---|
| Principal | Fondo `primary`, texto blanco | Fondo `primary`, texto blanco |
| Secundario | Fondo transparente, borde `border-strong`, texto `text` | Igual, con los tokens oscuros |
| Texto | Sin fondo, texto `primary` | Sin fondo, texto `link` |

Una sola acción principal por pantalla.

### 5.3 Plataforma

- **Celular:** una vista a la vez (bandeja → conversación → ficha), barra superior con título y acción, navegación inferior.
- **Escritorio:** tres columnas (bandeja 320 px · conversación flexible · ficha 360 px), separadas por `border`, sin sombras.
- **Bandeja:** cada caso en una fila con nombre visible, motivo y tiempo de espera; el seleccionado con fondo `accent-soft`.
- **Ficha del cliente:** montos con la tipografía de monto destacado; estados con color de estado + texto.

### 5.4 Superficies de vidrio (login e inicio)

El formulario del login y las tarjetas de `/inicio` usan la receta «vidrio con reflejo». El fondo de la pantalla sigue plano; el efecto está en la propia superficie. Ninguna otra pantalla la usa.

| Parte | Clara | Oscura |
|---|---|---|
| Relleno | `accent-soft` al 40 % | `accent-soft` al 40 % |
| Borde | `accent` al 25 % | `accent` al 25 % |
| Filo de luz (1 px en el borde superior interno) | blanco al 70 % | blanco al 10 % |
| Sombra | La de elemento flotante (§4) | Ninguna: solo el borde |

- **Tarjetas del inicio:** al pasar el mouse, relleno al 70 % y borde al 40 %, con la transición de §1.7. El recuadro del ícono va sobre `bg`: en `accent-soft` se perdería sobre el relleno.
- **Formulario del login:** sin estado hover. Los campos y el mensaje de error van sobre `bg` sólido, para que el borde de los campos mantenga 3:1.
- **Luz detrás del logo (solo login):** un resplandor `accent` difuso, más angosto que el logo, detrás de él. El archivo del logo no se toca (§8).

En Tailwind: `border-accent/25 bg-accent-soft/40 inset-shadow-2xs inset-shadow-white/70 dark:inset-shadow-white/10`, más la sombra de §4 con `dark:shadow-none`.

## 6. Modo claro y oscuro

| Dónde | Comportamiento |
|---|---|
| Plataforma | Sigue al sistema (`prefers-color-scheme`) y tiene un selector manual (claro · oscuro · sistema) que se recuerda en el navegador |
| Widget | Sigue al sistema del visitante |

## 7. Widget y la marca de cada empresa

- Por defecto, el widget usa la paleta de Cléo.
- Cada empresa puede cambiar **solo el color principal** (`widget.theme.primary` en su configuración). Al cargar la configuración, Cléo comprueba que el texto blanco sobre ese color tenga al menos 4.5:1; si no, usa el azul de Cléo y lo registra en el log.
- Un aviso discreto «con Cléo» en el pie del panel.

## 8. Identidad visual y recursos

La identidad es el sistema **Acento v1.0**. Los archivos de marca que usan las apps viven en `apps/web/projects/platform/public/`, con la misma estructura con la que se publican. Esa carpeta es su **fuente única**: no hay otras copias en el repo.

| Dónde | Recurso (en `projects/platform/public/`) |
|---|---|
| Pestaña del navegador (plataforma) | `favicon.svg`, `favicon.ico`, `favicon-32x32.png`, `apple-touch-icon.png` |
| PWA (instalación) | `site.webmanifest` con `icon-192.png`, `icon-512.png` e `icon-maskable-512.png` |
| Login y barra de la plataforma | `brand/cleo-logo-principal.svg` (claro) · `brand/cleo-logo-inverso.svg` (oscuro) |
| Fuente de la plataforma y del widget | `fonts/Inter-Variable.ttf`, con su licencia `fonts/OFL.txt` |

El widget dibuja su burbuja y el avatar de Cléo con SVG en línea, y toma la fuente de esa misma carpeta (`angular.json`).

Reglas que afectan a la interfaz:
- En el **logo**, la marca es *cléo* en minúsculas. En los **textos** (documentación, interfaz, respuestas del bot), la marca es **Cléo**, siempre con acento.
- El logo (solo el nombre) se usa desde 96 px de ancho visible. Por debajo, el símbolo (24 px o más). A 16 px, el favicon con fondo celeste.
- Espacio libre alrededor del logo: al menos el 25 % de su altura.
- No deformar, recolorear, quitar el acento, agregar sombras ni degradados. Una luz difusa detrás del logo, sin modificar el archivo, no cuenta como sombra; solo se usa en el login (§5.4).
- Los colores de la marca son los de §2; en las apps se usan como tokens de Tailwind (§9).

## 9. Tokens para Tailwind v4

```css
@import "tailwindcss";

@theme {
  --font-sans: "Inter", ui-sans-serif, system-ui, sans-serif;
  --color-bg: #FFFFFF;
  --color-surface: #F4F7FB;
  --color-border: #E2E8F0;
  --color-border-strong: #8492A6;
  --color-text: #0B1220;
  --color-text-muted: #475569;
  --color-primary: #1D4ED8;
  --color-primary-hover: #1E40AF;
  --color-link: #1D4ED8;
  --color-accent: #38BDF8;
  --color-accent-soft: #E0F2FE;
  --color-on-accent-soft: #075985;
  --color-success: #15803D;
  --color-warning: #B45309;
  --color-danger: #B91C1C;
}

@custom-variant dark (&:where(.dark, .dark *));

.dark {
  --color-bg: #000000;
  --color-surface: #141414;
  --color-border: #262626;
  --color-border-strong: #5F5F68;
  --color-text: #F5F7FA;
  --color-text-muted: #A1A1AA;
  --color-primary: #2563EB;
  --color-primary-hover: #1D4ED8;
  --color-link: #60A5FA;
  --color-accent-soft: #082F49;
  --color-on-accent-soft: #7DD3FC;
  --color-success: #4ADE80;
  --color-warning: #FBBF24;
  --color-danger: #F87171;
}
```

La clase `.dark` la pone cada app según §6. Los componentes usan los tokens (`bg-surface`, `text-text-muted`, `bg-primary`), nunca valores sueltos. Así, el modo oscuro y el color de cada empresa cambian en un solo lugar.
