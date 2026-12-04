# -*- coding: utf-8 -*-
"""Arma el proyecto de ArcMap 10.8 del grupo RECT2 a partir de datos/shp/.

Genera:
  arcgis/RECT2.gdb            File Geodatabase (WGS84) con dominios para TIPO, PISO y S/N
  arcgis/RECT2_Plano.mxd      plano con capas simbolizadas por TIPO, etiquetas, leyenda,
                              norte y escala (vista en WGS84 / UTM 20S para medir en metros)
  arcgis/RECT2_Plano_PB.png/.pdf   plano de la planta baja
  arcgis/RECT2_Plano_P1.png/.pdf   plano del primer piso

Se corre con el Python de ArcGIS (2.7), después de scripts/etl/exportar_shp.py y
scripts/arcgis/descargar_fondo.py (imagen satelital de fondo):
  C:\\Python27\\ArcGIS10.8\\python.exe scripts\\arcgis\\armar_arcmap.py [--gdb]
"""
from __future__ import print_function

import math
import os

import arcpy

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SHP = os.path.join(RAIZ, "datos", "shp")
SALIDA = os.path.join(RAIZ, "arcgis")
GDB = os.path.join(SALIDA, "RECT2.gdb")
MXD = os.path.join(SALIDA, "RECT2_Plano.mxd")
INSTAL = arcpy.GetInstallInfo()["InstallDir"]
PLANTILLA = os.path.join(INSTAL, "MapTemplates", "Traditional Layouts", "LetterLandscape.mxd")  # carta horizontal
FONDO = os.path.join(SALIDA, "fondo", "satelite.tif")
# Simbología propia: si existe arcgis/simbologia/<archivo>.lyr se usa en vez de los colores automáticos
SIMBOLOGIA_PROPIA = os.path.join(SALIDA, "simbologia")
SIMBOLOGIA_ARCHIVO = {
    u"Edificio Administrativo": "edificio.lyr", u"Áreas": "areas.lyr", u"Vías y senderos": "vias.lyr",
    u"Puntos de interés (planta baja)": "puntos_pb.lyr", u"Puntos de interés (piso 1)": "puntos_p1.lyr",
    u"Ambientes (planta baja)": "ambientes_pb.lyr", u"Ambientes (piso 1)": "ambientes_p1.lyr",
    # el piso 2 usa los mismos colores que el piso 1
    u"Puntos de interés (piso 2)": "puntos_p1.lyr", u"Ambientes (piso 2)": "ambientes_p1.lyr",
}
PISOS = [("PB", u"planta baja"), ("P1", u"piso 1"), ("P2", u"piso 2")]  # scripts/arcgis/descargar_fondo.py
SIMBOLOGIA = os.path.join(INSTAL, "ArcToolbox", "Templates", "Layers")
WGS84 = arcpy.SpatialReference(4326)
UTM20S = arcpy.SpatialReference(32720)  # WGS 84 / UTM zona 20 Sur: solo para la vista

