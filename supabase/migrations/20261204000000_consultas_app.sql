-- Funciones que usa la app web: capas en GeoJSON y consultas espaciales.
-- Todas son "create or replace": la migración se puede volver a correr sin error.

-- ---------------------------------------------------------------------------------------------
-- capa(nombre): FeatureCollection lista para Leaflet, con los atributos y el estilo del catálogo.
-- ---------------------------------------------------------------------------------------------
create or replace function public.capa(nombre text)
returns jsonb
language plpgsql
stable
set search_path = public, extensions
as $$
declare
  r jsonb;
begin
  if nombre = 'edificio' then
    select jsonb_agg(jsonb_build_object('type', 'Feature', 'geometry', st_asgeojson(e.geom)::jsonb,
      'properties', jsonb_build_object('codigo', e.codigo, 'nombre', e.nombre, 'alias', e.alias, 'uso', e.uso,
        'pisos', e.pisos, 'ascensor', e.ascensor, 'descripcion', e.descripcion, 'area_m2', e.area_m2,
        'sede', s.codigo, 'grupo', e.grupo_id,
        'fotos', (select coalesce(jsonb_agg(f.ruta order by f.principal desc, f.id), '[]') from foto f where f.edificio_id = e.id))))
      into r
    from edificio e join sede s on s.id = e.sede_id
    where e.geom is not null;
  elsif nombre = 'area' then
    select jsonb_agg(jsonb_build_object('type', 'Feature', 'geometry', st_asgeojson(a.geom)::jsonb,
      'properties', jsonb_build_object('codigo', a.codigo, 'nombre', coalesce(a.nombre, t.nombre), 'tipo', t.codigo,
        'tipo_nombre', t.nombre, 'categoria', t.categoria, 'color', t.color, 'material', a.material,
        'capacidad', a.capacidad, 'acceso', a.acceso, 'nota', a.nota, 'area_m2', a.area_m2, 'grupo', a.grupo_id,
        'fotos', (select coalesce(jsonb_agg(f.ruta order by f.principal desc, f.id), '[]') from foto f where f.area_id = a.id))))
      into r
    from area a join tipo_area t on t.id = a.tipo_area_id;
  elsif nombre = 'via' then
    select jsonb_agg(jsonb_build_object('type', 'Feature', 'geometry', st_asgeojson(v.geom)::jsonb,
      'properties', jsonb_build_object('codigo', v.codigo, 'nombre', coalesce(v.nombre, t.nombre), 'tipo', t.codigo,
        'tipo_nombre', t.nombre, 'categoria', t.categoria, 'color', t.color, 'superficie', v.superficie,
        'techado', v.techado, 'accesible', v.accesible, 'longitud_m', v.longitud_m, 'grupo', v.grupo_id)))
      into r
    from via v join tipo_via t on t.id = v.tipo_via_id;
  elsif nombre = 'ambiente' then
    select jsonb_agg(jsonb_build_object('type', 'Feature', 'geometry', st_asgeojson(a.geom)::jsonb,
      'properties', jsonb_build_object('codigo', a.codigo, 'nombre', a.nombre, 'tipo', a.tipo,
        'tipo_nombre', a.tipo_nombre, 'categoria', a.categoria, 'color', a.color, 'piso', a.piso,
        'unidad', a.unidad, 'unidad_nombre', a.unidad_nombre, 'edificio', a.edificio,
        'edificio_nombre', a.edificio_nombre, 'referencia', a.referencia, 'descripcion', a.descripcion,
        'encargado', coalesce(a.encargado, u.responsable), 'horario', a.horario, 'telefono', a.telefono,
        'verificado_en', a.verificado_en, 'llegada_sin_escaleras', a.llegada_sin_escaleras, 'grupo', a.grupo_id,
        'fotos', (select coalesce(jsonb_agg(f.ruta order by f.principal desc, f.id), '[]') from foto f where f.ambiente_id = a.id))))
      into r
    from v_ambiente a left join unidad u on u.id = a.unidad_id;
  elsif nombre = 'punto_interes' then
    select jsonb_agg(jsonb_build_object('type', 'Feature', 'geometry', st_asgeojson(p.geom)::jsonb,
      'properties', jsonb_build_object('codigo', p.codigo, 'nombre', coalesce(p.nombre, p.tipo_nombre), 'tipo', p.tipo,
        'tipo_nombre', p.tipo_nombre, 'categoria', p.categoria, 'color', p.color, 'piso', p.piso,
        'edificio', p.edificio, 'accesible', p.accesible, 'nota', p.nota,
        'llegada_sin_escaleras', p.llegada_sin_escaleras, 'verificado_en', p.verificado_en, 'grupo', p.grupo_id,
        'fotos', (select coalesce(jsonb_agg(f.ruta order by f.principal desc, f.id), '[]') from foto f where f.punto_interes_id = p.id))))
      into r
    from v_punto_interes p;
  else
    raise exception 'Capa desconocida: %', nombre;
  end if;
  return jsonb_build_object('type', 'FeatureCollection', 'features', coalesce(r, '[]'::jsonb));
