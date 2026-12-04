# Mapa de Infraestructura UAGRM — Oficinas Administrativas del Rectorado (2)

Plano digital y aplicación web, con consultas y rutas, de las oficinas del Rectorado (2) en el **Edificio Administrativo** del Campus Universitario de Santa Cruz de la Sierra.

Proyecto de la materia **Sistemas de Información Geográfica (INF442-SA)** · Semestre 2-2026 · UAGRM, Facultad de Ingeniería en Ciencias de la Computación y Telecomunicaciones. **Punto 2 del enunciado**, grupo Rectorado (2).

> **Repositorio público.** No guarda contraseñas ni claves privadas (van en `.env` y en los secretos de GitHub) ni datos personales de los integrantes más allá de sus nombres.

---

## Dónde está desplegado

| Qué | Enlace |
|---|---|
| **Aplicación web (producción)** | <https://sig-uagrm.pages.dev> |
| Aplicación web (desarrollo) | <https://develop.sig-uagrm.pages.dev> |
| **Planos en PDF** (planta baja, piso 1, piso 2) | [`RECT2_Plano_PB.pdf`](arcgis/RECT2_Plano_PB.pdf) · [`RECT2_Plano_P1.pdf`](arcgis/RECT2_Plano_P1.pdf) · [`RECT2_Plano_P2.pdf`](arcgis/RECT2_Plano_P2.pdf) |
| Proyecto de ArcMap | [`arcgis/RECT2_Plano.mxd`](arcgis/RECT2_Plano.mxd) + [`arcgis/RECT2.gdb`](arcgis/RECT2.gdb) |
| **Modelo de datos común** (propuesto a los 22 grupos) | [documento](docs/diseno-bd.md) ([Word](docs/Diseno-BD-SIG-UAGRM.docx) · [PDF](docs/Diseno-BD-SIG-UAGRM.pdf)) · [SQL](supabase/migrations/20261119000000_modelo_datos.sql) |
| Repositorio | <https://github.com/MatiusProg/sig-uagrm-rectorado-2> |

**Instalarla en el celular:** abrir <https://sig-uagrm.pages.dev> en Chrome, recargar una vez y elegir ⋮ → **Instalar app**. Queda con su ícono y se abre sin la barra del navegador.

> **Antes de una defensa o demostración, entrar el día anterior a la aplicación** y comprobar que carga el mapa. El plan gratuito de Supabase pausa el proyecto tras días sin uso. El workflow [`keepalive.yml`](.github/workflows/keepalive.yml) lo consulta a diario para evitarlo.

---

## Qué hace

<p>
  <img src="docs/img/app/web-ruta.jpg" alt="Ruta desde la avenida hasta Presupuesto" width="640">
  <img src="docs/img/app/movil-ruta.jpg" alt="La ruta en el celular" width="190">
</p>

| Exigencia del enunciado | Cómo se cumple |
|---|---|
| Sistema de referencia **WGS84** | Todas las geometrías en EPSG:4326. UTM 20S solo como vista para medir en ArcMap |
| **Datos vectoriales** | Puntos (ambientes, puntos de interés), líneas (vías) y polígonos (edificio, áreas) |
| Información alfanumérica al tocar | Ficha con código, tipo, piso, unidad, responsable, referencia y fotos |
| Cálculo de superficies | `area_m2` y `longitud_m` se calculan solos en la base, en metros reales (`geography`) |
| **Consultas alfanuméricas** | `buscar()` sin tildes por nombre, sigla, unidad y servicios, más filtros de tipo, piso y unidad |
| **Consultas espaciales** | ¿Qué hay dentro? (`ST_Contains`) · ¿Qué hay cerca? (`ST_DWithin`) |
| Leyenda y tablas de infraestructura | Leyenda desde los catálogos de la base · tabla de atributos por capa con exportación CSV |
| **Punto 22: camino de inicio a fin** | pgRouting (Dijkstra) sobre la red de senderos, con opción «solo accesible» |
| Plano digital con leyenda | ArcMap 10.8: geodatabase con dominios y un plano por piso |
| Esquema común entre los 22 grupos | [Modelo de datos](docs/diseno-bd.md) compartido el 19-11-2026 |
| Punto 21: apuntar con el celular | **Pendiente** |

