"""ETL del levantamiento de campo (SW Maps) → Supabase, grupo RECT2.

Lee los proyectos crudos de datos/campo/swmaps/*.swmz y la digitalización de
scripts/etl/digitalizar.py, aplica la curaduría de abajo (qué registro se queda, con qué código,
y si su posición se corrige) y genera:

  - datos/carga/carga-rect2.sql        SQL idempotente: borra y vuelve a cargar lo del grupo 2
  - web/public/fotos/RECT2/<CODIGO>/   fotos reducidas a 1280 px (las sirve la web)

Uso:
  python scripts/etl/cargar_campo.py                 # solo genera
  python scripts/etl/cargar_campo.py --aplicar dev   # genera y carga en Supabase dev
  python scripts/etl/cargar_campo.py --aplicar prod

Las contraseñas se leen del .env de la raíz (SUPABASE_DB_PASSWORD_DEV / _PROD).
"""
import argparse
import datetime as dt
import os
import sqlite3
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import digitalizar as dg  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
RAIZ = Path(__file__).resolve().parents[2]
CRUDOS = RAIZ / "datos" / "campo" / "swmaps"
SQL_SALIDA = RAIZ / "datos" / "carga" / "carga-rect2.sql"
FOTOS_WEB = RAIZ / "web" / "public" / "fotos"
FOTOS_KAREN = RAIZ / "datos" / "campo" / "fotos-karen"
GRUPO = 2
EDIF = "CAMPUS-ADM"

# --------------------------------------------------------------------------------------------
# Organigrama (fuente: uagrm.edu.bo/unidades-administrativas/rectorado, ver docs/reparticion-rectorado.md)
# --------------------------------------------------------------------------------------------
UNIDADES = [
    # codigo, nombre, sigla, tipo, padre, responsable, cargo
    ("RECT", "Rectorado", None, "autoridad", None, "Dr. Reinerio Vargas Banegas", "Rector"),
    ("SG", "Secretaría General", "SG", "direccion", "RECT", None, None),
    ("PLAN", "Planificación", "PLAN", "direccion", "RECT", "Msc. Jhonny David Atila Lijerón", "Director"),
    ("UJL", "Unidad Jurídico Legal", "UJL", "departamento", "RECT", None, None),
    ("AUD", "Auditoría Interna", "AUD", "departamento", "RECT", "Lic. Magrith Pardo Espinosa", "Jefa"),
    ("DH", "Desarrollo Humano", "DH", "departamento", "RECT", "M.Sc. Edgar Omar Mendez Justiniano", "Director"),
    ("DAEF", "Dirección Administrativa Económica y Financiera", "DAEF", "direccion", "RECT",
     "MSc. Berman Hillman Gil", "Director"),
    ("DAEF-AF", "Activo Fijo", "AF", "departamento", "DAEF", None, None),
    ("DAEF-CC", "Compras y Contrataciones", "CC", "departamento", "DAEF", None, None),
    ("DAEF-IEU", "Infraestructura y Equipamiento Universitario", "IEU", "departamento", "DAEF", None, None),
    ("DAEF-MMU", "Mantenimiento y Mejoramiento Universitario", "MMU", "departamento", "DAEF", None, None),
    ("DAEF-PRES", "Presupuesto", "PRES", "departamento", "DAEF", None, None),
]

# --------------------------------------------------------------------------------------------
# Curaduría: un registro crudo (archivo, prefijo de uuid) → elemento de la base.
#   pos = None        se usa la coordenada de SW Maps
#   pos = (a, b)      se reubica dentro del edificio según el croquis (ver digitalizar.en_edificio)
#   pos = "N_..."     se ubica en un nodo de la red de vías
# Un mismo código puede recibir varios registros: se toma la geometría del primero y las
# fotos de todos.
# --------------------------------------------------------------------------------------------
# Croquis de Douglas: marco exterior del edificio en píxeles (x0, y0, x1, y1). Arriba = fachada norte
# (lo confirman los puntos de SW Maps, que caen todos del lado correcto aunque corridos 2–10 m).
CROQUIS_P1 = (15, 15, 610, 765)  # datos/campo/croquis/douglas-piso-1.jpeg
CROQUIS_P2 = (10, 10, 608, 762)  # datos/campo/croquis/douglas-piso-2.jpeg


