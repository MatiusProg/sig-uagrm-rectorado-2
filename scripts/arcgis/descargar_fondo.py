"""Descarga la imagen satelital de fondo para el plano de ArcMap (arcgis/fondo/).

Arma un mosaico de Esri World Imagery (zoom 19, ~0,3 m/píxel) que cubre todo lo digitalizado
más un margen, y lo guarda como GeoTIFF RGB georreferenciado (.tfw + .prj en Web Mercator, EPSG:3857).
ArcMap lo reproyecta al vuelo a la vista UTM 20S. La imagen no se sube al repo (.gitignore):
cada uno la regenera con este script.

Uso:  python scripts/arcgis/descargar_fondo.py
"""
import io
import json
import math
import urllib.request
from pathlib import Path

from PIL import Image

RAIZ = Path(__file__).resolve().parents[2]
DIGITALIZADO = RAIZ / "datos" / "digitalizado"
SALIDA = RAIZ / "arcgis" / "fondo"
ZOOM = 19
MARGEN_M = 30
URL = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"
R = 6378137.0
PRJ_3857 = ('PROJCS["WGS_1984_Web_Mercator_Auxiliary_Sphere",GEOGCS["GCS_WGS_1984",DATUM["D_WGS_1984",'
            'SPHEROID["WGS_1984",6378137.0,298.257223563]],PRIMEM["Greenwich",0.0],UNIT["Degree",0.0174532925199433]],'
            'PROJECTION["Mercator_Auxiliary_Sphere"],PARAMETER["False_Easting",0.0],PARAMETER["False_Northing",0.0],'
            'PARAMETER["Central_Meridian",0.0],PARAMETER["Standard_Parallel_1",0.0],'
            'PARAMETER["Auxiliary_Sphere_Type",0.0],UNIT["Meter",1.0]]')


def coords(g):
    if isinstance(g[0], (int, float)):
        yield g
    else:
        for c in g:
            yield from coords(c)


def tile(lon, lat):
    n = 2 ** ZOOM
    x = (lon + 180) / 360 * n
    y = (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n
    return x, y


def main():
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    pts = [c for f in ("edificio", "area", "via") for feat in
           json.loads((DIGITALIZADO / f"{f}.geojson").read_text(encoding="utf-8"))["features"]
           for c in coords(feat["geometry"]["coordinates"])]
    lons, lats = [p[0] for p in pts], [p[1] for p in pts]
    dlat = MARGEN_M / 111320
    dlon = dlat / math.cos(math.radians(sum(lats) / len(lats)))
    x0, y0 = tile(min(lons) - dlon, max(lats) + dlat)
    x1, y1 = tile(max(lons) + dlon, min(lats) - dlat)
    tx0, ty0, tx1, ty1 = int(x0), int(y0), int(x1), int(y1)
    ancho, alto = (tx1 - tx0 + 1) * 256, (ty1 - ty0 + 1) * 256
    mosaico = Image.new("RGB", (ancho, alto))
    for tx in range(tx0, tx1 + 1):
        for ty in range(ty0, ty1 + 1):
            req = urllib.request.Request(URL.format(z=ZOOM, x=tx, y=ty), headers={"User-Agent": "sig-uagrm-etl"})
            with urllib.request.urlopen(req) as r:
                mosaico.paste(Image.open(io.BytesIO(r.read())).convert("RGB"), ((tx - tx0) * 256, (ty - ty0) * 256))
    SALIDA.mkdir(parents=True, exist_ok=True)
    jpg = SALIDA / "satelite.tif"
    mosaico.save(jpg, compression="tiff_lzw")
    # World file en Web Mercator: tamaño de píxel y centro del píxel superior izquierdo
    tam = 2 * math.pi * R / (256 * 2 ** ZOOM)
    xmin = -math.pi * R + tx0 * 256 * tam
    ymax = math.pi * R - ty0 * 256 * tam
    jpg.with_suffix(".tfw").write_text(f"{tam}\n0\n0\n{-tam}\n{xmin + tam / 2}\n{ymax - tam / 2}\n", encoding="ascii")
    jpg.with_suffix(".prj").write_text(PRJ_3857, encoding="ascii")
    print(f"{(tx1 - tx0 + 1) * (ty1 - ty0 + 1)} mosaicos → {jpg.relative_to(RAIZ)} ({ancho}×{alto} px, {tam:.2f} m/px)")


if __name__ == "__main__":
    main()
