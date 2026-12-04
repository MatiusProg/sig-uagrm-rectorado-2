import { useEffect, useMemo, useState } from 'react'
import Mapa, { type Base, type Foco, type RutaDibujo } from './components/Mapa'
import {
  CAPAS, NOMBRE_CAPA, buscar, calcularRuta, cargarDatos, cargarLeyenda, centro, cercaDe, dentroDe, nombrePiso,
  type Capa, type Datos, type Feature, type Leyenda, type Resultado,
} from './lib/api'
import './App.css'

type Pestana = 'capas' | 'buscar' | 'espacial' | 'ruta'
type Click = null | 'cerca' | 'origen'
/** Altura del panel en el celular: solo pestañas, mitad de pantalla o casi completa. */
type Hoja = 'min' | 'media' | 'max'
const esMovil = () => window.matchMedia('(max-width: 800px)').matches

const NOMBRE_RESULTADO: Record<string, string> = {
  ambiente: 'Ambiente', punto_interes: 'Punto', area: 'Área', edificio: 'Edificio', via: 'Vía',
}

export default function App() {
  const [datos, setDatos] = useState<Datos | null>(null)
  const [leyenda, setLeyenda] = useState<Leyenda[]>([])
  const [error, setError] = useState<string | null>(null)
  const [pestana, setPestana] = useState<Pestana>('capas')
  const [visibles, setVisibles] = useState<Record<Capa, boolean>>(
    { edificio: true, area: true, via: true, ambiente: true, punto_interes: true },
  )
  const [piso, setPiso] = useState<number | null>(null)
  const [base, setBase] = useState<Base>('satelite')
  const [foco, setFoco] = useState<Foco | null>(null)
  const [resaltados, setResaltados] = useState<Resultado[]>([])
  const [buffer, setBuffer] = useState<{ lon: number; lat: number; radio: number } | null>(null)
  const [poligono, setPoligono] = useState<string | null>(null)
  const [ruta, setRuta] = useState<RutaDibujo | null>(null)
  const [modoClick, setModoClick] = useState<Click>(null)
  const [tabla, setTabla] = useState<Capa | null>(null)
  const [hoja, setHoja] = useState<Hoja>('min')
  const [avisoRuta, setAvisoRuta] = useState<string | null>(null)
  // En el celular, el panel se pliega cuando hay que mirar o tocar el mapa
  const plegar = () => { if (esMovil()) setHoja('min') }
  const mostrar = () => { if (esMovil()) setHoja('media') }

  useEffect(() => {
    cargarDatos().then(setDatos).catch((e: Error) => setError(e.message))
    cargarLeyenda().then(setLeyenda).catch(() => {})
  }, [])

  const pisos = useMemo(() => {
    if (!datos) return []
    const s = new Set<number>()
    for (const f of [...datos.ambiente.features, ...datos.punto_interes.features])
      if (typeof f.properties.piso === 'number') s.add(f.properties.piso)
    return [...s].sort((a, b) => a - b)
  }, [datos])

  const irA = (lon: number, lat: number, codigo?: string, zoom?: number) => {
    setFoco({ lon, lat, codigo, zoom, n: Date.now() })
    plegar()
  }
  const elegirEnMapa = (c: Click) => { setModoClick(c); if (c) plegar() }
  const elegirPestana = (p: Pestana) => {
    if (p === pestana) setHoja(hoja === 'min' ? 'media' : 'min')
    else { setPestana(p); if (hoja === 'min') setHoja('media') }
  }
  // arrastrar la barra del panel hacia arriba o abajo
  const [arrastre, setArrastre] = useState<number | null>(null)
  const soltar = (y: number) => {
    if (arrastre === null) return
    const dy = y - arrastre
    setArrastre(null)
    if (Math.abs(dy) < 25) return
    const orden: Hoja[] = ['min', 'media', 'max']
    const i = orden.indexOf(hoja) + (dy < 0 ? 1 : -1)
    setHoja(orden[Math.max(0, Math.min(2, i))])
  }

  const limpiar = () => {
    setResaltados([]); setBuffer(null); setPoligono(null); setRuta(null); setModoClick(null); setAvisoRuta(null)
  }

  // estado compartido por los paneles de consulta espacial y ruta
  const [radio, setRadio] = useState(25)
  const [resultados, setResultados] = useState<Resultado[] | null>(null)
  const [origen, setOrigen] = useState<[number, number] | null>(null)

  const onClickMapa = async (lon: number, lat: number) => {
    if (modoClick === 'cerca') {
      setModoClick(null)
      setBuffer({ lon, lat, radio })
      setPoligono(null)
      try {
        const r = await cercaDe(lon, lat, radio)
        setResultados(r); setResaltados(r)
        mostrar()
      } catch (e) { setError((e as Error).message) }
    } else if (modoClick === 'origen') {
      setModoClick(null)
      setOrigen([lon, lat])
      mostrar()
    }
  }

  return (
    <div className="app">
      <header>
        <div>
          <h1>SIG UAGRM · <span className="largo">Edificio Administrativo</span><span className="corto">Rectorado (2)</span></h1>
          <p>Oficinas administrativas del Rectorado (2) · Campus Universitario · WGS84</p>
        </div>
        <div className="controles-header">
          <label>Piso
            <select value={piso ?? ''} onChange={(e) => setPiso(e.target.value === '' ? null : Number(e.target.value))}>
              <option value="">Todos</option>
              {pisos.map((p) => <option key={p} value={p}>{nombrePiso(p)}</option>)}
            </select>
          </label>
          <label><span className="largo">Mapa base</span><span className="corto">Mapa</span>
            <select value={base} onChange={(e) => setBase(e.target.value as Base)}>
              <option value="satelite">Satélite</option>
              <option value="calles">Calles</option>
            </select>
          </label>
        </div>
      </header>

      <aside className={`hoja-${hoja}`}>
        <div className="asa" onClick={() => setHoja(hoja === 'min' ? 'media' : hoja === 'media' ? 'max' : 'min')}
          onPointerDown={(e) => setArrastre(e.clientY)} onPointerUp={(e) => soltar(e.clientY)}
          aria-label="Subir o bajar el panel" role="button" />
        <nav onPointerDown={(e) => setArrastre(e.clientY)} onPointerUp={(e) => soltar(e.clientY)}>
          {(['capas', 'buscar', 'espacial', 'ruta'] as Pestana[]).map((p) => (
            <button key={p} className={pestana === p ? 'activa' : ''} onClick={() => elegirPestana(p)}>
              {p === 'espacial'
                ? <><span className="largo">Consultas espaciales</span><span className="corto">Consultas</span></>
                : { capas: 'Capas', buscar: 'Buscar', ruta: 'Ruta' }[p]}
            </button>
          ))}
        </nav>
        <div className="panel">
          {error && <p className="error" onClick={() => setError(null)}>{error}</p>}
          {!datos && !error && <p>Cargando capas…</p>}
          {datos && pestana === 'capas' && (
            <PanelCapas datos={datos} visibles={visibles} setVisibles={setVisibles} leyenda={leyenda}
              abrirTabla={(c) => { setTabla(c); plegar() }} />
          )}
          {datos && pestana === 'buscar' && <PanelBuscar datos={datos} irA={irA} setResaltados={setResaltados} />}
          {datos && pestana === 'espacial' && (
            <PanelEspacial datos={datos} radio={radio} setRadio={setRadio} modoClick={modoClick}
              setModoClick={elegirEnMapa} resultados={resultados} setResultados={setResultados}
              setResaltados={setResaltados} setPoligono={setPoligono} setBuffer={setBuffer} irA={irA} limpiar={limpiar} />
          )}
          {datos && pestana === 'ruta' && (
            <PanelRuta datos={datos} origen={origen} setOrigen={setOrigen} modoClick={modoClick}
              setModoClick={elegirEnMapa} setRuta={setRuta}
              alCalcular={(t) => { setAvisoRuta(t); plegar() }} setError={setError} limpiar={limpiar} />
          )}
        </div>
      </aside>

      <main>
        <Mapa datos={datos} visibles={visibles} piso={piso} base={base} foco={foco} resaltados={resaltados}
          buffer={buffer} poligono={poligono} ruta={ruta} modoClick={modoClick !== null} onClickMapa={onClickMapa} onPopup={plegar} />
        {avisoRuta && !modoClick && (
          <div className="aviso-ruta" onClick={() => setAvisoRuta(null)}>{avisoRuta} <span>×</span></div>
        )}
        {modoClick && <div className="aviso-click">Toque el mapa para elegir el punto <button onClick={() => { setModoClick(null); mostrar() }}>Cancelar</button></div>}
        {tabla && datos && <Tabla capa={tabla} datos={datos} piso={piso} cerrar={() => setTabla(null)} irA={irA} cambiar={setTabla} />}
      </main>
    </div>
  )
}