def croquis(marco, x, y):
    """Píxel del croquis → posición local (a, b) del edificio (ver digitalizar.en_edificio)."""
    x0, y0, x1, y1 = marco
    return round((x - x0) / (x1 - x0), 3), round(1 - (y - y0) / (y1 - y0), 3)


SIN_ACCESO = "Del croquis del piso 2: no hubo acceso para relevar qué unidad ocupa la oficina."


def oficina_p2(n, x, y):
    return dict(nombre=f"Oficina {n}", tipo="OFICINA", unidad=None, piso=2, pos=croquis(CROQUIS_P2, x, y),
                crudos=[], descripcion=SIN_ACCESO)


AMBIENTES = {
    "CAMPUS-ADM-SG": dict(nombre="Secretaría General", tipo="SECRETARIA", unidad="SG", piso=0, pos=(0.15, 0.25),
                          referencia="Al lado del cajero del Banco Ganadero",
                          crudos=[("cristian", "070d18ee")]),
    "CAMPUS-ADM-RECEP": dict(nombre="Recepción", tipo="OFICINA", unidad=None, piso=0, pos=(0.45, 0.30),
                             referencia="Frente a los asientos, al pie de las gradas",
                             crudos=[("cristian", "134be3c6"), ("cristian", "bb33e404")]),
    "CAMPUS-ADM-RECT": dict(nombre="Rectorado", tipo="OFICINA", unidad="RECT", piso=0, pos=(0.50, 0.75),
                            referencia="Acceso solo con autorización", crudos=[],
                            descripcion="Ubicado según el croquis de planta baja."),
    "CAMPUS-ADM-DIEU": dict(nombre="Departamento de Infraestructura y Equipamiento Universitario (DIEU)",
                            tipo="OFICINA", unidad="DAEF-IEU", piso=0, pos=(0.78, 0.15),
                            referencia="Frente a la entrada", crudos=[("yeison", "d1346183")]),
    "CAMPUS-ADM-ATM-MSC": dict(nombre="Cajero automático Banco Mercantil Santa Cruz", tipo="CAJA", unidad=None,
                               piso=0, pos=(0.90, 0.08), referencia="En la entrada principal",
                               crudos=[("cristian", "7438439b")]),
    # Piso 1 (Douglas): en SW Maps se ubicaron a mano, sin GPS; la posición sale de su croquis
    "CAMPUS-ADM-DAEF": dict(nombre="Dirección Administrativa Económica y Financiera", tipo="OFICINA",
                            unidad="DAEF", piso=1, pos=croquis(CROQUIS_P1, 535, 236), crudos=[("douglas", "cdab1256")]),
    "CAMPUS-ADM-DAEF-SEC": dict(nombre="Secretaría DAF", tipo="SECRETARIA", unidad="DAEF", piso=1,
                                pos=croquis(CROQUIS_P1, 510, 88), crudos=[("douglas", "321aea35")]),
    "CAMPUS-ADM-AF": dict(nombre="Activo Fijo", tipo="OFICINA", unidad="DAEF-AF", piso=1,
                          pos=croquis(CROQUIS_P1, 535, 539), crudos=[("douglas", "15509df5")]),
    "CAMPUS-ADM-CC": dict(nombre="Compras y Contrataciones", tipo="OFICINA", unidad="DAEF-CC", piso=1,
                          pos=croquis(CROQUIS_P1, 114, 690), crudos=[("douglas", "337254b8")]),
    "CAMPUS-ADM-IEU": dict(nombre="Infraestructura y Equipamiento Universitario", tipo="OFICINA",
                           unidad="DAEF-IEU", piso=1, pos=croquis(CROQUIS_P1, 89, 501), crudos=[("douglas", "5e65b077")]),
    "CAMPUS-ADM-MMU": dict(nombre="Mantenimiento y Mejoramiento Universitario", tipo="OFICINA",
                           unidad="DAEF-MMU", piso=1, pos=croquis(CROQUIS_P1, 311, 690), crudos=[("douglas", "9bcb1abe")]),
    "CAMPUS-ADM-PRES": dict(nombre="Presupuesto", tipo="OFICINA", unidad="DAEF-PRES", piso=1,
                            pos=croquis(CROQUIS_P1, 535, 388), crudos=[("douglas", "0d6e6b7f")]),
    "CAMPUS-ADM-CONT-SEC": dict(nombre="Secretaría de Contabilidad", tipo="SECRETARIA", unidad=None, piso=1,
                                pos=croquis(CROQUIS_P1, 114, 88), crudos=[("douglas", "d40da848")]),
    "CAMPUS-ADM-UJL": dict(nombre="Unidad Jurídico Legal", tipo="OFICINA", unidad="UJL", piso=1,
                           pos=croquis(CROQUIS_P1, 89, 274), crudos=[("douglas", "7a25ffe8")]),
    "CAMPUS-ADM-PLAN": dict(nombre="Unidad de Planificación", tipo="OFICINA", unidad="PLAN", piso=1,
                            pos=croquis(CROQUIS_P1, 311, 88), crudos=[("douglas", "124ec755")]),
    # Piso 2: solo el croquis de Douglas (centro de cada oficina)
    **{f"CAMPUS-ADM-OF{n}": oficina_p2(n, x, y) for n, x, y in (
        (201, 109, 75), (202, 307, 75), (203, 507, 75), (204, 524, 307), (205, 315, 696), (206, 510, 696),
        (207, 93, 232), (208, 93, 401), (209, 93, 553))},
}

