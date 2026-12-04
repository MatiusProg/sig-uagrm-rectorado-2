import { useEffect, useRef } from 'react'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { CAPAS, fotoUrl, nombrePiso, type Capa, type Datos, type Feature, type Props, type Resultado } from '../lib/api'

export type Base = 'satelite' | 'calles'
export type Foco = { lon: number; lat: number; codigo?: string; zoom?: number; n: number }
export type RutaDibujo = { linea: GeoJSON.Geometry; origen: [number, number]; destino: [number, number] }

type Opciones = {
  datos: Datos | null
  visibles: Record<Capa, boolean>
  piso: number | null
  base: Base
  foco: Foco | null
  resaltados: Resultado[]
  buffer: { lon: number; lat: number; radio: number } | null
  poligono: string | null
  ruta: RutaDibujo | null
  modoClick: boolean
  onClickMapa: (lon: number, lat: number) => void
  onPopup?: () => void
}

const CENTRO: L.LatLngExpression = [-17.77548, -63.19205]

const ETIQUETAS: Record<string, string> = {
  codigo: 'Código', tipo_nombre: 'Tipo', piso: 'Piso', unidad_nombre: 'Unidad', edificio_nombre: 'Edificio',
  referencia: 'Referencia', encargado: 'Responsable', horario: 'Horario', telefono: 'Teléfono',
  descripcion: 'Descripción', nota: 'Nota', uso: 'Uso', pisos: 'Plantas', area_m2: 'Área (m²)',
  material: 'Material', acceso: 'Acceso', superficie: 'Superficie', techado: 'Techado', accesible: 'Accesible',
  longitud_m: 'Longitud (m)', llegada_sin_escaleras: 'Se llega sin escaleras', verificado_en: 'Verificado en campo',
}

const esc = (s: unknown) =>
  String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]!)

function valor(k: string, v: unknown) {
  if (typeof v === 'boolean') return v ? 'Sí' : 'No'
  if (k === 'piso') return nombrePiso(v as number)
  return esc(v)
}

function popupHtml(p: Props) {
  const filas = Object.entries(ETIQUETAS)
    .filter(([k]) => p[k] !== null && p[k] !== undefined && p[k] !== '')
    .map(([k, et]) => `<tr><th>${et}</th><td>${valor(k, p[k])}</td></tr>`)
    .join('')
  const fotos = (p.fotos ?? [])
    .map((r) => `<a href="${fotoUrl(r)}" target="_blank" rel="noreferrer"><img src="${fotoUrl(r)}" alt="" loading="lazy"/></a>`)
    .join('')
  return `<div class="popup"><h3>${esc(p.nombre ?? p.codigo)}</h3>${fotos ? `<div class="fotos">${fotos}</div>` : ''}<table>${filas}</table></div>`
}

function estilo(capa: Capa, p: Props): L.PathOptions {
  const color = p.color ?? '#888'
  if (capa === 'edificio') return { color: '#E5484D', weight: 3, fillColor: '#E5484D', fillOpacity: 0.25 }
  if (capa === 'area') return { color, weight: 2, fillColor: color, fillOpacity: 0.35 }
  if (capa === 'via')
    return { color: p.techado ? '#F5D90A' : '#4CC3FF', weight: 5, opacity: 0.95, dashArray: p.accesible === false ? '6 6' : undefined }
  return { color: '#fff', weight: 2, fillColor: color, fillOpacity: 1 }
}

