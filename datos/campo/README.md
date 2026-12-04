# Levantamiento de campo (30-11 al 04-12-2026)

Datos crudos tal como llegaron del grupo. **No se editan aquí**: la limpieza la hace el ETL y el resultado va a Supabase.

Un `.swmz` de SW Maps es un zip con `Projects/*.swm2` (SQLite) y `Photos/`.

| Archivo | Quién | Qué trae |
|---|---|---|
| `swmaps/yeison-exterior.swmz` | Yeison | 1 oficina (DIEU), entrada principal, sendero "Tramo 1" (54 puntos), 3 fotos |
| `swmaps/cristian-planta-baja.swmz` | Cristian | Planta baja: secretaría general, 2 cajas, recepción, 4 entradas, 7 fotos |
| `swmaps/douglas-pisos-superiores.swmz` | Douglas | Piso 1: 9 oficinas/secretarías, baño y gradas, 1 foto |
| `swmaps/luis-sendero.swmz` | Luis | Entrada principal y sendero "entrada más cercana" (11 puntos), 1 foto |
| `croquis/yeison-exterior.jpeg` | Yeison | Exterior: entrada principal, rampa, paso de cebra, Cruce 1, Tramos 1 y 2, parqueo |
| `croquis/cristian-planta-baja.jpeg` | Cristian | Planta baja: Secretaría General, Recepción, gradas, Rectorado |
| `fotos-karen/*.jpeg` | Karen | Parqueos y paso de cebra (sin GPS: WhatsApp borra el EXIF) |

Pendiente: croquis de Douglas.

## Observaciones

- Los puntos de Douglas en el piso 1 no tienen GPS (precisión 0, altura 0, todos a las 11:04 del 04-12): se ubicaron a mano en el mapa. Su posición es aproximada. A partir del 2.º piso el GPS no marcaba bien y no hubo acceso a más oficinas.
- En interiores el GPS falla bastante: hay puntos de Cristian a 50–60 m del edificio. Se corrigen contra el croquis al digitalizar.
- Hay registros sin geometría (uno de Yeison, uno de Cristian, un "Tramo 1" duplicado): el ETL los descarta.
- `EDIFICIO` viene como `campus-adm`, `CAMPUS-ADM` o `Edificio administrativo`: se normaliza a `CAMPUS-ADM`.