PUNTOS = {
    "CAMPUS-ADM-ENT-PRINC": dict(tipo="ENTRADA", nombre="Entrada principal", piso=0, accesible=True, pos="N_ENT",
                                 crudos=[("yeison", "c2931df5"), ("luis", "fc5f5260")]),
    "CAMPUS-ADM-RAMPA": dict(tipo="RAMPA", nombre="Rampa de la entrada principal (Ent-1)", piso=0,
                             accesible=True, pos="N_RAMPA", crudos=[], exterior=True,
                             nota="Del croquis exterior: Ent-1 Rampa, accesible."),
    "CAMPUS-ADM-ENT-ESTE": dict(tipo="ENTRADA", nombre="Entrada lateral (Unidad Administrativa)", piso=0,
                                accesible=True, pos="N_ESTE",
                                crudos=[("cristian", "991e30f8"), ("cristian", "693d3bb1")]),
    "CAMPUS-ADM-ENT-RECT": dict(tipo="ENTRADA", nombre="Entrada del Rectorado", piso=0, accesible=False,
                                pos="N_PAS_O", nota="Solo se puede entrar con autorización.",
                                crudos=[("cristian", "8fe29d16")]),
    "CAMPUS-ADM-GRADAS": dict(tipo="GRADAS", nombre="Gradas principales", piso=1, accesible=False,
                              pos=croquis(CROQUIS_P1, 311, 388), crudos=[("douglas", "a51da683")]),
    "CAMPUS-ADM-SAN-P1": dict(tipo="SANITARIO", nombre="Baño del primer piso", piso=1, accesible=None,
                              pos=croquis(CROQUIS_P1, 510, 690), crudos=[("douglas", "db2ce3a7")]),
    "CAMPUS-ADM-GRADAS-P2": dict(tipo="GRADAS", nombre="Gradas principales (piso 2)", piso=2, accesible=False,
                                 pos=croquis(CROQUIS_P2, 308, 385), crudos=[], nota="Del croquis del piso 2."),
    "CAMPUS-ADM-SAN-P2-H": dict(tipo="SANITARIO", nombre="Baño de hombres (piso 2)", piso=2, accesible=None,
                                pos=croquis(CROQUIS_P2, 62, 696), crudos=[], nota="Del croquis del piso 2."),
    "CAMPUS-ADM-SAN-P2-M": dict(tipo="SANITARIO", nombre="Baño de mujeres (piso 2)", piso=2, accesible=None,
                                pos=croquis(CROQUIS_P2, 166, 696), crudos=[], nota="Del croquis del piso 2."),
}

# Registros que no se cargan y por qué (queda en el reporte)
DESCARTES = {
    ("yeison", "224e174a"): "sin geometría (duplicado de la entrada principal)",
    ("yeison", "058da28d"): "sin geometría (duplicado de 'Tarmo 1')",
    ("yeison", "19d05f10"): "recorrido usado para digitalizar el pasillo frontal (V01, V02)",
    ("luis", "4b30458a"): "recorrido usado para digitalizar el acceso, la rampa y los tramos 1 y 2 (V03–V07)",
    ("cristian", "79c1f148"): "sin geometría ni nombre",
    ("cristian", "8d3436bc"): "entrada sin nombre a 50 m del edificio: no se puede identificar",
}

