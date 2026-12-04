"""Digitalización del Edificio Administrativo y su entorno (grupo RECT2).

Se digitalizó sobre la imagen Esri World Imagery (zoom 19, ~0,28 m/píxel), la misma que usa
la app como mapa base, apoyándose en los recorridos GPS de SW Maps y en los croquis de campo.
Las coordenadas se anotan en píxeles de un mosaico de 5×5 teselas cuyo origen es la tesela
(x=170111, y=288455) y se convierten a WGS84 (EPSG:4326).

Notas de método:
- La imagen es oblicua: el techo del edificio aparece corrido unos 10 m al noroeste de su base.
  La planta se dibujó en la base (el techo desplazado por la altura de las fachadas visibles).
- Las vías salen de los recorridos GPS (precisión ~1,5 m): recorrido de Luis (sendero a la avenida)
  y de Yeison (pasillo frontal). Se cortaron en cada cruce y los extremos comparten coordenada
  exacta para que pgRouting arme la red.

Uso:  python scripts/etl/digitalizar.py   → escribe datos/digitalizado/*.geojson
"""
import json
import math
from pathlib import Path

Z, X0, Y0 = 19, 170111, 288455
SALIDA = Path(__file__).resolve().parents[2] / "datos" / "digitalizado"


def lonlat(px, py):
    n = 2 ** Z
    x = X0 + px / 256
    y = Y0 + py / 256
    lon = x / n * 360 - 180
    lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / n))))
    return [round(lon, 7), round(lat, 7)]


def pixel(lon, lat):
    n = 2 ** Z
    x = (lon + 180) / 360 * n
    y = (1 - math.log(math.tan(math.radians(lat)) + 1 / math.cos(math.radians(lat))) / math.pi) / 2 * n
    return (x - X0) * 256, (y - Y0) * 256


def anillo(pxs):
    c = [lonlat(*p) for p in pxs]
    return c + [c[0]]


# --- Edificio: base de la torre (esquinas SO, SE, NE, NO) -----------------------------------
# Techo en la imagen: NO (695,331) NE (796,366) SE (767,470) SO (662,440). El desplazamiento
# techo → base se mide en la esquina SE, donde se ve el pie de las fachadas sur y este: (+10, +37).
SO, SE, NE, NO = (672, 477), (777, 507), (808, 400), (705, 368)


def en_edificio(a, b):
    """Punto dentro del edificio en coordenadas locales: a = 0 (oeste) → 1 (este),
    b = 0 (fachada sur, la de la entrada) → 1 (fachada norte)."""
    ux, uy = SE[0] - SO[0], SE[1] - SO[1]
    vx, vy = NO[0] - SO[0], NO[1] - SO[1]
    return lonlat(SO[0] + a * ux + b * vx, SO[1] + a * uy + b * vy)


EDIFICIOS = [{
    "CODIGO": "CAMPUS-ADM",
    "geom": [anillo([SO, SE, NE, NO])],
}]

# --- Áreas ------------------------------------------------------------------------------------
AREAS = [
    {"CODIGO": "CAMPUS-PARQ-ADM", "TIPO": "PARQUEO", "NOMBRE": "Parqueo del Edificio Administrativo",
     "MATERIAL": "cemento", "ACCESO": "publico",
     "NOTA": "Al este del edificio, entre el Rectorado y el CAI-UAGRM. Solo la superficie pavimentada.",
     "px": [(830, 405), (872, 400), (930, 412), (995, 428), (1025, 438), (1045, 455), (1052, 480), (1040, 493),
            (965, 515), (912, 532), (885, 530), (878, 490), (882, 457), (860, 448), (835, 448), (826, 430)]},
    {"CODIGO": "CAMPUS-JAR-PARQ", "TIPO": "JARDIN", "NOMBRE": "Isla verde del parqueo",
     "MATERIAL": "cesped_natural", "ACCESO": "publico",
     "NOTA": "Isla arbolada entre el acceso este del edificio y el parqueo.",
     "px": [(835, 451), (880, 458), (876, 503), (845, 512), (818, 495), (815, 466)]},
    {"CODIGO": "CAMPUS-AV-ADM", "TIPO": "AREA_VERDE", "NOMBRE": "Franja verde lateral del Edificio Administrativo",
     "MATERIAL": "cesped_natural", "ACCESO": "publico",
     "NOTA": "Franja arbolada entre la fachada oeste y la acera de la avenida (no incluye la avenida).",
     "px": [(682, 360), (702, 369), (670, 478), (676, 512), (655, 524), (633, 530), (639, 500), (652, 450),
            (667, 405)]},
]