### Datos cargados

| Capa | Elementos | Detalle |
|---|---|---|
| Edificio | 1 | Edificio Administrativo (`CAMPUS-ADM`), 5 plantas, 983 m² |
| Ambientes | 24 | Planta baja 5 · piso 1 10 · piso 2 9 |
| Puntos de interés | 9 | Entradas, rampa, gradas y sanitarios |
| Áreas | 3 | Parqueo 1.438 m² · área verde 350 m² · jardín 247 m² |
| Vías | 7 | 209,1 m de red peatonal, 8 nodos |

Los pisos 3 y 4 no se pudieron levantar (sin autorización para ingresar). Del piso 2 solo hay croquis: se conoce la posición de las oficinas 201 a 209, no qué unidad ocupa cada una.

---

## Tecnologías

| Parte | Herramienta | Versión | Por qué |
|---|---|---|---|
| Levantamiento | SW Maps (Android) | — | GPS en WGS84, formularios con listas y fotos, gratis |
| Plano | ArcGIS Desktop (ArcMap) | **10.8** | El SIG de la materia: dominios, simbología y plano con leyenda |
| Base de datos | PostgreSQL + PostGIS | **17 · 3.3** | Consultas espaciales y superficies en SQL (estándar OGC) |
| Rutas | pgRouting | **3.4** | Camino mínimo dentro de la base |
| Servidor de datos | Supabase | — | PostGIS en la nube con API REST, seguridad por filas y fotos; dos proyectos (dev y prod) |
| Aplicación | React + Vite + TypeScript, como PWA | React 19 | Una sola app para PC y celular, instalable |
| Mapa web | Leaflet | — | Libre y liviano; lee GeoJSON de la base |
| Publicación | Cloudflare Pages | — | Gratis y con HTTPS (lo exige el GPS del celular) |
| ETL y scripts | Python 3 · arcpy (Python 2.7 de ArcGIS) | — | Carga repetible desde SW Maps y armado del plano |
| CI/CD | GitHub Actions | — | Lint, build y migraciones en cada PR; despliegue a dev y prod |

En clase se usan ActualMap y AspMap (VDS Technologies). El ingeniero aceptó otros lenguajes siempre que el resultado sea **web** y se pueda **integrar** entre grupos. Por qué se eligió cada herramienta, en [`docs/arquitectura.md`](docs/arquitectura.md).

---

## Cómo fluyen los datos

```
SW Maps (campo, WGS84) ──▶ scripts/etl/cargar_campo.py ──▶ Supabase (PostgreSQL + PostGIS + pgRouting)
   + croquis por piso        curaduría, ubicación,            reglas, vistas y funciones
                             carga SQL repetible                   │
scripts/etl/digitalizar.py ─────────┘                              ├──▶ App web / PWA (React + Leaflet)
   edificio, áreas y vías                                          │
                                                                   └──▶ scripts/etl/exportar_shp.py
                                                                          └─▶ scripts/arcgis/armar_arcmap.py
                                                                                geodatabase, .mxd y planos PDF
```

- Los interiores no se ubican por GPS (falla dentro del edificio): el croquis de cada piso se ajusta a las cuatro esquinas del edificio. Detalle en [`datos/campo/README.md`](datos/campo/README.md).
- La carga es **idempotente**: borra y vuelve a cargar lo del grupo 2, así que se puede ejecutar las veces que haga falta.

### Recargar los datos o rehacer el plano

