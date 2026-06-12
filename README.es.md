# apthunt

**Pipeline autoalojado para buscar vivienda.** Scrapea con respeto los
portales de avisos de *tu* ciudad, normaliza todo en un solo CSV limpio y
explóralo en un tablero local muy cómodo — con seguimiento de bajadas de
precio, distancias a tus sitios, alertas push y cero suscripciones, cuentas
o APIs de pago.

*Read this in English: [README.md](README.md)*

> Nació de una búsqueda real de apartamento en Bogotá; se generalizó para que
> sirva en cualquier ciudad, cualquier moneda, comprando o arrendando.

<!-- captura: corre `apthunt demo && apthunt serve`, toma una captura y guárdala como docs/screenshot.png -->

## Por qué

Los portales quieren que hagas scroll infinito. Tú quieres un cerebro de
hoja de cálculo: *todo lo que está en mi presupuesto, en mis zonas, por
precio por m², con mis notas encima, y avísame cuando aparezca algo nuevo o
más barato.* apthunt es ese cerebro:

```
 portales ──▶ dicts crudos ──▶ normalizar ──▶ data/listings.csv ──▶ viewer.html ──▶ tú
 (cada uno            (limpiar + dedupe + precio/m²        (filtrar, mapa,
  pre-filtrado)        + diff de historial + alertas)       etiquetar, llamar)
```

## Funciones

- **Cualquier ciudad.** Todo lo específico del sitio y la ciudad vive en
  `config.toml`: zonas, presupuesto, moneda, locale, portales. FincaRaíz,
  Ciencuadras y Properati (Colombia) vienen integrados; **cualquier otro
  sitio se agrega con ~15 líneas de configuración, sin código**
  ([docs/ADDING_A_SITE.es.md](docs/ADDING_A_SITE.es.md)).