# Catálogos (los mismos de supabase/migrations/20261119000000_modelo_datos.sql)
DOMINIOS = {
    "dom_tipo_ambiente": ("Tipo de ambiente", [
        ("OFICINA", u"Oficina administrativa"), ("SECRETARIA", u"Secretaría"), ("CAJA", u"Caja"),
        ("AULA", u"Aula"), ("LABORATORIO", u"Laboratorio"), ("BIBLIOTECA", u"Biblioteca"),
        ("AUDITORIO", u"Auditorio"), ("INVESTIGACION", u"Investigación"), ("EXTENSION", u"Extensión"),
        ("CENTRO_INTERNO", u"Centro interno"), ("CPD", u"Centro de procesamiento de datos"),
        ("SALA_COMPUTO", u"Sala de cómputo"), ("KIOSCO", u"Kiosco"), ("FOTOCOPIADORA", u"Fotocopiadora"),
        ("COMEDOR", u"Comedor"), ("GUARDERIA", u"Guardería"), ("CONSULTORIO", u"Consultorio médico"),
        ("ENFERMERIA", u"Enfermería")]),
    "dom_tipo_punto": ("Tipo de punto de interés", [
        ("ENTRADA", u"Entrada"), ("RAMPA", u"Rampa"), ("GRADAS", u"Gradas"), ("EXTINTOR", u"Extintor"),
        ("BOTIQUIN", u"Botiquín"), ("SALIDA_EMERGENCIA", u"Salida de emergencia"),
        ("PUNTO_ENCUENTRO", u"Punto de encuentro"), ("SANITARIO", u"Sanitario"), ("BEBEDERO", u"Bebedero")]),
    "dom_tipo_area": ("Tipo de área", [
        ("CANCHA_FUTBOL", u"Cancha de fútbol"), ("CANCHA_MULTIPLE", u"Cancha múltiple"),
        ("PISTA_ATLETISMO", u"Pista de atletismo"), ("PISCINA", u"Piscina"), ("JARDIN", u"Jardín"),
        ("AREA_VERDE", u"Área verde"), ("PLAZA", u"Plaza"), ("PARQUEO", u"Parqueo")]),
    "dom_tipo_via": ("Tipo de vía", [
        ("SENDERO", u"Sendero"), ("ACERA", u"Acera"), ("PASILLO_TECHADO", u"Pasillo techado"),
        ("VIA_INTERNA", u"Vía interna"), ("CALLE", u"Calle / avenida")]),
    "dom_sn": ("Sí / No", [("S", u"Sí"), ("N", u"No")]),
}

# capa: (alias, {campo: dominio})
CAPAS = [
    ("edificio", u"Edificio", {}),
    ("area", u"Áreas", {"TIPO": "dom_tipo_area"}),
    ("via", u"Vías y senderos", {"TIPO": "dom_tipo_via", "TECHADO": "dom_sn", "ACCESIBLE": "dom_sn"}),
    ("ambiente", u"Ambientes", {"TIPO": "dom_tipo_ambiente", "PISO": "dom_piso"}),
    ("punto_interes", u"Puntos de interés", {"TIPO": "dom_tipo_punto", "PISO": "dom_piso", "ACCESIBLE": "dom_sn"}),
]


def armar_gdb():
    if arcpy.Exists(GDB):
        arcpy.Delete_management(GDB)
    arcpy.CreateFileGDB_management(SALIDA, "RECT2.gdb")
    for nombre, (desc, valores) in sorted(DOMINIOS.items()):
        arcpy.CreateDomain_management(GDB, nombre, desc, "TEXT", "CODED")
        for cod, txt in valores:
            arcpy.AddCodedValueToDomain_management(GDB, nombre, cod, txt)
    arcpy.CreateDomain_management(GDB, "dom_piso", "Piso (0 = planta baja)", "SHORT", "RANGE")
    arcpy.SetValueForRangeDomain_management(GDB, "dom_piso", -3, 30)
    for nombre, alias, dominios in CAPAS:
        arcpy.FeatureClassToFeatureClass_conversion(os.path.join(SHP, nombre + ".shp"), GDB, nombre)
        fc = os.path.join(GDB, nombre)
        arcpy.AlterAliasName(fc, alias)
        for campo, dom in dominios.items():
            arcpy.AssignDomainToField_management(fc, campo, dom)
        if "TIPO" in dominios:
            arcpy.AlterField_management(fc, "TIPO", new_field_alias=alias)
    print("GDB:", GDB)


