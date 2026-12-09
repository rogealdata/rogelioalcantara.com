#!/usr/bin/env python3
"""Pruebas de tools/notion_sync.py: python3 tools/test_notion_sync.py

Toman el contenido actual de data/*.json, lo convierten en filas con la forma que devuelve la API
de Notion, corren la sincronización y comprueban que sale lo mismo en los tres idiomas.
Estas mismas funciones sirven para llenar las tablas de Notion la primera vez.
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import notion_sync as ns  # noqa: E402

TIPO_NOTION = {v: k for k, v in ns.TIPOS.items()}
SECCION_NOTION = {v: k for k, v in ns.SECCIONES_CV.items()}

ESQUEMAS = {
    "obras": {"Título": "title", "Tipo": "select", "Fecha": "date", "Precisión": "select",
              "Texto de fecha": "rich_text", "Idioma": "select", "Medio": "rich_text", "Medio EN": "rich_text",
              "Medio FR": "rich_text", "Lugar": "rich_text", "Lugar EN": "rich_text", "Lugar FR": "rich_text",
              "Nota": "rich_text", "Nota EN": "rich_text", "Nota FR": "rich_text", "Enlace": "url",
              "DOI": "rich_text", "PDF": "rich_text", "Dirección": "rich_text", "Académico": "checkbox",
              "Publicar": "checkbox"},
    "curriculum": {"Cargo": "title", "Cargo EN": "rich_text", "Cargo FR": "rich_text", "Sección": "select",
                   "Organización": "rich_text", "Organización EN": "rich_text", "Organización FR": "rich_text",
                   "Orden": "number", "Publicar": "checkbox"},
    "editorial": {"Título": "title", "Desde": "rich_text", "Hasta": "rich_text", "Rol": "rich_text",
                  "Rol EN": "rich_text", "Rol FR": "rich_text", "Descripción": "rich_text",
                  "Descripción EN": "rich_text", "Descripción FR": "rich_text", "Enlace": "url",
                  "Publicar": "checkbox"},
    "enlaces": {"Nombre": "title", "Grupo": "select", "Dirección": "rich_text", "Icono": "select",
                "Orden": "number", "Publicar": "checkbox"},
    "textos": {"Clave": "title", "ES": "rich_text", "EN": "rich_text", "FR": "rich_text",
               "Dónde se ve": "rich_text"},
}

DONDE = {
    "inicio.frase": "Portada: la frase junto a tu foto",
    "acerca.frase": "Currículum: la frase junto a tu foto",
    "contacto.texto": "Pie de página: el texto de la tarjeta de contacto",
    "cv.areas": "Currículum: las áreas, separadas con ·",
    "nav.escritos": "Menú", "nav.docencia": "Menú", "nav.proyectos": "Menú", "nav.teatro": "Menú",
    "nav.editorial": "Menú", "nav.terreno": "Menú", "nav.acerca": "Menú", "nav.contacto": "Menú",
    "preparacion.docencia": "Página de docencia: la frase bajo el título",
    "preparacion.proyectos": "Página de proyectos: la frase bajo el título",
    "preparacion.teatro": "Página de teatro: la frase bajo el título",
    "preparacion.editorial": "Página de editorial: la frase bajo el título",
}
ORDEN_TEXTOS = list(DONDE)


# ---------------------------------------------------------------- data/*.json -> filas canónicas

def _tri(valor):
    """valor (str o {en, es, fr}) -> (base, en, fr)"""
    if isinstance(valor, dict):
        return valor["es"], valor["en"], valor["fr"]
    return valor or "", "", ""


def _md(s):
    return re.sub(r"<i>(.*?)</i>", r"*\1*", s)


def filas_obras(obra):
    filas = []
    for i in obra:
        partes = i["fecha"].split("-")
        if len(partes) == 1:
            inicio, precision = f"{partes[0]}-01-01", "Año"
        elif i.get("dia"):
            inicio, precision = f"{partes[0]}-{partes[1]}-{int(i['dia']):02d}", "Día"
        else:
            inicio, precision = f"{partes[0]}-{partes[1]}-01", "Mes"
        medio, medio_en, medio_fr = _tri(i.get("medio"))
        lugar, lugar_en, lugar_fr = _tri(i.get("lugar"))
        nota, nota_en, nota_fr = (_md(x) for x in _tri(i.get("nota")))
        filas.append({
            "Título": i["titulo"], "Tipo": TIPO_NOTION[i["tipo"]], "Fecha": inicio, "Precisión": precision,
            "Texto de fecha": i.get("fecha_texto", ""), "Idioma": i["idioma"],
            "Medio": medio, "Medio EN": medio_en, "Medio FR": medio_fr,
            "Lugar": lugar, "Lugar EN": lugar_en, "Lugar FR": lugar_fr,
            "Nota": nota, "Nota EN": nota_en, "Nota FR": nota_fr,
            "Enlace": i.get("url", ""), "DOI": i.get("doi", ""), "PDF": i.get("pdf", ""),
            "Dirección": i.get("direccion", ""), "Académico": bool(i.get("academico")), "Publicar": True})
    return filas


def filas_curriculum(textos):
    filas = []
    for seccion in ("formacion", "trayectoria"):
        for n, (cargo, org) in enumerate(textos["cv"]["es"]["lineas"][seccion], start=1):
            cargo_en, org_en = textos["cv"]["en"]["lineas"][seccion][n - 1]
            cargo_fr, org_fr = textos["cv"]["fr"]["lineas"][seccion][n - 1]
            filas.append({"Cargo": cargo, "Cargo EN": cargo_en, "Cargo FR": cargo_fr,
                          "Sección": SECCION_NOTION[seccion], "Organización": org, "Organización EN": org_en,
                          "Organización FR": org_fr, "Orden": n, "Publicar": True})
    return filas


def filas_editorial(editorial):
    filas = []
    for p in editorial:
        rol, rol_en, rol_fr = _tri(p.get("rol"))
        desc, desc_en, desc_fr = _tri(p.get("descripcion"))
        filas.append({"Título": p["titulo"], "Desde": p.get("desde", ""), "Hasta": p.get("hasta", ""),
                      "Rol": rol, "Rol EN": rol_en, "Rol FR": rol_fr, "Descripción": desc,
                      "Descripción EN": desc_en, "Descripción FR": desc_fr, "Enlace": p.get("url", ""),
                      "Publicar": True})
    return filas


def filas_enlaces(textos):
    e = textos["enlaces"]
    filas = []
    for n, s in enumerate(e["newsletters"], start=1):
        filas.append({"Nombre": s["nombre"], "Grupo": "Substack", "Dirección": s["url"], "Icono": "",
                      "Orden": n, "Publicar": True})
    for n, p in enumerate(e["perfiles"], start=1):
        filas.append({"Nombre": p["nombre"], "Grupo": "Perfil", "Dirección": "" if ns_pendiente(p["url"]) else p["url"],
                      "Icono": p["icono"], "Orden": n, "Publicar": True})
    filas.append({"Nombre": "Correo", "Grupo": "Correo", "Dirección": e["correo_invertido"][::-1], "Icono": "",
                  "Orden": 1, "Publicar": True})
    return filas


def ns_pendiente(v):
    return not v or str(v).startswith("TODO")


def filas_textos(textos):
    filas = []
    for clave in ORDEN_TEXTOS:
        seccion, campo = ns.CLAVES_TEXTOS[clave]
        filas.append({"Clave": clave, "ES": textos[seccion]["es"][campo], "EN": textos[seccion]["en"][campo],
                      "FR": textos[seccion]["fr"][campo], "Dónde se ve": DONDE[clave]})
    return filas


def todas_las_filas(obra, textos, editorial):
    return {"obras": filas_obras(obra), "curriculum": filas_curriculum(textos),
            "editorial": filas_editorial(editorial), "enlaces": filas_enlaces(textos),
            "textos": filas_textos(textos)}


# ---------------------------------------------------------------- filas canónicas -> forma de la API

def _partes(valor):
    return [{"type": "text", "plain_text": valor, "annotations": {"italic": False}}] if valor else []


def pagina_api(esquema, fila):
    props = {}
    for col, tipo in esquema.items():
        v = fila.get(col)
        if tipo == "title":
            props[col] = {"type": "title", "title": _partes(v)}
        elif tipo == "rich_text":
            props[col] = {"type": "rich_text", "rich_text": _partes(v)}
        elif tipo == "select":
            props[col] = {"type": "select", "select": {"name": v} if v else None}
        elif tipo == "url":
            props[col] = {"type": "url", "url": v or None}
        elif tipo == "number":
            props[col] = {"type": "number", "number": v if v != "" else None}
        elif tipo == "checkbox":
            props[col] = {"type": "checkbox", "checkbox": bool(v)}
        elif tipo == "date":
            props[col] = {"type": "date", "date": {"start": v} if v else None}
    return {"object": "page", "properties": props}


def fixture(filas):
    return {t: [pagina_api(ESQUEMAS[t], f) for f in lista] for t, lista in filas.items()}


# ---------------------------------------------------------------- comparaciones

def _res(v, idioma):
    return v.get(idioma, "") if isinstance(v, dict) else (v or "")


def vista_obra(i, idioma):
    return (i["fecha"], i.get("dia", 0), i.get("fecha_texto", ""), i["tipo"], bool(i.get("academico")),
            i["titulo"], i["idioma"], _res(i.get("medio"), idioma), _res(i.get("lugar"), idioma),
            _res(i.get("nota"), idioma), i.get("direccion", ""), i.get("url", ""), i.get("doi", ""),
            i.get("pdf", ""))


def vista_editorial(p, idioma):
    return (p["titulo"], p.get("desde", ""), p.get("hasta", ""), _res(p.get("rol"), idioma),
            _res(p.get("descripcion"), idioma), p.get("url", ""))


def cargar(nombre):
    with open(os.path.join(ns.DATA, nombre), encoding="utf-8") as f:
        return json.load(f)


def prueba_ida_y_vuelta():
    obra, editorial, textos = cargar("obra.json")["obra"], cargar("editorial.json")["proyectos"], cargar("textos.json")
    nuevos, avisos = ns.calcular(fixture(todas_las_filas(obra, textos, editorial)))
    assert not avisos, avisos
    obra2 = json.loads(nuevos["obra.json"])["obra"]
    editorial2 = json.loads(nuevos["editorial.json"])["proyectos"]
    textos2 = json.loads(nuevos["textos.json"])

    assert len(obra2) == len(obra), (len(obra2), len(obra))
    for idioma in ns.IDIOMAS:
        assert sorted(vista_obra(i, idioma) for i in obra2) == sorted(vista_obra(i, idioma) for i in obra), idioma
        assert [vista_editorial(p, idioma) for p in editorial2] == [vista_editorial(p, idioma) for p in editorial]
        for seccion, campo in ns.CLAVES_TEXTOS.values():
            assert textos2[seccion][idioma][campo] == textos[seccion][idioma][campo], (seccion, idioma, campo)
        assert textos2["cv"][idioma]["lineas"] == textos["cv"][idioma]["lineas"], idioma
    ok = lambda lista: [{k: ("" if k == "url" and ns_pendiente(v) else v) for k, v in x.items()} for x in lista]
    assert ok(textos2["enlaces"]["newsletters"]) == ok(textos["enlaces"]["newsletters"])
    assert ok(textos2["enlaces"]["perfiles"]) == ok(textos["enlaces"]["perfiles"])
    assert textos2["enlaces"]["correo_invertido"] == textos["enlaces"]["correo_invertido"]
    # Lo que no está en Notion no se toca.
    for clave in textos:
        if clave not in ("nav", "inicio", "acerca", "comun", "cv", "enlaces", "secciones_en_preparacion"):
            assert textos2[clave] == textos[clave], clave
    print("ok  ida y vuelta: obras, currículum, editorial, enlaces y textos iguales en en/es/fr")


def prueba_reglas():
    obra, editorial, textos = cargar("obra.json")["obra"], cargar("editorial.json")["proyectos"], cargar("textos.json")
    base = todas_las_filas(obra, textos, editorial)

    # El resultado no depende del orden en que Notion devuelva las filas.
    import random
    ref, _ = ns.calcular(fixture(base))
    for semilla in (1, 2, 3):
        barajadas = {}
        for tabla, lista in base.items():
            lista = list(lista)
            random.Random(semilla).shuffle(lista)
            barajadas[tabla] = lista
        otro, _ = ns.calcular(fixture(barajadas))
        assert otro == ref, f"el orden cambia con la semilla {semilla}"

    # Una fila sin marcar Publicar no sale.
    filas = {t: [dict(f) for f in lista] for t, lista in base.items()}
    filas["obras"][0]["Publicar"] = False
    nuevos, _ = ns.calcular(fixture(filas))
    assert len(json.loads(nuevos["obra.json"])["obra"]) == len(obra) - 1

    # Sin obras publicadas, se niega a borrar el sitio.
    filas = {t: [dict(f) for f in lista] for t, lista in base.items()}
    for f in filas["obras"]:
        f["Publicar"] = False
    try:
        ns.calcular(fixture(filas))
        raise AssertionError("debió fallar")
    except ns.ErrorDeSincronizacion:
        pass

    # Un tipo desconocido es un error claro.
    filas = {t: [dict(f) for f in lista] for t, lista in base.items()}
    filas["obras"][0]["Tipo"] = "Libro"
    try:
        ns.calcular(fixture(filas))
        raise AssertionError("debió fallar")
    except ns.ErrorDeSincronizacion as e:
        assert "Libro" in str(e)

    # Una clave de Textos desconocida se avisa y se omite.
    filas = {t: [dict(f) for f in lista] for t, lista in base.items()}
    filas["textos"].append({"Clave": "inventada.clave", "ES": "x", "EN": "", "FR": ""})
    _, avisos = ns.calcular(fixture(filas))
    assert any("inventada.clave" in a for a in avisos)

    # Las cursivas de Notion (anotación) y los asteriscos dan <i>; el HTML se escapa.
    pag = pagina_api(ESQUEMAS["obras"], base["obras"][0])
    pag["properties"]["Nota"]["rich_text"] = [
        {"plain_text": "Apunte sobre ", "annotations": {"italic": False}},
        {"plain_text": "Un libro", "annotations": {"italic": True}},
        {"plain_text": " <b>x</b> & más", "annotations": {"italic": False}}]
    assert ns.cursivas(ns.texto(pag["properties"], "Nota")) == "Apunte sobre <i>Un libro</i> &lt;b&gt;x&lt;/b&gt; &amp; más"

    # Fechas: año, mes y día.
    for precision, esperado in (("Año", ("2022", None)), ("Mes", ("2022-05", None)), ("Día", ("2022-05", 7))):
        filas = {t: [dict(f) for f in lista] for t, lista in base.items()}
        filas["obras"][0].update({"Fecha": "2022-05-07", "Precisión": precision})
        nuevos, _ = ns.calcular(fixture(filas))
        item = next(i for i in json.loads(nuevos["obra.json"])["obra"] if i["titulo"] == filas["obras"][0]["Título"])
        assert (item["fecha"], item.get("dia")) == esperado, (precision, item)
    print("ok  reglas: orden estable, Publicar, protección contra tabla vacía, tipos, claves, cursivas y fechas")


if __name__ == "__main__":
    prueba_ida_y_vuelta()
    prueba_reglas()
    print("Todas las pruebas pasaron.")