// ---------------------------------------------------------------------------------------------
function PanelCapas(p: {
  datos: Datos; visibles: Record<Capa, boolean>; setVisibles: (v: Record<Capa, boolean>) => void
  leyenda: Leyenda[]; abrirTabla: (c: Capa) => void
}) {
  const usados = useMemo(() => {
    const s = new Set<string>()
    for (const c of CAPAS) for (const f of p.datos[c].features) if (f.properties.tipo) s.add(`${c}:${f.properties.tipo}`)
    return s
  }, [p.datos])
  return (
    <>
      <h2>Capas</h2>
      <ul className="capas">
        {CAPAS.map((c) => (
          <li key={c}>
            <label>
              <input type="checkbox" checked={p.visibles[c]} onChange={(e) => p.setVisibles({ ...p.visibles, [c]: e.target.checked })} />
              {NOMBRE_CAPA[c]} <span className="n">{p.datos[c].features.length}</span>
            </label>
            <button className="link" onClick={() => p.abrirTabla(c)}>Tabla</button>
          </li>
        ))}
      </ul>
      <h2>Leyenda</h2>
      <ul className="leyenda">
        <li><span className="sim poligono" style={{ background: '#E5484D55', borderColor: '#E5484D' }} />Edificio</li>
        {p.leyenda.filter((l) => usados.has(`${l.capa}:${l.codigo}`)).map((l) => (
          <li key={`${l.capa}:${l.codigo}`}>
            <span className={`sim ${l.capa === 'area' ? 'poligono' : l.capa === 'via' ? 'linea' : 'punto'}`}
              style={l.capa === 'via' ? { background: l.codigo === 'PASILLO_TECHADO' ? '#F5D90A' : '#4CC3FF' }
                : l.capa === 'area' ? { background: l.color + '88', borderColor: l.color } : { background: l.color }} />
            {l.nombre} <small>({NOMBRE_RESULTADO[l.capa] ?? l.capa})</small>
          </li>
        ))}
      </ul>
      <p className="nota">El piso 2 sale del croquis (sin acceso para saber qué unidad ocupa cada oficina). Los pisos 3 y 4 no se pudieron levantar.</p>
    </>
  )
}