def simbolizar(df, lyr, plantilla, fc, campo="TIPO"):
    """Valores únicos por TIPO, solo con los valores que existen en los datos (y su texto del dominio)."""
    arcpy.mapping.UpdateLayer(df, lyr, arcpy.mapping.Layer(os.path.join(SIMBOLOGIA, plantilla)), True)
    if lyr.symbologyType != "UNIQUE_VALUES":
        return
    donde = lyr.definitionQuery or None
    valores = sorted(set(r[0] for r in arcpy.da.SearchCursor(fc, [campo], donde) if r[0]))
    textos = {}
    for d in arcpy.da.ListDomains(GDB):
        if d.domainType == "CodedValue":
            textos.update(d.codedValues)
    lyr.symbology.valueField = campo
    lyr.symbology.classValues = valores
    lyr.symbology.classLabels = [textos.get(v, v) for v in valores]
    lyr.symbology.showOtherValues = False


# Escala de referencia: los símbolos del mapa se dibujan AUMENTO veces más grandes
AUMENTO = 2.5
LETRA_BASE = 8.0  # tamaño de la etiqueta por defecto de ArcMap (pt), que también crece AUMENTO veces


def etiquetar(lyr, campo, tam=7, color=(255, 255, 255)):
    """Etiqueta en negrita: blanca sobre la imagen, negra sobre el techo claro del edificio. tam: pt.
    Con escala de referencia ArcMap ignora un tamaño fijo, así que se da en % del tamaño base."""
    lyr.showLabels = True
    escala = int(round(100.0 * tam / (LETRA_BASE * AUMENTO)))
    for lc in lyr.labelClasses:
        lc.expression = ('"<FNT scale=\'%d\'><CLR red=\'%d\' green=\'%d\' blue=\'%d\'><BOL>" & [%s] & '
                         '"</BOL></CLR></FNT>"' % ((escala,) + tuple(color) + (campo,)))
        lc.showClassLabels = True


# Diagramación en pulgadas sobre carta horizontal (11 x 8,5): mapa grande a la izquierda y
# una columna de 2,5" a la derecha con leyenda, norte, escala y créditos.
PAGINA_ANCHO, PAGINA_ALTO = 11.0, 8.5
MARGEN = 0.3
COLUMNA_X = 8.35
TITULO = u"Edificio Administrativo · UAGRM"
CREDITOS = (u"SIG INF442 · Grupo Rectorado (2)\r\n"
            u"Sistema de referencia: WGS84\r\n(vista en UTM 20S para medir en metros)\r\n"
            u"Datos: levantamiento de campo con\r\nSW Maps y digitalización propia\r\n"
            u"Imagen: Esri World Imagery\r\nDiciembre 2026")


