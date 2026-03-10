# Impresión de apuntes: Markdown → HTML/PDF con Pandoc

Aplicación web contenedorizada para convertir apuntes en Markdown con assets locales (imágenes, fuentes, etc.) usando Pandoc.

## Estado actual del proyecto

La app principal está en `printing-app/` y usa este flujo:

1. Subes una carpeta de assets desde el navegador.
2. Subes el markdown de apuntes.
3. Opcionalmente subes CSS, template y filtros Lua propios.
4. Eliges formato de salida: **HTML** o **PDF**.
5. Indicas solo el **nombre** de salida (sin ruta ni extensión).
6. Descargas el archivo generado.

La salida se guarda internamente en `_outputs/` dentro de la subida temporal del servidor.

## Requisitos

- Docker

## Ejecutar la app

Desde `printing-app/`:

```bash
docker build -t notas-printing-test .
docker run --rm -it -p 8000:8000 notas-printing-test
```

Abrir en navegador:

- `http://localhost:8000`

## Qué soporta

- Markdown con tablas, listas, bloques de código y fórmulas LaTeX.
- Mermaid (filtro `mermaid.lua` integrado).
- Enlaces web en texto plano (`autolink_bare_uris`).
- Normalización de enlaces tipo `www...` a `https://...`.
- Recursos remotos en modo autocontenido con cabeceras HTTP (evita bloqueos comunes de Wikimedia por user-agent).

## Formatos de salida

- **HTML**: ideal para revisar en navegador e imprimir.
- **PDF directo**: generado por Pandoc usando `weasyprint` como motor (`--pdf-engine=weasyprint`).

## Campos de la UI

- **Carpeta de assets**: obligatoria (subida por carpeta).
- **Markdown de apuntes**: obligatorio.
- **Nombre de salida**: sin ruta ni extensión (ej: `tema-1`).
- **Formato**: `HTML` o `PDF`.
- **CSS propio** (opcional).
- **Template propio** (opcional).
- **Filtros Lua propios** (opcional, múltiples).
- Booleanos:
  - TOC
  - Mermaid
  - HTML autocontenido

## Estructura relevante

- `printing-app/app.py`: backend Flask y comando Pandoc.
- `printing-app/index.html`: formulario y flujo de subida/conversión.
- `printing-app/modules/styles.css`: estilos por defecto.
- `printing-app/modules/template.html`: template Pandoc por defecto.
- `printing-app/modules/mermaid.lua`: filtro Mermaid.
- `printing-app/modules/link-normalize.lua`: normalización de enlaces.

## Nota de almacenamiento

Las subidas y salidas se guardan temporalmente en `/tmp/impresion-apuntes-uploads` dentro del contenedor.