- **Bajadas de precio.** Cada scrape se guarda como snapshot y se compara:
  avisos nuevos, retirados y cambios de precio salen con insignias en el
  visor y (si quieres) como **notificación push gratis** a tu celular vía
  [ntfy.sh](https://ntfy.sh) — sin registro, sin API key.
- **Un tablero de verdad, en un archivo.** `viewer.html` corre local:
  tarjetas, tabla densa y mapa Leaflet con pines coloreados por valor de
  precio/m². Filtra por zona, precio (con atajo en millones), $/m², área,
  habitaciones, antigüedad, fuente, etiquetas. Estados, notas y etiquetas
  predefinidas de un clic — autoguardado en tu navegador y re-aplicado
  después de cada re-scrape. Cambio de idioma ES/EN.
- **Distancias a tus sitios.** Define puntos de interés (trabajo, familia,
  gimnasio) y cada aviso muestra los km en línea recta a cada uno —
  ordenable y filtrable. Sin API keys.
- **Prospectos (puerta fría).** ¿Te encanta un edificio que no está en
  venta? Regístralo como *prospecto*, llama a la portería y gestiona el
  embudo `por contactar → abierto a vender → negociando` junto a los avisos
  reales.
- **Cortés por diseño.** Respeta robots.txt, espacia las peticiones, pide
  pocas páginas y no martilla páginas de detalle (una página de búsqueda ≈
  21 avisos completos en FincaRaíz). Ver [Ética](#ética-y-uso-justo).
- **Sin lock-in.** CSV plano + un HTML autocontenido. Tus datos no salen de
  tu máquina (salvo las alertas que tú actives).

## Inicio rápido

```bash
git clone https://github.com/johnvergel-dev/House-Research.git apthunt
cd apthunt
pip install -e .          # instala scrapling + el comando `apthunt`

apthunt init              # asistente interactivo (ES/EN) -> config.toml
apthunt scrape            # la primera corrida crea tu línea base
apthunt serve             # abre http://localhost:8000/viewer.html
```

¿Sin configurar nada y solo quieres verlo? `apthunt demo && apthunt serve`.

> Python ≥ 3.10. El portal opcional `metrocuadrado` y el modo
> `fetcher = "browser"` requieren además `scrapling install` una vez
> (descarga un navegador headless).

## Comandos

| Comando | Qué hace |
|---|---|
| `apthunt init` | Asistente interactivo → escribe `config.toml` (bilingüe) |
| `apthunt scrape` | Corre los portales activos → normaliza → dedupe → diff → alerta. Flags: `--portal X` `--zone Y` `--max-pages N` `--dump-html DIR` |
| `apthunt serve` | Sirve la carpeta + abre el visor (puerto 8000 por defecto — consérvalo: tus ediciones del navegador van atadas al origen) |
| `apthunt diff` | Qué cambió en el último scrape; `apthunt diff <snapA> <snapB>` compara dos snapshots |
| `apthunt add` | Agrega a mano un aviso o un *prospecto* no listado (la forma segura de incluir hallazgos de Facebook/Instagram) |
| `apthunt test-adapter F --portal X` | Parsea un HTML guardado (o URL) con un adaptador: conteos, filas de muestra, cobertura por campo |
| `apthunt demo` | Escribe datos de muestra para ver el visor al instante |
| `apthunt notify-test` | Envía un push de prueba a tu topic de ntfy |
| `apthunt migrate-v1` | Actualiza un `listings.csv` v1 (era Bogotá) + ediciones del navegador |

Todos aceptan `--config RUTA` (por defecto `./config.toml`) y `-h`.

## Configurar

Copia [`config.example.toml`](config.example.toml) a `config.toml` (o deja
que `apthunt init` lo escriba) y edítalo. El ejemplo es una configuración
real de Bogotá; cada llave está documentada en
[docs/CONFIG.md](docs/CONFIG.md) (inglés). En corto:

```toml
[search]   operation = "sale"            # o "rent"
           city = "Bogotá, Colombia"
[filters]  price_max = 800_000_000
           zones = ["Chapinero", "Teusaquillo", "Chicó"]
[locale]   language = "es"  currency = "COP"  locale = "es-CO"
[[pois]]   name = "Oficina"  lat = 4.6585  lng = -74.0935
[notify]   ntfy_topic = "apthunt-tunombre-x7k2"
[portals.fincaraiz]  enabled = true  city_slug = "bogota"
```

`config.toml` y `data/` están en el **.gitignore** — tu presupuesto, notas y
datos scrapeados se quedan en tu máquina.

## Agrega el portal de tu ciudad (sin código)

La mayoría de los sitios de avisos entregan sus datos en una de tres formas
legibles por máquina. apthunt trae un motor para cada una:

| Motor | Cuándo | Tú das |
|---|---|---|
| `next_data` | El sitio es Next.js (muy común) — el código fuente muestra `<script id="__NEXT_DATA__">` | la ruta al arreglo de avisos + un mapa de campos |
| `jsonld` | El código fuente muestra `<script type="application/ld+json">` con Products | normalmente solo la URL de búsqueda |
| `css` | Último recurso: tarjetas renderizadas en el servidor | un selector de tarjeta + selectores por campo |

El paso a paso de ~15 minutos (DevTools, validación con
`apthunt test-adapter`, etiqueta para salir a producción):
**[docs/ADDING_A_SITE.es.md](docs/ADDING_A_SITE.es.md)**. Hay plantillas
funcionales en [`examples/`](examples/). Si armas el adaptador de tu ciudad,
por favor mándalo en un PR a `examples/` para que la siguiente persona
arranque desde el tuyo.

## Cambios y alertas

Cada scrape guarda un snapshot del CSV en `data/history/` y escribe
`data/changes.json`. El visor muestra **insignias de Nuevo**, **píldoras de
bajada de precio con el precio viejo tachado** y un panel de **Retirados**.
`apthunt diff` imprime lo mismo en la terminal.

Para alertas push: instala la app de [ntfy](https://ntfy.sh), elige un topic
largo y aleatorio, ponlo en `[notify] ntfy_topic` y corre
`apthunt notify-test`. Programa los scrapes con el Programador de tareas /
cron — recetas en [docs/SCHEDULING.es.md](docs/SCHEDULING.es.md).

## Ética y uso justo

- apthunt **respeta robots.txt**, espacia las peticiones (~6 s) y pide unas
  pocas páginas de búsqueda por corrida — una fracción de lo que causa una
  sesión humana de scroll.
- Varios portales prohíben el scraping en sus términos. **Tú** eres
  responsable de mantenerte dentro de los términos de los sitios que
  actives. Mantén el volumen bajo; trata esto como un acelerador personal,
  no como minería de datos, y conserva las alertas de búsqueda guardada de
  los propios portales como tu respaldo confiable.
- Los datos scrapeados son para **tu propia búsqueda**. No los republiques.

## Preguntas frecuentes

**¿Necesita servidor?** No. `apthunt serve` usa el http.server de Python en
localhost para que el visor cargue tu CSV solo. También puedes abrir
`viewer.html` con doble clic y usar el botón *Cargar CSV*.

**¿Dónde quedan mis notas/etiquetas?** En el localStorage de tu navegador,
por id de aviso, re-aplicadas en cada carga. *Exportar CSV* las baja a un
archivo cuando quieras respaldo portable.

**¿Arriendo en vez de compra?** `operation = "rent"` — mismo pipeline, las
etiquetas se adaptan.

## Licencia

[MIT](LICENSE). Buena cacería. 🏠
