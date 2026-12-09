#!/usr/bin/env python3
"""Actualiza data/*.json a partir de las tablas de Notion.

Uso:
    NOTION_TOKEN=secret_xxx python3 tools/notion_sync.py          # sincroniza
    NOTION_TOKEN=secret_xxx python3 tools/notion_sync.py --dry-run  # sólo muestra qué cambiaría
    python3 tools/notion_sync.py --fixture filas.json              # lee filas de un archivo (pruebas)

Después hay que correr `python3 tools/build.py` para regenerar las páginas.

Sin dependencias: sólo la biblioteca estándar de Python 3.8+.
Los ids de las tablas están en data/notion.json.

Qué escribe:
    data/obra.json       <- tabla Obras
    data/editorial.json  <- tabla Editorial
    data/textos.json     <- tablas Currículum, Enlaces y Textos (sólo esas claves;
                            el resto del archivo no se toca)
"""
import argparse
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(RAIZ, "data")
API = "https://api.notion.com/v1"
VERSION = "2022-06-28"

TIPOS = {"Artículo": "articulo", "Entrevista": "entrevista", "Tesis": "tesis",
         "Ponencia": "ponencia", "Organización": "organizacion"}
SECCIONES_CV = {"Formación": "formacion", "Trayectoria": "trayectoria"}
IDIOMAS = ("en", "es", "fr")

# Clave de la tabla Textos -> (sección de textos.json, campo). El idioma va en medio:
# textos[seccion][idioma][campo].
CLAVES_TEXTOS = {
    "inicio.frase": ("inicio", "frase"),
    "acerca.frase": ("acerca", "frase"),
    "contacto.texto": ("comun", "contacto_texto"),
    "cv.areas": ("cv", "areas_texto"),
}
for _k in ("escritos", "docencia", "proyectos", "teatro", "editorial", "terreno", "acerca", "contacto"):
    CLAVES_TEXTOS[f"nav.{_k}"] = ("nav", _k)
for _k in ("docencia", "proyectos", "teatro", "editorial"):
    CLAVES_TEXTOS[f"preparacion.{_k}"] = ("secciones_en_preparacion", _k)


class ErrorDeSincronizacion(Exception):
    pass


# ---------------------------------------------------------------- lectura de propiedades

def _rich(partes):
    """Texto de un campo de Notion. Las cursivas vuelven a ser *asteriscos*."""
    salida = []
    for p in partes or []:
        t = p.get("plain_text", "")
        if t.strip() and (p.get("annotations") or {}).get("italic"):
            t = f"*{t}*"
        salida.append(t)
    return "".join(salida).strip()


def texto(props, nombre):
    p = props.get(nombre) or {}
    tipo = p.get("type")
    if tipo == "title":
        return _rich(p.get("title"))
    if tipo == "rich_text":
        return _rich(p.get("rich_text"))
    if tipo == "url":
        return (p.get("url") or "").strip()
    if tipo == "select":
        return (p.get("select") or {}).get("name") or ""
    return ""


def casilla(props, nombre):
    return bool((props.get(nombre) or {}).get("checkbox"))


def numero(props, nombre, defecto=0):
    n = (props.get(nombre) or {}).get("number")
    return defecto if n is None else n


def fecha_inicio(props, nombre):
    return ((props.get(nombre) or {}).get("date") or {}).get("start") or ""


def cursivas(s):
    """Escapa HTML y convierte *texto* en <i>texto</i> (las notas admiten cursivas)."""
    return re.sub(r"\*([^*]+)\*", r"<i>\1</i>", html.escape(s, quote=False))


def trilingue(base, en, fr, formato=lambda s: s):
    """Un texto simple si EN y FR están vacíos; si no, {en, es, fr}."""
    if not base and not en and not fr:
        return None
    if not en and not fr:
        return formato(base)
    return {"en": formato(en or base), "es": formato(base), "fr": formato(fr or base)}


def poner(d, clave, valor):
    if valor not in (None, "", False):
        d[clave] = valor


def publicadas(filas):
    return [f for f in filas if casilla(f.get("properties", {}), "Publicar")]