FOTO_CAMPO = {"FOTO_PTA": "puerta", "FOTO_INT": "interior", "FOTO": "referencia", "FOTO_FACH": "fachada"}


# --------------------------------------------------------------------------------------------
def leer_crudos(tmp):
    """{(quien, uuid8): {...}} con atributos, coordenadas, fecha y carpeta de fotos."""
    registros = {}
    for swmz in sorted(CRUDOS.glob("*.swmz")):
        quien = swmz.stem.split("-")[0]
        destino = Path(tmp) / quien
        with zipfile.ZipFile(swmz) as z:
            z.extractall(destino)
        db = sqlite3.connect(next(destino.glob("Projects/*.swm2")))
        campos = dict(db.execute("select uuid, field_name from attribute_fields"))
        for fid, capa in db.execute("select f.uuid, l.name from features f join feature_layers l on l.uuid = f.layer_id"):
            attrs = {campos[f]: v for f, v in db.execute(
                "select field_id, value from attribute_values where item_id = ?", (fid,)) if v not in (None, "")}
            pts = db.execute("select lon, lat, time, accuracy_h from points where fid = ? order by seq", (fid,)).fetchall()
            registros[(quien, fid[:8])] = dict(
                capa=capa, attrs=attrs, pts=pts, fotos_dir=destino / "Photos",
                fecha=dt.datetime.fromtimestamp(pts[0][2] / 1000).date() if pts else None)
    return registros


def q(v):
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return str(v)
    return "'" + str(v).replace("'", "''") + "'"


def punto_sql(lonlat):
    return f"st_setsrid(st_makepoint({lonlat[0]}, {lonlat[1]}), 4326)"


def poligono_sql(anillos):
    wkt = "MULTIPOLYGON(((" + ", ".join(f"{x} {y}" for x, y in anillos[0]) + ")))"
    return f"st_geomfromtext('{wkt}', 4326)"


def linea_sql(coords):
    return f"st_geomfromtext('LINESTRING(" + ", ".join(f"{x} {y}" for x, y in coords) + ")', 4326)"


def ubicar(item, crudos):
    pos = item.get("pos")
    if isinstance(pos, tuple):
        return dg.en_edificio(*pos), "croquis"
    if isinstance(pos, str):
        return dg.lonlat(*dg.NODOS[pos]), "red de vías"
    lon, lat, _, prec = crudos[item["crudos"][0]]["pts"][0]
    return [round(lon, 7), round(lat, 7)], ("GPS" if prec else "ubicado a mano en el mapa")


def copiar_foto(origen, codigo, nombre):
    from PIL import Image, ImageOps
    destino = FOTOS_WEB / "RECT2" / codigo / nombre
    destino.parent.mkdir(parents=True, exist_ok=True)
    im = ImageOps.exif_transpose(Image.open(origen)).convert("RGB")
    im.thumbnail((1280, 1280))
    im.save(destino, "JPEG", quality=82, optimize=True)
    return f"RECT2/{codigo}/{nombre}"