def armar_mxd():
    mxd = arcpy.mapping.MapDocument(PLANTILLA)
    df = arcpy.mapping.ListDataFrames(mxd)[0]
    df.name = u"Edificio Administrativo"
    df.spatialReference = UTM20S
    leyenda = arcpy.mapping.ListLayoutElements(mxd, "LEGEND_ELEMENT")[0]
    leyenda.title = u"Leyenda"

    # Fondo: imagen satelital georreferenciada (fuera de la leyenda)
    leyenda.autoAdd = False
    if os.path.exists(FONDO):
        # el .jgw da la posición; el sistema (Web Mercator) hay que declararlo
        arcpy.DefineProjection_management(FONDO, arcpy.SpatialReference(3857))
        arcpy.CalculateStatistics_management(FONDO)  # sin estadísticas ArcMap no realza bien los colores
        # capa de 3 bandas explícita para que se dibuje en color real (RGB)
        fondo = arcpy.MakeRasterLayer_management(FONDO, u"Imagen satelital (Esri)", band_index="1;2;3").getOutput(0)
        arcpy.mapping.AddLayer(df, fondo, "BOTTOM")
    else:
        print("Aviso: no hay imagen de fondo; correr antes scripts/arcgis/descargar_fondo.py")
    leyenda.autoAdd = True

    def agregar(nombre, titulo, plantilla=None, consulta=None, etiqueta=None, visible=True, transparencia=0):
        lyr = arcpy.mapping.Layer(os.path.join(GDB, nombre))
        lyr.name = titulo
        if consulta:
            lyr.definitionQuery = consulta
        arcpy.mapping.AddLayer(df, lyr, "TOP")
        lyr = arcpy.mapping.ListLayers(mxd, titulo, df)[0]
        propia = os.path.join(SIMBOLOGIA_PROPIA, SIMBOLOGIA_ARCHIVO[titulo])
        if os.path.exists(propia):
            # colores elegidos a mano en ArcMap y guardados como .lyr (ver arcgis/simbologia/LEEME.txt)
            arcpy.mapping.UpdateLayer(df, lyr, arcpy.mapping.Layer(propia), True)
        elif plantilla:
            simbolizar(df, lyr, plantilla, os.path.join(GDB, nombre))
        if etiqueta:
            etiquetar(lyr, *etiqueta)
        if transparencia:
            lyr.transparency = transparencia
        lyr.visible = visible
        return lyr

    agregar("edificio", u"Edificio Administrativo", etiqueta=("NOMBRE", 10), transparencia=45)
    agregar("area", u"Áreas", "GroupPolygons.lyr", transparencia=35)
    agregar("via", u"Vías y senderos", "GroupPolylines.lyr")
    agregar("punto_interes", u"Puntos de interés (planta baja)", "GroupPoints.lyr", "PISO = 0", ("NOMBRE", 6.5, (0, 0, 0)))
    agregar("punto_interes", u"Puntos de interés (piso 1)", "GroupPoints.lyr", "PISO = 1", ("NOMBRE", 6.5, (0, 0, 0)), False)
    agregar("ambiente", u"Ambientes (planta baja)", "GroupPoints.lyr", "PISO = 0", ("NOMBRE", 7, (0, 0, 0)))
    agregar("ambiente", u"Ambientes (piso 1)", "GroupPoints.lyr", "PISO = 1", ("NOMBRE", 7, (0, 0, 0)), False)
    agregar("punto_interes", u"Puntos de interés (piso 2)", "GroupPoints.lyr", "PISO = 2", ("NOMBRE", 6.5, (0, 0, 0)), False)
    agregar("ambiente", u"Ambientes (piso 2)", "GroupPoints.lyr", "PISO = 2", ("NOMBRE", 7, (0, 0, 0)), False)

    # Encuadre: edificio, áreas y vías, a una escala redonda
    ext = None
    for lyr in arcpy.mapping.ListLayers(mxd, "*", df):
        if lyr.name in (u"Edificio Administrativo", u"Áreas", u"Vías y senderos"):
            e = lyr.getExtent()
            ext = e if ext is None else arcpy.Extent(min(ext.XMin, e.XMin), min(ext.YMin, e.YMin),
                                                     max(ext.XMax, e.XMax), max(ext.YMax, e.YMax))

    # Diagramación
    marco = arcpy.mapping.ListLayoutElements(mxd, "DATAFRAME_ELEMENT")[0]
    marco.elementPositionX, marco.elementPositionY = MARGEN, MARGEN
    marco.elementWidth = COLUMNA_X - 2 * MARGEN
    marco.elementHeight = PAGINA_ALTO - 2 * MARGEN - 0.55
    df.extent = ext
    df.scale = math.ceil(df.scale * 1.06 / 50.0) * 50
    df.referenceScale = df.scale * AUMENTO  # a la escala del mapa todo se ve AUMENTO veces más grande

    for t in arcpy.mapping.ListLayoutElements(mxd, "TEXT_ELEMENT"):
        if "title" in t.text:
            t.name = "titulo"
            t.text = TITULO
            t.fontSize = 20
            # el texto está anclado al centro: se centra sobre el mapa
            t.elementPositionX = COLUMNA_X / 2.0
            t.elementPositionY = PAGINA_ALTO - MARGEN - 0.45
        else:
            t.name = "creditos"
            t.text = CREDITOS
            t.fontSize = 7.5
            t.elementPositionX, t.elementPositionY = COLUMNA_X, MARGEN
    for e in arcpy.mapping.ListLayoutElements(mxd, "MAPSURROUND_ELEMENT"):
        if "North" in e.name:
            e.elementHeight = 0.7
            e.elementPositionX, e.elementPositionY = COLUMNA_X + 0.95, 2.45
        else:
            e.elementWidth = 2.3
            e.elementPositionX, e.elementPositionY = COLUMNA_X, 1.85

    mxd.relativePaths = True
    mxd.title = u"Oficinas Administrativas del Rectorado (2)"
    mxd.author = u"Grupo Rectorado (2)"
    if os.path.exists(MXD):
        os.remove(MXD)
    mxd.saveACopy(MXD)
    print("MXD:", MXD)