# ---------------------------------------------------------------- conversiones

def convertir_obras(filas, avisos):
    obras = []
    for fila in publicadas(filas):
        p = fila["properties"]
        titulo = texto(p, "Título")
        if not titulo:
            avisos.append("Obras: una fila publicada no tiene título; se omite.")
            continue
        tipo_notion = texto(p, "Tipo")
        if tipo_notion not in TIPOS:
            raise ErrorDeSincronizacion(f"Obras: «{titulo}» tiene el tipo «{tipo_notion}», que no existe.")
        inicio = fecha_inicio(p, "Fecha")
        if not re.match(r"^\d{4}-\d{2}-\d{2}", inicio):
            raise ErrorDeSincronizacion(f"Obras: «{titulo}» no tiene fecha.")
        anio, mes, dia = inicio[:4], inicio[5:7], int(inicio[8:10])
        precision = texto(p, "Precisión") or "Mes"
        item = {}
        if precision == "Año":
            item["fecha"] = anio
        else:
            item["fecha"] = f"{anio}-{mes}"
            if precision == "Día":
                item["dia"] = dia
        poner(item, "fecha_texto", texto(p, "Texto de fecha"))
        item["tipo"] = TIPOS[tipo_notion]
        if casilla(p, "Académico"):
            item["academico"] = True
        item["titulo"] = titulo
        item["idioma"] = texto(p, "Idioma") or "es"
        poner(item, "medio", trilingue(texto(p, "Medio"), texto(p, "Medio EN"), texto(p, "Medio FR")))
        poner(item, "lugar", trilingue(texto(p, "Lugar"), texto(p, "Lugar EN"), texto(p, "Lugar FR")))
        poner(item, "nota", trilingue(texto(p, "Nota"), texto(p, "Nota EN"), texto(p, "Nota FR"), cursivas))
        poner(item, "direccion", texto(p, "Dirección"))
        poner(item, "url", texto(p, "Enlace"))
        poner(item, "doi", texto(p, "DOI"))
        poner(item, "pdf", texto(p, "PDF"))
        obras.append(item)
    if not obras:
        raise ErrorDeSincronizacion("Obras: no hay ninguna fila publicada; no se toca nada para no borrar el sitio.")
    # Más reciente primero. Notion no garantiza el orden de las filas, así que se desempata
    # siempre igual (día, tipo, título): si no, cada sincronización podría reordenar el sitio.
    obras.sort(key=lambda i: i["titulo"])
    obras.sort(key=lambda i: i["tipo"])
    obras.sort(key=lambda i: i.get("dia", 0), reverse=True)
    obras.sort(key=lambda i: i["fecha"], reverse=True)
    return obras


def convertir_editorial(filas, avisos):
    proyectos = []
    for fila in publicadas(filas):
        p = fila["properties"]
        titulo = texto(p, "Título")
        if not titulo:
            avisos.append("Editorial: una fila publicada no tiene título; se omite.")
            continue
        item = {"id": re.sub(r"[^a-z0-9]+", "-", titulo.lower()).strip("-"), "titulo": titulo,
                "desde": texto(p, "Desde")}
        poner(item, "hasta", texto(p, "Hasta"))
        poner(item, "rol", trilingue(texto(p, "Rol"), texto(p, "Rol EN"), texto(p, "Rol FR")))
        poner(item, "descripcion", trilingue(texto(p, "Descripción"), texto(p, "Descripción EN"),
                                             texto(p, "Descripción FR")))
        poner(item, "url", texto(p, "Enlace"))
        if "rol" not in item:
            item["rol"] = ""
        if "descripcion" not in item:
            item["descripcion"] = ""
        proyectos.append(item)
    proyectos.sort(key=lambda p: p["titulo"])
    proyectos.sort(key=lambda p: p["desde"], reverse=True)
    return proyectos


