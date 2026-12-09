# rogelioalcantara.com

Sitio estático en tres idiomas (inglés en la raíz, español en `es/`, francés en `fr/`). GitHub Pages sirve el HTML tal cual: no hay build en el servidor ni CMS.

## Cómo se edita

Todo el contenido vive en `data/`:

| Archivo | Qué contiene |
| --- | --- |
| `data/obra.json` | Escritos, tesis, ponencias y organización académica (un solo archivo para el índice de Escritos y la portada) |
| `data/textos.json` | Todos los textos de las páginas, por idioma (en, es, fr), y los enlaces externos |
| `data/terreno.json` | Proyectos y fotos de Trabajo de campo |
| `data/editorial.json` | Actividades editoriales (revistas, edición) |

Después de editar, regenera las páginas:

```
python3 tools/build.py
```

Sólo necesita Python 3 (sin instalar nada). Escribe los `.html` de los tres idiomas, el `sitemap.xml` y las etiquetas `hreflang`/Open Graph. Los `.html` generados se versionan; no los edites a mano porque el siguiente build los sobrescribe.

### Añadir una obra

Copia una entrada en `data/obra.json` y cambia los campos. `fecha` es `AAAA-MM` (o sólo `AAAA`); `tipo` es `articulo`, `entrevista`, `tesis`, `ponencia` u `organizacion`; opcionales: `dia`, `academico: true`, `direccion` y `pdf` (ruta de un PDF dentro de `assets/pdf/`, que enlaza la entrada). Los títulos no se traducen; `medio`, `lugar` y `nota` pueden ser texto simple o `{ "en": …, "es": …, "fr": … }`.

### Añadir fotos de terreno

1. Procesa cada foto (borra EXIF y GPS, corrige orientación, genera AVIF, WebP y JPG):

   ```
   pip install pillow pillow-heif   # una sola vez
   python3 tools/fotos.py ORIGEN.jpg assets/img/terreno/PROYECTO/001
   ```

2. Añade la foto en `data/terreno.json` (hay un `_ejemplo`) con `"publicar": true` sólo después de revisar rostros, ubicación, fecha y consentimiento.

Nunca subas la foto original al repositorio.

## Editar el contenido desde Notion

El contenido (obras, currículum, editorial, enlaces y algunos textos) se puede editar en las tablas de la página de Notion **«Contenido del sitio · rogelioalcantara.com»**. El diseño no cambia: las tablas solo alimentan los archivos de `data/`.

| Tabla de Notion | Archivo que alimenta |
| --- | --- |
| Obras | `data/obra.json` |
| Editorial | `data/editorial.json` |
| Currículum, Enlaces y Textos | `data/textos.json` (solo esas claves) |

Los ids de las tablas están en `data/notion.json`.

**Sincronizar:**

```
NOTION_TOKEN=secret_xxx python3 tools/notion_sync.py   # trae el contenido de Notion a data/
python3 tools/build.py                                 # regenera las páginas
```

Con `--dry-run` solo muestra qué cambiaría. `python3 tools/test_notion_sync.py` corre las pruebas (no necesita token).

**Sincronización automática:** `.github/workflows/notion-sync.yml` hace lo anterior cada 30 minutos y también a mano (pestaña Actions > Run workflow), y publica en `main` si hubo cambios. Necesita el secreto `NOTION_TOKEN` en GitHub (Settings > Secrets and variables > Actions) y que la página «Contenido del sitio» esté conectada a la integración de Notion. Sin el secreto, el flujo no hace nada.

Cuando Notion es la fuente, los archivos `data/obra.json`, `data/editorial.json` y las claves de `data/textos.json` que alimenta Notion se sobrescriben en cada sincronización: no los edites a mano. Las fotos y los PDF se siguen subiendo al repositorio.

## Estructura

```
index.html, escritos.html, docencia.html, proyectos.html, teatro-politico.html,
editorial.html, trabajo-de-campo.html, acerca.html            → inglés
es/…, fr/…                                                     → mismos archivos
escritos/cartografia-chiapas.html, cv.html                     → redirecciones (rutas antiguas)
assets/style.css      → estilos (modo claro/oscuro incluido)
assets/script.js      → lámpara, correo protegido, filtro de Escritos
assets/fonts/         → EB Garamond y Hanken Grotesk (licencia OFL)
assets/img/           → imágenes ya limpias de metadatos
assets/pdf/           → PDF de textos (p. ej. extracto del mémoire)
assets/cv/            → CV descargable (CV_Rogelio_Alcantara.pdf, el mismo en los tres idiomas)
data/, tools/         → contenido y generador
```

## Previsualizar

```
python3 -m http.server 8000
```

y abre http://localhost:8000.

## Correo

La dirección no aparece en el HTML: va invertida en `data-e` y `assets/script.js` arma el `mailto:` en el navegador. Si el dominio pasa por Cloudflare, su Email Obfuscation añade otra capa.

## Publicación

GitHub Pages, rama `main`, carpeta raíz. El dominio está en `CNAME`.

## El CV descargable

El botón «descargar cv» de la página de currículum baja `assets/cv/CV_Rogelio_Alcantara.pdf`, el mismo archivo en los tres idiomas. Para actualizarlo, reemplaza ese archivo por el nuevo (con el mismo nombre) y sube el cambio. La ruta está en `RUTA_CV`, dentro de `tools/build.py`.