def generar():
    out, reporte = [], []
    fotos = []  # (tabla_fk, codigo, ruta, tipo, principal, fecha, descripcion)
    with tempfile.TemporaryDirectory() as tmp:
        crudos = leer_crudos(tmp)
        usados = set()

        def fotos_de(codigo, claves):
            n = 0
            for clave in claves:
                r = crudos[clave]
                for campo, tipo in FOTO_CAMPO.items():
                    archivo = r["attrs"].get(campo)
                    if not archivo or not (r["fotos_dir"] / archivo).exists():
                        continue
                    n += 1
                    ruta = copiar_foto(r["fotos_dir"] / archivo, codigo, f"{tipo}-{n}.jpg")
                    yield ruta, tipo, n == 1, r["fecha"], f"Foto de {clave[0].capitalize()}"

        out.append("-- Generado por scripts/etl/cargar_campo.py. No editar a mano.")
        out.append(f"-- {dt.datetime.now():%Y-%m-%d %H:%M}")
        out.append("begin;")
        out.append(f"delete from public.foto where grupo_id = {GRUPO};")
        for t in ("via", "area", "punto_interes", "ambiente"):
            out.append(f"delete from public.{t} where grupo_id = {GRUPO};")
        out.append(f"delete from public.unidad where grupo_id = {GRUPO};")  # la FK padre se verifica al final
        out.append(f"delete from public.edificio where codigo = '{EDIF}';")

        # Edificio
        e = dg.EDIFICIOS[0]
        out.append(
            "insert into public.edificio (codigo, nombre, alias, sede_id, uso, pisos, ascensor, descripcion, geom, grupo_id) values ("
            f"'{EDIF}', 'Edificio Administrativo', array['Rectorado', 'Edificio del Rectorado'], "
            "(select id from public.sede where codigo = 'CAMPUS'), 'administrativo', 5, null, "
            "'Edificio de 5 plantas en el Campus (Av. Busch, 2do anillo). Digitalizado sobre imagen satelital y GPS de campo.', "
            f"{poligono_sql(e['geom'])}, {GRUPO});")
        fotos.append(("edificio_id", "edificio", EDIF,
                      copiar_foto(FOTOS_KAREN / "edificio-y-parqueo.jpeg", EDIF, "fachada-1.jpg"),
                      "fachada", True, dt.date(2026, 12, 4), "Foto de Karen"))

        # Unidades
        for cod, nom, sig, tipo, padre, resp, cargo in UNIDADES:
            padre_sql = f"(select id from public.unidad where codigo = '{padre}')" if padre else "null"
            out.append("insert into public.unidad (codigo, nombre, sigla, tipo, padre_id, responsable, cargo_responsable, grupo_id) "
                       f"values ({q(cod)}, {q(nom)}, {q(sig)}, {q(tipo)}, {padre_sql}, {q(resp)}, {q(cargo)}, {GRUPO});")

        # Ambientes
        for cod, a in AMBIENTES.items():
            geom, origen = ubicar(a, crudos)
            usados.update(a["crudos"])
            fecha = crudos[a["crudos"][0]]["fecha"] if a["crudos"] else None
            unidad = f"(select id from public.unidad where codigo = '{a['unidad']}')" if a["unidad"] else "null"
            desc = a.get("descripcion") or f"Posición: {origen}."
            out.append(
                "insert into public.ambiente (codigo, nombre, tipo_ambiente_id, unidad_id, edificio_id, piso, referencia, descripcion, verificado_en, geom, grupo_id) values ("
                f"{q(cod)}, {q(a['nombre'])}, (select id from public.tipo_ambiente where codigo = '{a['tipo']}'), {unidad}, "
                f"(select id from public.edificio where codigo = '{EDIF}'), {a['piso']}, {q(a.get('referencia'))}, {q(desc)}, "
                f"{q(fecha.isoformat() if fecha else None)}, {punto_sql(geom)}, {GRUPO});")
            for ruta, tipo, principal, f, d in fotos_de(cod, a["crudos"]):
                fotos.append(("ambiente_id", "ambiente", cod, ruta, tipo, principal, f, d))
            reporte.append(f"ambiente {cod:24} piso {a['piso']}  {origen:26} {len(a['crudos'])} registro(s)")

        # Puntos de interés
        for cod, p in PUNTOS.items():
            geom, origen = ubicar(p, crudos)
            usados.update(p["crudos"])
            fecha = crudos[p["crudos"][0]]["fecha"] if p["crudos"] else None
            nota = p.get("nota") or f"Posición: {origen}."
            ext = "'PQS'" if p["tipo"] == "EXTINTOR" else "null"
            if p.get("exterior"):  # fuera del edificio: va a la sede, no al edificio
                ubic = "null, (select id from public.sede where codigo = 'CAMPUS')"
            else:
                ubic = f"(select id from public.edificio where codigo = '{EDIF}'), null"
            out.append(
                "insert into public.punto_interes (codigo, tipo_punto_id, nombre, edificio_id, sede_id, piso, accesible, nota, extintor_agente, verificado_en, geom, grupo_id) values ("
                f"{q(cod)}, (select id from public.tipo_punto where codigo = '{p['tipo']}'), {q(p['nombre'])}, "
                f"{ubic}, {p['piso']}, {q(p['accesible'])}, {q(nota)}, {ext}, "
                f"{q(fecha.isoformat() if fecha else None)}, {punto_sql(geom)}, {GRUPO});")
            for ruta, tipo, principal, f, d in fotos_de(cod, p["crudos"]):
                fotos.append(("punto_interes_id", "punto_interes", cod, ruta, tipo, principal, f, d))
            reporte.append(f"punto    {cod:24} piso {p['piso']}  {origen:26} {len(p['crudos'])} registro(s)")

        # Áreas
        for a in dg.AREAS:
            out.append(
                "insert into public.area (codigo, tipo_area_id, nombre, sede_id, material, acceso, nota, verificado_en, geom, grupo_id) values ("
                f"{q(a['CODIGO'])}, (select id from public.tipo_area where codigo = '{a['TIPO']}'), {q(a['NOMBRE'])}, "
                f"(select id from public.sede where codigo = 'CAMPUS'), {q(a['MATERIAL'])}, {q(a['ACCESO'])}, {q(a['NOTA'])}, "
                f"'2026-12-04', {poligono_sql([dg.anillo(a['px'])])}, {GRUPO});")
        for i, nombre in enumerate(["parqueo-paso-cebra.jpeg", "parqueo-motos.jpeg"], 1):
            fotos.append(("area_id", "area", "CAMPUS-PARQ-ADM",
                          copiar_foto(FOTOS_KAREN / nombre, "CAMPUS-PARQ-ADM", f"referencia-{i}.jpg"),
                          "referencia", i == 1, dt.date(2026, 12, 4), "Foto de Karen"))

        # Vías
        for v in dg.VIAS:
            coords = [dg.lonlat(*p) for p in v["px"]]
            out.append(
                "insert into public.via (codigo, tipo_via_id, nombre, sede_id, superficie, techado, accesible, verificado_en, geom, grupo_id) values ("
                f"{q(v['CODIGO'])}, (select id from public.tipo_via where codigo = '{v['TIPO']}'), {q(v['NOMBRE'])}, "
                f"(select id from public.sede where codigo = 'CAMPUS'), {q(v['SUPERFICIE'])}, {q(v['TECHADO'])}, "
                f"{q(v['ACCESIBLE'])}, '2026-12-02', {linea_sql(coords)}, {GRUPO});")

        # Fotos
        for fk, tabla, cod, ruta, tipo, principal, fecha, desc in fotos:
            out.append(
                f"insert into public.foto ({fk}, ruta, tipo, principal, descripcion, tomada_en, grupo_id) values ("
                f"(select id from public.{tabla} where codigo = '{cod}'), {q(ruta)}, {q(tipo)}, {q(principal)}, "
                f"{q(desc)}, {q(fecha.isoformat() if fecha else None)}, {GRUPO});")

        out.append("commit;")

        for clave, r in crudos.items():
            if clave in usados:
                continue
            motivo = DESCARTES.get(clave)
            if motivo is None:
                sys.exit(f"Registro crudo sin curaduría: {clave} {r['capa']} {r['attrs']}")
            reporte.append(f"descarte {clave[0]}/{clave[1]}: {motivo}")

    SQL_SALIDA.parent.mkdir(parents=True, exist_ok=True)
    SQL_SALIDA.write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(reporte))
    print(f"\n{len(AMBIENTES)} ambientes, {len(PUNTOS)} puntos, {len(dg.AREAS)} áreas, {len(dg.VIAS)} vías, "
          f"{len(fotos)} fotos → {SQL_SALIDA.relative_to(RAIZ)}")