def convertir_curriculum(filas, avisos):
    """-> {idioma: {formacion: [[cargo, organización]], trayectoria: [...]}}"""
    por_seccion = {"formacion": [], "trayectoria": []}
    for fila in publicadas(filas):
        p = fila["properties"]
        seccion = SECCIONES_CV.get(texto(p, "Sección"))
        cargo = texto(p, "Cargo")
        if not seccion or not cargo:
            avisos.append("Currículum: una fila publicada no tiene sección o cargo; se omite.")
            continue
        por_seccion[seccion].append((numero(p, "Orden"), cargo, texto(p, "Cargo EN"), texto(p, "Cargo FR"),
                                     texto(p, "Organización"), texto(p, "Organización EN"),
                                     texto(p, "Organización FR")))
    salida = {l: {} for l in IDIOMAS}
    for seccion, filas_s in por_seccion.items():
        filas_s.sort(key=lambda f: f[1])  # desempate estable por cargo
        filas_s.sort(key=lambda f: f[0])
        for _, cargo, cargo_en, cargo_fr, org, org_en, org_fr in filas_s:
            salida["es"].setdefault(seccion, []).append([cargo, org])
            salida["en"].setdefault(seccion, []).append([cargo_en or cargo, org_en or org])
            salida["fr"].setdefault(seccion, []).append([cargo_fr or cargo, org_fr or org])
    return salida


def convertir_enlaces(filas, avisos):
    """-> (newsletters, perfiles, correo_invertido o None)"""
    substacks, perfiles, correo = [], [], None
    for fila in publicadas(filas):
        p = fila["properties"]
        nombre, grupo, direccion = texto(p, "Nombre"), texto(p, "Grupo"), texto(p, "Dirección")
        orden = numero(p, "Orden")
        if grupo == "Correo":
            if direccion:
                correo = direccion[::-1]
        elif grupo == "Substack" and nombre:
            substacks.append((orden, {"nombre": nombre, "url": direccion or f"TODO: falta la URL de {nombre}"}))
        elif grupo == "Perfil" and nombre:
            icono = texto(p, "Icono")
            if not icono:
                avisos.append(f"Enlaces: «{nombre}» es un perfil sin icono; se omite.")
                continue
            perfiles.append((orden, {"nombre": nombre, "icono": icono,
                                     "url": direccion or f"TODO: falta la URL de {nombre}"}))
        else:
            avisos.append(f"Enlaces: la fila «{nombre}» no tiene un grupo válido; se omite.")
    substacks.sort(key=lambda x: x[1]["nombre"])
    perfiles.sort(key=lambda x: x[1]["nombre"])
    substacks.sort(key=lambda x: x[0])
    perfiles.sort(key=lambda x: x[0])
    if not substacks and not perfiles:
        raise ErrorDeSincronizacion("Enlaces: no hay ninguna fila publicada; no se toca nada.")
    return [x for _, x in substacks], [x for _, x in perfiles], correo


def convertir_textos(filas, avisos):
    """-> {(sección, idioma, campo): texto}"""
    salida = {}
    for fila in filas:
        p = fila["properties"]
        clave = texto(p, "Clave")
        if clave not in CLAVES_TEXTOS:
            if clave:
                avisos.append(f"Textos: la clave «{clave}» no existe; se omite.")
            continue
        seccion, campo = CLAVES_TEXTOS[clave]
        for idioma, columna in (("es", "ES"), ("en", "EN"), ("fr", "FR")):
            valor = texto(p, columna)
            if valor:
                salida[(seccion, idioma, campo)] = valor
    return salida


# ---------------------------------------------------------------- aplicar a data/

def volcar(obj):
    return json.dumps(obj, ensure_ascii=False, indent=2) + "\n"


def leer_json(nombre):
    with open(os.path.join(DATA, nombre), encoding="utf-8") as f:
        return json.load(f)


