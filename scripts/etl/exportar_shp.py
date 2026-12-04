"""Exporta las capas de Supabase a shapefiles WGS84 para ArcMap 10.8 (datos/shp/).

Lee la función capa() por la API pública, así que no necesita contraseña.
Uso:  python scripts/etl/exportar_shp.py [dev|prod]      (por defecto dev)
Necesita: pip install pyshp
"""
import json
import sys
import urllib.request
from pathlib import Path

import shapefile

sys.stdout.reconfigure(encoding="utf-8")
RAIZ = Path(__file__).resolve().parents[2]
SALIDA = RAIZ / "datos" / "shp"
PRJ = ('GEOGCS["GCS_WGS_1984",DATUM["D_WGS_1984",SPHEROID["WGS_1984",6378137.0,298.257223563]],'
       'PRIMEM["Greenwich",0.0],UNIT["Degree",0.0174532925199433]]')

# capa → [(campo del GeoJSON, nombre en el .dbf (máx. 10), tipo, largo)]
CAMPOS = {
    "edificio": [("codigo", "CODIGO", "C", 30), ("nombre", "NOMBRE", "C", 80), ("uso", "USO", "C", 20),
                 ("pisos", "PISOS", "N", 3), ("area_m2", "AREA_M2", "F", 12), ("descripcion", "DESCRIP", "C", 200)],
    "area": [("codigo", "CODIGO", "C", 30), ("tipo", "TIPO", "C", 20), ("nombre", "NOMBRE", "C", 80),
             ("material", "MATERIAL", "C", 20), ("acceso", "ACCESO", "C", 12), ("area_m2", "AREA_M2", "F", 12),
             ("nota", "NOTA", "C", 200)],
    "via": [("codigo", "CODIGO", "C", 30), ("tipo", "TIPO", "C", 20), ("nombre", "NOMBRE", "C", 80),
            ("superficie", "SUPERFICIE", "C", 12), ("techado", "TECHADO", "C", 1), ("accesible", "ACCESIBLE", "C", 1),
            ("longitud_m", "LONG_M", "F", 10)],
    "ambiente": [("codigo", "CODIGO", "C", 30), ("tipo", "TIPO", "C", 20), ("nombre", "NOMBRE", "C", 100),
                 ("piso", "PISO", "N", 3), ("unidad_nombre", "UNIDAD", "C", 80), ("edificio", "EDIFICIO", "C", 20),
                 ("referencia", "REFERENCIA", "C", 120), ("encargado", "ENCARGADO", "C", 80)],
    "punto_interes": [("codigo", "CODIGO", "C", 30), ("tipo", "TIPO", "C", 20), ("nombre", "NOMBRE", "C", 80),
                      ("piso", "PISO", "N", 3), ("edificio", "EDIFICIO", "C", 20), ("accesible", "ACCESIBLE", "C", 1),
                      ("nota", "NOTA", "C", 200)],
}


def leer_env():
    env = {}
    for linea in (RAIZ / ".env").read_text(encoding="utf-8").splitlines():
        if "=" in linea and not linea.lstrip().startswith("#"):
            k, v = linea.split("=", 1)
            env[k.strip()] = v.strip()
    return env


def capa(env, sufijo, nombre):
    req = urllib.request.Request(
        f"{env[f'SUPABASE_URL_{sufijo}']}/rest/v1/rpc/capa", data=json.dumps({"nombre": nombre}).encode(),
        headers={"apikey": env[f"SUPABASE_ANON_KEY_{sufijo}"], "Content-Type": "application/json"})
    with urllib.request.urlopen(req) as r:
        return json.load(r)


def valor(v, tipo):
    if isinstance(v, bool):
        return "S" if v else "N"
    if v is None:
        return None if tipo in "NF" else ""
    return v


def main():
    sufijo = (sys.argv[1] if len(sys.argv) > 1 else "dev").upper()
    env = leer_env()
    SALIDA.mkdir(parents=True, exist_ok=True)
    for nombre, campos in CAMPOS.items():
        fc = capa(env, sufijo, nombre)
        ruta = SALIDA / nombre
        with shapefile.Writer(str(ruta), encoding="cp1252") as w:
            for _, dbf, tipo, largo in campos:
                w.field(dbf, tipo, size=largo, decimal=1 if tipo == "F" else 0)
            for f in fc["features"]:
                g = f["geometry"]
                if g["type"] == "Point":
                    w.point(*g["coordinates"])
                elif g["type"] == "LineString":
                    w.line([g["coordinates"]])
                elif g["type"] == "MultiPolygon":
                    w.poly([anillo for pol in g["coordinates"] for anillo in pol])
                p = f["properties"]
                w.record(*[valor(p.get(k), tipo) for k, _, tipo, _ in campos])
        ruta.with_suffix(".prj").write_text(PRJ, encoding="ascii")
        ruta.with_suffix(".cpg").write_text("1252", encoding="ascii")
        print(f"{nombre}: {len(fc['features'])} elementos → {ruta.relative_to(RAIZ)}.shp")


if __name__ == "__main__":
    main()