end;
$$;
comment on function public.capa is 'Capa completa en GeoJSON (WGS84) con atributos y estilo, para la app web.';

-- ---------------------------------------------------------------------------------------------
-- cerca_de: consulta espacial por proximidad (buffer de radio_m metros alrededor de un punto).
-- ---------------------------------------------------------------------------------------------
create or replace function public.cerca_de(lon double precision, lat double precision, radio_m integer default 30)
returns table (capa text, codigo text, nombre text, tipo text, piso smallint, distancia_m numeric,
               lon_e double precision, lat_e double precision)
language sql
stable
set search_path = public, extensions
as $$
  with p as (select st_setsrid(st_makepoint(lon, lat), 4326)::geography as g)
  select * from (
    select 'ambiente'::text, a.codigo, a.nombre, ta.nombre, a.piso,
           round(st_distance(a.geom::geography, p.g)::numeric, 1), st_x(a.geom), st_y(a.geom)
    from ambiente a join tipo_ambiente ta on ta.id = a.tipo_ambiente_id, p
    where st_dwithin(a.geom::geography, p.g, radio_m)
    union all
    select 'punto_interes', pi.codigo, coalesce(pi.nombre, tp.nombre), tp.nombre, pi.piso,
           round(st_distance(pi.geom::geography, p.g)::numeric, 1), st_x(pi.geom), st_y(pi.geom)
    from punto_interes pi join tipo_punto tp on tp.id = pi.tipo_punto_id, p
    where st_dwithin(pi.geom::geography, p.g, radio_m)
    union all
    select 'area', ar.codigo, coalesce(ar.nombre, t.nombre), t.nombre, null::smallint,
           round(st_distance(ar.geom::geography, p.g)::numeric, 1), st_x(st_pointonsurface(ar.geom)), st_y(st_pointonsurface(ar.geom))
    from area ar join tipo_area t on t.id = ar.tipo_area_id, p
    where st_dwithin(ar.geom::geography, p.g, radio_m)
    union all
    select 'edificio', e.codigo, e.nombre, e.uso, null::smallint,
           round(st_distance(e.geom::geography, p.g)::numeric, 1), st_x(e.centro), st_y(e.centro)
    from edificio e, p
    where e.geom is not null and st_dwithin(e.geom::geography, p.g, radio_m)
  ) x
  order by 6, 1;
$$;
comment on function public.cerca_de is 'Consulta espacial: elementos a menos de radio_m metros del punto (st_dwithin sobre geography).';

-- ---------------------------------------------------------------------------------------------
-- dentro_de: consulta espacial por contención (qué hay dentro de un edificio o un área).
-- ---------------------------------------------------------------------------------------------
create or replace function public.dentro_de(codigo_poligono text, piso_filtro integer default null)
returns table (capa text, codigo text, nombre text, tipo text, piso smallint,
               lon double precision, lat double precision)
language sql
stable
set search_path = public, extensions
as $$
  with pol as (
    select geom from edificio where codigo = codigo_poligono and geom is not null
    union all
    select geom from area where codigo = codigo_poligono
  )
  select 'ambiente'::text, a.codigo, a.nombre, ta.nombre, a.piso, st_x(a.geom), st_y(a.geom)
  from ambiente a join tipo_ambiente ta on ta.id = a.tipo_ambiente_id, pol
  where st_contains(pol.geom, a.geom) and (piso_filtro is null or a.piso = piso_filtro)
  union all
  select 'punto_interes', p.codigo, coalesce(p.nombre, tp.nombre), tp.nombre, p.piso, st_x(p.geom), st_y(p.geom)
  from punto_interes p join tipo_punto tp on tp.id = p.tipo_punto_id, pol
  where st_contains(pol.geom, p.geom) and (piso_filtro is null or p.piso = piso_filtro)
  union all
  select 'via', v.codigo, coalesce(v.nombre, tv.nombre), tv.nombre, null::smallint,
         st_x(st_lineinterpolatepoint(v.geom, 0.5)), st_y(st_lineinterpolatepoint(v.geom, 0.5))
  from via v join tipo_via tv on tv.id = v.tipo_via_id, pol
  where st_intersects(pol.geom, v.geom) and piso_filtro is null
  order by 1, 5, 3;
$$;
comment on function public.dentro_de is 'Consulta espacial: elementos contenidos en el polígono de un edificio o área (st_contains).';

grant execute on function public.capa(text) to anon, authenticated;
grant execute on function public.cerca_de(double precision, double precision, integer) to anon, authenticated;
grant execute on function public.dentro_de(text, integer) to anon, authenticated;