def calcular(filas_por_tabla):
    """Devuelve ({archivo: texto nuevo}, avisos)."""
    avisos = []
    nuevos = {}

    obras = convertir_obras(filas_por_tabla["obras"], avisos)
    nuevos["obra.json"] = volcar({
        "_instrucciones": "Generado desde la tabla Obras de Notion (python3 tools/notion_sync.py). "
                          "No lo edites a mano: la próxima sincronización lo sobrescribe.",
        "obra": obras})

    proyectos = convertir_editorial(filas_por_tabla["editorial"], avisos)
    nuevos["editorial.json"] = volcar({
        "_instrucciones": "Generado desde la tabla Editorial de Notion (python3 tools/notion_sync.py). "
                          "No lo edites a mano: la próxima sincronización lo sobrescribe.",
        "proyectos": proyectos})

    textos = leer_json("textos.json")
    for (seccion, idioma, campo), valor in convertir_textos(filas_por_tabla["textos"], avisos).items():
        textos.setdefault(seccion, {}).setdefault(idioma, {})[campo] = valor

    lineas = convertir_curriculum(filas_por_tabla["curriculum"], avisos)
    for idioma in IDIOMAS:
        if lineas[idioma]:
            textos["cv"][idioma]["lineas"] = lineas[idioma]

    substacks, perfiles, correo = convertir_enlaces(filas_por_tabla["enlaces"], avisos)
    textos["enlaces"]["newsletters"] = substacks
    textos["enlaces"]["perfiles"] = perfiles
    if correo:
        textos["enlaces"]["correo_invertido"] = correo
    nuevos["textos.json"] = volcar(textos)
    return nuevos, avisos


# ---------------------------------------------------------------- Notion

def consultar(token, id_tabla):
    filas, cursor = [], None
    while True:
        cuerpo = {"page_size": 100}
        if cursor:
            cuerpo["start_cursor"] = cursor
        pedido = urllib.request.Request(
            f"{API}/databases/{id_tabla}/query", data=json.dumps(cuerpo).encode(), method="POST",
            headers={"Authorization": f"Bearer {token}", "Notion-Version": VERSION,
                     "Content-Type": "application/json"})
        for intento in range(4):
            try:
                with urllib.request.urlopen(pedido, timeout=30) as r:
                    resp = json.load(r)
                break
            except urllib.error.HTTPError as e:
                detalle = e.read().decode("utf-8", "replace")[:300]
                if e.code == 429 and intento < 3:
                    time.sleep(float(e.headers.get("Retry-After", "2")))
                    continue
                if e.code in (401, 403, 404):
                    raise ErrorDeSincronizacion(
                        f"Notion respondió {e.code}. Revisa el token y que la página «Contenido del sitio» "
                        f"esté conectada a la integración. Detalle: {detalle}")
                raise ErrorDeSincronizacion(f"Notion respondió {e.code}: {detalle}")
            except urllib.error.URLError as e:
                if intento < 3:
                    time.sleep(2 * (intento + 1))
                    continue
                raise ErrorDeSincronizacion(f"No se pudo conectar con Notion: {e.reason}")
        filas.extend(resp.get("results", []))
        if not resp.get("has_more"):
            return filas
        cursor = resp.get("next_cursor")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true", help="muestra qué cambiaría y no escribe nada")
    ap.add_argument("--fixture", help="lee las filas de este JSON en vez de Notion")
    args = ap.parse_args()
    try:
        if args.fixture:
            with open(args.fixture, encoding="utf-8") as f:
                filas = json.load(f)
        else:
            token = os.environ.get("NOTION_TOKEN", "").strip()
            if not token:
                raise ErrorDeSincronizacion("Falta la variable NOTION_TOKEN.")
            ids = leer_json("notion.json")["tablas"]
            filas = {nombre: consultar(token, id_tabla) for nombre, id_tabla in ids.items()}
        nuevos, avisos = calcular(filas)
    except ErrorDeSincronizacion as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1

    cambios = 0
    for nombre, contenido in nuevos.items():
        ruta = os.path.join(DATA, nombre)
        with open(ruta, encoding="utf-8") as f:
            igual = f.read() == contenido
        if igual:
            print(f"  sin cambios  data/{nombre}")
            continue
        cambios += 1
        print(f"  {'cambiaría' if args.dry_run else 'actualizado'}  data/{nombre}")
        if not args.dry_run:
            with open(ruta, "w", encoding="utf-8") as f:
                f.write(contenido)
    for a in avisos:
        print(f"AVISO: {a}")
    print(f"{cambios} archivo(s) con cambios." if cambios else "Todo al día.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