# --- Vías (de los recorridos GPS, en píxeles) -------------------------------------------------
N_ESTE = (788, 476)      # entrada lateral este (Unidad Administrativa)
N_ENT = (787, 522)       # entrada principal: cruce del pasillo con el acceso
N_RAMPA = (785, 566)     # pie de la rampa (Ent-1 Rampa del croquis)
N_CRUCE1 = (843, 596)    # Cruce 1 del croquis
N_GIRO = (782, 752)      # fin del paso de cebra (Tramo 1)
N_AV = (566, 810)        # salida a la avenida
N_PAS_O = (688, 518)     # extremo oeste del pasillo frontal
N_PAS_E = (829, 533)     # extremo este del pasillo frontal (borde del parqueo)

VIAS = [
    {"CODIGO": "CAMPUS-ADM-V01", "TIPO": "PASILLO_TECHADO", "NOMBRE": "Pasillo frontal (oeste)",
     "SUPERFICIE": "cemento", "TECHADO": True, "ACCESIBLE": True,
     "px": [N_PAS_O, (703, 514), (709, 507), (717, 499), (726, 499), (735, 514), (743, 520),
            (764, 520), (775, 520), N_ENT]},
    {"CODIGO": "CAMPUS-ADM-V02", "TIPO": "PASILLO_TECHADO", "NOMBRE": "Pasillo frontal (este)",
     "SUPERFICIE": "cemento", "TECHADO": True, "ACCESIBLE": True,
     "px": [N_ENT, (798, 524), (811, 530), N_PAS_E]},
    {"CODIGO": "CAMPUS-ADM-V03", "TIPO": "SENDERO", "NOMBRE": "Acceso lateral este",
     "SUPERFICIE": "cemento", "TECHADO": False, "ACCESIBLE": True,
     "px": [N_ESTE, (788, 505), N_ENT]},
    {"CODIGO": "CAMPUS-ADM-V04", "TIPO": "SENDERO", "NOMBRE": "Rampa de la entrada principal (Ent-1)",
     "SUPERFICIE": "cemento", "TECHADO": False, "ACCESIBLE": True,
     "px": [N_ENT, N_RAMPA]},
    {"CODIGO": "CAMPUS-ADM-V05", "TIPO": "SENDERO", "NOMBRE": "Tramo 2 (rampa – Cruce 1)",
     "SUPERFICIE": "cemento", "TECHADO": False, "ACCESIBLE": True,
     "px": [N_RAMPA, N_CRUCE1]},
    {"CODIGO": "CAMPUS-ADM-V06", "TIPO": "SENDERO", "NOMBRE": "Tramo 1 (paso de cebra)",
     "SUPERFICIE": "cemento", "TECHADO": False, "ACCESIBLE": True,
     "px": [N_CRUCE1, (850, 659), (841, 700), (808, 715), (795, 747), N_GIRO]},
    {"CODIGO": "CAMPUS-ADM-V07", "TIPO": "SENDERO", "NOMBRE": "Sendero a la avenida",
     "SUPERFICIE": "cemento", "TECHADO": False, "ACCESIBLE": True,
     "px": [N_GIRO, (624, 767), N_AV]},
]

NODOS = {"N_ESTE": N_ESTE, "N_ENT": N_ENT, "N_RAMPA": N_RAMPA, "N_CRUCE1": N_CRUCE1,
         "N_PAS_O": N_PAS_O, "N_PAS_E": N_PAS_E}


def coleccion(features):
    return {"type": "FeatureCollection",
            "crs": {"type": "name", "properties": {"name": "urn:ogc:def:crs:EPSG::4326"}},
            "features": features}


def escribir():
    SALIDA.mkdir(parents=True, exist_ok=True)
    ed = [{"type": "Feature", "properties": {"CODIGO": e["CODIGO"]},
           "geometry": {"type": "Polygon", "coordinates": e["geom"]}} for e in EDIFICIOS]
    ar = [{"type": "Feature", "properties": {k: v for k, v in a.items() if k != "px"},
           "geometry": {"type": "Polygon", "coordinates": [anillo(a["px"])]}} for a in AREAS]
    vi = [{"type": "Feature", "properties": {k: v for k, v in v.items() if k != "px"},
           "geometry": {"type": "LineString", "coordinates": [lonlat(*p) for p in v["px"]]}} for v in VIAS]
    for nombre, fc in (("edificio", ed), ("area", ar), ("via", vi)):
        (SALIDA / f"{nombre}.geojson").write_text(json.dumps(coleccion(fc), ensure_ascii=False, indent=1),
                                                  encoding="utf-8")
    print("GeoJSON escritos en", SALIDA)


if __name__ == "__main__":
    escribir()