// ---------------------------------------------------------------------------------------------
function PanelBuscar(p: { datos: Datos; irA: (lon: number, lat: number, codigo?: string) => void; setResaltados: (r: Resultado[]) => void }) {
  const [q, setQ] = useState('')
  const [tipo, setTipo] = useState('')
  const [piso, setPiso] = useState('')
  const [unidad, setUnidad] = useState('')
  const [res, setRes] = useState<Resultado[] | null>(null)
  const filtros = { q, tipo, piso, unidad }
  // los filtros se aplican apenas se elige una opción
  const filtrar = (cambio: Partial<{ tipo: string; piso: string; unidad: string }>) => {
    if (cambio.tipo !== undefined) setTipo(cambio.tipo)
    if (cambio.piso !== undefined) setPiso(cambio.piso)
    if (cambio.unidad !== undefined) setUnidad(cambio.unidad)
    void ejecutar(cambio)
  }

  const amb = p.datos.ambiente.features
  const tipos = [...new Set(amb.map((f) => f.properties.tipo_nombre as string))].sort()
  const unidades = [...new Set(amb.map((f) => f.properties.unidad_nombre as string).filter(Boolean))].sort()
  const pisos = [...new Set(amb.map((f) => f.properties.piso as number))].sort()

  type Filtros = { q: string; tipo: string; piso: string; unidad: string }
  const ejecutar = async (cambio: Partial<Filtros> = {}) => {
    const { q, tipo, piso, unidad } = { ...filtros, ...cambio }
    // 1) texto: función buscar() de la base (sin tildes ni mayúsculas, busca también por unidad y sigla)
    let codigos: Set<string> | null = null
    let extra: Resultado[] = []
    if (q.trim()) {
      const r = await buscar(q.trim())
      codigos = new Set(r.map((x) => x.codigo))
      extra = r.filter((x) => x.capa !== 'ambiente')
    }
    // 2) filtros alfanuméricos sobre los atributos
    const filtrados = amb.filter((f) => {
      const a = f.properties
      return (!codigos || codigos.has(a.codigo)) && (!tipo || a.tipo_nombre === tipo) &&
        (piso === '' || a.piso === Number(piso)) && (!unidad || a.unidad_nombre === unidad)
    }).map((f) => {
      const [lon, lat] = centro(f)
      return { capa: 'ambiente', codigo: f.properties.codigo, nombre: f.properties.nombre ?? '', detalle: f.properties.tipo_nombre,
        piso: f.properties.piso, lon, lat } as Resultado
    })
    const todo = [...filtrados, ...(tipo || piso !== '' || unidad ? [] : extra)]
    setRes(todo)
    p.setResaltados(todo)
  }

  return (
    <>
      <h2>Consulta alfanumérica</h2>
      <form onSubmit={(e) => {
        e.preventDefault(); (document.activeElement as HTMLElement | null)?.blur(); void ejecutar()
      }} className="form">
        <div className="fila-busqueda">
          <input type="search" enterKeyHint="search" placeholder="Ej.: secretaría, DAEF, activo fijo" value={q}
            onChange={(e) => setQ(e.target.value)} />
          <button type="submit">Buscar</button>
        </div>
        <div className="filtros">
        <label>Tipo<select value={tipo} onChange={(e) => filtrar({ tipo: e.target.value })}><option value="">Todos</option>{tipos.map((t) => <option key={t}>{t}</option>)}</select></label>
        <label>Piso<select value={piso} onChange={(e) => filtrar({ piso: e.target.value })}><option value="">Todos</option>{pisos.map((x) => <option key={x} value={x}>{nombrePiso(x)}</option>)}</select></label>
        <label>Unidad<select value={unidad} onChange={(e) => filtrar({ unidad: e.target.value })}><option value="">Todas</option>{unidades.map((u) => <option key={u}>{u}</option>)}</select></label>
        </div>
      </form>
      <ListaResultados res={res} irA={p.irA} />
    </>
  )
}