export default function Mapa(o: Opciones) {
  const div = useRef<HTMLDivElement>(null)
  const mapa = useRef<L.Map | null>(null)
  const bases = useRef<Record<Base, L.TileLayer> | null>(null)
  const capas = useRef<Partial<Record<Capa, L.GeoJSON>>>({})
  const porCodigo = useRef<Map<string, L.Layer>>(new Map())
  const extras = useRef<L.LayerGroup | null>(null)
  const onClick = useRef(o.onClickMapa)
  const modo = useRef(o.modoClick)
  const onPopup = useRef(o.onPopup)
  useEffect(() => { onClick.current = o.onClickMapa; modo.current = o.modoClick; onPopup.current = o.onPopup })

  // Crear el mapa una sola vez
  useEffect(() => {
    if (!div.current || mapa.current) return
    const m = L.map(div.current, { center: CENTRO, zoom: 19, maxZoom: 21, zoomControl: true })
    bases.current = {
      satelite: L.tileLayer(
        'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
        { maxZoom: 21, maxNativeZoom: 19, attribution: 'Imagen © Esri, Maxar, Earthstar Geographics' },
      ),
      calles: L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
        maxZoom: 21, maxNativeZoom: 19, attribution: '© colaboradores de OpenStreetMap',
      }),
    }
    L.control.scale({ metric: true, imperial: false }).addTo(m)
    extras.current = L.layerGroup().addTo(m)
    m.on('click', (e: L.LeafletMouseEvent) => onClick.current(e.latlng.lng, e.latlng.lat))
    m.on('popupopen', () => onPopup.current?.())
    mapa.current = m
    return () => {
      m.remove()
      mapa.current = null
    }
  }, [])

  // Mapa base
  useEffect(() => {
    const m = mapa.current
    if (!m || !bases.current) return
    for (const [k, t] of Object.entries(bases.current)) {
      if (k === o.base) t.addTo(m).bringToBack()
      else t.remove()
    }
  }, [o.base])

  // Capas temáticas (se rehacen cuando cambian datos, piso o visibilidad)
  useEffect(() => {
    const m = mapa.current
    if (!m || !o.datos) return
    for (const l of Object.values(capas.current)) l?.remove()
    capas.current = {}
    porCodigo.current.clear()
    for (const capa of CAPAS) {
      if (!o.visibles[capa]) continue
      const fc = o.datos[capa]
      const feats = fc.features.filter(
        (f) => o.piso === null || !('piso' in f.properties) || f.properties.piso === null || f.properties.piso === o.piso,
      )
      const layer = L.geoJSON({ type: 'FeatureCollection', features: feats } as GeoJSON.FeatureCollection, {
        style: (f) => estilo(capa, (f as unknown as Feature).properties),
        pointToLayer: (f, latlng) =>
          L.circleMarker(latlng, {
            ...estilo(capa, (f as unknown as Feature).properties),
            radius: capa === 'ambiente' ? 8 : 6,
          }),
        onEachFeature: (f, l) => {
          const p = (f as unknown as Feature).properties
          l.bindPopup(popupHtml(p), { maxWidth: Math.min(320, window.innerWidth - 60), autoPanPadding: [12, 12] })
          l.on('click', (e: L.LeafletMouseEvent) => {
            if (!modo.current) return
            l.closePopup()
            onClick.current(e.latlng.lng, e.latlng.lat)
          })
          l.bindTooltip(esc(p.nombre ?? p.codigo), { direction: 'top', sticky: capa !== 'ambiente' && capa !== 'punto_interes' })
          porCodigo.current.set(p.codigo, l)
        },
      })
      layer.addTo(m)
      capas.current[capa] = layer
    }
    // orden de dibujo: polígonos abajo, puntos arriba
    capas.current.via?.bringToFront()
    capas.current.ambiente?.bringToFront()
    capas.current.punto_interes?.bringToFront()
  }, [o.datos, o.visibles, o.piso])

  // Resaltados, buffer, polígono consultado y ruta
  useEffect(() => {
    const g = extras.current
    if (!g || !mapa.current) return
    g.clearLayers()
    if (o.buffer) {
      L.circle([o.buffer.lat, o.buffer.lon], {
        radius: o.buffer.radio, color: '#FF8A00', weight: 2, fillOpacity: 0.12, dashArray: '4 4',
      }).addTo(g)
      L.circleMarker([o.buffer.lat, o.buffer.lon], { radius: 5, color: '#FF8A00', fillOpacity: 1 }).addTo(g)
    }
    if (o.poligono && o.datos) {
      const f = [...o.datos.edificio.features, ...o.datos.area.features].find((x) => x.properties.codigo === o.poligono)
      if (f) L.geoJSON(f as unknown as GeoJSON.Feature, { style: { color: '#FF8A00', weight: 4, fillOpacity: 0.05 } }).addTo(g)
    }
    for (const r of o.resaltados) {
      L.circleMarker([r.lat, r.lon], { radius: 13, color: '#FF8A00', weight: 3, fill: false }).addTo(g)
    }
    if (o.ruta) {
      L.geoJSON(o.ruta.linea as GeoJSON.Geometry, { style: { color: '#FF2D55', weight: 7, opacity: 0.9 } }).addTo(g)
      const coords = o.ruta.linea.type === 'LineString' ? (o.ruta.linea.coordinates as number[][]) :
        o.ruta.linea.type === 'MultiLineString' ? (o.ruta.linea.coordinates as number[][][]).flat() : []
      if (coords.length) {
        const ini = coords[0], fin = coords[coords.length - 1]
        const dist = (a: number[], b: [number, number]) => Math.hypot(a[0] - b[0], a[1] - b[1])
        // conectar origen/destino con el extremo más cercano de la red
        const [a, b] = dist(ini, o.ruta.origen) <= dist(fin, o.ruta.origen) ? [ini, fin] : [fin, ini]
        L.polyline([[o.ruta.origen[1], o.ruta.origen[0]], [a[1], a[0]]], { color: '#FF2D55', weight: 3, dashArray: '4 6' }).addTo(g)
        L.polyline([[b[1], b[0]], [o.ruta.destino[1], o.ruta.destino[0]]], { color: '#FF2D55', weight: 3, dashArray: '4 6' }).addTo(g)
      }
      L.circleMarker([o.ruta.origen[1], o.ruta.origen[0]], { radius: 8, color: '#fff', weight: 3, fillColor: '#30A46C', fillOpacity: 1 })
        .bindTooltip('Origen').addTo(g)
      L.circleMarker([o.ruta.destino[1], o.ruta.destino[0]], { radius: 8, color: '#fff', weight: 3, fillColor: '#FF2D55', fillOpacity: 1 })
        .bindTooltip('Destino').addTo(g)
    }
  }, [o.buffer, o.poligono, o.resaltados, o.ruta, o.datos])

  // Encuadrar una ruta nueva completa
  useEffect(() => {
    const m = mapa.current
    if (!m || !o.ruta) return
    const b = L.geoJSON(o.ruta.linea as GeoJSON.Geometry).getBounds()
      .extend([o.ruta.origen[1], o.ruta.origen[0]]).extend([o.ruta.destino[1], o.ruta.destino[0]])
    m.closePopup()
    m.fitBounds(b, { padding: [40, 40], maxZoom: 20 })
  }, [o.ruta])

  // Ir a un elemento
  useEffect(() => {
    const m = mapa.current
    if (!m || !o.foco) return
    m.flyTo([o.foco.lat, o.foco.lon], o.foco.zoom ?? Math.max(m.getZoom(), 19), { duration: 0.6 })
    const l = o.foco.codigo ? porCodigo.current.get(o.foco.codigo) : undefined
    if (l) setTimeout(() => (l as L.Path).openPopup?.(), 650)
  }, [o.foco])

  useEffect(() => {
    div.current?.classList.toggle('modo-click', o.modoClick)
  }, [o.modoClick])

  return <div ref={div} className="mapa" />
}