def leer_env():
    env = {}
    for linea in (RAIZ / ".env").read_text(encoding="utf-8").splitlines():
        if "=" in linea and not linea.lstrip().startswith("#"):
            k, v = linea.split("=", 1)
            env[k.strip()] = v.strip()
    return env


def aplicar(ambiente):
    env = leer_env()
    sufijo = ambiente.upper()
    # Cada proyecto quedó en un clúster del pooler distinto (ver Supabase → Connect → Session pooler)
    host = {"DEV": "aws-1-sa-east-1", "PROD": "aws-0-sa-east-1"}[sufijo]
    conexion = (f"host={host}.pooler.supabase.com port=5432 dbname=postgres "
                f"user=postgres.{env[f'SUPABASE_PROJECT_REF_{sufijo}']} sslmode=require")
    proc = subprocess.run(["psql", conexion, "-v", "ON_ERROR_STOP=1", "-q", "-f", str(SQL_SALIDA)],
                          env={**os.environ, "PGPASSWORD": env[f"SUPABASE_DB_PASSWORD_{sufijo}"]})
    sys.exit(proc.returncode)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--aplicar", choices=["dev", "prod"])
    args = ap.parse_args()
    dg.escribir()
    generar()
    if args.aplicar:
        aplicar(args.aplicar)