function ListaResultados({ res, irA }: { res: Resultado[] | null; irA: (lon: number, lat: number, codigo?: string) => void }) {
  if (res === null) return null
  if (!res.length) return <p className="nota">Sin resultados.</p>
  return (
    <>
      <p className="nota">{res.length} resultado(s). Tóquelo para ubicarlo en el mapa.</p>
      <ul className="resultados">
        {res.map((r) => (
          <li key={r.capa + r.codigo} onClick={() => irA(r.lon, r.lat, r.codigo)}>
            <strong>{r.nombre}</strong>
            <small>
              {NOMBRE_RESULTADO[r.capa] ?? r.capa}{r.tipo || r.detalle ? ` · ${r.tipo ?? r.detalle}` : ''}
              {r.piso !== undefined && r.piso !== null ? ` · ${nombrePiso(r.piso)}` : ''}
              {r.distancia_m !== undefined ? ` · ${r.distancia_m} m` : ''}
            </small>
          </li>
        ))}
      </ul>
    </>
  )
}

// ---------------------------------------------------------------------------------------------
function PanelEspacial(p: {
  datos: Datos; radio: number; setRadio: (n: number) => void; modoClick: Click; setModoClick: (c: Click) => void
  resultados: Resultado[] | null; setResultados: (r: Resultado[] | null) => void; setResaltados: (r: Resultado[]) => void
  setPoligono: (c: string | null) => void; setBuffer: (b: null) => void
  irA: (lon: number, lat: number, codigo?: string, zoom?: number) => void; limpiar: () => void
}) {
  const poligonos = [...p.datos.edificio.features, ...p.datos.area.features]
  const [pol, setPol] = useState(poligonos[0]?.properties.codigo ?? '')
  const [pisoPol, setPisoPol] = useState('')

  const dentro = async () => {
    p.setBuffer(null)
    p.setPoligono(pol)
    const r = await dentroDe(pol, pisoPol === '' ? null : Number(pisoPol))
    p.setResultados(r); p.setResaltados(r)
    const f = poligonos.find((x) => x.properties.codigo === pol)
    if (f) { const [lon, lat] = centro(f); p.irA(lon, lat, undefined, 19) }
  }

  return (
    <>
      <h2>¿Qué hay cerca?</h2>
      <p className="nota">Proximidad: todo lo que está a menos de N metros de un punto (PostGIS <code>ST_DWithin</code>).</p>
      <div className="form">
        <label>Radio: {p.radio} m<input type="range" min={5} max={150} step={5} value={p.radio} onChange={(e) => p.setRadio(Number(e.target.value))} /></label>
        <button onClick={() => p.setModoClick(p.modoClick === 'cerca' ? null : 'cerca')}>
          {p.modoClick === 'cerca' ? 'Haga clic en el mapa…' : 'Elegir punto en el mapa'}
        </button>
      </div>

      <h2>¿Qué hay dentro?</h2>
      <p className="nota">Contención: elementos dentro del polígono de un edificio o área (<code>ST_Contains</code>).</p>
      <div className="form">
        <label>Polígono<select value={pol} onChange={(e) => setPol(e.target.value)}>
          {poligonos.map((f: Feature) => <option key={f.properties.codigo} value={f.properties.codigo}>{f.properties.nombre}</option>)}
        </select></label>
        <label>Piso<select value={pisoPol} onChange={(e) => setPisoPol(e.target.value)}>
          <option value="">Todos</option><option value="0">Planta baja</option><option value="1">Piso 1</option><option value="2">Piso 2</option>
        </select></label>
        <button onClick={() => void dentro()}>Consultar</button>
      </div>
      <button className="link" onClick={() => { p.limpiar(); p.setResultados(null) }}>Limpiar consulta</button>
      <ListaResultados res={p.resultados} irA={p.irA} />
    </>
  )
}

