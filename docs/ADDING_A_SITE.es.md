# Agrega el portal de tu ciudad — sin escribir código

*In English: [ADDING_A_SITE.md](ADDING_A_SITE.md)*

apthunt trae portales colombianos integrados, pero la gracia de los motores
sin código es que **puedes conectar los sitios de avisos de tu propia
ciudad en ~15 minutos**, solo desde `config.toml`. Este es el paso a paso.

## 0. El árbol de decisión

Abre la **página de resultados de búsqueda** del portal (una búsqueda real:
ciudad + una zona + venta/arriendo) en el navegador, dale `Ctrl+U` (ver
código fuente) y revisa, en este orden:

1. `Ctrl+F` por `__NEXT_DATA__` → ¿aparece? Usa **engine = "next_data"**
   (el mejor).
2. `Ctrl+F` por `application/ld+json` → ¿aparece, y el JSON menciona
   `Product`, `RealEstateListing`, `ItemList` o precios? Usa
   **engine = "jsonld"** (el más fácil).
3. ¿Ninguno, pero el HTML de los avisos sí está en el código fuente
   (encuentras un precio buscándolo)? Usa **engine = "css"** (el más frágil).
4. ¿Nada de lo anterior (el código fuente es un cascarón de JS)? El sitio
   renderiza en el cliente: agrega `fetcher = "browser"` (requiere
   `scrapling install` una vez) y usa el motor `css` sobre el DOM
   renderizado — o salta ese sitio y usa sus alertas por correo.

## 1. Captura una página para trabajar

No iteres contra el sitio en vivo. Guarda la página de búsqueda una vez:

- Navegador: `Ctrl+S` → "Página web, solo HTML" → `misitio.html`, **o**
- si el fetch básico funciona: `apthunt scrape --portal misitio
  --max-pages 1 --dump-html data/debug` después del paso 2.

Cada ajuste del config lo validas offline contra ese archivo:

```bash
apthunt test-adapter misitio.html --portal misitio
```

Imprime cuántos avisos parseó, 5 filas de muestra y una barra de cobertura
por campo — ese es tu ciclo de retroalimentación.

## 2. Describe la URL de búsqueda

Haz un par de búsquedas reales en el portal mirando la barra de direcciones.
Necesitas una plantilla con placeholders:

```toml
[portals.misitio]
enabled = false                       # apagado hasta que test-adapter pase
engine = "next_data"                  # decidido en el paso 0
search_url = "https://portal.ejemplo/venta/{zone}?max={price_max}"
```

Placeholders disponibles: `{zone}` (el slug de tu zona), `{page}`,
`{price_min}`, `{price_max}`, `{min_bedrooms}`. ¿La URL no lleva `{zone}`?
No importa — la búsqueda corre una vez para toda la ciudad y tu filtro de
zonas poda el resto.

Paginación, si quieres más de la página 1:

```toml
pagination = "suffix"                 # página 2 -> search_url + "/pagina2"
page_suffix = "/pagina{page}"
# o:
pagination = "param"                  # página 2 -> ...&page=2
page_param = "page"
```

## 3a. Motor `next_data`: encuentra el arreglo y mapea campos

En el código fuente, copia el JSON de
`<script id="__NEXT_DATA__" …>…</script>` a un visor de JSON (más fácil aún:
en la consola de DevTools, sobre la página misma,
`JSON.parse(document.getElementById('__NEXT_DATA__').textContent)`).
Recórrelo hasta dar con **el arreglo de avisos** — suele estar bajo algo
como `props.pageProps.searchResult.listings`. Esa es tu `items_path`:

```toml
items_path = "props.pageProps.searchResult.listings"
url_prefix = "https://portal.ejemplo"   # si los links vienen relativos
```

Expande UN item y mapea sus campos:

```toml
[portals.misitio.fields]
title = "title|name"            # "a|b" = prueba a, luego b (gana el primero con valor)
price = "price.amount"          # los puntos caminan objetos; números indexan listas
area_m2 = "surface.value|m2"
bedrooms = "bedrooms|rooms"
bathrooms = "bathrooms"
source_url = "link"
neighborhood = "location.neighborhood.name"
lat = "location.lat"
lng = "location.lon"
image_url = "pictures.0.url"
tipo = "=apartamento"           # "=x" = constante
```

Campos canónicos mapeables: `title, price, monthly_fee, area_m2, bedrooms,
bathrooms, stratum, age_years, zone, neighborhood, address, source_url,
lat, lng, image_url, contact_phone, tipo`. Lo que no encuentres queda en
blanco — el pipeline tolera vacíos (y la mezcla entre portales muchas veces
los rellena desde otra fuente).

## 3b. Motor `jsonld`: casi nunca hay que mapear

```toml
[portals.misitio]
enabled = false
engine = "jsonld"
search_url = "https://portal.ejemplo/arriendo/{zone}"
delay = 6
```

El mapeo estándar de schema.org (name, url, offers.price,
itemOffered.floorSize/geo/baños, image) ya viene integrado. Si el portal
mete algo no estándar en su JSON-LD, agrega una tabla
`[portals.misitio.fields]` con rutas con puntos sobre el objeto crudo —
sobreescriben los valores por defecto.

## 3c. Motor `css`: selectores como último recurso

Encuentra el contenedor repetido de la tarjeta en DevTools (clic derecho en
un aviso → Inspeccionar). Luego selectores por campo, con `::text` /
`::attr(nombre)`:

```toml
items = "article.listing-card"
[portals.misitio.fields]
title = "h2.card-title::text"
price = "span.price::text"           # "$ 1.234.567" sirve — se extraen los dígitos
source_url = "a.card-link::attr(href)"
```

Prefiere atributos que se vean estables (`data-test=…`, `data-qa=…`, clases
semánticas) sobre los generados (`css-1x2y3z`).

## 4. Valida offline y sal a producción

```bash
apthunt test-adapter misitio.html --portal misitio
#  [misitio] parsed 24 listings, 19 passed filters, 19 after dedupe
#    ... filas de muestra ...
#    cobertura: price ████████████ 19/19   lat ░░ 0/19 ...
```

Itera el config hasta que los conteos y la cobertura se vean bien. Después:

```toml
enabled = true
max_pages = 2          # empieza bajo
delay = 6              # segundos entre peticiones — no lo bajes
```

```bash
apthunt scrape --portal misitio --max-pages 1    # primera corrida real, con calma
```

## 5. Etiqueta y legalidad (léete este)

- **robots.txt se respeta siempre** — si el portal prohíbe la ruta, apthunt
  la salta. No le des la vuelta; usa las alertas por correo del portal.
- Mantén `delay` ≥ 6 s y `max_pages` bajo. Una corrida debe parecer un
  humano curioso, no un crawler.
- Varios portales prohíben el scraping en sus Términos de Servicio.
  Activar un portal es decisión y responsabilidad **tuya**, en tu
  jurisdicción.
- Scrapea para tu búsqueda personal. No redistribuyas los datos ni montes
  un producto encima.
- Si el sitio ofrece API oficial o feed de datos — usa eso.

## 6. Compártelo

Si conectaste un portal de tu ciudad, copia el bloque `[portals.X]` a un
archivo en `examples/` (sin secretos, `enabled = false`) y abre un PR — la
siguiente persona de tu ciudad arrancará desde tus 15 minutos en vez de los
suyos. Anota más o menos cuándo funcionó por última vez; los portales
cambian.
