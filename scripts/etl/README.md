# ETL: campo (SW Maps) → Supabase

| Script | Qué hace |
|---|---|
| `digitalizar.py` | Edificio, áreas y vías digitalizados sobre Esri World Imagery (z19) y los recorridos GPS. Escribe `datos/digitalizado/*.geojson` (WGS84). |
| `exportar_shp.py` | Exporta las 5 capas de Supabase a `datos/shp/` (shapefiles WGS84 para ArcMap 10.8). Necesita `pyshp`. |
| `cargar_campo.py` | Lee `datos/campo/swmaps/*.swmz`, aplica la curaduría (códigos, duplicados, posiciones corregidas con el croquis) y genera `datos/carga/carga-rect2.sql` y las fotos de `web/public/fotos/RECT2/`. |

```bash
python scripts/etl/cargar_campo.py                 # solo genera
python scripts/etl/cargar_campo.py --aplicar dev   # y carga en Supabase dev
python scripts/etl/cargar_campo.py --aplicar prod
```

- Lee las contraseñas del `.env` de la raíz (`SUPABASE_DB_PASSWORD_DEV` / `_PROD`) y usa `psql`. Necesita Pillow.
- La carga es idempotente: borra todo lo del grupo 2 y lo vuelve a insertar en una sola transacción.
- Cada registro crudo tiene que estar en la curaduría (`AMBIENTES`, `PUNTOS` o `DESCARTES`); si aparece uno nuevo el script se detiene.
- Controles después de cargar: `v_ambiente_fuera_de_edificio`, `v_via_desconectada`, `v_entrada_sin_via` (deben quedar vacías).