```bash
python scripts/etl/cargar_campo.py                  # solo genera datos/carga/carga-rect2.sql
python scripts/etl/cargar_campo.py --aplicar dev    # y lo carga en Supabase dev
python scripts/etl/cargar_campo.py --aplicar prod   # o en producción

python scripts/etl/exportar_shp.py prod             # shapefiles WGS84 en datos/shp/
python scripts/arcgis/descargar_fondo.py            # imagen satelital de fondo (no se sube al repo)
C:\Python27\ArcGIS10.8\python.exe scripts\arcgis\armar_arcmap.py --gdb   # GDB, .mxd y planos
```

Las contraseñas de la base se leen del `.env` de la raíz (`SUPABASE_DB_PASSWORD_DEV` / `_PROD`). Los colores del plano salen de [`arcgis/simbologia/`](arcgis/simbologia/LEEME.txt).

---

## Correr la web en local

Requisitos: Node 20+.

```bash
cd web
cp .env.example .env.local   # completar con la URL y la clave anon de Supabase dev
npm install
npm run dev                  # http://localhost:5173
```

---

## Estructura

```
.github/       CI (lint, build, migraciones), despliegue y keep-alive
arcgis/        proyecto de ArcMap, geodatabase, simbología (.lyr) y planos PNG/PDF
datos/
  campo/       lo que llegó del campo: proyectos de SW Maps, croquis y fotos (no se editan)
  digitalizado/ edificio, áreas y vías en GeoJSON
  carga/       SQL generado por el ETL
  shp/         shapefiles exportados para ArcMap
  plantilla-swmaps/  plantilla de capas para el celular
docs/          enunciado, notas de clase, arquitectura, modelo de datos, guía de campo
scripts/
  etl/         digitalización, carga a Supabase y exportación a shapefile
  arcgis/      imagen de fondo y armado del plano con arcpy
  ea/          diagrama del modelo en Enterprise Architect
supabase/      migraciones de la base (modelo de datos y funciones de la app)
web/           aplicación React + Vite + TypeScript (PWA)
```

### Dónde mirar

| Si quieres… | Lee |
|---|---|
| **entender el modelo de datos común** | **[docs/diseno-bd.md](docs/diseno-bd.md)** — tablas, códigos, reglas automáticas y plantilla de campos |
| **levantar datos con el celular** | **[docs/guia-campo.md](docs/guia-campo.md)** — SW Maps paso a paso ([PDF](docs/Guia-Campo-RECT2.pdf)) |
| saber qué hizo cada integrante | [docs/reparto-tareas.md](docs/reparto-tareas.md) |
| ver cómo se repartieron las oficinas con Rectorado (1) y (3) | [docs/reparticion-rectorado.md](docs/reparticion-rectorado.md) |
| entender el stack, los ambientes y los secretos | [docs/arquitectura.md](docs/arquitectura.md) |
| ver qué pidió el ingeniero | [docs/notas-clases-y-sorteo.md](docs/notas-clases-y-sorteo.md) · [enunciado](docs/enunciado-proyecto-sig-2026.pdf) |
| saber de dónde salió cada dato | [datos/campo/README.md](datos/campo/README.md) |
| tocar la base de datos | [supabase/migrations/](supabase/migrations/) |

---

## Cómo contribuir

Ver [CONTRIBUTING.md](CONTRIBUTING.md). En resumen: se trabaja en una rama (`feat/...`, `datos/...`, `docs/...`), se abre un Pull Request a `develop` (despliega en dev) y, para producción, de `develop` a `main`. Las dos ramas están protegidas y exigen CI en verde.

## Equipo — Rectorado (2)

| Integrante | Responsabilidad |
|---|---|
| Luis Mateo Hurtado Castro | Modelo de datos, ETL, rutas y coordinación |
| Karen Paola Ortega Mancilla | Aplicación web, ArcMap y plano |
| Cristian Mamani Arcayne | Levantamiento del interior: planta baja |
| Douglas Padilla Severiche | Levantamiento del interior: piso 1 y superiores, croquis |
| Yeison Choque Leon | Levantamiento del exterior: entradas, rampa y senderos |