// ---------------------------------------------------------------------------------------------
function PanelRuta(p: {
  datos: Datos; origen: [number, number] | null; setOrigen: (o: [number, number] | null) => void
  modoClick: Click; setModoClick: (c: Click) => void; setRuta: (r: RutaDibujo | null) => void
  setError: (e: string | null) => void; limpiar: () => void; alCalcular: (info: string) => void
}) {
  const destinos = [...p.datos.ambiente.features, ...p.datos.punto_interes.features, ...p.datos.area.features]
  const viaAv = p.datos.via.features.find((f) => f.properties.codigo.endsWith('V07'))
  const salidaAv = viaAv ? ((viaAv.geometry.coordinates as [number, number][]).at(-1) as [number, number]) : null
  const [origenSel, setOrigenSel] = useState(salidaAv ? 'avenida' : 'mapa')
  const [destino, setDestino] = useState(destinos[0]?.properties.codigo ?? '')
  const [accesible, setAccesible] = useState(false)
  const [info, setInfo] = useState<string | null>(null)

  const o: [number, number] | null = origenSel === 'avenida' ? salidaAv
    : origenSel === 'mapa' ? p.origen
    : (() => { const f = destinos.find((x) => x.properties.codigo === origenSel); return f ? centro(f) : null })()

  const calcular = async () => {
    const fd = destinos.find((x) => x.properties.codigo === destino)
    if (!o || !fd) { p.setError('Elija origen y destino.'); return }
    const d = centro(fd)
    // Dentro de un edificio se llega por su entrada principal (la del Rectorado es solo con autorización)
    const entrada = fd.properties.edificio
      ? p.datos.punto_interes.features.find((x) => x.properties.edificio === fd.properties.edificio &&
          x.properties.tipo === 'ENTRADA' && x.properties.accesible === true && /principal/i.test(String(x.properties.nombre)))
      : undefined
    const r = await calcularRuta(o, entrada ? centro(entrada) : d, accesible)
    if (!r.encontrada || !r.ruta) { setInfo(r.motivo ?? 'No se encontró ruta.'); p.setRuta(null); return }
    p.setRuta({ linea: r.ruta as GeoJSON.Geometry, origen: o, destino: d })
    const pisoDest = fd.properties.piso
    const texto = (`Recorrido por la red: ${r.longitud_m} m (unos ${Math.max(1, Math.round((r.longitud_m ?? 0) / 75))} min a pie).` +
      (typeof pisoDest === 'number' && pisoDest > 0 ? ` El destino está en ${nombrePiso(pisoDest)}: subir por las gradas principales.` : '') +
      (r.seguridad?.length ? ` Elementos de seguridad cerca: ${r.seguridad.map((s) => s.nombre).join(', ')}.` : ''))
    setInfo(texto)
    p.alCalcular(texto)
  }

  return (
    <>
      <h2>Ruta más corta</h2>
      <p className="nota">Calculada en la base con pgRouting (Dijkstra) sobre la red de senderos levantada con GPS.</p>
      <div className="form">
        <label>Desde<select value={origenSel} onChange={(e) => setOrigenSel(e.target.value)}>
          {salidaAv && <option value="avenida">Salida a la avenida</option>}
          <option value="mapa">Un punto del mapa</option>
          {destinos.map((f) => <option key={f.properties.codigo} value={f.properties.codigo}>{f.properties.nombre}</option>)}
        </select></label>
        {origenSel === 'mapa' && (
          <button onClick={() => p.setModoClick('origen')}>{p.origen ? 'Cambiar punto de origen' : 'Elegir origen en el mapa'}</button>
        )}
        <label>Hasta<select value={destino} onChange={(e) => setDestino(e.target.value)}>
          {destinos.map((f) => <option key={f.properties.codigo} value={f.properties.codigo}>{f.properties.nombre}{typeof f.properties.piso === 'number' ? ` (${nombrePiso(f.properties.piso)})` : ''}</option>)}
        </select></label>
        <label className="check"><input type="checkbox" checked={accesible} onChange={(e) => setAccesible(e.target.checked)} /> Solo vías accesibles (silla de ruedas)</label>
        <button onClick={() => void calcular()}>Calcular ruta</button>
      </div>
      {info && <p className="info">{info}</p>}
      <button className="link" onClick={() => { p.limpiar(); setInfo(null) }}>Limpiar ruta</button>
    </>
  )
}

