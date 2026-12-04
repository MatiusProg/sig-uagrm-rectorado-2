import { supabase } from './supabase'

export type Props = Record<string, unknown> & {
  codigo: string
  nombre?: string
  tipo?: string
  tipo_nombre?: string
  color?: string
  piso?: number | null
  fotos?: string[]
}

export type Feature = {
  type: 'Feature'
  geometry: { type: string; coordinates: unknown }
  properties: Props
}

export type FC = { type: 'FeatureCollection'; features: Feature[] }

export const CAPAS = ['edificio', 'area', 'via', 'ambiente', 'punto_interes'] as const
export type Capa = (typeof CAPAS)[number]

export const NOMBRE_CAPA: Record<Capa, string> = {
  edificio: 'Edificios',
  area: 'Áreas (parqueos, áreas verdes)',
  via: 'Vías y senderos',
  ambiente: 'Ambientes (oficinas)',
  punto_interes: 'Puntos de interés',
}

export type Datos = Record<Capa, FC>

export type Leyenda = { capa: string; categoria: string; codigo: string; nombre: string; color: string; orden: number }

export type Resultado = {
  capa: string
  codigo: string
  nombre: string
  tipo?: string
  detalle?: string
  piso?: number | null
  distancia_m?: number
  lon: number
  lat: number
}

export type Ruta = {
  encontrada: boolean
  motivo?: string
  longitud_m?: number
  ruta?: { type: string; coordinates: unknown }
  seguridad?: { codigo: string; tipo: string; nombre: string }[]
}

async function rpc<T>(fn: string, args: Record<string, unknown>): Promise<T> {
  const { data, error } = await supabase.rpc(fn, args)
  if (error) throw new Error(`${fn}: ${error.message}`)
  return data as T
}

export async function cargarDatos(): Promise<Datos> {
  const fcs = await Promise.all(CAPAS.map((c) => rpc<FC>('capa', { nombre: c })))
  return Object.fromEntries(CAPAS.map((c, i) => [c, fcs[i]])) as Datos
}

export async function cargarLeyenda(): Promise<Leyenda[]> {
  const { data, error } = await supabase.from('v_leyenda').select('*').order('orden')
  if (error) throw new Error(error.message)
  return data as Leyenda[]
}

export async function buscar(q: string): Promise<Resultado[]> {
  const filas = await rpc<{ capa: string; codigo: string; nombre: string; detalle: string; lon: number; lat: number }[]>(
    'buscar',
    { q },
  )
  return filas.map((f) => ({ ...f }))
}

export async function cercaDe(lon: number, lat: number, radio_m: number): Promise<Resultado[]> {
  const filas = await rpc<
    { capa: string; codigo: string; nombre: string; tipo: string; piso: number | null; distancia_m: number; lon_e: number; lat_e: number }[]
  >('cerca_de', { lon, lat, radio_m })
  return filas.map((f) => ({ ...f, lon: f.lon_e, lat: f.lat_e }))
}

export async function dentroDe(codigo: string, piso: number | null): Promise<Resultado[]> {
  return rpc<Resultado[]>('dentro_de', { codigo_poligono: codigo, piso_filtro: piso })
}

export async function calcularRuta(
  o: [number, number],
  d: [number, number],
  soloAccesible: boolean,
): Promise<Ruta> {
  return rpc<Ruta>('ruta', { o_lon: o[0], o_lat: o[1], d_lon: d[0], d_lat: d[1], solo_accesible: soloAccesible })
}

/** Coordenada representativa [lon, lat] de un elemento (punto, centro de línea o de polígono). */
export function centro(f: Feature): [number, number] {
  const g = f.geometry
  if (g.type === 'Point') return g.coordinates as [number, number]
  let pts: [number, number][] = []
  if (g.type === 'LineString') pts = g.coordinates as [number, number][]
  else if (g.type === 'MultiPolygon') pts = (g.coordinates as [number, number][][][])[0][0]
  else if (g.type === 'Polygon') pts = (g.coordinates as [number, number][][])[0]
  if (g.type === 'LineString') return pts[Math.floor(pts.length / 2)]
  const n = pts.length - 1 || 1
  return [pts.slice(0, n).reduce((s, p) => s + p[0], 0) / n, pts.slice(0, n).reduce((s, p) => s + p[1], 0) / n]
}

export const fotoUrl = (ruta: string) => `/fotos/${ruta}`

export const nombrePiso = (p: number | null | undefined) =>
  p === null || p === undefined ? '—' : p === 0 ? 'Planta baja' : p < 0 ? `Sótano ${-p}` : `Piso ${p}`