def exportar():
    """Un plano por piso: solo sus capas visibles y en la leyenda, en PNG (diapositivas) y PDF."""
    for sufijo, piso in PISOS:
        mxd = arcpy.mapping.MapDocument(MXD)
        df = arcpy.mapping.ListDataFrames(mxd)[0]
        leyenda = arcpy.mapping.ListLayoutElements(mxd, "LEGEND_ELEMENT")[0]
        for lyr in arcpy.mapping.ListLayers(mxd, "*", df):
            if u"(" in lyr.name and u"(Esri)" not in lyr.name:
                lyr.visible = piso in lyr.name
                if not lyr.visible:
                    leyenda.removeItem(lyr)
        if sufijo != "PB":
            # plano interior: acercar al edificio (el sendero a la avenida es de planta baja)
            edificio = arcpy.mapping.ListLayers(mxd, u"Edificio Administrativo", df)[0]
            df.extent = edificio.getExtent()
            df.scale = math.ceil(df.scale * 1.5 / 50.0) * 50
            df.referenceScale = df.scale * AUMENTO
        # encabezado = nombre de la capa (en vez del campo "TIPO")
        estilo = arcpy.mapping.ListStyleItems("ESRI.style", "Legend Items",
                                              "Horizontal Single Symbol Layer Name and Label")[0]
        for lyr in leyenda.listLegendItemLayers():
            # use_visible_extent: solo los tipos que se ven en el plano (el piso 2 no tiene secretarías)
            leyenda.updateItem(lyr, estilo, use_visible_extent=True)
        if sufijo != "PB":
            # más corta: así ArcMap elige divisiones redondas (0-5-10 m) y el rótulo no se sale de la hoja
            barra = [e for e in arcpy.mapping.ListLayoutElements(mxd, "MAPSURROUND_ELEMENT") if "North" not in e.name][0]
            barra.elementWidth = 1.6
        # la leyenda ocupa la columna derecha, entre el título y el norte
        leyenda.elementWidth = 2.3
        if leyenda.elementHeight > 4.1:
            leyenda.elementHeight = 4.1
        leyenda.elementPositionX = COLUMNA_X
        leyenda.elementPositionY = PAGINA_ALTO - MARGEN - 0.55 - leyenda.elementHeight
        titulo = arcpy.mapping.ListLayoutElements(mxd, "TEXT_ELEMENT", "titulo")[0]
        titulo.text = TITULO + u" · " + piso.capitalize()
        base = os.path.join(SALIDA, "RECT2_Plano_%s" % sufijo)
        arcpy.mapping.ExportToPNG(mxd, base + ".png", resolution=150)
        arcpy.mapping.ExportToPDF(mxd, base + ".pdf", resolution=200, image_quality="BEST")
        print("Exportado:", base + ".png / .pdf")


if __name__ == "__main__":
    import sys
    arcpy.env.overwriteOutput = True
    # La GDB solo se rehace si no existe o si se pide (--gdb): ArcMap abierto la bloquea
    if "--gdb" in sys.argv or not arcpy.Exists(GDB):
        armar_gdb()
    armar_mxd()
    exportar()
