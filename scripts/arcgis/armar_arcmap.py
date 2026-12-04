# -*- coding: utf-8 -*-
"""Arma el proyecto de ArcMap 10.8 del grupo RECT2 a partir de datos/shp/.

Genera:
  arcgis/RECT2.gdb            File Geodatabase (WGS84) con dominios para TIPO, PISO y S/N
  arcgis/RECT2_Plano.mxd      plano con capas simbolizadas por TIPO, etiquetas, leyenda,
                              norte y escala (vista en WGS84 / UTM 20S para medir en metros)
  arcgis/RECT2_Plano_PB.png   exportación de la planta baja
  arcgis/RECT2_Plano_P1.png   exportación del primer piso

Se corre con el Python de ArcGIS (2.7), después de scripts/etl/exportar_shp.py:
  C:\\Python27\\ArcGIS10.8\\python.exe scripts\\arcgis\\armar_arcmap.py
"""
from __future__ import print_function

import os
import shutil

import arcpy

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SHP = os.path.join(RAIZ, "datos", "shp")
SALIDA = os.path.join(RAIZ, "arcgis")
GDB = os.path.join(SALIDA, "RECT2.gdb")
MXD = os.path.join(SALIDA, "RECT2_Plano.mxd")
INSTAL = arcpy.GetInstallInfo()["InstallDir"]
PLANTILLA = os.path.join(INSTAL, "MapTemplates", "Traditional Layouts", "LandscapeClassic.mxd")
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


def etiquetar(lyr, expresion):
    lyr.showLabels = True
    for lc in lyr.labelClasses:
        lc.expression = expresion
        lc.showClassLabels = True


def armar_mxd():
    mxd = arcpy.mapping.MapDocument(PLANTILLA)
    df = arcpy.mapping.ListDataFrames(mxd)[0]
    df.name = u"Edificio Administrativo"
    df.spatialReference = UTM20S
    leyenda = arcpy.mapping.ListLayoutElements(mxd, "LEGEND_ELEMENT")[0]
    leyenda.autoAdd = True
    leyenda.title = u"Leyenda"

    def agregar(nombre, titulo, plantilla=None, consulta=None, etiqueta=None, visible=True):
        lyr = arcpy.mapping.Layer(os.path.join(GDB, nombre))
        lyr.name = titulo
        if consulta:
            lyr.definitionQuery = consulta
        arcpy.mapping.AddLayer(df, lyr, "TOP")
        lyr = arcpy.mapping.ListLayers(mxd, titulo, df)[0]
        if plantilla:
            simbolizar(df, lyr, plantilla, os.path.join(GDB, nombre))
        if etiqueta:
            etiquetar(lyr, etiqueta)
        lyr.visible = visible
        return lyr

    agregar("edificio", u"Edificio Administrativo", etiqueta="[NOMBRE]")
    agregar("area", u"Áreas", "GroupPolygons.lyr")
    agregar("via", u"Vías y senderos", "GroupPolylines.lyr")
    agregar("punto_interes", u"Puntos de interés (planta baja)", "GroupPoints.lyr", "PISO = 0", "[NOMBRE]")
    agregar("punto_interes", u"Puntos de interés (piso 1)", "GroupPoints.lyr", "PISO = 1", "[NOMBRE]", False)
    agregar("ambiente", u"Ambientes (planta baja)", "GroupPoints.lyr", "PISO = 0", "[NOMBRE]")
    agregar("ambiente", u"Ambientes (piso 1)", "GroupPoints.lyr", "PISO = 1", "[NOMBRE]", False)

    # Encuadre: edificio, áreas y vías, con margen
    ext = None
    for lyr in arcpy.mapping.ListLayers(mxd, "*", df):
        if lyr.name in (u"Edificio Administrativo", u"Áreas", u"Vías y senderos"):
            e = lyr.getExtent()
            ext = e if ext is None else arcpy.Extent(min(ext.XMin, e.XMin), min(ext.YMin, e.YMin),
                                                     max(ext.XMax, e.XMax), max(ext.YMax, e.YMax))
    df.extent = ext
    df.scale = df.scale * 1.1

    # Diagramación: vista más angosta y leyenda a la derecha, sobre fondo blanco
    marco = arcpy.mapping.ListLayoutElements(mxd, "DATAFRAME_ELEMENT")[0]
    marco.elementWidth = 22.0
    leyenda.elementPositionX = 27.6
    leyenda.elementPositionY = 21.0 - leyenda.elementHeight
    for e in arcpy.mapping.ListLayoutElements(mxd, "MAPSURROUND_ELEMENT"):
        if "North" in e.name:
            e.elementPositionX, e.elementPositionY = 25.6, 18.6
        else:
            e.elementPositionX, e.elementPositionY = 21.0, 1.5

    for t in arcpy.mapping.ListLayoutElements(mxd, "TEXT_ELEMENT"):
        if "title" in t.text:
            t.text = u"Edificio Administrativo · UAGRM"
            t.fontSize = 40
        elif "Double-click" in t.text:
            t.text = u"SIG INF442 · Grupo Rectorado (2) · Datum WGS84 (vista UTM 20S) · Diciembre 2026"
            t.elementPositionX, t.elementPositionY = 5.3, 1.3

    mxd.relativePaths = True
    mxd.title = u"Oficinas Administrativas del Rectorado (2)"
    mxd.author = u"Grupo Rectorado (2)"
    if os.path.exists(MXD):
        os.remove(MXD)
    mxd.saveACopy(MXD)

    # Exportar planta baja y primer piso
    mxd = arcpy.mapping.MapDocument(MXD)
    df = arcpy.mapping.ListDataFrames(mxd)[0]
    for sufijo, piso in (("PB", "planta baja"), ("P1", "piso 1")):
        for lyr in arcpy.mapping.ListLayers(mxd, "*", df):
            if "(" in lyr.name:
                lyr.visible = piso in lyr.name
        for t in arcpy.mapping.ListLayoutElements(mxd, "TEXT_ELEMENT"):
            if t.text.startswith(u"Edificio Administrativo"):
                t.text = u"Edificio Administrativo · " + piso.capitalize()
        arcpy.mapping.ExportToPNG(mxd, os.path.join(SALIDA, "RECT2_Plano_%s.png" % sufijo), resolution=110)
    print("MXD:", MXD)


if __name__ == "__main__":
    arcpy.env.overwriteOutput = True
    armar_gdb()
    armar_mxd()