// ---------------------------------------------------------------------------------------------
const OCULTAS = new Set(['fotos', 'color', 'categoria', 'tipo', 'grupo', 'alias', 'edificio', 'unidad'])

function Tabla(p: { capa: Capa; datos: Datos; piso: number | null; cerrar: () => void; cambiar: (c: Capa) => void
  irA: (lon: number, lat: number, codigo?: string) => void }) {
  const feats = p.datos[p.capa].features.filter((f) => p.piso === null || !('piso' in f.properties) || f.properties.piso === p.piso)
  const cols = [...new Set(feats.flatMap((f) => Object.keys(f.properties)))].filter((c) => !OCULTAS.has(c))
  const csv = () => {
    const filas = [cols.join(','), ...feats.map((f) => cols.map((c) => JSON.stringify(f.properties[c] ?? '')).join(','))]
    const a = document.createElement('a')
    a.href = URL.createObjectURL(new Blob(['﻿' + filas.join('\n')], { type: 'text/csv' }))
    a.download = `${p.capa}.csv`
    a.click()
  }
  return (
    <div className="tabla">
      <div className="tabla-barra">
        <strong>Tabla de atributos:</strong>
        <select value={p.capa} onChange={(e) => p.cambiar(e.target.value as Capa)}>
          {CAPAS.map((c) => <option key={c} value={c}>{NOMBRE_CAPA[c]}</option>)}
        </select>
        <span>{feats.length} registro(s){p.piso !== null ? ` · ${nombrePiso(p.piso)}` : ''}</span>
        <button className="link" onClick={csv}>Exportar CSV</button>
        <button className="cerrar" onClick={p.cerrar}>×</button>
      </div>
      <div className="tabla-cuerpo">
        <table>
          <thead><tr>{cols.map((c) => <th key={c}>{c}</th>)}</tr></thead>
          <tbody>
            {feats.map((f) => (
              <tr key={f.properties.codigo} onClick={() => { const [lon, lat] = centro(f); p.irA(lon, lat, f.properties.codigo) }}>
                {cols.map((c) => {
                  const v = f.properties[c]
                  return <td key={c}>{c === 'piso' ? nombrePiso(v as number) : typeof v === 'boolean' ? (v ? 'Sí' : 'No') : v === null || v === undefined ? '' : String(v)}</td>
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
